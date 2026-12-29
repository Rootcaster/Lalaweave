"""Project: conversion, history, saving and export."""
import copy, functools, hashlib, json, os, re, sys, time, zlib
from pathlib import Path
from zipfile import BadZipFile, ZipFile
import numpy as np
from . import layers, fit_lower, config, checks, bodies, geo, mdl, men, opacity, outfit, sizes, tools
from .bodies import SHAPES
from .pack import Pack
from .outfit import SKIN, Outfit
from .language import txt


@functools.lru_cache(1)
def code_digest():
    """Identifies the calculations themselves, not the version shown: works from the sources and in the built packages."""
    def read(c): return [c.co_code.hex(), c.co_names, [read(k) if hasattr(k, 'co_code') else sorted(map(repr, k)) if isinstance(k, frozenset) else repr(k) for k in c.co_consts]]
    try: return hashlib.md5(json.dumps([read(m.__spec__.loader.get_code(m.__name__)) for m in (bodies, checks, fit_lower, geo, layers, mdl, men, outfit, tools, sys.modules[__name__])]).encode()).hexdigest()
    except (AttributeError, ImportError, TypeError): return ''       # the version number remains


class Shapes(list):
    """Shapes to convert to. race: whose clothes to take, when the mod holds some for women and for men."""
    def __init__(self, shapes, race=None): super().__init__(shapes); self.race = race


class Project:
    name = ''       # given by the user to a copy of a project
    def __init__(self, pack_path, choice=None, shape_list=SHAPES, say=lambda x: None, member=None):
        self.pack_path = str(Path(pack_path).absolute()); self.pack = Pack(pack_path, member, race=getattr(shape_list, 'race', None)); self.shape_list = tuple(shape_list); self.choice = dict(choice) if choice is not None else {p: self.pack.suggest(p) for p in self.pack.options}; self.say = say
        if 'Otopop' in self.shape_list and (self.shape_list != ('Otopop',) or self.pack.is_oto):
            raise ValueError('Hyur → Otopop | Otopop → FluxHD2')
        if men.SHAPE in self.shape_list and (self.shape_list != (men.SHAPE,) or self.pack.is_oto):
            raise ValueError('Hyur → FluxHD2 ♂')
        men.require(self.pack.race == men.MAN, men.SHAPE in self.shape_list, say)
        if not self.choice: raise ValueError(txt('Keep at least one part of the outfit.'))
        self.T = Outfit(self.pack, self.choice, say); self.base = {}; self.edits = []; self.pos = 0; self.cache = {}; self.auto = []; self.file_path = None; self.setting = [1., 1.]; self.part_names = {p.id: p.title for p in self.T.part_list}; self.exports = []; self.prints = {p: self.pack.fingerprint(p, i) for p, i in self.choice.items()}

    # ----- results kept on disk: opening an outfit again, or converting it again with the same choices, does not compute anything
    KEEP = 12

    def _result_file(self, auto_fix):
        path = Path(self.pack_path); files = [path] if path.is_file() else sorted(path.rglob('*.json')); mod = [(f.name, f.stat().st_size, f.stat().st_mtime_ns) for f in files]
        used = [e['hash'] for e in self.T.bodies.values()] + [hashlib.md5(bodies.target_part(s, pl).read_bytes()).hexdigest()[:12] for s in self.shape_list for pl in bodies.PLACES if bodies.target_part(s, pl).is_file()]
        key = [config.VERSION, code_digest(), mod, self.pack.internal, self.pack.race, sorted(self.choice.items()), sorted(self.prints.items()), used, self.shape_list, self.setting, auto_fix and txt('Trying another fabric setting')]
        return config.DATA / 'results' / (hashlib.md5(json.dumps(key, default=str).encode()).hexdigest() + ('.json' if auto_fix else '.npz'))

    def _load_result(self, auto_fix):
        before = self.setting
        try:
            g = self._result_file(True) if auto_fix else None; d = json.loads(g.read_text(encoding='utf-8')) if auto_fix else dict(edits=[], setting=self.setting, auto=[]); edits, auto, self.setting = list(d['edits']), list(d['auto']), list(d['setting']); f = self._result_file(False)
            with open(f, 'rb') as h, np.load(h) as z:
                base = {s: {p.id: z[f'{s} {p.id}'] for p in self.T.part_list} for s in self.shape_list}
            if any(base[s][p.id].shape != p.Y.shape for s in base for p in self.T.part_list): raise ValueError
        except (OSError, ValueError, KeyError, TypeError, EOFError, BadZipFile, zlib.error): self.setting = before; return False
        self.base = base; self.edits = edits; self.pos = len(edits); self.auto = auto; self.cache = {}
        for x in (f, g):
            try: x and os.utime(x)
            except OSError: pass
        return True

    def _save_result(self, start):
        try:
            f = self._result_file(False); f.parent.mkdir(parents=True, exist_ok=True); arrays = {f'{s} {i}': x for s, l in self.base.items() for i, x in l.items()}; config.write_whole(f, lambda o: np.savez(o, **arrays))
            if start is not None:
                d = json.dumps(dict(edits=self.edits, setting=self.setting, auto=self.auto, positions=f.name)).encode(); end, self.setting = self.setting, start
                try: g = self._result_file(True)
                finally: self.setting = end
                config.write_whole(g, lambda o: o.write(d))
            for old in sorted(f.parent.glob('*.npz'), key=lambda p: -p.stat().st_mtime)[self.KEEP:]: old.unlink()
            for g in f.parent.glob('*.json'):
                if not (f.parent / str(json.loads(g.read_text(encoding='utf-8')).get('positions'))).is_file(): g.unlink()
        except (OSError, TypeError, ValueError, KeyError, AttributeError): pass

    # ----- conversion
    def _reshape(self, shape_name, first):
        a, m = self.setting; fixes = None if shape_name == first else {i: x for i, x in self.base[first].items() if not self.T.follows_chest(i)}
        return self.T.adjust(shape_name, a, m, fixes) if shape_name == first or self.T.per_shape else {k: v.copy() for k, v in self.base[first].items()}

    def convert_all(self, auto_fix=True, progress=None):
        if self._load_result(auto_fix): return self
        start_setting = list(self.setting) if auto_fix else None
        report = progress or (lambda value: None)
        f0 = self.shape_list[0]
        self.base = {}
        self.edits = []
        self.pos = 0
        self.cache = {}
        self.auto = []
        # Reserve time for setup and the final checks. Rounds can finish early.
        span = (.85 if auto_fix else .87) / len(self.shape_list)
        for i, shape in enumerate(self.shape_list):
            start = .10 + i * span
            report(start)
            self.say(txt('Fitting to the {shape_name} body', shape_name=txt('male') if shape == men.SHAPE else shape))
            self.T.fit_progress = lambda r: report(start + span*(.12 + .73*r))
            try:
                self.base[shape] = self._reshape(shape, f0)
            finally:
                self.T.fit_progress = None
            if i == 0 and auto_fix:
                self._choose_setting(f0)
        report(.99); self._save_result(start_setting)
        return self

    def _choose_setting(self, f):
        """Try other softness settings if the fabric folds; keep one only if it is clearly better."""
        deadline = time.time() + 30; d, n = checks.analyse(self.T, f, self.base[f])
        if any(x.problem_kind == 'fold' for x in d):
            for r in ([1.8, 1.], [.4, 1.]):
                if time.time() > deadline: break
                self.say(txt('Trying another fabric setting')); av, self.setting = self.setting, r; X = self._reshape(f, f); n2 = checks.analyse(self.T, f, X)[1]
                if n2 < .85 * n: self.base[f], n = X, n2; self.auto = [txt('I picked the softness setting that gives the smoothest fabric.')]
                else: self.setting = av

    # ----- history
    def scope(self, id, shape_name):
        """Sizes that share the model of this part (or place) with this one: {} when the pack holds a single one for everyone."""
        return {'chest': [str(shape_name)]} if len(self.shape_list) > 1 and self.T.follows_chest(id) else {}
    def replay(self, shape_name, X, op): return sizes.apply(self, shape_name, X, op, layers.change)
    def state(self, shape_name=None, pos=None):
        """Positions after the first edits. Legs, gloves and shoes exist only once in the pack: every shape shows those of the first one."""
        f = shape_name or self.shape_list[0]; f0 = self.shape_list[0]; n = self.pos if pos is None else pos
        if (f, n) in self.cache: return self.cache[f, n]
        k = max((j for g, j in self.cache if g == f and j < n), default=0); X = self.cache.get((f, k), self.base[f])
        for j in range(k, n + 1):
            if j > k: X = self.replay(f, X, self.edits[j - 1])
            if f != f0: S = self.state(f0, j); X = {i: x if self.T.follows_chest(i) else S[i] for i, x in X.items()}
            self.cache[f, j] = X
            for q in [q for q in self.cache if q[0] == f and q[1] < j - 12]: del self.cache[q]
        return X
    def _forget(self):
        """Drop results that belong to edits that no longer exist."""
        for k in [k for k in self.cache if k[1] > self.pos]: del self.cache[k]
    def add_edit(self, *ops):
        self._forget(); self.edits = self.edits[:self.pos] + [dict(o) for o in ops]; self.pos = len(self.edits)
    def frozen(self):
        """The outfit with its edits as they are now, for a computation that goes on while the user makes other ones."""
        r = copy.copy(self); r.edits = list(self.edits); return r
    def undo(self):
        if self.pos: self.pos -= 1; return True
    def redo(self):
        if self.pos < len(self.edits): self.pos += 1; return True

    # ----- saving: the pack path and the list of edits are enough to redo everything
    def save_project(self, file_path=None):
        config.PROJECTS.mkdir(parents=True, exist_ok=True)
        if file_path or not self.file_path:
            b = re.sub(r'[^\w +-]+', ' ', self.pack.title).strip()[:60] or 'outfit'; f = Path(file_path) if file_path else config.PROJECTS / f'{b}.json'; n = 2
            while not file_path and f.exists(): f = config.PROJECTS / f'{b} {n}.json'; n += 1
            self.file_path = f
        sizes.keep_former(self.file_path, self.edits); d = dict(version=config.VERSION, format=sizes.format_of(self.edits), title=self.pack.title, name=self.name, source=self.pack_path, race=self.pack.race, member=self.pack.internal, prints=self.prints, choice=self.choice, variants={p: self.pack.options[p][i]['title'] for p, i in self.choice.items()}, shape_list=self.shape_list, setting=self.setting, edits=self.edits[:self.pos], redo=self.edits[self.pos:], auto=self.auto, part_names={p.id: self.part_names[p.id] for p in self.T.part_list if self.part_names[p.id] != p.title}, exports=self.exports, date=time.strftime('%Y-%m-%d %H:%M'))
        config.write_whole(self.file_path, lambda o: o.write(json.dumps(d, ensure_ascii=False).encode())); return self.file_path

    @classmethod
    def open_project(c, file_path, say=lambda x: None):
        d = json.loads(Path(file_path).read_text(encoding='utf-8')); sizes.check_format(d)
        if not Path(d['source']).exists(): raise FileNotFoundError(txt('The original pack was moved or deleted: {file_path}', file_path=d['source']))
        s = c(d['source'], _same_variants(d), Shapes(d['shape_list'], d.get('race') or men.WOMAN), say, d.get('member')); s.setting = d['setting']; s.convert_all(False); s.edits = [layers.current(o) for o in d['edits'] + d.get('redo', [])]; s.pos = len(d['edits']); s.auto = d['auto']; s.exports = d.get('exports', []); s.file_path = Path(file_path); s.name = d.get('name', '')
        s.part_names.update({k: v for k, v in d['part_names'].items() if k in s.part_names}); return s

    # ----- export
    def export_pack(self, dest):
        M = {}
        for pl in self.choice:
            fs = self.shape_list if pl in self.T.per_shape else self.shape_list[:1]; M[pl] = {f: model(self, pl, f) for f in fs}
        n = [tools.describe(o, self.part_names) for o in self.edits[:self.pos]]; r = self.pack.write_data(dest, self.choice, M, config.VERSION, txt('Variants: {items_list}', items_list=', '.join(self.pack.options[p][i]['title'] for p, i in self.choice.items())) + ('\n' + txt('Adjustments: {items_list}', items_list='; '.join(n)) if n else ''))
        self.exports.append(str(Path(r).absolute())); return r


def created_packs(d):
    """Packs created from a saved outfit that still exist. Only files written by Lalaweave, never the original mod."""
    r = []
    for f in dict.fromkeys(d.get('exports') or []):
        try:
            if Path(f).resolve() == Path(d['source']).resolve(): continue
            with ZipFile(f) as z:
                if any(n.startswith(('lalaweave/', 'lalatelier/')) for n in z.namelist()): r.append(Path(f))
        except (OSError, BadZipFile): pass
    return r
def forget(file_path):
    """Take an outfit off the list. Its corrections are kept aside, in a folder that is not listed."""
    f = Path(file_path); d = f.parent / 'removed'; d.mkdir(exist_ok=True); t = d / f.name; n = 2
    while t.exists(): t = d / f'{f.stem} {n}.json'; n += 1
    f.rename(t); return t
def forget_packs(file_path, gone):
    f = Path(file_path); d = json.loads(f.read_text(encoding='utf-8')); gone = {str(g) for g in gone}; d['exports'] = [e for e in d.get('exports') or [] if e not in gone]; m = f.stat(); t = f.with_suffix('.tmp'); t.write_text(json.dumps(d, ensure_ascii=False), encoding='utf-8'); os.utime(t, (m.st_atime, m.st_mtime)); t.replace(f)       # same date: the list keeps its order


def _same_variants(d):
    """Variants of a saved outfit, even if the author reordered them. The edits only make sense on the same models."""
    pack = Pack(d['source'], d.get('member'), race=d.get('race') or men.WOMAN); choice = dict(d['choice'])
    for p, h in (d.get('prints') or {}).items():
        l = range(len(pack.options.get(p, []))); i = next((i for i in sorted(l, key=lambda i: i != choice[p]) if pack.fingerprint(p, i) == h), None)
        if i is None: raise ValueError(txt('The mod has changed since this conversion: “{variant}” is different. Convert it again from the home page.', variant=d['variants'][p]))
        choice[p] = i
    return choice


def _rotate(m, X, Y, T, entry_path):
    """The author's normals and tangents, rotated like the surface."""
    a, b = geo.normals_of(Y, T, entry_path), geo.normals_of(X, T, entry_path); v = np.cross(a, b); c = (a * b).sum(1); k = 1 / np.maximum(1 + c, .05)
    def r(n): return geo.unit(n * c[:, None] + np.cross(v, n) + v * ((v * n).sum(1) * k)[:, None])
    return r


KNOWN = {}
def _known_bones(male=False):
    if male not in KNOWN: KNOWN[male] = set(bodies.transforms()[3]) | {b for f in (bodies.DATA / 'target').glob('*.mdl') if f.stem.endswith('_' + men.SHAPE) == male for b in mdl.read(f.read_bytes())[1]['bones']}
    return KNOWN[male]


def model(s, place, shape_name):
    """Rebuild a model: converted fabric + FluxHD2 skin, without the skin the author had removed under the fabric."""
    T, X = s.T, s.state(shape_name); ms, info = T.raw_models[place]; known = _known_bones(shape_name == men.SHAPE); out = []; bb = dict(info['bonebb']); weights = {}
    pr = {id(m): (p, k) for p in T.part_list if p.place == place for m, k in zip(p.ms, p.starts)}
    for m in ms:
        if id(m) not in pr: continue
        p, k = pr[id(m)]; q = slice(k, k + m.vc); x = X[p.id]; tr = _rotate(m, x, p.Y, p.T, p.fabric.w) if k == 0 or p.id not in _rot else _rot[p.id]; _rot[p.id] = tr; n = m.copy(); n.set(0, x[q])
        def turned(v): z = np.zeros((len(p.Y), 3)); z[q] = v; return tr(z)[q]
        if m.el(3): n.set(3, turned(m.get(3)[:, :3]))
        for u in (5, 6):
            if m.el(u): e = m.get(u); n.set(u, np.c_[turned(e[:, :3] * 2 - 1) * .5 + .5, e[:, 3]] if m.el(u)[2] in (8,) else np.c_[turned(e[:, :3]), e[:, 3:]])
        if k == 0 or p.id not in weights: weights[p.id] = _follow_body(T, p, shape_name, x, known)
        names, W = weights[p.id]; n.set_weights(names, W[q]); n.subs = [(a, c, [_heel(t) for t in at]) for a, c, at in m.subs]; out.append(n)
    _rot.clear(); garment_count = len(out); out += _new_skin(s, place, shape_name, X, bb)
    if not out: raise ValueError(txt('There is nothing to write for this part.'))
    if place == "dwn":
        fit_lower.stabilise(out[:garment_count], out[garment_count:])
    return mdl.write(out, bb)


def _carried(T, pl):
    """Is this piece of the body already part of another garment, as the legs in a dress?"""
    kept = T.__dict__.setdefault('carried', {})
    if pl not in kept:
        src = T.cat.read_data(T.bodies[pl]); e = bodies.pose_foot(src, T.pose, src['P'][::7]) if pl == 'sho' and T.pose else src['P'][::7]
        bare = [geo.Surface(k['P'], k['T'], None, .03) for k in T.skins.values() if k is not None]
        kept[pl] = any((S.g.closest(e)[1] < .004).mean() >= .3 for S in bare)
    return kept[pl]


def _new_skin(s, place, shape_name, X, bb, quick=False):
    """Skin of the new body, without what the author had removed under the fabric."""
    T = s.T; skin = T.skins.get(place); out = []
    if skin is None: return out
    Sp = geo.Surface(skin['P'], skin['T'], None, .03); fabric = _covered(s, X, place, shape_name)
    for pl in bodies.PLACES:
        f = bodies.target_part(shape_name, pl); src = T.cat.read_data(T.bodies[pl])
        if pl != place:           # a dress may also carry the legs, trousers may carry the feet
            e = src['P'][::7]; e = bodies.pose_foot(src, T.pose, e) if pl == 'sho' and T.pose else e; _, d = Sp.g.closest(e)
            if pl in s.choice or (d < .004).mean() < .3: continue
        b, i2 = mdl.read(f.read_bytes()); bb |= i2['bonebb']
        for m in b:
            if not m.vc or not len(m.tris) or (not m.mat.endswith('b0001_g.mtrl') if shape_name == 'Otopop' else 'fluxhd' not in m.mat): continue
            m = m.copy(); P = m.P
            if pl == 'sho' and T.pose: q = bodies.target_skin(shape_name, pl); m.set(0, bodies.pose_foot(q, T.pose, P, lala=True)); r = _rotate(m, m.P, P, m.tris, geo.weld_vertices(P)); m.set(3, r(m.get(3)[:, :3]))
            c = _cache(s, shape_name, m, Sp, fabric, quick); m.keep_tris(~c[m.tris].all(1))
            if not len(m.tris): continue
            m = mdl.compact(m); m.mat = '/' + m.mat.split('/')[-1]; out.append(m)
    return out


def skin_view(s, shape_name, X):
    """Skin of the result for the 3D preview at rest."""
    T = s.T; P = []; F = []; n = 0
    for pl in s.choice:
        ms = _new_skin(s, pl, shape_name, X, {}, True)
        if pl == 'dwn' and ms:
            cloth = []
            for p in T.part_list:
                if p.place == 'dwn':
                    for m, k in zip(p.ms, p.starts): c = m.copy(); c.set(0, X[p.id][k:k + m.vc]); cloth.append(c)
            fit_lower.stabilise(cloth, ms)
        for m in ms: P.append(m.P); F.append(m.tris + n); n += m.vc
    for pl in bodies.PLACES:
        if pl not in s.choice and not _carried(T, pl): k = bodies.target_skin(shape_name, pl); P.append(k['P']); F.append(k['T'] + n); n += len(k['P'])
    return (np.concatenate(P), np.concatenate(F)) if P else (np.zeros((0, 3)), np.zeros((0, 3), int))


BODY = re.compile(r'(j|iv)_(kosi|sebo|c_mune|mune|kubi|kao|sako|ude|te|asi|oya|hito|naka|kusu|ko|shiri|fukubu|daitai|nitoukin|heso)(_|$)|n_(hkata|hhiji|hte)_')
def _follow_body(T, p, shape_name, x, known):
    """Bone weights of the fabric. Close to the skin they are those of the FluxHD2 skin just below: otherwise skin and fabric part
    as soon as the character breathes. Further away, and for skirt bones, the author's weights are kept."""
    c, S = T.target(shape_name); mod = {}
    for b, w in p.bone_weights.items(): b = b if b in known else _fallback(b, known); mod[b] = mod.get(b, 0) + w
    skin = [b if BODY.match(b) else 'j_kosi' for b in c['bone_names']]       # the smallest bones of the body are not for clothes
    names = sorted(set(mod) | set(skin)); A = np.stack([mod.get(b, np.zeros(len(x))) for b in names], 1); A /= np.maximum(A.sum(1, keepdims=True), 1e-9)
    i, d = S.g.closest(x, lambda a, b: (p.G[a] * S.G[b]).sum(1) > .15); near = i >= 0; j = np.maximum(i, 0); B = np.zeros_like(A); C = np.einsum('nk,nkc->nc', S.B[j], c['W'][S.I[j]]); [np.add(B[:, names.index(b)], C[:, q], out=B[:, names.index(b)]) for q, b in enumerate(skin)]; B /= np.maximum(B.sum(1, keepdims=True), 1e-9)
    k = np.where(near, np.clip((.030 - d) / .022, 0, 1), 0); k = k * k * (3 - 2 * k); k = k * (1 - np.clip(p.G[:, 5] + p.G[:, 6], 0, 1))       # full up to 8 mm from the skin, none beyond 30 mm; a shoe does not follow each toe
    other = np.array([not BODY.match(b) for b in names]); own = A * other; free = 1 - own.sum(1, keepdims=True)
    f = p.fabric; k = f.smooth_out(f.average(k), 3)[f.w][:, None]; B = f.smooth_out(f.average(np.where(near[:, None], B, A)), 2)[f.w]; W = own + (1 - k) * (A - own) + k * free * B
    r = p.rigid[f.lab][f.w]       # buckles and beads move as one block
    if r.any(): l = f.lab[f.w]; n = np.maximum(np.bincount(l), 1); m = np.stack([np.bincount(l, W[:, q]) for q in range(W.shape[1])], 1) / n[:, None]; W[r] = m[l[r]]
    return names, W / np.maximum(W.sum(1, keepdims=True), 1e-9)


_rot = {}
def _heel(a):
    m = re.match(r'heels_offset=([-\d.]+)$', a); return f'heels_offset={float(m[1]) * .55:.4f}' if m else a
def _fallback(b, known):
    c = b[-2:] if b[-2:] in ('_l', '_r') else ''
    for pattern, o in (('mune', 'j_mune' + c), ('asi_|daitai|hiza', 'j_asi_a' + c), ('ude|nitou', 'j_ude_a' + c), ('te_|hito|naka|kusu|_ko|oya', 'j_te' + c)):
        if re.search(pattern, b) and o in known: return o
    return 'j_kosi'


def _covered(s, X, place, shape_name):
    """Surface of the fabric, and of the fabric that hides the skin for sure: chosen with "Hide the skin below", or opaque and in the same model."""
    P = s.T.part_list; f = lambda l: geo.Surface(np.concatenate([X[p.id] for p in l]), np.concatenate([p.T + k for p, k in zip(l, np.cumsum([0] + [len(p.Y) for p in l]))]), None, .02) if l else None
    force = sizes.hiding(s, place, shape_name); tris = []
    for p, k in zip(P, np.cumsum([0] + [len(p.Y) for p in P])):
        if p.id in force: tris.append(p.T + k)
        elif p.place == place:
            if not hasattr(p, 'opaque'): p.opaque = opacity.opaque(s.pack, p, s.pack.always_shown(place, s.pack.options[place][s.choice[place]]['eq']))
            tris.append(p.T[p.opaque] + k)
    tris = np.concatenate(tris) if tris else (); return f(P), geo.Surface(np.concatenate([X[p.id] for p in P]), tris, None, .02) if len(tris) else None


def _cache(s, shape_name, m, Sp, fabric, quick=False):
    """Skin vertices to remove: missing from the mod's skin and covered by fabric, or requested by the user."""
    P, N = m.P, m.N; t = geo.Fabric(P, m.tris); W = m.weights(); G = bodies.regions(W, m.bones); C = s.T.field(shape_name); r = np.zeros(len(P), bool)
    if not hasattr(C, 'inverse'): I = bodies.Field(dict(Y=C.X, X=C.Y, G=C.G, N=C.NX, NX=C.N)); C.inverse = I
    d = geo.d2(P, C.X) + np.where(G.astype('f4') @ C.G.astype('f4').T > .3, 0, .09); k = np.argsort(d, 1)[:, :4]; w = 1 / (np.take_along_axis(d, k, 1) + 1e-6); w /= w.sum(1, keepdims=True); Q = (w[..., None] * C.Y[k]).sum(1); _, a = Sp.g.closest(Q)
    def covers(S, h, P=P, N=N, aside=.006):
        if S is None: return np.zeros(len(P), bool)
        i, e = S.g.closest(P + .35 * h * N); j = np.maximum(i, 0); v = S.P[j] - P; z = (v * N).sum(1); return (i >= 0) & (z > -.001) & (z < h) & (np.linalg.norm(v - z[:, None] * N, axis=1) < aside)
    def hidden(S, h):
        """Covered closely, and invisible from every side: at a waistband, between two straps or at an armpit one can see below the fabric."""
        c = covers(S, h); T = m.tris[c[m.tris].any(1)]
        if not len(T): return c
        k = 5; B = np.array([(a, b, k - a - b) for a in range(k + 1) for b in range(k + 1 - a)]) / k; p = np.einsum('sk,nkc->nsc', B, P[T]).reshape(-1, 3); n = geo.unit(np.einsum('sk,nkc->nsc', B, N[T]).reshape(-1, 3)); body = s.T.target(shape_name)[1]
        seen = geo.seen_from_outside(p, n, [(S.triangles, 0.), (body.triangles, .004)]).reshape(len(T), -1).any(1); c[T[seen].ravel()] = False; return c
    r = (a > .014) & covers(fabric[0], .02)
    if not quick: r |= hidden(fabric[1], .012)
    f = t.average(r.astype(float)); f = np.minimum(f, 1 - (t.neighbours((f < .99).astype(float)) > 0)); return f[t.w] > .99
