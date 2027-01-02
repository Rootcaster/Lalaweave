"""An outfit: named parts, automatic fitting to the target body and rebuilding of the models."""
import re
import numpy as np
from .drape import drape, finish
from . import bodies, geo, mdl, men
from .bodies import JEWELS, PLACES, SHAPES
from .language import txt
SKIN = re.compile(r'b0001_', re.I)
KEYWORDS = [('panty|pantie|thong|brief|undies|underwear', 'Panties'), ('noxskirt|garter', 'Garter belt'), ('skirt|jupe', 'Skirt'), ('dress|robe|gown', 'Dress'), ('vest|jacket|coat', 'Jacket'), ('corset', 'Corset'), ('cape|cloak', 'Cape'), ('bra(?!c)', 'Bra'), ('pants|trouser|jean', 'Trousers'), ('short', 'Shorts'), ('stock|sock|tights|hose|leg(?!s)', 'Stockings'), ('boot', 'Boots'), ('heel|shoe', 'Shoes'), ('glove|glv', 'Gloves'), ('sleeve', 'Sleeves'), ('belt', 'Belt'), ('strap|harness', 'Straps'), ('armor|metal|plate', 'Armour'), ('chain|jewel|pierc|ring|gem|gold', 'Jewellery'), ('fur|feather', 'Fur'), ('lace', 'Lace'), ('choker|collar', 'Choker'), ('shirt|top_top|tunic', 'Top'), ('bottom', 'Lower body')]
DEFAULT_NAMES = dict(top='Top', dwn='Lower body', glv='Gloves', sho='Shoes', ear='Earrings', nek='Necklace', wrs='Bracelets', ril='Left ring', rir='Right ring')

ORDER = 12, .006, .03       # last ordering of the layers: rounds, longest push (a longer one would inflate a whole jacket for a few points), size of the zones where two pieces lie in the same order
WORTH = 2e-5       # a push has to mend at least this much fabric (m2)


class Part:
    def __init__(self, id, place, mat, mesh_list):
        self.id, self.place, self.mat, self.ms = id, place, mat, mesh_list; n = 0; T = []; self.starts = []
        for m in mesh_list: T.append(m.tris + n); self.starts.append(n); n += m.vc
        self.Y = np.concatenate([m.P for m in mesh_list]); self.T = np.concatenate(T); self.UV = np.concatenate([m.UV if m.el(4) else np.zeros((m.vc, 2)) for m in mesh_list]); bone_names = sorted({b for m in mesh_list for b in m.bones}); W = np.concatenate([m.weights(bone_names) for m in mesh_list]); self.G = bodies.regions(W, bone_names)
        self.fabric = geo.Fabric(self.Y, self.T); self.N = geo.normals_of(self.Y, self.T, self.fabric.w); self.double = self.fabric.double(self.T); self.bone_weights = {o: W[:, k] for k, o in enumerate(bone_names)}; t = self.fabric; l = t.lab[t.w]; k = t.lab.max() + 1
        lo = np.full((k, 3), np.inf); hi = -lo; np.minimum.at(lo, l, self.Y); np.maximum.at(hi, l, self.Y); self.extent = np.linalg.norm(hi - lo, axis=1); self.rigid = self.extent < .045
        e = self.Y[self.T]; self.area = np.linalg.norm(np.cross(e[:, 1] - e[:, 0], e[:, 2] - e[:, 0]), axis=1) / 2; self.title = txt(self._guess_name())

    def on_torso(self): return float((self.G[:, 0] > .5).mean())
    def garment(self): return self.place not in JEWELS or np.ptp(self.Y[:, 1]) > .15 and self.on_torso() > .2       # some mods put a jacket on the earrings or the bracelets
    def _guess_name(self):
        b = self.mat.split('/')[-1].lower().removesuffix('.mtrl'); q = re.sub(r'^mt_c\d+[eba]\d+_', '', b); rest_of_name = re.sub(r'^(top|dwn|glv|sho|ear|nek|wrs|ril|rir)_?', '', q)
        for m, n in KEYWORDS:
            if re.search(m, rest_of_name): return n
        h = np.ptp(self.Y[:, 1]); small = self.area[(self.extent < .10)[self.fabric.lab[self.fabric.w[self.T[:, 0]]]]].sum() > .5 * self.area.sum()
        if self.place in JEWELS and self.garment(): return 'Jacket' if (self.G[:, 1:3].max(1) > .7).mean() > .1 else 'Top'
        if small and self.place not in JEWELS: return 'Small details'
        if self.place == 'top' and self.Y[:, 1].min() < .72 and h > .5: return 'Dress'
        if self.place == 'dwn':
            b = self.Y[self.Y[:, 1] < .72]; skirt = len(b) > 50 and (np.abs(b[:, 0]) < .02).mean() > .03
            return 'Skirt' if skirt and self.Y[:, 1].max() > .85 else 'Trousers' if self.Y[:, 1].min() < .5 and self.Y[:, 1].max() > .85 else 'Stockings' if self.Y[:, 1].max() < .85 else 'Lower body' if h > .25 else 'Panties'
        return DEFAULT_NAMES[self.place]


def rename_part(part_list):
    seen = {}
    for p in part_list: seen.setdefault(p.title, []).append(p)
    for n, l in seen.items():
        if len(l) > 1:
            pl = [p.place for p in l]; where = dict(top='top', dwn='legs', glv='hands', sho='feet')
            for i, p in enumerate(l): p.title = f'{n} ({txt(where[p.place])})' if pl.count(p.place) == 1 and p.place in where else f'{n} {i + 1}'


TARGET_SLOTS = ('top', 'dwn', 'glv', 'sho')


def _fit_shoe(p, X, S):
    """Keep the shell outside the arched instep and each nail against its toe."""
    f = p.fabric
    if 'nail' in p.mat.lower():
        # Move each nail as one piece, without changing its curvature.
        labels = f.lab[f.w]
        for label in np.unique(labels):
            mask = labels == label
            Q = X[mask]
            if np.ptp(Q, axis=0).max() > .025: continue
            for _ in range(3):
                e, d, j = S.signed_distance(Q, fine=True)
                if not (j >= 0).all() or np.median(d) > .009: break
                N = geo.unit(S.N[j].mean(0))
                if np.linalg.norm(N) < .5: break
                Q += np.clip(.00045 - np.median(e), -.004, .004) * N
            X[mask] = Q
        return
    for _ in range(3):
        e, d, j = S.signed_distance(X, fine=True)
        near = (j >= 0) & (e < .0012) & (d < .008) & (e > -.007)
        if not near.any(): break
        h = np.zeros(f.n)
        np.maximum.at(h, f.w[near], .0012 - e[near])
        h = f.slope(h, X[f.rep], .18)
        n = geo.unit(f.smooth_out(f.average(np.where((j >= 0)[:, None], S.N[j.clip(0)], 0.)), 6))
        X += (n * h[:, None])[f.w]


class Outfit:
    """Everything that depends on the pack and the chosen variants, before any edit."""
    def __init__(self, pack, choice, say=lambda x: None):
        self.pack, self.choice = pack, dict(choice); self.part_list = []; self.skins = {}; self.raw_models = {}; self.man = getattr(pack, 'race', men.WOMAN) == men.MAN
        if not self.man and not pack.is_oto: bodies.complete(self.choice, say)
        cat = bodies.Catalogue(self.man) if self.man else bodies.Catalogue(); family = pack.region_of(self.choice)
        for pl in PLACES + JEWELS:
            if pl not in self.choice: continue
            b = pack.raw_model(pack.options[pl][self.choice[pl]]); ms, info = mdl.read(b); self.raw_models[pl] = (ms, info); self.skins[pl] = bodies.read_skin(b, r'b0001_(?!.*(pube|finger|claw|pierc|nail|bra)).*\.mtrl$')
            par = {}
            for m in ms:
                if m.vc and len(m.tris) and not SKIN.search(m.mat): par.setdefault(m.mat, []).append(m)
            self.part_list += [Part(f'{pl}:{i}', pl, k, v) for i, (k, v) in enumerate(par.items())]
        self.per_shape = {pl for pl in self.choice if pl == 'top' or pl in JEWELS and any(p.on_torso() > .05 for p in self.part_list if p.place == pl)}       # places that need one model per chest shape
        if not self.part_list: raise ValueError(txt('These variants contain no fabric to convert.'))
        rename_part(self.part_list); self.bodies = {}; notes = []
        for pl in PLACES:
            if pack.is_oto:
                family = 'Otopop'
                self.bodies[pl] = cat.oto_source(pl)
                continue
            skin = self.skins.get(pl)
            source = family
            if pl in self.choice and family == 'Neolithe':
                source = pack.variant_family(pl, self.choice[pl]) or family
            f, e = cat.choose(pl, skin if skin is not None and len(skin['P']) > 60 else None,
                              source, unused=pl not in self.choice,
                              hips=pack.combined_hips(self.choice) if pl == 'dwn' and source == 'Neolithe' else None)
            self.bodies[pl] = f
            if pl == 'top' and (family is None or self.man and e is not None and e < .001): family = f.name.split('_')[1]
            if e is not None: notes.append((pl, cat.title(f), e))
        self.recognised = notes; say(txt('Body recognised: {bodies}', bodies=', '.join(sorted({n.split(' · ')[0] for _, n, _ in notes}))) if notes else txt('Assumed body: {bodies}', bodies=family or 'Rue+')); self.cat = cat; src = [cat.read_data(self.bodies[p]) for p in PLACES]
        self.pose = bodies.foot_pose(src[3], self.skins['sho']) if self.skins.get('sho') is not None else None
        if self.pose and self.man: self.pose.man = True
        if self.pose: say(txt('High heels: the foot is arched as in the mod')); src[3] = dict(src[3], P=bodies.pose_foot(src[3], self.pose, src[3]['P']))
        self.src = bodies.merge(src); self.src_view = bodies.merge([self.skins[pl] if pl in self.choice else c for c, pl in zip(src, PLACES) if not (pl in self.choice and self.skins.get(pl) is None)] or src)       # displayed as the original: the skin of the mod itself, the reference body would poke through its fabric
        self.Ssrc = geo.Surface(self.src['P'], self.src['T'], bodies.neighbour_regions(bodies.regions(self.src['W'], self.src['bone_names']))); self.placeholders = {}; self.targets = {}; self.J = {}; self.say = say; self.tick = getattr(say, 'tick', lambda: None)       # tick: lets the user cancel
        self.Y = np.concatenate([p.Y for p in self.part_list]); self.tr = {}; n = 0
        for p in self.part_list: self.tr[p.id] = slice(n, n + len(p.Y)); n += len(p.Y)
        self.G = np.concatenate([p.G for p in self.part_list]); self.e, self.d, _ = self.Ssrc.signed_distance(self.Y, lambda a, b: (self.G[a] * self.Ssrc.G[b]).sum(1) > .15); self._mod_skin(); self._order_layers()

    def follows_chest(self, id): return id.split(':')[0] in self.per_shape
    def component(self, id): return next(p for p in self.part_list if p.id == id)

    def _mod_skin(self):
        """The author often hollowed out or removed the skin under a tight garment: that fabric was therefore visible even if it
        goes below the reference body. The converted outfit gets a full body, so the fabric must stay in front of the skin."""
        k = np.isfinite(self.e) & (self.e < .0003) & (self.e > -.006) & (self.d < .02); ps = [p for p in self.skins.values() if p is not None and len(p['P']) > 60]
        if not k.any(): return
        vu = np.ones(k.sum(), bool); em = np.full(k.sum(), .0003)
        if ps:
            c = bodies.merge(ps); S = geo.Surface(c['P'], c['T'], bodies.neighbour_regions(bodies.regions(c['W'], c['bone_names']))); G = self.G[k]; e, d, j = S.signed_distance(self.Y[k], lambda a, b: (G[a] * S.G[b]).sum(1) > .15); la = (j >= 0) & (d < .012); vu = ~la | (e > -.0002); em = np.where(la & (e > .0003), np.minimum(e, .002), .0003)
        i = np.flatnonzero(k)[vu]; self.e[i] = em[vu]

    def _order_layers(self):
        """Pairs of neighbouring layers in the original: which point is in front of which other part."""
        n = 0; T = []; lab = []; m = 0
        for p in self.part_list: T.append(p.T + n); n += len(p.Y); lab.append(p.fabric.lab[p.fabric.w] + m); m += p.fabric.lab.max() + 1
        self.T = np.concatenate(T); self.lab = np.concatenate(lab); self.pid = np.repeat(np.arange(len(self.part_list)), [len(p.Y) for p in self.part_list]); S = geo.Surface(self.Y, self.T, None, .020); self.St = S; ls = self.lab[S.I[:, 0]]; N = np.concatenate([p.N for p in self.part_list]); apart = _never_together(self.part_list); ps = self.pid[S.I[:, 0]]
        e, d, j = S.signed_distance(self.Y, lambda a, b: self.lab[a] != ls[b]); ok = (j >= 0) & (d > 2e-4) & (np.abs(e) > .55 * d); i = np.flatnonzero(ok); j = j[ok]
        # "outwards" direction: normal of the source body, otherwise normal of the fabric
        k, _ = self.Ssrc.g.closest(self.Y[i]); b = np.where((k >= 0)[:, None], self.Ssrc.N[np.maximum(k, 0)], N[i]); direction = np.sign(e[i]); ext = direction * (S.N[j] * b).sum(1) > 0
        self.co = dict(i=i, I=S.I[j], B=S.B[j], direction=direction, ext=ext, e=np.abs(e[i]), pj=self.pid[S.I[j][:, 0]])
        def pairs(S, i, j, e):
            k, _ = self.Ssrc.g.closest(self.Y[i]); b = np.where((k >= 0)[:, None], self.Ssrc.N[np.maximum(k, 0)], N[i]); side = np.sign(e); return dict(i=i, I=S.I[j], B=S.B[j], direction=side, ext=side * (S.N[j] * b).sum(1) > 0, e=np.abs(e), pj=self.pid[S.I[j][:, 0]])
        near = self.co
        if apart.any(): e, d, j = S.signed_distance(self.Y, lambda a, b: (self.lab[a] != ls[b]) & ~apart[self.pid[a], ps[b]]); ok = (j >= 0) & (d > 2e-4) & (np.abs(e) > .55 * d); i = np.flatnonzero(ok); j = j[ok]; near = pairs(S, i, j, e[i])       # two copies of one jacket are not two layers
        # the next layer after the closest one: a belt lies on a shirt, and a jacket covers both
        first = np.full(len(self.Y), -1); first[i] = ls[j]; fabric = np.array([p.garment() for p in self.part_list])[self.pid]; q = np.flatnonzero((first >= 0) & fabric); i2 = j2 = np.zeros(0, int); e2 = np.zeros(0)       # jewels: tens of thousands of points and nothing to gain
        if len(q):
            e, d, j = S.signed_distance(self.Y[q], lambda a, b: (self.lab[q[a]] != ls[b]) & (first[q[a]] != ls[b]) & fabric[S.I[b, 0]] & ~apart[self.pid[q[a]], ps[b]]); ok = (j >= 0) & (d > 2e-4) & (np.abs(e) > .55 * d); i2, j2, e2 = q[ok], j[ok], e[ok]
        more = [pairs(S, i2, j2, e2)]; q = np.flatnonzero((first < 0) & fabric & (self.d < .08))       # an open coat hangs far from the shirt, but a breast can reach it
        if len(q):
            far = geo.Surface(self.Y, self.T, None, .05); lf, pf = self.lab[far.I[:, 0]], self.pid[far.I[:, 0]]; e, d, j = far.signed_distance(self.Y[q], lambda a, b: (self.lab[q[a]] != lf[b]) & fabric[far.I[b, 0]] & ~apart[self.pid[q[a]], pf[b]]); ok = (j >= 0) & (np.abs(e) > .55 * d); more.append(pairs(far, q[ok], j[ok], e[ok]))
        keep = fabric[near['i']] & fabric[near['I'][:, 0]]; self.both = {k: np.concatenate([near[k][keep], *(m[k] for m in more)]) for k in near}
        r, _ = self._gaps(self.Y); k = r > .5 * self.both['e']; self.both = {n: v[k] for n, v in self.both.items()}       # around sharp edges and large triangles, this measure already gets the original wrong: such a pair says nothing

        # seams: edges of two parts lying at the same place in the original (top and bottom of one dress)
        w = geo.weld_vertices(self.Y, 4e-4); g = w.max() + 1; lo = np.full(g, 9999); hi = np.full(g, -1); np.minimum.at(lo, w, self.pid); np.maximum.at(hi, w, self.pid); self.seams = np.flatnonzero((lo < hi)[w]); self.racg = np.unique(w[self.seams], return_inverse=True)[1].ravel()

    def close_seams(self, X, movable):
        """Keep the seams between parts closed, with a smooth transition around them."""
        if not len(self.seams): return X
        g = self.racg; n = g.max() + 1; w = np.where(movable[self.seams], 1., 1e4); m = np.stack([np.bincount(g, w * X[self.seams][:, k], n) for k in range(3)], 1) / np.bincount(g, w, n)[:, None]; V = np.zeros_like(X); V[self.seams] = m[g] - X[self.seams]; t = np.zeros(len(X)); t[self.seams] = 1
        for p in self.part_list:
            q = self.tr[p.id]
            if movable[q.start] and t[q].any(): f = p.fabric; k = np.minimum(1, 2 * f.average(t[q])); v = f.average(V[q]); v = f.smooth_out(np.where(k[:, None] > .9, v, 0), 12, k); X[q] += as_one_block(p, v)[f.w]
        return X

    def target(self, shape_name):
        if shape_name not in self.targets:
            ps = [bodies.target_skin(shape_name, pl) for pl in PLACES]
            if self.pose: ps[3] = dict(ps[3], P=bodies.pose_foot(ps[3], self.pose, ps[3]['P'], lala=True))
            if self.pose and self.pose.mirrored:
                self.foot_surface = geo.Surface(ps[3]['P'], ps[3]['T'])
            bare_places = [i for i, pl in enumerate(TARGET_SLOTS) if not (pl in self.choice and self.skins.get(pl) is None)]       # boots without a foot, gloves without a hand: the pack will not contain any either
            c = bodies.merge([ps[i] for i in bare_places] or ps); self.targets[shape_name] = (c, geo.Surface(c['P'], c['T'], bodies.neighbour_regions(bodies.regions(c['W'], c['bone_names']))))
        return self.targets[shape_name]

    def field(self, shape_name):
        if shape_name not in self.placeholders:
            r = bodies.landmarks(self.cat, self.bodies, shape_name, self.say)
            if self.pose:
                w = lambda G: G[:, 5] + G[:, 6]; foot = w(r['G']) > .5; Y0 = self.cat.read_data(self.bodies['sho']); r['X'] = r['X'].copy(); r['Y'] = r['Y'].copy(); q = r['Y'][foot]
                r['Y'][foot] = bodies.pose_foot(Y0, self.pose, q); r['X'][foot] = bodies.pose_foot(bodies.target_skin(shape_name, 'sho'), self.pose, r['X'][foot], lala=True)
            self.placeholders[shape_name] = bodies.Field(r)
        return self.placeholders[shape_name]

    def _gaps(self, X):
        """For each pair in self.both: how far the point is on its own side of the other fabric (negative: it went through), and the normal of that fabric."""
        co = self.both; F = X[co['I']]; n = geo.unit(np.cross(F[:, 1] - F[:, 0], F[:, 2] - F[:, 0])); n *= np.sign((n * self.St_n(X, co)).sum(1))[:, None]; return ((X[co['i']] - np.einsum('nk,nkc->nc', co['B'], F)) * n).sum(1) * co['direction'], n
    def _crossed(self, X): r, _ = self._gaps(X); return (r < -.0005) & (r > -.02) & (self.both['e'] > .0004)

    def _outward(self, X, S, movable, scale):
        """Removing the spikes smoothed each fabric on its own: some layers may have crossed again. Each one is pushed away from the body until it lies in front of the one below, from the innermost to the outermost.
        Nothing ever moves inwards, both faces of a fabric move together and every push comes down in a gentle slope: this cannot crumple a fabric, nor bring the skin out."""
        co = self.both; r, n = self._gaps(X); k, _ = S.g.closest(X); out = np.where((k >= 0)[:, None], S.N[np.maximum(k, 0)], np.concatenate([p.N for p in self.part_list]))
        for p in self.part_list: q = self.tr[p.id]; out[q] = geo.unit(p.fabric.smooth_out(p.fabric.average(out[q]), 20))[p.fabric.w]
        cos = np.abs((n * out[co['i']]).sum(1)); facing = cos > .5       # edges and folds seen from the side say nothing about what is in front
        # which one is in front: settled zone by zone, a lapel covers a strap that lies on the rest of the same jacket. Otherwise two pieces fitted into each other would push one another without end
        a, b = self.lab[co['i']], self.lab[co['I'][:, 0]]; side = np.where(co['ext'] == (a < b), 1, -1); zone = np.unique(np.c_[np.minimum(a, b), np.maximum(a, b), np.floor(self.Y[co['i']] / ORDER[2])], axis=0, return_inverse=True)[1].ravel(); vote = np.bincount(zone, side * facing)
        edge = np.concatenate([p.fabric.edge[p.fabric.w] for p in self.part_list]); edge = np.maximum(edge[co['i']], edge[co['I']].max(1)); gap = np.clip(.5 * co['e'] * scale[co['i']], .0002, np.clip(edge ** 2 / .3, .0008, .006));       # large triangles cut across the round of a breast: they need more room
        use = facing & (r > -.012) & (co['e'] > .0004) & (side * vote[zone] > 0); i, I, B, ext, need = co['i'][use], co['I'][use], co['B'][use], co['ext'][use], ((gap - r) / np.maximum(cos, .5))[use]
        if not (need > 0).any(): return X
        h = np.zeros(len(X)); at = {p.id: p.fabric.average(X[self.tr[p.id]]) for p in self.part_list}
        for _ in range(ORDER[0]):
            old = h.copy(); v = need + (B * h[I]).sum(1); m = ext & (v > 0); np.maximum.at(h, i[m], v[m]); v = need + h[i]; m = ~ext & (v > (B * h[I]).sum(1)) & (v > 0)
            for c in range(3): np.maximum.at(h, I[m][:, c], v[m])
            h = np.where(movable, np.minimum(h, ORDER[1]), 0)
            for p in self.part_list:
                q = self.tr[p.id]
                if not h[q].any(): continue
                f = p.fabric; H = np.zeros(f.n); np.maximum.at(H, f.w, h[q]); H = np.maximum(H, H[other_face(p)]); top = np.zeros(len(p.rigid)); np.maximum.at(top, f.lab, H); h[q] = f.slope(np.where(p.rigid[f.lab], top[f.lab], H), at[p.id])[f.w]
            if len(self.seams): top = np.zeros(self.racg.max() + 1); np.maximum.at(top, self.racg, h[self.seams]); h[self.seams] = np.where(movable[self.seams], top[self.racg], 0)
            if np.abs(h - old).max() < 2e-5: break
        Z = X.copy()
        for p in self.part_list:
            q = self.tr[p.id]; f = p.fabric
            if h[q].any(): H = f.average(h[q]); Z[q] += as_one_block(p, np.maximum(f.smooth_out(H, 6), .8 * H)[:, None] * f.average(out[q]))[f.w]
        return self._worth(X, Z)

    def _worth(self, X, Z):
        """Of the push from X to Z, keep only the zones that put more fabric back in order than they upset. Elsewhere it would swell a claw or lift a tie over its collar, for nothing."""
        co = self.both; moved = np.linalg.norm(Z - X, axis=1) > 2e-5; w = np.concatenate([p.fabric.w + n for p, n in zip(self.part_list, np.cumsum([0] + [p.fabric.n for p in self.part_list]))])
        # zones: points that moved, joined by the fabric, by the seams and by the layers that push each other
        links = [self.T[:, [0, 1]], self.T[:, [1, 2]], *(np.c_[co['i'], co['I'][:, c]] for c in range(3)), np.c_[np.arange(len(X)), np.unique(w, return_index=True)[1][w]]]
        if len(self.seams): links.append(np.c_[self.seams, self.seams[np.unique(self.racg, return_index=True)[1][self.racg]]])
        a, b = np.concatenate(links).T; k = moved[a] & moved[b]; zone = geo.pieces(len(X), a[k], b[k])
        F = X[self.T]; size = np.bincount(self.T.ravel(), np.repeat(np.linalg.norm(np.cross(F[:, 1] - F[:, 0], F[:, 2] - F[:, 0]), axis=1) / 6, 3), len(X)); wrong = lambda P: self._gaps(P)[0] < -.0005; trust = co['e'] > .0004
        gain = (wrong(X).astype(float) - wrong(Z)) * trust * size[co['i']]; far = co['I'][np.arange(len(co['i'])), moved[co['I']].argmax(1)]; gain = np.bincount(np.where(moved[co['i']], zone[co['i']], zone[far]), gain, zone.max() + 1)
        return np.where((moved & (gain[zone] > WORTH))[:, None], Z, X)

    def adjust(self, shape_name, looseness=1., margin=1., fixes=None, rounds=7):
        """Converted positions of the whole outfit. looseness: smoothness of loose fabric. fixes: {id: positions} that must not move."""
        C = self.field(shape_name); X, J = C(self.Y, self.G, looseness, True, self._loose(C)); self.J[shape_name] = J; skin, S = self.target(shape_name); GS = S.G; scale = np.clip(np.cbrt(np.abs(np.linalg.det(J))), .35, 1.); movable = np.ones(len(X), bool)
        for id, P in (fixes or {}).items(): X[self.tr[id]] = P; movable[self.tr[id]] = False
        for p in self.part_list:
            if p.id not in (fixes or {}): X[self.tr[p.id]] = rigids(p, X[self.tr[p.id]], scale[self.tr[p.id]])
        allow = lambda a, b: (self.G[a] * GS[b]).sum(1) > .15; nearby = np.isfinite(self.e) & (self.e < .03) & (self.d < .035); wanted = np.where(self.e > 0, np.clip(scale * self.e, .0011 * margin, .004 * margin), np.maximum(self.e * scale, -.003)); sticks = nearby & (self.e < .007) & (self.e > -.002)
        for p in self.part_list:
            q = self.tr[p.id]
            if movable[q.start]:
                sticks[q] &= ~drape(X[q], p, skin, nearby[q], margin)
        X0 = X.copy()
        co = self.co; io = co['i']; tri_near = self.T[nearby[self.T].all(1) & (self.e[self.T] > -.0002).all(1)]; Gt = self.G[tri_near[:, 0]]; allow_c = lambda a, b: (Gt[a] * GS[b]).sum(1) > .15
        for t in range(rounds):
            if getattr(self, "fit_progress", None): self.fit_progress(t / rounds)
            self.tick(); last_rounds = t >= rounds - 2; e, d, j = S.signed_distance(X, allow, t > 0); m = (j >= 0) & movable & nearby; b = np.zeros(len(X)); k = m & (e < wanted) & (e > -.035); b[k] = (wanted - e)[k]
            if t < rounds - 3: k = m & sticks & (e > wanted + .002); b[k] = .6 * (wanted - e)[k]
            NV = S.N[np.maximum(j, 0)]
            if t >= rounds - 4: b, NV = self.centres(X, S, allow_c, b, NV, tri_near, movable)
            V = b[:, None] * NV; held = (b > 0) * (.55 if not last_rounds else .92)
            # order of the layers
            Q = np.einsum('nk,nkc->nc', co['B'], X[co['I']]); faces = X[co['I']]; nn = geo.unit(np.cross(faces[:, 1] - faces[:, 0], faces[:, 2] - faces[:, 0])); nn *= np.sign((nn * self.St_n(X)).sum(1))[:, None]
            r = ((X[io] - Q) * nn).sum(1) * co['direction']; g = np.clip(co['e'] * scale[io] * .6, .0003, .002); missing = np.where((r < g) & (r > -.02), g - r, 0); jl = movable[co['I'][:, 0]]; moved = movable[io] & (co['ext'] | ~jl) & (missing > 0)
            i = io[moved]; step = (missing * co['direction'])[moved][:, None] * nn[moved]; more = np.linalg.norm(step, axis=1) > np.linalg.norm(V[i], axis=1); V[i[more]] = step[more]; held[i] = np.maximum(held[i], .55 if not last_rounds else .9)
            # lining that sticks out: the fabric in front moves forward, even if none of its points is exactly opposite
            k = ~co['ext'] & jl & (r < 0) & (missing > 0)
            if k.any():
                step = -(missing * co['direction'])[k][:, None] * nn[k]; ta = np.linalg.norm(step, axis=1); o = np.argsort(ta)
                for c in range(3): v = co['I'][k][o, c]; g2 = ta[o] > np.linalg.norm(V[v], axis=1); V[v[g2]] = step[o][g2]; held[v[g2]] = np.maximum(held[v[g2]], .55 if not last_rounds else .9)
            if not (np.abs(V) > 5e-5).any(): break
            for p in self.part_list:
                q = self.tr[p.id]
                if not movable[q.start]: continue
                f = p.fabric; v = f.average(V[q]); k = f.average(held[q]); o = other_face(p); g = np.linalg.norm(v[o], axis=1) > np.linalg.norm(v, axis=1); v = np.where(g[:, None], v[o], v); k = np.maximum(k, k[o]); v = f.smooth_out(v, 2 if last_rounds else 24 if t < 2 else 10, k * (.5 if t < 2 else 1)); v = as_one_block(p, .5 * (v + v[o])); X[q] += v[f.w]
            X = self.close_seams(X, movable)
        for p in self.part_list:       # isolated points pushed much further than their neighbours: spikes
            q = self.tr[p.id]
            if not movable[q.start]: continue
            f = p.fabric; d = f.average(X[q] - X0[q])
            for _ in range(3):
                bad = np.linalg.norm(d - f.neighbours(d) / np.maximum(f.deg, 1)[:, None], axis=1) > .0012
                if not bad.any(): break
                bad = f.neighbours(bad.astype(float)) + bad > 0; d = f.smooth_out(d, 12, 1. - bad)
            Z = X0[q] + as_one_block(p, d)[f.w]; g = self.G[q]; near = lambda a, b: (g[a] * GS[b]).sum(1) > .15; ok = nearby[q] & (self.e[q] > -.0002)
            e0, _, j0 = S.signed_distance(X[q], near, True); e1, _, j1 = S.signed_distance(Z, near, True); lost = ok & (j1 >= 0) & (e1 < .0004) & (j0 >= 0) & (e0 > e1 + .0002)
            if lost.any():       # not where this would bring the skin out again: on a pointed chest these points are not spikes
                k = np.maximum(f.average(lost.astype(float)), 0) > 0; k = np.maximum(k, k[other_face(p)]).astype(float); w = np.maximum(k, f.smooth_out(k, 6, k)); w = np.clip(2 * w, 0, 1); d2 = d + w[:, None] * (f.average(X[q] - X0[q]) - d); inner = p.T[ok[p.T].all(1)]
                def showing(Y):       # area of fabric under the skin
                    y = Y[inner]; e, _, j = S.signed_distance(y.mean(1), lambda a, b: (g[inner[a, 0]] * GS[b]).sum(1) > .15, True); return np.linalg.norm(np.cross(y[:, 1] - y[:, 0], y[:, 2] - y[:, 0]), axis=1)[(j >= 0) & (e < -.0003)].sum()
                if len(inner):
                    zone = k.copy()
                    for _ in range(8): zone = np.maximum(zone, f.neighbours(zone) > 0)
                    candidates = [Z] + [X0[q] + as_one_block(p, v)[f.w] for v in (d2, *(f.smooth_out(d2, n, np.where(k > 0, h, 1. - zone)) for h, n in ((.8, 30), (.5, 30), (.3, 30))))]; area = [showing(Y) for Y in candidates]
                    best = min(area[1:])       # the softest fabric among those that hide the skin about as well
                    if best < area[0]: Z = candidates[max(i for i in range(1, len(area)) if area[i] <= best + min(.05 * (area[0] - best), 1e-4))]
            X[q] = Z
        X = self._outward(X, S, movable, scale)
        X = self.cover_ankles(self.settle_small_items(X, movable, scale), movable, shape_name)
        for p in self.part_list:
            q = self.tr[p.id]
            if movable[q.start]:
                finish(X[q], p, shape_name, skin["P"], margin)
                if p.place == 'sho' and self.pose and self.pose.mirrored:
                    _fit_shoe(p, X[q], self.foot_surface)
        result = {p.id: X[self.tr[p.id]].copy() for p in self.part_list}
        if self.man or shape_name == men.SHAPE:       # the two bodies differ more: the layers can push a tight panel back under the skin
            from .tools import clear_skin
            for p in self.part_list:
                if movable[self.tr[p.id].start] and p.place in PLACES and self._skin_share(p, result[p.id], S) > .006: clear_skin(self, shape_name, result, [p.id], margin=.002, rounds=10)
        return result

    def _skin_share(self, p, x, S):
        """Share of a part that went under the skin."""
        e, _, j = S.signed_distance(x[p.T].mean(1), lambda a, b: (p.G[p.T[a, 0]] * S.G[b]).sum(1) > .15, True); return float(p.area[(j >= 0) & (e < -.0003) & (self.e[self.tr[p.id]][p.T] > -.0002).all(1)].sum() / max(p.area.sum(), 1e-9))

    def cover_ankles(self, X, movable, shape_name):
        """Trousers that come without leg skin must still cover the top of the foot, as in the original: otherwise there is a gap at the ankle."""
        if 'dwn' not in self.choice or self.skins.get('dwn') is not None or 'sho' in self.choice and self.skins.get('sho') is None: return X
        top0 = float(self.cat.read_data(self.bodies['sho'])['P'][:, 1].max()); top1 = float(bodies.target_skin(shape_name, 'sho')['P'][:, 1].max()); X = X.copy()
        for p in self.part_list:
            q = self.tr[p.id]
            if p.place != 'dwn' or not movable[q.start]: continue
            x = X[q]; t = p.fabric; new = x.copy()
            for leg in (p.Y[:, 0] > 0, p.Y[:, 0] < 0):
                low = leg & (p.Y[:, 1] < top0 + .02)
                if low.sum() < 24: continue
                c = np.median(p.Y[low], 0); r = ((np.arctan2(p.Y[low, 2] - c[2], p.Y[low, 0] - c[0]) + np.pi) / (2 * np.pi) * 12).astype(int) % 12
                if len(np.unique(r)) < 12: continue       # a strap or a chain, not a trouser leg
                hem = lambda y: max(y[low][r == k].min() for k in range(12)); h0, h1 = hem(p.Y[:, 1]), hem(x[:, 1]); d = h1 - (top1 - np.clip(.5 * (top0 - h0), .002, .005))
                if h0 > top0 - .001 or not 0 < d < .02: continue
                w = np.clip((h1 + .06 - x[:, 1]) / .06, 0, 1) * leg; w = w * w * (3 - 2 * w); l = t.lab[t.w]; n = np.maximum(np.bincount(l), 1); w = np.where(p.rigid[l], (np.bincount(l, w) / n)[l], w); new[:, 1] -= d * w
            X[q] = new
        return X

    def settle_small_items(self, X, movable, scale):
        """Rings, beads and studs often go through a fabric on purpose. Give each one, as one block, the position it had around that fabric."""
        co = self.co; n = self.lab.max() + 1; rigid = np.concatenate([p.rigid for p in self.part_list]); li, lj = self.lab[co['i']], self.lab[co['I'][:, 0]]; goal = co['e'] * scale[co['i']]; count = lambda b: np.bincount(li, b, n) + np.bincount(lj, b, n)
        def sides(X):
            Q = np.einsum('nk,nkc->nc', co['B'], X[co['I']]); T = X[co['I']]; N = geo.unit(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])); N *= (np.sign((N * self.St_n(X)).sum(1)) * co['direction'])[:, None]; r = ((X[co['i']] - Q) * N).sum(1); return r, N, (r < -.0003) & (r > -.02) & (co['e'] > .0004)
        r, N, bad = sides(X); done = np.zeros((n, 3))
        for _ in range(3):
            move = rigid & (np.bincount(li, bad, n) >= 4); k = move[li] & movable[co['i']] & (np.abs(r) < .02)
            if not k.any(): break
            A = np.zeros((n, 3, 3)); b = np.zeros((n, 3)); np.add.at(A, li[k], N[k][:, :, None] * N[k][:, None]); np.add.at(b, li[k], N[k] * (goal - r)[k][:, None]); m = np.maximum(np.bincount(li[k], minlength=n), 1)[:, None]
            V = np.linalg.solve(A / m[..., None] + .05 * np.eye(3), (b / m)[..., None])[..., 0]; V += done; V *= np.minimum(1, .003 / np.maximum(np.linalg.norm(V, axis=1), 1e-9))[:, None]; V -= done; Y = X + V[self.lab]       # never more than 3 mm: links stay attached
            better = move & (count(sides(Y)[2]) < count(bad)); X = np.where(better[self.lab][:, None], Y, X); done[better] += V[better]; r, N, bad = sides(X)
        return X

    def centres(self, X, S, allow, b, N, faces, movable):
        """Also check the middle of the triangles: a vertex outside is not enough on rounded skin."""
        if not len(faces): return b, N
        e, _, j = S.signed_distance(X[faces].mean(1), allow, True); k = (j >= 0) & (e < .0006) & (e > -.012); m = np.where(k, .0006 - np.where(k, e, 0), 0); b, N = b.copy(), N.copy()
        for c in range(3): v = faces[k, c]; g = m[k] > b[v]; o = np.argsort(m[k][g]); b[v[g][o]] = m[k][g][o]; N[v[g][o]] = S.N[j[k]][g][o]
        b[~movable] = 0; return b, N

    def _loose(self, C):
        """Distance from the body, smoothed along the fabric: a skirt panel moves as one piece."""
        if not hasattr(self, 'amp'):
            m = C.distance(self.Y, self.G); self.amp = np.zeros(len(m))
            for p in self.part_list:
                q = self.tr[p.id]; f = p.fabric; v = f.average(m[q]); l = f.lab; n = l.max() + 1; g = np.zeros(n); np.maximum.at(g, l, v)
                for _ in range(3): v = np.maximum(v, f.smooth_out(v, 25))
                self.amp[q] = np.minimum(f.smooth_out(v, 40), g[l])[f.w]
            co = self.co; pr = co['e'] < .012; i = co['i'][pr]; j = co['I'][pr][:, 0]       # two layers touching each other share the same softness
            for _ in range(3):
                a = self.amp.copy(); np.maximum.at(a, i, self.amp[j]); np.maximum.at(a, j, self.amp[i])
                for p in self.part_list: q = self.tr[p.id]; f = p.fabric; self.amp[q] = f.smooth_out(f.average(a[q]), 20)[f.w]
        return self.amp

    def looseness_of(self):
        """How far each point hangs from the body, computed by adjust()."""
        return self.amp

    def St_n(self, X, co=None):
        N = np.zeros_like(X)
        for p in self.part_list: N[self.tr[p.id]] = geo.normals_of(X[self.tr[p.id]], p.T, p.fabric.w)
        return N[(co or self.co)['I'][:, 0]]


def _never_together(parts):
    """Some mods carry the same jacket twice, on the top and on the wrists for example, to be worn over another top: these copies are not layers of one outfit. Table part by part."""
    same = np.array([[a.place != b.place and len(a.Y) == len(b.Y) and np.array_equal(a.T, b.T) for b in parts] for a in parts]); places = [p.place for p in parts]; has = np.array([[any(same[k, j] for j, q in enumerate(places) if q == place) for place in places] for k in range(len(parts))])       # has[a, b]: a has a copy on the piece of b
    return has & has.T


def rigids(p, X, scale, which=None):
    """Put small items (buckles, beads, buttons) back without distorting them."""
    X = X.copy(); l = p.fabric.lab[p.fabric.w]; q = p.rigid if which is None else which
    if not q.any(): return X
    return _procrustes(p.Y, X, l, q, scale)


def _procrustes(Y, X, l, q, scale):
    X = X.copy(); n = len(q); c = np.maximum(np.bincount(l, minlength=n), 1)[:, None]; m = lambda V: np.stack([np.bincount(l, V[:, k], n) for k in range(V.shape[1])], 1) / c
    a, b = m(Y), m(X); s = m(scale[:, None]); y = Y - a[l]; x = X - b[l]; H = np.zeros((n, 9))
    for i in range(3):
        for j in range(3): H[:, 3 * i + j] = np.bincount(l, y[:, i] * x[:, j], n)
    U, _, Vt = np.linalg.svd(H.reshape(-1, 3, 3)); D = np.ones((n, 3)); D[:, 2] = np.sign(np.linalg.det(U @ Vt)); R = np.einsum('nji,nj,nkj->nik', Vt, D, U); k = q[l]; X[k] = (b[l] + s[l] * np.einsum('nij,nj->ni', R[l], y))[k]; return X


def other_face(p):
    """For each point of thick fabric, the point on the other face: both must move together (otherwise the lining pokes through)."""
    if not hasattr(p, 'other_face'):
        f = p.fabric; P, N = p.Y[f.rep], p.N[f.rep]; G = geo.Grid(P, .005); i, _ = G.closest(P, lambda a, b: ((N[a] * N[b]).sum(1) < -.6) & (((P[b] - P[a]) * N[a]).sum(1) < 0) & (f.lab[a] == f.lab[b])); p.other_face = np.where(i < 0, np.arange(f.n), i)
    return p.other_face


def as_one_block(p, v, which=None):
    """Same displacement for all points of a small rigid item."""
    q = p.rigid if which is None else which; l = p.fabric.lab; n = len(q); a = np.linalg.norm(v, axis=1) + 1e-9
    if not q.any(): return v
    s = np.bincount(l, a, n); m = np.stack([np.bincount(l, a * v[:, k], n) for k in range(3)], 1) / s[:, None]; return np.where(q[l][:, None], m[l], v)
