"""NumPy geometry: neighbours, welding, smoothing, signed distances."""
import threading
import numpy as np
from concurrent.futures import ThreadPoolExecutor
_run = ThreadPoolExecutor(6); _here = threading.local()
PAIRS = 1_000_000       # compared at once by each of the threads: about 100 MB


def interruptible(tick, f):
    """f(), with tick() called often from this thread: it raises an exception to stop there. The results are the same."""
    _here.tick = tick
    try: return f()
    finally: del _here.tick
def _pause(): getattr(_here, 'tick', int)()


def blocks(n, step): return [slice(i, min(i + step, n)) for i in range(0, n, step)]


def par(f, n, step=1500):
    """Apply f(slice) in parallel and join the results."""
    r = list(_run.map(f, blocks(n, step))) if n else [f(slice(0, 0))]
    return tuple(np.concatenate(x) for x in zip(*r)) if isinstance(r[0], tuple) else np.concatenate(r)


def d2(A, B):
    _pause(); A = np.asarray(A, np.float32); B = np.asarray(B, np.float32)
    return np.maximum((A * A).sum(1)[:, None] + (B * B).sum(1)[None] - 2 * A @ B.T, 0)


def unit(v): return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


class Grid:
    """k nearest points within a radius: sorted cells, 27 cells visited."""
    def __init__(self, P, h):
        self.P = np.asarray(P, float); self.h = h; self.nearby = None; self.small = False; self.o = self.P.min(0) - h if len(P) else np.zeros(3)
        c = ((self.P - self.o) / h).astype(np.int64); self.dim = (c.max(0) + 3) if len(P) else np.ones(3, int)
        k = (c[:, 0] * self.dim[1] + c[:, 1]) * self.dim[2] + c[:, 2]; self.preference = np.argsort(k, kind='stable'); self.used_texts = k[self.preference]
        self.dec = np.array([(a, b, c) for a in (-1, 0, 1) for b in (-1, 0, 1) for c in (-1, 0, 1)])

    def pairs(self, Q):
        """All pairs (i in Q, j in P) closer than h."""
        Q = np.asarray(Q, float); c = np.floor((Q - self.o) / self.h).astype(np.int64); I = []; J = []
        for d in self.dec:
            e = c + d; ok = np.flatnonzero(((e >= 0) & (e < self.dim)).all(1)); e = e[ok]
            k = (e[:, 0] * self.dim[1] + e[:, 1]) * self.dim[2] + e[:, 2]
            a = np.searchsorted(self.used_texts, k, 'left'); n = np.searchsorted(self.used_texts, k, 'right') - a
            if not n.sum(): continue
            i = np.repeat(np.arange(len(ok)), n); deb = np.repeat(np.cumsum(n) - n, n)
            j = self.preference[np.repeat(a, n) + np.arange(n.sum()) - deb]; i = ok[i]
            q = Q[i] - self.P[j]; m = q[:, 0] ** 2 + q[:, 1] ** 2 + q[:, 2] ** 2 < self.h ** 2; I.append(i[m]); J.append(j[m])
        if not I: return np.zeros(0, int), np.zeros(0, int)
        return np.concatenate(I), np.concatenate(J)

    def _shares(self, Q):
        """Points of Q to handle together: 1500, or fewer where the fabric is so dense that their pairs would fill the memory."""
        c = np.floor((Q - self.o) / self.h).astype(np.int64); n = np.zeros(len(Q), np.int64); r = []
        for d in self.dec:
            e = c + d; ok = ((e >= 0) & (e < self.dim)).all(1); k = (e[:, 0] * self.dim[1] + e[:, 1]) * self.dim[2] + e[:, 2]; n += np.where(ok, np.searchsorted(self.used_texts, k, 'right') - np.searchsorted(self.used_texts, k, 'left'), 0)
        for s in blocks(len(Q), 1500):
            t = np.cumsum(n[s]); parts = int(t[-1] // PAIRS) + 1; cuts = [s.start, *(s.start + np.unique(np.searchsorted(t, np.arange(1, parts) * (t[-1] / parts)))).tolist(), s.stop]; r += [slice(a, b) for a, b in zip(cuts, cuts[1:]) if b > a]
        return r

    def closest(self, Q, allow=None):
        """Index of the nearest point (-1 if none) and distance. allow(i, j) -> mask of permitted pairs."""
        _pause(); Q = np.asarray(Q, float)
        if not self.small and len(Q) > 200 and len(self.P) > 200:      # first very close: a point found within h/4 is necessarily the nearest
            if self.nearby is None: self.nearby = Grid(self.P, self.h / 4); self.nearby.small = True
            idx, dist = self.nearby.closest(Q, allow); r = np.flatnonzero(idx < 0)
            if len(r): idx[r], dist[r] = self._nearest(Q[r], allow and (lambda i, j: allow(r[i], j)))
            return idx, dist
        return self._nearest(Q, allow)

    def _nearest(self, Q, allow=None):
        idx = np.full(len(Q), -1); dist = np.full(len(Q), np.inf)
        def f(sl):
            i, j = self.pairs(Q[sl]); i = i + sl.start
            if allow is not None and len(i): m = allow(i, j); i, j = i[m], j[m]
            d = np.linalg.norm(Q[i] - self.P[j], axis=1); o = np.lexsort((d, i)); i, j, d = i[o], j[o], d[o]
            u = np.ones(len(i), bool); u[1:] = i[1:] != i[:-1]; idx[i[u]] = j[u]; dist[i[u]] = d[u]
        for _ in _run.map(f, self._shares(Q)): _pause()
        return idx, dist


def normals_of(P, T, entry_path=None):
    """Area-weighted vertex normals, welded across seams if a key is given."""
    n = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]); w = np.arange(len(P)) if entry_path is None else entry_path
    if entry_path is not None and len(P):       # fabric with two coincident faces: one normal per face, not their zero sum
        v = np.zeros((len(P), 3)); [np.add.at(v, T[:, k], n) for k in range(3)]; r = np.zeros(w.max() + 1, int); r[w[::-1]] = np.arange(len(P))[::-1]; w = 2 * w + ((v * v[r[w]]).sum(1) < 0)
    m = w.max() + 1 if len(w) else 0
    a = np.stack([sum(np.bincount(w[T[:, k]], n[:, c], m) for k in range(3)) for c in range(3)], 1)
    return unit(a)[w]


def weld_vertices(P, eps=1e-5):
    return np.unique(np.round(np.asarray(P) / eps).astype(np.int64), axis=0, return_inverse=True)[1].ravel()


def pieces(n, a, b):
    """Number of the connected piece each of the n points belongs to; a, b: points that are linked."""
    l = np.arange(n)
    while True:
        m = l.copy(); np.minimum.at(m, a, l[b]); np.minimum.at(m, b, l[a]); m = m[m]
        if (m == l).all(): break
        l = m
    return np.unique(l, return_inverse=True)[1].ravel() if n else l


class Fabric:
    """Welded mesh: edges, connected pieces and smoothing of per-vertex fields."""
    def __init__(self, P, T):
        self.w = weld_vertices(P); self.n = self.w.max() + 1 if len(P) else 0; self.rep = np.zeros(self.n, int); self.rep[self.w] = np.arange(len(P))
        t = self.w[T]; e = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]); e = np.unique(np.sort(e[e[:, 0] != e[:, 1]], 1), axis=0)
        self.a, self.b = (e[:, 0], e[:, 1]) if len(e) else (np.zeros(0, int),) * 2
        self.deg = np.bincount(self.a, minlength=self.n) + np.bincount(self.b, minlength=self.n)
        self.lab = self._pieces(); self.edge = np.zeros(self.n)       # mean length of the edges around each vertex
        if len(self.a): c = np.asarray(P, float)[self.rep]; l = np.linalg.norm(c[self.a] - c[self.b], axis=1); self.edge = (np.bincount(self.a, l, self.n) + np.bincount(self.b, l, self.n)) / np.maximum(self.deg, 1)

    def double(self, T):
        """True if the fabric is modelled as two coincident faces."""
        t = np.sort(self.w[T], 1); return len(t) > 0 and len(np.unique(t, axis=0)) < .8 * len(t)

    def _pieces(self): return pieces(self.n, self.a, self.b)

    def average(self, V):
        V = np.asarray(V, float); V2 = V.reshape(len(V), -1); c = np.maximum(np.bincount(self.w, minlength=self.n), 1)
        return np.stack([np.bincount(self.w, V2[:, k], self.n) / c for k in range(V2.shape[1])], 1).reshape((self.n,) + V.shape[1:])

    def neighbours(self, V):
        V2 = V.reshape(self.n, -1)
        r = np.stack([np.bincount(self.a, V2[self.b, k], self.n) + np.bincount(self.b, V2[self.a, k], self.n) for k in range(V2.shape[1])], 1)
        return r.reshape(V.shape)

    def smooth_out(self, V, rounds, held=0.0):
        """Average with the neighbours, repeated. held (0..1 per vertex) keeps the original value."""
        d = np.maximum(self.deg, 1).reshape((-1,) + (1,) * (V.ndim - 1)); h = np.asarray(held, float)
        h = h.reshape((-1,) + (1,) * (V.ndim - 1)) if h.ndim else h; O = V; only = (self.deg == 0).reshape(d.shape)
        for _ in range(rounds): V = np.where(only, V, h * O + (1 - h) * (.5 * V + .5 * self.neighbours(V) / d))
        return V

    def slope(self, H, P, fall=.12, rounds=12):
        """Heights H per vertex, raised around each high point so that they come down in a gentle slope: pushed alone, a few points would leave a bump. P: where the vertices are."""
        if not len(self.a) or not H.any(): return H
        d = fall * np.linalg.norm(P[self.a] - P[self.b], axis=1)
        for _ in range(rounds):
            m = H.copy(); np.maximum.at(m, self.a, H[self.b] - d); np.maximum.at(m, self.b, H[self.a] - d); done = np.abs(m - H).max() < 1e-6; H = m
            if done: break
        return H


class Surface:
    """Skin or layer: dense points (vertices, midpoints, centres) with normals, for fast signed distances."""
    def __init__(self, P, T, group=None, h=.03):
        w = weld_vertices(P); N = normals_of(P, T, w); a, b, c = T.T; self.triangles = P[T]
        bar = [(a, b, c, (1, 0, 0)), (b, c, a, (1, 0, 0)), (c, a, b, (1, 0, 0)), (a, b, c, (.5, .5, 0)), (b, c, a, (.5, .5, 0)), (c, a, b, (.5, .5, 0)), (a, b, c, (1 / 3,) * 3)]
        self.I = np.concatenate([np.stack([x, y, z], 1) for x, y, z, _ in bar]); self.B = np.concatenate([np.tile(k, (len(T), 1)) for *_, k in bar])
        _, u = np.unique(np.round(np.einsum('nk,nkc->nc', self.B, P[self.I]) / 2e-5).astype(np.int64), axis=0, return_index=True); self.I, self.B = self.I[u], self.B[u]
        self.P = self.mix(P); self.N = unit(self.mix(N)); self.G = None if group is None else self.mix(group); self.h = h; self.g = Grid(self.P, h); self.fine = Grid(self.P, min(h, .014))

    def mix(self, V): return np.einsum('nk,nkc->nc', self.B, V[self.I])

    def signed_distance(self, Q, allow=None, fine=False):
        """(signed gap along the normal, distance, index)."""
        i, d = (self.fine if fine else self.g).closest(Q, allow); j = np.maximum(i, 0); e = ((Q - self.P[j]) * self.N[j]).sum(1); e[i < 0] = np.inf
        return e, d, i


def scatter(Q, step):
    """Points spread over triangles (n, 3, 3), no further apart than step."""
    size = np.ceil(np.linalg.norm(Q - np.roll(Q, 1, 1), axis=2).max(1) / step).astype(int).clip(1, 60); r = []
    for k in np.unique(size): B = np.array([(a, b, k - a - b) for a in range(k + 1) for b in range(k + 1 - a)]) / k; r.append(np.einsum('sk,nkc->nsc', B, Q[size == k]).reshape(-1, 3))
    return np.concatenate(r).astype(np.float32)


def seen_from_outside(p, n, screens, views=60, pixel=.0025):
    """Points p (normals n) that distant viewers can see from at least two sides: a real opening is never visible from a single one. screens: [(triangles, how far in front of p they must be)]."""
    thin = lambda x: x[np.unique(np.floor(x / (.5 * pixel)).astype(np.int64) @ [1, 1 << 20, 1 << 40], return_index=True)[1]]; pts = [(thin(scatter(Q, .7 * pixel)), gap) for Q, gap in screens]; seen = np.zeros(len(p), int); i = np.arange(views) + .5; z = 1 - 2 * i / views; a = np.pi * (1 + 5 ** .5) * i; D = np.c_[np.sqrt(1 - z * z) * np.cos(a), z, np.sqrt(1 - z * z) * np.sin(a)]
    lo = np.min([q.min(0) for q, _ in pts] + [p.min(0)], 0); c = (lo + np.max([q.max(0) for q, _ in pts] + [p.max(0)], 0)) / 2; R = np.linalg.norm(c - lo) + 2 * pixel; w = int(2 * R / pixel) + 3
    for d in D:
        k = np.flatnonzero((seen < 2) & (n @ d > .15))
        if not len(k): continue
        u = unit(np.cross(d, [0, 1, 0] if abs(d[1]) < .9 else [1, 0, 0])); v = np.cross(d, u); M = np.stack([u, v], 1); at = lambda x: (lambda g: g[:, 0] * w + g[:, 1])(((x - c) @ M + R) / pixel // 1).astype(np.int64); hidden = np.zeros(len(k), bool); q = at(p[k]); depth = p[k] @ d
        for x, gap in pts: z = np.full(w * w, -np.inf); np.maximum.at(z, at(x), x @ d); hidden |= z[q] > depth + gap
        seen[k[~hidden]] += 1
    return seen > 1
