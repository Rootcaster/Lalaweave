"""Belts, straps, braids and other narrow pieces laid on a larger fabric. They often belong to the same part as that fabric, with few and
long triangles: once the fabric underneath has been fitted, they cut through it. Here they are laid on top again, as in the original."""
import hashlib
import numpy as np
from . import geo, own

GRIDS = {k: np.array([(a, b, k - a - b) for a in range(k + 1) for b in range(k + 1 - a)]) / k for k in range(1, 7)}; STEP = .003       # points checked on each triangle, not only its corners; m between them
NEAR = .008; LOW, HIGH, FAR = own.TRIMS; HIDDEN = .003       # m: laid on the fabric in the original; gap wanted in the result, largest move (own.py). Share that may stay below
WIDTH = .026; ITEM = .12; INWARD = .05; SEEN = 4e-4, .15       # m: mean width of the widest ribbon, size of the largest item on it; a larger piece is a panel or a heel. A ribbon has no back; a buckle, a lace or a ring has one, and lifting its points would tear it. Hidden area (m2) or share worth a warning


class Trim:
    """One narrow piece. vertices, faces: in the outfit; base: faces it lies on; front: which of its points were in front of them; gap: how far."""
    def __init__(self, part, vertices, faces, base, front, gap, grid): self.part, self.vertices, self.faces, self.base, self.front, self.gap, self.grid = part, vertices, faces, base, front, gap, grid


def _grid(F): return GRIDS[int(np.clip(np.ceil(np.percentile(np.linalg.norm(F - np.roll(F, 1, 1), axis=2).max(1), 95) / STEP), 1, 6))]       # long triangles need more points
def _spread(X, faces, grid): return np.einsum('sk,nkc->nsc', grid, X[faces]).reshape(-1, 3)


class Base:
    """The fabric a piece lies on, with normals that point away from the body."""
    def __init__(self, X, base, body): used, t = np.unique(base, return_inverse=True); self.S = geo.Surface(X[used], t.reshape(base.shape), None, .02); self.body = body; self.sign = np.zeros(len(self.S.P))

    def height(self, q):
        """Height of points above this fabric, distance, and the direction that goes up."""
        e, d, j = self.S.signed_distance(q, None, True); k = np.maximum(j, 0); new = np.unique(k[self.sign[k] == 0])
        if len(new): b, _ = self.body.g.closest(self.S.P[new]); s = np.sign((self.S.N[new] * self.body.N[np.maximum(b, 0)]).sum(1)); self.sign[new] = np.where(s == 0, 1, s)
        s = self.sign[k]; return np.where(j >= 0, e * s, 0), np.where(j >= 0, d, np.inf), self.S.N[k] * s[:, None]


def _width(P, faces):
    """Mean width of a sheet: twice its area over the length of its edges."""
    v, f = np.unique(faces, return_inverse=True); w = geo.weld_vertices(P[v])[f.reshape(-1, 3)]; at = np.zeros((w.max() + 1, 3)); at[w.ravel()] = P[faces.ravel()]
    e, n = np.unique(np.sort(np.concatenate([w[:, [0, 1]], w[:, [1, 2]], w[:, [2, 0]]]), 1), axis=0, return_counts=True); e = e[n == 1]; F = P[faces]
    return np.linalg.norm(np.cross(F[:, 1] - F[:, 0], F[:, 2] - F[:, 0]), axis=1).sum() / max(np.linalg.norm(at[e[:, 0]] - at[e[:, 1]], axis=1).sum(), 1e-9)


def find(T):
    """Narrow pieces of an outfit that lie on another fabric."""
    if hasattr(T, 'trims'): return T.trims
    r = []; lab = T.lab[T.T[:, 0]]; F = T.Y[T.T]; area = np.bincount(lab, np.linalg.norm(np.cross(F[:, 1] - F[:, 0], F[:, 2] - F[:, 0]), axis=1) / 2, T.lab.max() + 1); rigid = np.concatenate([p.rigid for p in T.part_list])
    order = np.argsort(lab, kind='stable'); start = np.searchsorted(lab[order], np.arange(len(area) + 1)); of = lambda l: order[start[l]:start[l + 1]]; low, high = F.min(1), F.max(1); box = np.full((len(area), 3), np.inf), np.full((len(area), 3), -np.inf); np.minimum.at(box[0], lab, low); np.maximum.at(box[1], lab, high)       # boxes of the pieces: most of them are nowhere near each other
    for l in np.flatnonzero((area > 1e-4) & ~rigid):
        own = of(l); f = T.T[own]; lo, hi = box[0][l] - .02, box[1][l] + .02; big = np.flatnonzero((area > 3 * area[l]) & (box[1] > lo).all(1) & (box[0] < hi).all(1))
        if not len(big): continue
        m = np.sort(np.concatenate([of(b) for b in big])); m = m[((high[m] > lo) & (low[m] < hi)).all(1)]
        if not len(m) or _width(T.Y, f) > WIDTH: continue
        g = _grid(F[own]); q = _spread(T.Y, f, g); samples = geo.Grid(np.unique(np.round(q / .004), axis=0) * .004, .03); m = m[samples.closest(F[m].mean(1))[1] < .024 + .4 * np.linalg.norm(F[m] - np.roll(F[m], 1, 1), axis=2).max(1)]       # the fabric around the piece is enough
        if not len(m): continue
        e, d, N = Base(T.Y, T.T[m], T.Ssrc).height(q); front = (d < NEAR) & (e > 1e-4)
        if front.mean() < .6: continue
        c = F[own]; c = np.cross(c[:, 1] - c[:, 0], c[:, 2] - c[:, 0]); size = np.linalg.norm(c, axis=1); up = (np.repeat(geo.unit(c), len(g), 0) * N).sum(1).reshape(-1, len(g)).mean(1)
        if size[up < -.3].sum() > INWARD * size.sum(): continue
        r.append(Trim(T.pid[f[0, 0]], np.unique(f), f, T.T[m], front, e, g)); r[-1].area = area[l]; r[-1].index, r[-1].under = own, m; r[-1].local = np.searchsorted(r[-1].vertices, f); r[-1].fabric = geo.Fabric(T.Y[r[-1].vertices], r[-1].local)
    T.piece_area = area; T.trims = r; return r


def lay_parts(T, shape_name, X, **k):
    """Same, for positions given part by part."""
    if k.get('before') is not None: k['before'] = np.concatenate([k['before'][p.id] for p in T.part_list])
    Y = lay(T, shape_name, np.concatenate([X[p.id] for p in T.part_list]), **k); return X | {p.id: Y[T.tr[p.id]] for p in T.part_list if not np.array_equal(Y[T.tr[p.id]], X[p.id])}


def nearest(T, X, id, vertex):
    """The narrow piece the user clicked, or the closest one: the clicked spot is often the fabric that hides it."""
    P = X[id][vertex]; Y = np.concatenate([X[p.id] for p in T.part_list]); r = min(((float(np.linalg.norm(Y[t.vertices] - P, axis=1).min()), k) for k, t in enumerate(find(T))), default=(1., -1)); return find(T)[r[1]] if r[0] < .04 else None


def _below(t, e, d): return t.front & (d < .02) & (e < -.0001)


def buried(T, shape_name, X, trim):
    """Share of the piece (0 to 1) that has gone below the fabric, and the faces concerned. Kept as long as neither of them moves."""
    if not hasattr(trim, 'known'): trim.known = {}; trim.around = np.unique(trim.base)
    key = shape_name, hashlib.md5(X[trim.vertices].tobytes() + X[trim.around].tobytes()).digest(); r = trim.known.get(key)
    if r is None:
        e, d, _ = Base(X, trim.base, T.target(shape_name)[1]).height(_spread(X, trim.faces, trim.grid)); bad = _below(trim, e, d); r = bad.sum() / max(trim.front.sum(), 1), bad.reshape(-1, len(trim.grid)).any(1)
        if len(trim.known) > 40: trim.known.clear()
        trim.known[key] = r
    return r


def noticeable(T, shape_name, X, trim, on=None, revealed=None):
    """Share of the piece that is hidden, or 0 if there is too little to be seen. on: faces of the outfit that the current options show; revealed: gives those that come into view with them."""
    if on is not None and (on[trim.index].mean() < .5 or on[trim.under].mean() < .5): return 0.       # the piece, or the fabric it lies on, is switched off
    s, faces = buried(T, shape_name, X, trim); enough = lambda s: s > .03 and s * trim.area > SEEN[0] or s > SEEN[1]
    if not enough(s): return 0.
    if not hasattr(trim, 'visible'): F = T.Y[trim.faces]; trim.visible = geo.seen_from_outside(F.mean(1), geo.unit(np.cross(F[:, 1] - F[:, 0], F[:, 2] - F[:, 0])), [(T.Y[T.T], .0015)])       # a strap that already runs under another garment in the original is no problem
    seen = trim.visible[faces]
    if on is not None and enough(s) and not seen.all(): seen = seen | revealed()[trim.index][faces]       # unless that garment is switched off
    s *= seen.mean(); return s if enough(s) else 0.


class Layers:
    """Points that are on the wrong side of a neighbouring layer, compared with the original (as checks.crossings, but for a few pieces)."""
    def __init__(self, T, X):
        co = T.co; self.T = T; self.li, self.lj = T.lab[co['i']], T.lab[co['I'][:, 0]]; F = X[co['I']]; n = np.cross(F[:, 1] - F[:, 0], F[:, 2] - F[:, 0]); self.side = np.sign((n * T.St_n(X)).sum(1)) * co['direction']; self.known = co['e'] > .0004

    def wrong(self, X, pieces):
        co = self.T.co; k = np.flatnonzero(self.known & (np.isin(self.li, pieces) | np.isin(self.lj, pieces))); F = X[co['I'][k]]; n = geo.unit(np.cross(F[:, 1] - F[:, 0], F[:, 2] - F[:, 0])) * self.side[k][:, None]
        r = ((X[co['i'][k]] - np.einsum('nk,nkc->nc', co['B'][k], F)) * n).sum(1); return int(((r < -.0003) & (r > -.02)).sum())

    def above(self, l):
        """Pieces laid on piece l: a buckle, studs, a bow."""
        ext = self.T.co['ext']; k = self.known; n = self.T.lab.max() + 1; on = np.bincount(self.li[k & ext & (self.lj == l)], minlength=n) + np.bincount(self.lj[k & ~ext & (self.li == l)], minlength=n); under = np.bincount(self.li[k & ~ext & (self.lj == l)], minlength=n) + np.bincount(self.lj[k & ext & (self.li == l)], minlength=n)
        return np.flatnonzero((on > 0) & (on > 3 * under))


def _items(T):
    """Small pieces laid on a ribbon (a buckle plate on a belt): the piece, its faces, and which points of the ribbon run behind it in the original."""
    if not hasattr(T, 'on_trims'):
        r = []; lab = T.lab[T.T[:, 0]]; layers = Layers(T, T.Y) if find(T) else None
        for t in find(T):
            for m in layers.above(T.lab[t.vertices[0]]):
                v = np.flatnonzero(T.lab == m)
                if T.piece_area[m] > T.piece_area[T.lab[t.vertices[0]]] or np.linalg.norm(np.ptp(T.Y[v], axis=0)) > ITEM: continue
                f = T.T[lab == m]; e, d, _ = Base(T.Y, f, T.Ssrc).height(_spread(T.Y, t.faces, t.grid)); behind = (d < .015) & (e < 0)
                if behind.sum() > 3: r.append((t, v, f, behind))
        T.on_trims = r
    return T.on_trims


def _keep_on_top(T, body, X, parts):
    """Bring a buckle forward in one block when the belt, more curved than in the original, comes through it, unless that sends it through something else."""
    layers = None
    for t, v, f, behind in _items(T):
        if parts is not None and t.part not in parts and T.pid[v[0]] not in parts: continue
        Y = X
        for _ in range(3):
            e, d, N = Base(Y, f, body).height(_spread(Y, t.faces, t.grid)); out = behind & (d < .015) & (e > -.0001)
            if out.sum() < 3: break
            Y = X.copy() if Y is X else Y; Y[v] += geo.unit(N[out].mean(0)) * min(e[out].max() + LOW, FAR)
        if Y is X: continue
        layers = layers or Layers(T, X); m = [T.lab[v[0]]]
        if layers.wrong(Y, m) <= layers.wrong(X, m): X = Y
    return X


def lay(T, shape_name, X, scale=.6, parts=None, more=0., only=None, before=None, rounds=12):
    """Lift the narrow pieces that sink into the fabric they lie on. more: extra gap. only: pieces to handle, whatever their state (asked by the user). before: positions before an edit, only what the edit has made worse is handled. Only what is too low moves, away from the body.
    A piece keeps its new place only if it is clearly better there, and if no other layer (a buckle on a belt) ends up on the wrong side."""
    body = T.target(shape_name)[1]; X = X.copy(); sewn = np.zeros(len(X), bool); sewn[T.seams] = True; layers = None; size_of = np.bincount(T.lab); rigid = np.concatenate([p.rigid for p in T.part_list])
    for t in find(T):
        if parts is not None and t.part not in parts or only is not None and t not in only: continue
        if only is None:
            share = buried(T, shape_name, X, t)[0]
            if share <= HIDDEN or before is not None and share <= buried(T, shape_name, before, t)[0] + HIDDEN: continue
        n = len(t.grid); w = t.grid / (t.grid ** 2).sum(1)[:, None]; U = Base(X, t.base, body); e, d, N = U.height(_spread(X, t.faces, t.grid)); low = _below(t, e, d).sum()
        l = T.lab[t.vertices[0]]; q = t.vertices; f = t.fabric; local = t.local; own = ~sewn[q][:, None]; Y = X.copy(); P = X[q]; y = P.copy(); best = low, y; under = np.unique(T.lab[t.base[:, 0]]); goal = np.clip(t.gap * scale, LOW, HIGH) + more
        for k in range(rounds):
            up = np.where(t.front & (d < .02), goal - e, 0).clip(0, .008).reshape(-1, n)
            if up.max() < 5e-5 or k == 5 and only is None and _below(t, e, d).sum() > low: break       # done, or getting worse
            v = np.zeros((len(q), 3)); size = np.zeros(len(q))
            for c in range(3):       # each corner takes the largest rise asked by the points of its triangles
                a = up * np.minimum(w[:, c], 1); i = a.argmax(1); rows = np.arange(len(a)); a = a[rows, i]; o = np.argsort(a); o = o[a[o] > size[local[o, c]]]; g = local[o, c]; v[g] = a[o, None] * N[o * n + i[o]]; size[g] = a[o]
            u = f.average(v); u = f.smooth_out(u, 2, .7 * (np.abs(u).sum(1) > 0)); move = y + np.where(own, u[f.w], 0) - P; new = P + move * np.minimum(1, (FAR + more) / np.maximum(np.linalg.norm(move, axis=1), 1e-9))[:, None]; m = np.flatnonzero((new != y).any(1)[local].any(1)); y = new; h = (m[:, None] * n + np.arange(n)).ravel()
            if len(m): e[h], d[h], N[h] = U.height(_spread(y, local[m], t.grid))       # the other triangles have not moved
            left = _below(t, e, d).sum(); best = (left, y) if left < best[0] else best
            if not left and k > 3: break       # well laid: the last tenths of a millimetre do not show
        if best[0] > .5 * low and only is None: continue
        Y[q] = y if _below(t, e, d).sum() <= best[0] else best[1]
        layers = layers or Layers(T, X)
        on = [m for m in layers.above(l) if T.piece_area[m] < T.piece_area[l] and m not in under]; v = Y[t.vertices] - X[t.vertices]
        for m in on:       # what is laid on the piece follows it
            i = np.flatnonzero(T.lab == m); j, dist = geo.Grid(T.Y[t.vertices], .02).closest(T.Y[i]); u = np.where((j >= 0)[:, None], v[np.maximum(j, 0)], 0) * np.clip(2 - np.where(j >= 0, dist, 1) / .01, 0, 1)[:, None]
            if rigid[m]: u[:] = u[np.linalg.norm(u, axis=1).argmax()]
            Y[i] += u
        pieces = [l, *on]
        if only is not None or layers.wrong(Y, pieces) <= layers.wrong(X, pieces) + 2 + .01 * size_of[pieces].sum(): X = Y
    return _keep_on_top(T, body, X, parts)
