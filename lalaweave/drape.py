"""Fit a coarse virtual cloth patch, keeping the original UV and skin indices."""
import os
import numpy as np
import functools
from . import geo, mdl
from .config import DATA


def basis(uv):
    x, y = uv.T
    return np.column_stack((np.ones_like(x), x, y, x*x, x*y, y*y))


def drape(X, part, skin, near, margin):
    changed = np.zeros(len(X), bool)
    if os.getenv("LALAWEAVE_LISSE") == "0":
        return changed
    if part.place != 'top' or part._guess_name() not in ('Top', 'Jacket', 'Dress', 'Bra', 'Corset'):
        return changed
    f = part.fabric
    P = X[f.rep]
    labels = f.lab
    for side in ('l', 'r'):
        bone = 'iv_c_mune_' + side
        if bone not in skin['bone_names']:
            continue
        w = skin['W'][:, skin['bone_names'].index(bone)]
        if w.max() < .1:
            continue
        body = skin['P'][w > .1]
        center = body[body[:, 2].argmax()]
        # Scale local coordinates so the least squares fit stays well conditioned.
        uv = (P[:, :2] - center[:2]) / .022
        r = np.linalg.norm(uv, axis=1)
        local = (r < 1.25) & (abs(P[:, 2] - center[2]) < .021) & near[f.rep]
        for label in np.unique(labels[local & (r < .65)]):
            if part.rigid[label]:
                continue
            panel = local & (labels == label)
            ring = panel & (r > .48)
            # Do not extrapolate across a neckline or an open panel.
            if ring.sum() < 12:
                continue
            angle = np.arctan2(*uv[ring].T)
            if len(np.unique(np.floor(angle * 4 / np.pi))) < 7:
                continue
            A = basis(uv[ring])
            if np.linalg.cond(A) > 40:
                continue
            coef = np.linalg.lstsq(A, P[ring, 2], rcond=None)[0]
            if np.mean(abs(A @ coef - P[ring, 2])) > .0015:
                continue
            # Lift the whole patch over local skin relief, not just one vertex.
            B = (body[:, :2] - center[:2]) / .022
            core = np.linalg.norm(B, axis=1) < .55
            lift = np.clip(np.max(body[core, 2] - basis(B[core]) @ coef) + .0014*margin, 0, .004)
            idx = panel & (r < 1.)
            t = np.clip((1 - r[idx]) / .55, 0, 1)
            dz = np.zeros(f.n)
            dz[idx] = t*t*(3 - 2*t) * np.clip(basis(uv[idx]) @ coef + lift - P[idx, 2], -.003, .004)
            X[:, 2] += dz[f.w]
            changed |= idx[f.w]
    return changed


@functools.lru_cache(8)
def smooth(shape_name): return Smooth(shape_name)


class Smooth:
    """Local frames and fitted reference curves."""
    INNER, OUTER = .020, .034

    def __init__(self, shape_name):
        if shape_name == 'Otopop':  # FluxHD2-specific relief landmarks
            self.sides = []
            return
        ms = mdl.read((DATA / 'target' / f'top_{shape_name}.mdl').read_bytes())[0]; skin = [m for m in ms if 'fluxhd_female' in m.mat]; self.sides = []
        if not skin: return
        P = np.concatenate([m.P for m in skin]); T = np.concatenate([m.tris + k for m, k in zip(skin, np.cumsum([0] + [len(m.P) for m in skin]))]); t = geo.Fabric(P, T); N = geo.normals_of(P, T, t.w); Q = t.average(P); front = (Q[:, 2] > .04) & (np.abs(Q[:, 0]) > .02) & (Q[:, 1] > .52) & (Q[:, 1] < .66)
        for side in (Q[:, 0] > 0, Q[:, 0] < 0):       # the tip is where the skin has the finest mesh
            q = Q[front & side]
            if len(q) < 30: continue
            D = np.linalg.norm(q[:, None] - q[None], axis=2) < .007; c = q[D[D.sum(1).argmax()]].mean(0); d = np.linalg.norm(P - c, axis=1); near = d < self.OUTER; n = geo.unit(N[near].mean(0)); u = geo.unit(np.cross([0, 1, 0], n)); R = np.stack([u, np.cross(n, u), n], 1); q = (P[near] - c) @ R; r = np.hypot(q[:, 0], q[:, 1]); ring = (r > .75 * self.INNER) & ((N[near] @ n) > .3)
            if ring.sum() < 12: continue
            self.sides.append((c, R, np.linalg.lstsq(self._terms(q[ring]), q[ring, 2], rcond=None)[0]))

    @staticmethod
    def _terms(q): x, y = q[:, 0] / .03, q[:, 1] / .03; return np.stack([np.ones(len(q)), x, y, x * x, x * y, y * y], 1)


def finish(X, part, shape, skin, margin):
    """Bridge the relief after collision corrections, along the local surface normal."""
    if os.getenv('LALAWEAVE_LISSE') == '0' or part.place != 'top' or part._guess_name() not in ('Top','Jacket','Dress','Bra','Corset'):
        return
    f = part.fabric
    for c, R, k in smooth(shape).sides:
        body = (skin - c) @ R
        core = body[np.linalg.norm(body, axis=1) < .012]
        if not len(core):
            continue
        peak = np.max(core[:,2] - Smooth._terms(core) @ k)
        q = (X[f.rep] - c) @ R
        r = np.linalg.norm(q[:,:2],axis=1)
        h = q[:,2] - Smooth._terms(q) @ k
        local = (r < .032) & (h > -.004) & (h < .016) & (q[:,2] > -.022)
        for lab in np.unique(f.lab[local & (r < .012)]):
            if part.rigid[lab]:
                continue
            panel = local & (f.lab == lab)
            ring = panel & (r > .016) & (r < .028)
            angles = np.arctan2(q[ring,1], q[ring,0])
            if ring.sum() < 10 or len(np.unique(np.floor(angles*4/np.pi))) < 7:
                continue
            base = np.median(h[ring])
            height = max(base, peak + .0019*margin)
            # Broad rounded cap, with a smooth handoff to the unmodified panel.
            target = height - (height-base)*.45*(r/.026)**2
            t = np.clip((.032-r)/.018,0,1)
            dz = np.where(panel, t*t*(3-2*t)*np.clip(target-h,-.002,.008),0)
            X += dz[f.w,None]*R[:,2]
