"""Synchronise a fitted lower garment with the standard FluxHD2 rig at export.

Coordinates are in metres in the target bind pose. Work on export copies only.
"""
import numpy as np
from . import geo

_FRONT = ('iv_inshin', 'iv_uinshin', 'iv_kuritto', 'iv_omanko', 'iv_uomanko', 'iv_domanko')
_BACK = ('iv_koumon', 'iv_ukoumon', 'iv_dkoumon', 'iv_wareme')


def fade(value):
    t = np.clip(value, 0., 1.)
    return t*t*(3 - 2*t)


def fitted(mesh):
    """Require a continuous, close strip in the fixed (non-toggle) fabric."""
    if not mesh.vc or 'j_kosi' not in mesh.bones or not len(mesh.tris):
        return False
    fixed = np.ones(len(mesh.tris), bool)
    for start, count, attrs in mesh.subs:
        if any(a.startswith('atr_dv_') for a in attrs):
            fixed[start:start+count] = False
    x, y, z = mesh.P.T
    near = (abs(x) < .014) & (y > .32) & (y < .36)
    fixed &= near[mesh.tris].all(axis=1)
    if not fixed.any():
        return False
    # Follow a connected strip, excluding skirts and separate thigh accessories.
    tris = mesh.tris[fixed]
    fabric = geo.Fabric(mesh.P, tris)
    labels = fabric.lab[fabric.w]
    ids = np.unique(tris)
    for lab in np.unique(labels[ids[(abs(z[ids]) < .01)]]):
        ix = ids[labels[ids] == lab]
        if z[ix].min() > -.036 or z[ix].max() < .032:
            continue
        mid = ix[abs(z[ix]) < .025]
        if len(mid) >= 8 and x[mid].min() < 0 < x[mid].max() and .328 < np.median(y[mid]) < .335:
            return True
    return False


def transfer(mesh, prefixes, amount):
    """Fold unsupported secondary motion into the same parent as the garment."""
    cols = [j for j, bone in enumerate(mesh.bones) if bone.startswith(prefixes)]
    if not cols or 'j_kosi' not in mesh.bones:
        return
    weights = mesh.weights()
    weights[:,mesh.bones.index('j_kosi')] += weights[:,cols].sum(1)*amount
    weights[:,cols] *= 1 - np.asarray(amount).reshape(-1, 1)
    mesh.set_weights(mesh.bones, weights)


def stabilise(clothes, skins):
    skin = next((m for m in skins if 'fluxhd_female' in m.mat and 'j_kosi' in m.bones), None)
    if skin is None or not any(b.startswith(_BACK) for b in skin.bones):
        return False
    candidates = [m for m in clothes if fitted(m)]
    # Ambiguous layered outfits need manual adjustment.
    if len(candidates) != 1:
        return False
    cloth = candidates[0]
    body = geo.Surface(skin.P, skin.tris)
    p = cloth.P
    x, y, z = p.T
    gap, dist, idx = body.signed_distance(p)
    centre = (abs(x)<.014) & (abs(z)<.025) & (abs(y-.331)<.01)
    if not centre.any() or np.median(dist[centre]) > .009:
        return False

    for m in skins:
        if 'fluxhd_female' in m.mat or 'fluxhd_fpl' in m.mat:
            transfer(m, _FRONT, 1.)

    # Smooth on welded vertices to keep trim and UV seams together.
    fabric = geo.Fabric(p, cloth.tris)
    front = np.clip((.05-abs(x))/.018,0,1)*np.clip((.395-y)/.02,0,1)*np.clip((z+.008)/.018,0,1)
    margin = front*np.clip(.0026-gap,0,.002)*np.clip((.01-dist)/.005,0,1)
    shift = body.N[np.maximum(idx,0)]*margin[:,None]
    cloth.set(0, p + fabric.smooth_out(fabric.average(shift),4)[fabric.w])

    # Match weights locally before adding clearance, while the fabric is close.
    p = cloth.P
    surface = geo.Surface(p, cloth.tris)
    u,v,w = skin.P.T
    nearest, distance = surface.g.closest(skin.P)
    blend = fade((.046-abs(u))/.024)*fade((.408-v)/.03)*fade((-w-.005)/.022)*fade((.018-distance)/.012)
    target = surface.mix(cloth.weights(skin.bones))[np.maximum(nearest,0)]
    blend[(nearest < 0) | (target.sum(1) < .999)] = 0
    weights = skin.weights()
    skin.set_weights(skin.bones, weights + blend[:,None]*(target-weights))
    transfer(skin, _BACK, fade((.04-abs(u))/.018)*fade((.398-v)/.033)*fade((.003-w)/.016))

    x,y,z = p.T
    gap, distance, _ = body.signed_distance(p)
    back = fade((.05-abs(x))/.03)*fade((.406-y)/.026)*fade((-z-.008)/.023)
    direction = geo.unit(np.stack([x*0, -.24-fade((.354-y)/.025), -np.ones_like(x)],1))
    shift = direction*(back*np.clip(.004-gap,0,.0038)*fade((.018-distance)/.008))[:,None]
    fabric = geo.Fabric(p,cloth.tris)
    delta = fabric.smooth_out(fabric.average(shift),5)[fabric.w]
    delta[z>=0] = 0
    cloth.set(0,p+delta)
    # The underside needs its own clearance even when the surface normals oppose.
    p = cloth.P.copy()
    x,y,z = p.T
    p[:,1] -= .003*fade((y-.305)/.015)*fade((.028-abs(x))/.017)*fade((.359-y)/.019)*fade((z+.066)/.031)*fade((.019-z)/.026)
    cloth.set(0,p)
    return True
