"""Clothes made for men (TBSE and the bodies derived from it), and FluxHD2 for Lalafell men. What concerns the women stays in files of its own, untouched."""
import hashlib, json, re
from pathlib import Path
import numpy as np
from . import bodies, config, geo, mdl, sqpack
from .language import txt
WOMAN, MAN = '0201', '0101'       # common model of the women, common model of the men
SHAPE = 'Male'       # FluxHD2 has a single chest for men
SKIN, TARGET_SKIN = r'b0001_b\.mtrl$', r'fluxhd_male\.mtrl$'
BODY = re.compile(r'\bbody se\b|\btbse'); OTHERS = re.compile(r'(?:\bbody se|\btbse)\W*[fh]\b|\bhr ?3\b')       # OTHERS: bodies of another build that carry the same name
DERIVED = (('TBSE Bara', r'\bbara\b'), ('TBSE Chonk', r'\bchonk\b'), ('TBSE Slim', r'(?:\bbody se|\btbse)\W+slim\b'), ('TBSE-X ALT', r'(?:\bbody se|\btbse)\W*x\W+alt\b'), *((f'TBSE-{c}', rf'(?:\bbody se|\btbse)\W*{c.lower()}(?:\b|(?=[xzqw]+\b))') for c in 'XQZW'))
USUAL = ('TBSE', 'TBSE-X')       # tried first when nothing tells which body an outfit was made for


def words(t): return re.sub(r'[_+]', ' ', t.lower())
def family_of(name):
    """Which of these bodies a name speaks of, or None."""
    n = words(name)
    if not BODY.search(n) or OTHERS.search(n): return None
    return next((f for f, p in DERIVED if re.search(p, n)), 'TBSE')
def is_source(f): return Path(f).name.split('_')[1].startswith('TBSE')


# ---------- preparation
CROTCH = ((.555, .675, .890, .975), (.890, 1., .520, .630))       # skin texture of these bodies: left, right, top and bottom of the anatomy
def _bare_legs(raw):
    """Legs without the anatomy, and closed there: trousers fitted on it would mould it. The skin below the underwear of the other options is cut."""
    left = []
    for m in mdl.read(raw)[0]:
        if not m.vc or not len(m.tris) or not re.search(SKIN, m.mat): continue
        q = m.UV[m.tris].mean(1) % 1; keep = ~np.any([(q[:, 0] > a) & (q[:, 0] < b) & (q[:, 1] > c) & (q[:, 1] < d) for a, b, c, d in CROTCH], 0)
        f = geo.Fabric(m.P, m.tris); l = f.lab[f.w[m.tris[:, 0]]]; keep &= np.bincount(l)[l] > .1 * len(m.tris)
        if keep.any(): m.keep_tris(keep); left.append(mdl.compact(m))
    return _filled(bodies.join(left)) if left else None


def _filled(p):
    """The hole left at the crotch, closed by a fan: fabric that passes there needs a skin behind it."""
    P, T, W, UV = [p['P']], [p['T']], [p['W']], [p['UV']]; n = len(p['P'])
    for o in _outlines(p):
        i = np.unique(o); c = p['P'][i].mean(0)
        if len(o) < 8 or abs(c[0]) > .03 or c[2] < .05 or not .8 < c[1] < 1.: continue
        P.append(c[None]); T.append(np.stack([o[:, 1], o[:, 0], np.full(len(o), n)], 1)); W.append(p['W'][i].mean(0)[None]); UV.append(p['UV'][i].mean(0)[None]); n += 1
    return p | dict(P=np.concatenate(P), T=np.concatenate(T), W=np.concatenate(W), UV=np.concatenate(UV))


def _outlines(p):
    """Edges of the open rims of a skin, one group per rim."""
    f = geo.Fabric(p['P'], p['T']); e = np.concatenate([p['T'][:, [0, 1]], p['T'][:, [1, 2]], p['T'][:, [2, 0]]]); _, back, n = np.unique(np.sort(f.w[e], 1), axis=0, return_inverse=True, return_counts=True); e = e[n[back.ravel()] == 1]
    if not len(e): return []
    a, b = f.w[e].T; k = geo.pieces(f.n, a, b)[a]; return [e[k == x] for x in np.unique(k)]


def _body(folder):
    """(family, {place: [(title, skin)]}) of an installed mod, or None if it is not one of these bodies."""
    try: name = json.loads((folder / 'meta.json').read_text(encoding='utf-8-sig')).get('Name') or ''
    except (OSError, ValueError, AttributeError): name = ''
    family = family_of(name) or family_of(folder.name)
    if not family: return None
    files = sorted(folder.rglob('c0101e0000_*.mdl')); r = {}
    if not any(f.stem[-3:] in ('top', 'dwn') for f in files): return None
    named = re.compile(r'\bbody se\b').search(words(name + ' ' + folder.name)); seen = set()
    for f in files:
        place = f.stem[-3:]; option = f.parts[f.parts.index('chara') - 1] if 'chara' in f.parts else ''
        if place not in bodies.PLACES or place == 'dwn' and (r.get('dwn') or re.search(r'\berect\b|\bsfw\b|underwear', option.lower())): continue       # one pair of legs is enough: only the anatomy differs
        raw = f.read_bytes(); h = hashlib.md5(raw).hexdigest()
        if h in seen: continue
        seen.add(h)
        try:
            ms = [m for m in mdl.read(raw)[0] if m.vc and len(m.tris)]
            if not named and not all('b0001_' in m.mat for m in ms): continue       # an outfit worn instead of the underwear
            p = _bare_legs(raw) if place == 'dwn' else bodies.read_skin(raw, SKIN)
        except Exception: continue
        if p is not None and len(p['P']) >= 800: r.setdefault(place, []).append((option or '-', p))
    return (family, r) if r else None


def setup(mods, flux, say=print):
    """Read these bodies among the mods. Returns the names of the files written, for the list of the bodies in use. flux: folder of FluxHD2."""
    skeleton = sqpack.read(f'chara/human/c{MAN}/skeleton/base/b0001/skl_c{MAN}b0001.sklb'); written = set()
    if skeleton is None: return written
    n, p, M = bodies._skeleton(skeleton); np.savez(bodies.DATA / 'skeleton_men.npz', n=n, p=p, M=M)
    read_target(flux, say); best = {}
    for d in sorted(Path(mods).iterdir()):
        if not d.is_dir() or not family_of(d.name) and not re.search('tbse|body.se', d.name, re.I): continue
        if (b := _body(d)): best.setdefault(b[0], []).append((len(b[1]), d.stat().st_mtime, d.name, b[1]))
    folder = bodies.DATA / 'sources'; folder.mkdir(exist_ok=True)
    for family, l in best.items():
        *_, name, pieces = max(l, key=lambda x: x[:3])       # several versions of one body: the most complete, then the latest
        for place, skins in pieces.items():
            for title, skin in skins:
                f = f"{place}_{family}_{hashlib.md5(np.round(skin['P'], 4).tobytes()).hexdigest()[:10]}"; bodies._save(folder / (f + '.npz'), skin); (folder / (f + '.txt')).write_text(f'{family} · {title}', encoding='utf-8'); written.add(f)
        say(f'{family} : {name}')
    return written


def read_target(flux, say=print):
    """FluxHD2 for men. The legs are the ones without relief at the crotch: any trousers fit on them."""
    models = [(f, '/' + f.relative_to(flux).as_posix().lower()) for f in Path(flux).rglob('c1101e0000_*.mdl')]; found = {}
    for place, *wanted in (('top', ''), ('dwn', '(ftm)', '/closed/'), ('glv', ''), ('sho', '')):
        l = [f for f, s in models if s.endswith(f'_{place}.mdl') and all(w in s for w in wanted)]
        if not l: return False
        found[place] = min(l, key=lambda f: len(str(f)))
    (bodies.DATA / 'target').mkdir(exist_ok=True); [(bodies.DATA / 'target' / f'{p}_{SHAPE}.mdl').write_bytes(f.read_bytes()) for p, f in found.items()]; say('FluxHD2 ♂ : ' + Path(flux).name); return True


def _lacks(source, target):
    a = source and not ((bodies.DATA / 'skeleton_men.npz').is_file() and any(is_source(f) for f in (bodies.DATA / 'sources').glob('top_TBSE*.npz')) and any(is_source(f) for f in (bodies.DATA / 'sources').glob('dwn_TBSE*.npz')))
    return a, target and not all((bodies.DATA / 'target' / f'{p}_{SHAPE}.mdl').is_file() for p in bodies.PLACES)


def require(source, target, say=print):
    """Read what a conversion needs, if the bodies were prepared before the men were known. source, target: is the outfit made for men, is it converted for men?"""
    if not any(_lacks(source, target)): return
    mods, game = config.guess_folders()
    if mods and game:
        flux = bodies.flux_folder(mods)
        if flux: say(txt('Reading the installed bodies')); sqpack.ROOT = str(Path(game) / 'game/sqpack/ffxiv') + '/'; sqpack._idx.clear(); setup(mods, flux, say)
    a, b = _lacks(source, target)
    if a: raise ValueError(txt('This outfit is made for men. Install TBSE in Penumbra, then prepare the bodies again from the settings.'))
    if b: raise ValueError(txt('Your version of FluxHD2 has no body for men. Install the current one in Penumbra, then prepare the bodies again from the settings.'))


# ---------- variants of a mod
def rank(o):
    """How promising a variant is (lowest first): all lead to the same body, so the ones made for the best known bodies first."""
    n = words(f"{o['group'].get('Name') or ''} {o['title']}"); f = family_of(n)
    return (0 if f == 'TBSE' else .1 if f == 'TBSE-X' else 1 if f is None and not re.search(r'\bhr ?3\b', n) else 3) + 10 * bool(re.search(r'highlander|\bbara\b|\bhr ?3\b|lalafell', n) and 'midlander' not in n) + 5 * bool(re.search(r'erect|flaccid|lewd|nude', n)) + 2 * bool(re.search(r'\bbuff|chonk', n))
