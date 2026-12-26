"""Automatic check: always compares the result with the original, and describes it in plain words."""
import numpy as np
from . import geo
from .language import txt
SENTENCES = dict(skin='Skin is poking through', fold='The fabric has a bump or a flipped fold', crumpled='The fabric is crumpled', layer='One garment clips through another', ground='The hem goes below the feet')

FABRIC = 1.       # m²: beyond that, a garment is made of many layers (fur), and even a large hole would be a small share of it


class Problem:
    """Kind, part, measured amount, per-vertex mark, sure (can be fixed automatically) or only worth showing."""
    def __init__(self, problem_kind, component, amount, mark, X, sure=True, other=None):
        self.problem_kind, self.component, self.amount, self.mark, self.sure, self.other = problem_kind, component, float(amount), mark, sure, other; i = np.flatnonzero(mark > .5); P = X[i]; c = np.median(P, 0); self.vertex = int(i[((P - c) ** 2).sum(1).argmin()]); self.point = X[self.vertex]
        self.reach = float(np.clip(np.percentile(np.linalg.norm(P - self.point, axis=1), 70), .025, .08))
    def sentence(self, part_names): return txt('{problem}: {component} and {other}' if self.other else '{problem}: {component}', problem=txt(SENTENCES[self.problem_kind]), component=part_names[self.component], other=part_names.get(self.other))


def bump(p, q, top_limit=.80):
    """Largest deviation of the width ratio (result/original) from a smooth curve, in %."""
    y = p[:, 1]; m = y < top_limit
    if m.sum() < 200 or np.ptp(y[m]) < .25: return 0.
    b = np.linspace(y[m].min() + .01, top_limit, 16); r = []
    for lo, hi in zip(b[:-1], b[1:]):
        k = (y >= lo) & (y < hi)
        if k.sum() < 8: return 0.
        r.append(np.abs(q[k, 0]).max() / max(np.abs(p[k, 0]).max(), 1e-6))
    r = np.array(r); x = np.arange(len(r)); return 100 * float(np.abs(r - np.polyval(np.polyfit(x, r, 2), x)).max() / r.mean())


def _face_normals(P, T): return geo.unit(np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]))


def analyse(T, shape_name, X, only=None):
    """List of problems, worst first, and an overall score (0 = nothing to report)."""
    c, S = T.target(shape_name); r = []; score = 0.; Q = np.concatenate([X[p.id] for p in T.part_list]); ps = [p for p in T.part_list if only is None or p.id in only]
    for p in ps:
        q = T.tr[p.id]; x = X[p.id]; e, d, j = S.signed_distance(x, lambda a, b: (p.G[a] * S.G[b]).sum(1) > .15, True); inside = (j >= 0) & (e < -.0004) & (T.e[q] > -.0002); u = p.area / max(p.area.sum(), 1e-9); faces = p.T; ec, _, jc = S.signed_distance(x[faces].mean(1), lambda a, b: (p.G[faces[a, 0]] * S.G[b]).sum(1) > .15, True); bad_c = (jc >= 0) & (ec < -.0003) & (T.e[q][faces] > -.0002).all(1); inside[faces[bad_c].ravel()] = True
        v = 100 * float(p.area[bad_c].sum() / max(min(p.area.sum(), FABRIC), 1e-9)); score += v
        if v > .6 and inside.sum() > 6: r.append(Problem('skin', p.id, v, inside.astype(float), x))
        # triangles flipped compared with the expected rotation of the fabric
        n0, n1 = _face_normals(p.Y, p.T), _face_normals(x, p.T); J = T.J[shape_name][q][p.T].mean(1); ne = geo.unit(np.einsum('nji,nj->ni', np.linalg.inv(J + 1e-9 * np.eye(3)), n0)); thin = p.area > .02 * np.median(p.area); f = ((n1 * ne).sum(1) < -.1) & thin
        w = np.zeros(len(x)); w[p.T[f].ravel()] = 1; bo = bump(p.Y, x); v = 100 * float(u[f].sum()); score += 2 * v + max(bo - 8, 0)
        if v > .8 and f.sum() > 12 or (bo > 11 and v > .15 and f.sum() > 12): r.append(Problem('fold', p.id, max(v, bo / 4), w, x))
        t = p.fabric; N0, N1 = geo.normals_of(p.Y, p.T, t.w)[t.rep], geo.normals_of(x, p.T, t.w)[t.rep]; fold = lambda N: np.minimum(np.linalg.norm(N[t.a] - N[t.b], axis=1), np.linalg.norm(N[t.a] + N[t.b], axis=1)); g = fold(N1) - fold(N0)
        h = (np.bincount(t.a, g, t.n) + np.bincount(t.b, g, t.n)) / np.maximum(t.deg, 1); k = (h > .32) & ~p.rigid[t.lab]; v = 100 * float(k.mean()); score += .5 * v
        if v > 1.5 and k.sum() > 25: r.append(Problem('crumpled', p.id, v, k[t.w].astype(float), x, False))
        footer = x[:, 1] < min(-.004, p.Y[:, 1].min() * .55 - .004); v = 100 * footer.mean(); score += v * (p.place != 'sho')
        if p.place != 'sho' and footer.sum() > 6: r.append(Problem('ground', p.id, max(v, 1), footer.astype(float), x))
    bad, co = crossings(T, Q)
    for a, p in enumerate(T.part_list):
        for b, o in enumerate(T.part_list):
            m = (T.pid[co['i']] == a) & (co['pj'] == b)
            if a == b or m.sum() < 30 or (only and p.id not in only and o.id not in only): continue
            n = bad & m; v = 100 * n.sum() / m.sum(); score += .02 * n.sum() ** .8
            if (n.sum() > 25 and v > 4 or n.sum() > 70) and not any(z.problem_kind == 'layer' and {z.component, z.other} == {p.id, o.id} for z in r):
                w = np.zeros(len(p.Y)); w[co['i'][n] - T.tr[p.id].start] = 1; r.append(Problem('layer', p.id, v / 4, w, X[p.id], False, o.id))
    r.sort(key=lambda z: (-z.sure, -z.amount)); return r, score


def crossings(T, Q):
    """Points that ended up on the other side of a neighbouring layer compared with the original."""
    co = T.co; B = np.einsum('nk,nkc->nc', co['B'], Q[co['I']]); n = geo.unit(np.cross(Q[co['I'][:, 1]] - Q[co['I'][:, 0]], Q[co['I'][:, 2]] - Q[co['I'][:, 0]])); n *= np.sign((n * T.St_n(Q)).sum(1))[:, None]
    r = ((Q[co['i']] - B) * n).sum(1) * co['direction']; return (r < -.0003) & (r > -.02) & (co['e'] > .0004), co
