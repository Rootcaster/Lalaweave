"""Bodies: reading, catalogue of installed bodies, Hyur -> Lalafell fitting and continuous deformation field."""
import hashlib, json, re, struct
from pathlib import Path
import numpy as np
from . import otopop, config, geo, hktag, mdl, sqpack
from .config import DATA
from .language import txt
SHAPES = ('Middy', 'Vanilla', 'Shini'); MENU = ('Vanilla', 'Middy', 'Shini'); menu_order = lambda l: sorted(l, key=lambda f: MENU.index(f) if f in MENU else 9)       # SHAPES: order of the calculations, the first one is the reference. MENU: order shown to the user, the same as in FluxHD2
PLACES = ('top', 'dwn', 'glv', 'sho'); JEWELS = ('ear', 'nek', 'wrs', 'ril', 'rir')       # jewels: many mods use these slots for a jacket, a belt or sleeves
REGIONS = ('torso', 'armL', 'armR', 'legL', 'legR', 'footL', 'footR', 'handL', 'handR') + tuple(f'{d}{c}' for c in 'LR' for d in ('oya', 'hito', 'naka', 'kusu', 'ko')) + ('skirt',)


def region_of(bone_names):
    """Body region driven by a bone."""
    c = 'L' if bone_names.endswith('_l') else 'R'
    if bone_names.startswith('iv_asi') or bone_names in (f'j_asi_d_{c.lower()}', f'j_asi_e_{c.lower()}'): return 'foot' + c
    for d in ('oya', 'hito', 'naka', 'kusu', 'ko'):
        if re.match(rf'(j|iv)_{d}_', bone_names) and bone_names[-2:] in ('_l', '_r'): return d + c
    if bone_names.startswith('j_sk_'): return 'skirt'
    if bone_names.startswith(('j_asi', 'n_hizasoubi', 'iv_daitai')): return 'leg' + c
    if re.match(r'j_te_|n_hte|n_buki_', bone_names): return 'hand' + c
    if re.match(r'j_ude|n_hhiji|n_hijisoubi|n_kataarmor|iv_nitoukin', bone_names): return 'arm' + c
    return 'torso'


def regions(W, bone_names):
    G = np.zeros((len(W), len(REGIONS)))
    for k, o in enumerate(bone_names): G[:, REGIONS.index(region_of(o))] += W[:, k]
    j = G[:, -1:]; G[:, 0:1] += j * .4; G[:, 3:5] += j * .5; G = G[:, :-1]
    return G / np.maximum(np.linalg.norm(G, axis=1, keepdims=True), 1e-9)


def neighbour_regions(G):
    """Extend each region to the ones touching it (hips and thigh, arm and hand...), never from one side to the other."""
    M = np.eye(len(REGIONS) - 1); i = REGIONS.index
    for c in 'LR':
        for a, b in (('torso', 'leg' + c), ('torso', 'arm' + c), ('leg' + c, 'foot' + c), ('arm' + c, 'hand' + c), *(('hand' + c, d + c) for d in ('oya', 'hito', 'naka', 'kusu', 'ko'))): M[i(a), i(b)] = M[i(b), i(a)] = .5
    return G @ M


# ---------- skeletons
def _skeleton(data):
    hk = struct.unpack_from('<I', data, 12)[0] if data[4:8] != b'0021' else struct.unpack_from('<H', data, 10)[0]
    sk = hktag.parse(data[hk:]).find('hkaSkeleton')[0]; part_names = [b['name'] for b in sk['bones']]; par = list(sk['parentIndices']); M = []
    for i, r in enumerate(sk['referencePose']):
        x, y, z, w = r[4:8]; R = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
        m = np.eye(4); m[:3, :3] = R * np.array(r[8:11]); m[:3, 3] = r[:3]; M.append(M[par[i]] @ m if par[i] >= 0 else m)
    return part_names, par, np.array(M)


def read_skin(raw_model, skin=r'b0001_(bibo|gen3|tbse|a|b|fluxhd_female)\.mtrl$'):
    """Points, triangles, weights and UVs of the skin of a model."""
    ms, _ = mdl.read(raw_model); ms = [m for m in ms if m.vc and len(m.tris) and re.search(skin, m.mat)]
    if not ms: return None
    return join(ms)


def join(ms):
    """One skin out of several meshes."""
    bone_names = sorted({b for m in ms for b in m.bones}); n = 0; T = []
    for m in ms: T.append(m.tris + n); n += m.vc
    return dict(P=np.concatenate([m.P for m in ms]), T=np.concatenate(T), W=np.concatenate([m.weights(bone_names) for m in ms]), bone_names=bone_names, UV=np.concatenate([m.UV for m in ms]))


def merge(parts):
    bone_names = sorted({o for p in parts for o in p['bone_names']}); n = 0; T = []; W = []
    for p in parts:
        T.append(p['T'] + n); n += len(p['P']); w = np.zeros((len(p['P']), len(bone_names))); w[:, [bone_names.index(o) for o in p['bone_names']]] = p['W']; W.append(w)
    return dict(P=np.concatenate([p['P'] for p in parts]), T=np.concatenate(T), W=np.concatenate(W), bone_names=bone_names, UV=np.concatenate([p['UV'] for p in parts]))


def _save(f, p, **k): np.savez_compressed(f, P=p['P'].astype('f4'), T=p['T'].astype('i4'), W=p['W'].astype('f4'), bone_names=p['bone_names'], UV=p['UV'].astype('f4'), **k)
def _load(f):
    d = np.load(f); return dict(P=d['P'].astype(float), T=d['T'].astype(int), W=d['W'].astype(float), bone_names=[str(x) for x in d['bone_names']], UV=d['UV'].astype(float))


# ---------- preparation (only once)
def _source_models(folder):
    primary = sorted(folder.rglob('c0201e0000_*.mdl'))
    if not any(f.stem.endswith('_top') for f in primary):
        return []
    slots = {f.stem[-3:] for f in primary}
    for slot in ('glv', 'sho'):
        if slot not in slots:
            primary.extend(sorted(folder.rglob(f'c0201e0279_{slot}.mdl')))
    return primary


def _declared_models(folder):
    """{(slot, set): {file: title}} of the female bodies that Penumbra reads in this folder, whatever the names of the files."""
    def load(f):
        try: d = json.loads(f.read_text(encoding='utf-8-sig'))
        except (OSError, ValueError): return {}
        return d if isinstance(d, dict) else {}
    meta = load(folder / 'meta.json')
    root = folder.resolve()
    models = {}
    groups = [*(meta.get('Groups') or []), *(load(f) for f in sorted(folder.glob('group_*.json')))]       # one file per group before the version 4 of these packs
    for group in [dict(Options=[meta.get('DefaultData') or {}, load(folder / 'default_mod.json')]), *groups]:
        for option in group.get('Options') or []:
            for key, value in (option.get('Files') or {}).items():
                match = re.fullmatch(r'chara/equipment/e(0000|0279)/model/c0201e\1_(top|dwn|glv|sho)\.mdl', key.replace(chr(92), '/').lower())
                if not match or not isinstance(value, str): continue
                path = (root / value.replace(chr(92), '/')).resolve()
                if not path.is_relative_to(root) or path.suffix.lower() != '.mdl' or not path.is_file(): continue
                slot = match[2]
                title = option.get('Name') or path.stem
                if title.lower() in ('sfw m', 'm'): title = 'SFW Medium' if title.lower() == 'sfw m' else 'Medium'
                if slot == 'dwn':
                    title = path.parent.name.split(' - ')[0] + ' · ' + title
                models.setdefault((slot, match[1]), {})[path] = title
    return models


def _neolithe_models(folder):
    """The renamed meshes of Neolithe packs."""
    models = _declared_models(folder)
    if ('top', '0000') not in models: return []
    return [(path, slot, title) for slot in PLACES
            for path, title in (models.get((slot, '0000')) or models.get((slot, '0279'), {})).items()]


def _lone_parts(folder, slot):
    """Hands or feet of a folder without a chest, or under another file name. Only used when no body brings them."""
    declared = _declared_models(folder)
    for eq in ('0000', '0279'):
        named = sorted(folder.rglob(f'c0201e{eq}_{slot}.mdl')); r = dict.fromkeys(named) | declared.get((slot, eq), {})
        if r: return [(f, slot, title) for f, title in r.items()]
    return []


def flux_folder(mods):
    mods = Path(mods); return next((d for d in (mods / '[IVCS] FluxHD2', *sorted(mods.glob('*FluxHD2*'))) if list(d.rglob('c1201e0000_top.mdl')) and list(d.rglob('c1201e0000_dwn.mdl'))), None) if mods.is_dir() else None


def run_setup(mods, game_dir, say=print):
    """Copy what is needed from the bodies installed on the user's computer into app_data/. Nothing is shipped with the program."""
    given = bool(str(mods).strip()); mods = Path(mods); DATA.mkdir(parents=True, exist_ok=True); sqpack.ROOT = str(Path(game_dir) / 'game/sqpack/ffxiv') + '/'; sqpack._idx.clear()
    if not Path(sqpack.ROOT).is_dir(): raise ValueError(txt('This is not the game folder: it must contain “game”.'))
    sk = {}
    for r in ('c0201', 'c1101'):
        b = sqpack.read(f'chara/human/{r}/skeleton/base/b0001/skl_{r}b0001.sklb')
        if b is None: raise ValueError(txt('The game folder does not contain the expected skeletons.'))
        n, p, M = _skeleton(b); sk |= {r + '_n': n, r + '_p': p, r + '_M': M}
    np.savez(DATA / 'skeletons.npz', **sk); say(txt('Skeletons read from the game'))
    flux = flux_folder(mods) if given else None
    if not flux: raise ValueError(txt('FluxHD2 is not installed in this Penumbra mod folder.'))
    every_file = [(f, '/' + f.relative_to(flux).as_posix().lower()) for f in flux.rglob('*.mdl')]
    def pick_one(*words, excluding=()):
        r = [f for f, s in every_file if all(m in s for m in words) and not any(x in s for x in excluding)]
        if not r: raise ValueError(txt('FluxHD2 is incomplete: {what}', what=' '.join(words)))
        return min(r, key=lambda f: len(str(f))).read_bytes()
    c = DATA / 'target'; c.mkdir(exist_ok=True)
    for f in SHAPES: (c / f'top_{f}.mdl').write_bytes(pick_one('/' + f.lower() + '/', 'c1201e0000_top'))
    (c / 'dwn.mdl').write_bytes(pick_one('/closed/', 'c1201e0000_dwn')); (c / 'glv.mdl').write_bytes(pick_one('c1201e0000_glv')); (c / 'sho.mdl').write_bytes(pick_one('c1201e0000_sho'))
    say('FluxHD2 : ' + flux.name)
    s = DATA / 'sources'; s.mkdir(exist_ok=True); seen = {}; current = set(); n = 0
    def keep(family, fs):
        """Write the skins of these models. Returns how many were kept."""
        kept = 0
        for f, pl, option_name in fs:
            b = f.read_bytes(); h = hashlib.md5(b).hexdigest()[:10]
            if pl not in PLACES or h in seen: continue
            seen[h] = 1
            try: p = read_skin(b, r'b0001_bibo\.mtrl$')
            except Exception: continue
            if p is None or len(p['P']) < 800: continue
            geo_h = hashlib.md5(np.round(p['P'], 4).tobytes()).hexdigest()[:10]
            if geo_h in seen: continue
            seen[geo_h] = 1
            title = option_name or (f.parts[f.parts.index('chara') - 1] if 'chara' in f.parts else f'{pl} {f.parent.name}')
            suffix = '_e0279' if f.stem.startswith('c0201e0279_') else ''
            name = f'{pl}_{family}_{geo_h}{suffix}'
            _save(s / (name + '.npz'), p)
            current.add(name)
            (s / (name + '.txt')).write_text(f'{family} · {title}', encoding='utf-8'); kept += 1
        return kept
    families = {family: list(dict.fromkeys(d for m in pattern for d in sorted(mods.glob(m), reverse=True))) for family, pattern in (('Rue+', ('hs-Rue+*', '*Rue+*')), ('YAB+', ('*Yet Another Body+*', '*YAB+*')), ('Tre+', ('hs-Tre-*', '*Tre+*', '*Tre*')), ('Bibo+', ('Bibo+*', '*Bibo*')), ('Neolithe', ('*[Nn][eéEÉ]olithe*',)))}
    for family, folders in families.items():
        for d in folders:
            have = {k.split('_')[0] for k in current if k.split('_')[1] == family}
            fs = (_neolithe_models(d) if family == 'Neolithe' else
                  [(f, f.stem[-3:], None) for f in _source_models(d)])
            if have and (family != 'YAB+' or 'dwn' in have): fs = [x for x in fs if x[1] not in have]       # another folder only brings the parts the first ones lack, feet for example
            if not fs: continue
            n += keep(family, fs)
            say(f'{family} : {d.name}')
            if all(any(k.startswith(f'{pl}_{family}_') for k in current) for pl in PLACES): break
    for slot in ('glv', 'sho'):       # hands and feet are nearly the same on all these bodies: one is enough
        if not current or any(k.startswith(slot + '_') for k in current): continue
        for family, d in ((family, d) for family, folders in families.items() for d in folders):
            if k := keep(family, _lone_parts(d, slot)): n += k; say(f'{family} : {d.name}'); break
    from . import men
    for_men = men.setup(mods, flux, say); current |= for_men; n += len(for_men)
    if not n:
        try:
            otopop.part('top', mods)
        except ValueError:
            raise ValueError(txt('No compatible Hyur or Otopop body was found.')) from None
        n = 1
        say('Otopop')
    # Only prune generated references after a successful scan.
    for old in s.glob('*.npz'):
        if old.stem not in current and re.fullmatch(r'(top|dwn|sho|glv)_[^_]+_[0-9a-f]{10}(_e0279)?', old.stem):
            old.unlink()
            old.with_suffix('.txt').unlink(missing_ok=True)
    (DATA / 'ready.json').write_text(json.dumps(dict(bodies=n, flux=flux.name), ensure_ascii=False), encoding='utf-8'); say(txt('{n} bodies ready', n=n)); return n


def ready(): return (DATA / 'ready.json').exists()
def complete(wanted, say=print):
    """Read the installed bodies again if the list lacks a part to convert: it may date from a former version, which did not find it, or from before a body was installed."""
    have = {f.name[:3] for f in (DATA / 'sources').glob('*.npz') if '_TBSE' not in f.name}
    if not have or have >= set(wanted) & set(PLACES): return
    mods, game_dir = config.guess_folders()
    if not mods or not game_dir: return
    say(txt('Reading the installed bodies'))
    try: run_setup(mods, game_dir, say)
    except (OSError, ValueError, LookupError, struct.error): pass       # the conversion goes on with the former list, and says what it lacks
def installed(): return {f.name.split('_')[1].rstrip('+').lower() for f in (DATA / 'sources').glob('top_*.npz') if '_TBSE' not in f.name}       # bodies for women


class Catalogue:
    def __init__(self, man=False):
        """man: the bodies for men, the usual ones first, instead of the bodies for women."""
        self.man = man; self.f = sorted(f for f in (DATA / 'sources').glob('*.npz') if ('_TBSE' in f.name) == man); self.c = {}
        if man: self.f.sort(key=lambda f: f.name.split('_')[1] not in ('TBSE', 'TBSE-X'))
    def oto_source(self, slot):
        raw = otopop.part(slot).read_bytes()
        key = Path(f'{slot}_Otopop_{hashlib.md5(raw).hexdigest()}.mdl')
        self.c[key] = read_skin(raw, otopop.SKIN)
        if self.c[key] is None:
            raise ValueError(txt('Install Otopop in Penumbra first.'))
        return key

    def read_data(self, f):
        if f not in self.c:
            # run_setup only accepts b0001_bibo. Older catalogues have no layout field.
            self.c[f] = dict(_load(f), layout='bibo')
        return self.c[f]
    def title(self, f): return f.with_suffix('.txt').read_text(encoding='utf-8')
    def _game_reference(self, place):
        # Keep the vanilla mesh out of the installed catalogue. Its own cache
        # key prevents reusing this fit once a modded reference is installed.
        race = 'c0101' if self.man else 'c0201'; key = DATA / 'game' / f'{place}_Game_{race}e0000.npz'
        if key not in self.c:
            if not sqpack.ROOT:
                game = config.guess_folders()[1]
                if not game: return None
                sqpack.ROOT = str(Path(game) / 'game/sqpack/ffxiv') + '/'
                sqpack._idx.clear()
            try:
                raw = sqpack.read(f'chara/equipment/e0000/model/{race}e0000_{place}.mdl')
                data = read_skin(raw, r'b0001_a\.mtrl$') if raw else None
            except (OSError, ValueError, IndexError, struct.error):
                return None
            if data is None: return None
            self.c[key] = data
        return key

    def choose(self, place, skin=None, family=None, *, unused=False, hips=None):
        """Installed body closest to the skin shipped with the mod (compares shapes, not names)."""
        c = [f for f in self.f if f.name.startswith(place)]
        # Keep the additional variants out of unrelated conversions and their cache keys.
        preferred = [f for f in c if ('_Neolithe_' in f.name) == (family == 'Neolithe')]
        c = preferred or c
        # Preserve existing fits when a standard reference is available.
        c = [f for f in c if not f.stem.endswith('_e0279')] or c
        if not c:
            if unused and self.f:
                reference = self._game_reference(place)
                if reference is not None: return reference, None
            raise ValueError(txt('Missing Hyur reference ({slot}). Check your game and Penumbra folders, then run Prepare again with a complete body installed.', slot=place))
        if skin is None:
            r = [f for f in c if family and f'_{family}_' in f.name] or c
            if '_Neolithe_' in r[0].name:
                if place == 'dwn' and hips:
                    size, belly = hips
                    group = 'neobelly legs' if belly else 'default legs'
                    wanted = f'{group} · sfw {size}'
                    match = next((f for f in r if self.title(f).lower().endswith(wanted)), None)
                    if match is not None: return match, None
                defaults = ('sfw medium', 'short nails', 'default')
                return next((f for f in r if self.title(f).lower().endswith(defaults)), r[0]), None
            return next((f for f in r if 'medium' in self.title(f).lower() or 'crushers - a' in self.title(f).lower()), r[0]), None
        q = skin['P'][:: max(1, len(skin['P']) // 700)]
        def score(f):
            known = f in self.c; P = self.read_data(f)['P']
            if not known: self.c.pop(f, None)       # dozens of bodies are compared: only the chosen one stays in memory
            return float(np.mean(np.minimum(np.sqrt(geo.d2(q, P).min(1)), .03)))
        n = {f: score(f) for f in c}; b = min(c, key=lambda f: n[f] + (0 if family and f'_{family}_' in f.name else 5e-5)); return b, n[b]


# ---------- fitting
def transforms(man=False):
    """Skeletons of the original and of the new body. man: the original is made for men."""
    d = np.load(DATA / 'skeletons.npz')
    if man: h = np.load(DATA / 'skeleton_men.npz'); return list(map(str, h['n'])), list(h['p']), h['M'], list(map(str, d['c1101_n'])), d['c1101_M']
    d = dict(d); nh, nl = [list(map(str, d[r + '_n'])) for r in ('c0201', 'c1101')]
    return nh, list(d['c0201_p']), d['c0201_M'], nl, d['c1101_M']


def _by_bone(src, tgt, man=False):
    """Roughly place the source body on the target, bone by bone (each with its own length and thickness)."""
    nh, par, H, nl, L = transforms(man); pos = lambda M: M[:, :3, 3]
    act = ['j_kosi', 'j_sebo_a', 'j_sebo_b', 'j_sebo_c', 'j_kubi', 'j_kao', 'j_mune_l', 'j_mune_r'] + [b + c for c in ('_l', '_r') for b in ('j_sako', 'j_ude_a', 'j_ude_b', 'j_te', 'j_asi_a', 'j_asi_b', 'j_asi_c', 'j_asi_d', 'j_asi_e') + tuple(f'j_{d}_{k}' for d in ('oya', 'hito', 'naka', 'kusu', 'ko') for k in 'ab')]
    act = [a for a in act if a in nh and a in nl]; child_of = {'j_sebo_a': 'j_sebo_b', 'j_sebo_b': 'j_sebo_c', 'j_sebo_c': 'j_kubi', 'j_kubi': 'j_kao'}
    for c in ('_l', '_r'):
        ch = ['j_sako', 'j_ude_a', 'j_ude_b', 'j_te', 'j_naka_a', 'j_naka_b']; ch2 = ['j_asi_a', 'j_asi_b', 'j_asi_c', 'j_asi_d', 'j_asi_e']
        for l in (ch, ch2): child_of |= {a + c: b + c for a, b in zip(l, l[1:])}
        for f in ('oya', 'hito', 'naka', 'kusu', 'ko'): child_of[f'j_{f}_a{c}'] = f'j_{f}_b{c}'
    def ancestor(o):
        if o in act: return o
        m = re.match(r'iv_(oya|hito|naka|kusu|ko)_c(_[lr])', o)
        if m: return f'j_{m[1]}_b{m[2]}'
        if o.startswith('iv_asi_'): return 'j_asi_e' + o[-2:]
        if o in nh:
            i = nh.index(o)
            while i >= 0:
                if nh[i] in act: return nh[i]
                i = par[i]
        if 'mune' in o: return 'j_mune' + o[-2:]
        if 'nitoukin' in o: return 'j_ude_a' + o[-2:]
        if 'daitai' in o: return 'j_asi_a' + o[-2:]
        return 'j_kosi'
    def bone_weights(p):
        w = np.zeros((len(p['P']), len(act)))
        for k, o in enumerate(p['bone_names']): w[:, act.index(ancestor(o))] += p['W'][:, k]
        return w / np.maximum(w.sum(1, keepdims=True), 1e-9)
    ws, wc = bone_weights(src), bone_weights(tgt); X = np.zeros_like(src['P']); thickness = {}
    def rep(M, part_names, o):
        a = pos(M)[part_names.index(o)]; e = child_of.get(o); d = pos(M)[part_names.index(e)] - a if e in part_names else M[part_names.index(o)][:3, 0] * .03
        x = geo.unit(d); up = M[part_names.index(o)][:3, 2]; z = geo.unit(up - x * (up @ x)); return a, np.stack([x, np.cross(z, x), z], 1), np.linalg.norm(d)
    for k, o in enumerate(act):
        ah, Rh, lh = rep(H, nh, o); al, Rl, ll = rep(L, nl, o)
        def r(p, w, a, R):
            m = w[:, k] > .5
            if m.sum() < 8: return None
            q = (p['P'][m] - a) @ R; q = q[np.unique(np.round(q / .012).astype(int), axis=0, return_index=True)[1]]; return np.percentile(np.hypot(*(q[:, 1:] - np.median(q[:, 1:], 0)).T), 80)
        if o == 'j_kosi':        # the pelvis has no useful bone length: compare the skin itself
            Rh = Rl = np.eye(3)[[1, 2, 0]].T; h = [np.ptp(p['P'][w[:, k] > .5][:, 1]) for p, w in ((src, ws), (tgt, wc))]
        a, b = r(src, ws, ah, Rh), r(tgt, wc, al, Rl); thick = b / a if a and b else thickness.get('last_folder', .6); thickness['last_folder'] = thick = float(np.clip(thick, .3, 1.3))
        lengths = h[1] / h[0] if o == 'j_kosi' else ll / lh if o in child_of else thick
        X += ws[:, k:k + 1] * (((src['P'] - ah) @ Rh * [lengths, thick, thick]) @ Rl.T + al)
    return X


def _sample(P, G, step):
    """One point per small cell and per region."""
    k = np.concatenate([np.floor(P / step), G.argmax(1)[:, None]], 1).astype(np.int64); return np.sort(np.unique(k, axis=0, return_index=True)[1])


def fit_bodies(src, tgt, say=lambda s: None, initial=None, man=False):
    """Anchor points (source, target): placed by bone, then gradually refitted to the target skin."""
    Gs, Gc = regions(src['W'], src['bone_names']), regions(tgt['W'], tgt['bone_names']); X0 = _by_bone(src, tgt, man) if initial is None else initial; w = geo.weld_vertices(src['P']); N0 = geo.normals_of(src['P'], src['T'], w)
    fine = Gs[:, 5:].max(1) > .5; i1 = _sample(src['P'], Gs, .021); i2 = _sample(src['P'], Gs, .009); i = np.unique(np.concatenate([i1[~fine[i1]], i2[fine[i2]]]))
    Y, X, G = src['P'][i], X0[i], Gs[i]; S = geo.Surface(tgt['P'], tgt['T'], Gc, .035)
    A = ((G @ G.T) ** 2).astype('f4'); D = geo.d2(Y, Y); sf = np.where(G[:, 5:].max(1) > .5, .35, 1.); SF = np.minimum(sf[:, None], sf[None]).astype('f4')
    # rotation of the normals approximated from the deformation of the triangles
    N1 = geo.normals_of(X0, src['T'], w)[i]
    for sig in (.12, .12, .08, .08, .055, .055, .04, .04, .03, .022, .022, .018) if initial is None else (.04, .03, .022, .018):
        ok = lambda a, b: ((G[a] * S.G[b]).sum(1) > .35) & ((N1[a] * S.N[b]).sum(1) > .2)
        e, d, j = S.signed_distance(X, ok); v = j >= 0; jj = np.maximum(j, 0); dep = np.where(v[:, None], S.P[jj] - X, 0)
        dep = np.where((np.linalg.norm(dep, axis=1) < .03)[:, None], dep, 0)
        dv = np.concatenate([dep, np.ones((len(X), 1))], 1).astype('f4') * v[:, None]
        r = geo.par(lambda sl: (np.exp(D[sl] * (-.5 / (sig * SF[sl]) ** 2)) * A[sl]) @ dv, len(X), 400); X = X + r[:, :3] / np.maximum(r[:, 3:], 1e-6)
    ok = lambda a, b: ((G[a] * S.G[b]).sum(1) > .35) & ((N1[a] * S.N[b]).sum(1) > 0)
    e, d, j = S.signed_distance(X, ok); v = (j >= 0) & (d < .012); X[v] = S.P[j[v]]; N1 = N1.copy(); N1[v] = S.N[j[v]]
    say(txt('The two bodies are matched'))
    return dict(Y=Y[v], X=X[v], G=G[v], N=N0[i][v], NX=N1[v])


class Field:
    """Continuous deformation of space, derived from the landmarks by moving least squares.
    Near the skin it follows the skin; further away it becomes smoother and smoother."""
    def __init__(self, r): self.__dict__.update({k: r[k] for k in ('Y', 'X', 'G', 'N', 'NX')})

    def distance(self, Q, G):
        """Distance from each point to the landmarks of its body region."""
        A = self.G.astype('f4').T; return geo.par(lambda sl: np.sqrt((geo.d2(Q[sl], self.Y) + np.where(np.asarray(G[sl], 'f4') @ A > .3, 0, .09)).min(1)), len(Q), 1200)

    def __call__(self, Q, G, looseness=1., want_jacobian=False, dist=None):
        Q = np.asarray(Q, float); c = self.Y.mean(0); Y = (self.Y - c).astype('f4'); X = (self.X - self.X.mean(0)).astype('f4'); G = np.asarray(G, 'f4'); Ga = self.G.astype('f4')
        fine = G[:, 5:].max(1) > .5; smin = np.where(fine, .008, .022)
        mono = np.concatenate([np.ones((len(Y), 1)), Y, X, np.einsum('ni,nj->nij', Y, Y).reshape(-1, 9), np.einsum('ni,nj->nij', X, Y).reshape(-1, 9)], 1).astype('f4')
        def f(sl):
            q = (Q[sl] - c).astype('f4'); D = geo.d2(q, Y); A = (G[sl] @ Ga.T).clip(0) ** 2 + 1e-4
            De = np.where(A > .1, D, D + .09); m = np.sqrt(De.min(1)) if dist is None else dist[sl]; u = np.clip((m - .008) / .035, 0, 1); sg = np.sqrt(smin[sl] ** 2 + (m * (.75 + 2.4 * looseness * u)) ** 2)[:, None]
            E = -De / (2 * sg ** 2); K = np.exp(E - E.max(1, keepdims=True)) * A
            M = (K @ mono).astype(float); w = M[:, 0]; my, mx = M[:, 1:4] / w[:, None], M[:, 4:7] / w[:, None]
            C = M[:, 7:16].reshape(-1, 3, 3) / w[:, None, None] - np.einsum('ni,nj->nij', my, my); B = M[:, 16:].reshape(-1, 3, 3) / w[:, None, None] - np.einsum('ni,nj->nij', mx, my)
            t = np.maximum(np.trace(C, axis1=1, axis2=2), 1e-9); k = np.clip(np.trace(B, axis1=1, axis2=2) / t, .35, 1.)
            lam = (.06 * t + 1e-7)[:, None, None]; J = np.linalg.solve(np.transpose(C + lam * np.eye(3), (0, 2, 1)), np.transpose(B + lam * k[:, None, None] * np.eye(3), (0, 2, 1))).transpose(0, 2, 1)
            return mx + np.einsum('nij,nj->ni', J, q - my) + self.X.mean(0), J
        x, J = geo.par(f, len(Q), 400); return (x, J) if want_jacobian else x


def target_part(shape_name, slot):
    if shape_name == 'Otopop':
        return otopop.part(slot)
    return DATA / 'target' / (f'{slot}_{shape_name}.mdl' if slot == 'top' or shape_name == 'Male' else slot + '.mdl')


def target_skin(shape_name, slot):
    raw = target_part(shape_name, slot).read_bytes()
    return read_skin(raw, otopop.SKIN if shape_name == 'Otopop' else r'fluxhd_male\.mtrl$' if shape_name == 'Male' else 'fluxhd_female')


def target(shape_name):
    return merge([target_skin(shape_name, slot) for slot in PLACES])


def landmarks(cat, choice, shape_name, say=lambda s: None):
    """Landmarks for a set of source bodies, cached on disk."""
    tgt = target(shape_name)
    h = hashlib.md5(('3' + '|'.join(choice[p].name for p in PLACES) + shape_name).encode())
    # Other shapes start from the Middy fit, so both targets affect the result.
    for mesh in ([tgt] if shape_name in ('Middy', 'Otopop', 'Male') else [tgt, target('Middy')]):
        for key in ('P', 'T'):
            h.update(mesh[key].tobytes())
    f = DATA / 'fits' / (h.hexdigest()[:16] + '.npz')
    if not f.exists():
        f.parent.mkdir(exist_ok=True); src = merge([cat.read_data(choice[p]) for p in PLACES]); dep = None
        if '_Otopop_' in choice['top'].name: dep = src['P'].copy()
        if shape_name not in ('Middy', 'Otopop', 'Male'): dep = Field(landmarks(cat, choice, 'Middy', say))(src['P'], regions(src['W'], src['bone_names']))
        r = fit_bodies(src, tgt, say, dep, *([True] if '_TBSE' in choice['top'].name else []))
        config.write_whole(f, lambda stream: np.savez(stream, **r))
    return dict(np.load(f))


# ---------- arched foot (heels): the pose comes from the skin of the mod, matched by its texture coordinates
def _toe(p): return sum((p['W'][:, k] for k, o in enumerate(p['bone_names']) if o.startswith(('j_asi_e', 'iv_asi'))), np.zeros(len(p['P'])))


def two_halves(p):
    """Does the texture show each side of the body in its own half, one the mirror image of the other? In the one of the game, both sides share one drawing."""
    return p.get('layout', '') not in ('', 'a')


def _closest(P, Q): d = geo.d2(Q, P); j = d.argmin(1); return j, d[np.arange(len(Q)), j]


class FootPose(dict):
    """Rotations by joint and side. Only a recovered pose needs the extra shoe fit."""
    mirrored = False; man = False       # man: foot of a body for men


def foot_pose(model, skin):
    """Rotations of the mod's foot and toes relative to the resting foot, or None if the foot is flat."""
    i = np.linspace(0, len(skin['P']) - 1, min(len(skin['P']), 2500)).astype(int); q = np.c_[skin['UV'][i] % 1, (skin['P'][i, 0] > 0) * 9.]; c = np.c_[model['UV'] % 1, (model['P'][:, 0] > 0) * 9.]; j, d = _closest(c, q)
    ok = d < 1e-5
    # Preserve the exact rotation of already recognised heels, including Shift.
    pose = _fit_pose(model, skin, i, j, ok)
    if pose is not None or not two_halves(model): return pose
    lost = np.flatnonzero(~ok)
    if not len(lost): return None
    q[lost, 0] = 1 - q[lost, 0]
    j[lost], d[lost] = _closest(c, q[lost])
    pose = _fit_pose(model, skin, i, j, d < 1e-5)
    if pose is not None: pose.mirrored = True
    return pose


def _fit_pose(model, skin, i, j, ok):
    A, B = model['P'][j[ok]], skin['P'][i[ok]]
    if ok.sum() < 150 or np.median(np.linalg.norm(A - B, axis=1)) < .006: return None
    b = _toe(model)[j[ok]]; r = FootPose()
    for c in (0, 1):
        for k, m in (('foot', b < .3), ('toe', b > .7)):
            m = m & ((A[:, 0] > 0) == bool(c)) & (A[:, 1] < .16)
            if m.sum() < 25: return None
            a0, b0 = A[m].mean(0), B[m].mean(0); U, _, V = np.linalg.svd((A[m] - a0).T @ (B[m] - b0)); D = np.diag([1, 1, np.sign(np.linalg.det(U @ V))]); R = (U @ D @ V).T; r[k, c] = (R, b0 - R @ a0)
    return r


def pose_foot(p, pose, Q, lala=False):
    """Apply the pose to points close to foot p."""
    nh, _, H, nl, L = transforms(getattr(pose, 'man', False)); b = _toe(p); k = _nearest(p['P'], Q); w = np.clip(b[k], 0, 1)[:, None]; r = np.zeros_like(Q); g = (Q[:, 0] > 0).astype(int)
    for c in (0, 1):
        m = g == c; cc = 'l' if c else 'r'
        def t(what, bone_names):
            R, d = pose[what, c]
            if not lala: return Q[m] @ R.T + d
            h = H[nh.index(bone_names + cc)][:3, 3]; l = L[nl.index(bone_names + cc)][:3, 3]; return (Q[m] - l) @ R.T + l + .55 * (R @ h + d - h)
        a, e = t('foot', 'j_asi_d_'), t('toe', 'j_asi_e_'); r[m] = a * (1 - w[m]) + e * w[m]
    return r


def _nearest(P, Q): return geo.par(lambda s: geo.d2(Q[s], P).argmin(1), len(Q), 800)
