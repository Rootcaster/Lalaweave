"""Editing tools. An edit is a small dictionary: it is replayed on each chest shape and can be undone."""
import numpy as np
from . import geo, own, trims
from .language import txt
from .outfit import _procrustes, as_one_block, other_face
AREAS = own.AREAS
# key: (displayed name, when to use it)
TOOLS = {
    'axis_scale': ('Scale by axis', 'Adjust width, height and depth independently.'),
    'twist': ('Twist', 'Twist the lower part around its vertical axis while keeping the top fixed.'),
    'lean': ('Side shift', 'Move the lower edge sideways without moving the upper edge.'),
    'flare': ('Flare', 'Widen the lower part gradually. Negative values narrow it.'),
    'cinch': ('Cinch', 'Tighten the middle while preserving the top and bottom edges.'),
    'hem': ('Adjust hem', 'Raise or lower the bottom edge. Upward travel is limited to avoid folding.'),
    'train': ('Train', 'Lengthen the back while keeping the front in place. Negative values shorten it.'),
    'inflate': ('Offset surface', 'Move along the fabric normals. A negative distance pulls the fabric inward.'),
    'relax': ('Soften folds', 'Soften uneven geometry, including folds in the original fabric.'),
    'flatten': ('Flatten locally', 'Flatten a bump against the plane tangent to the selected point.'),
    'pinch': ('Pinch', 'Pull nearby vertices towards the selected point. Negative values spread them out.'),

    'move_part': ('Move', 'The part is in the wrong place. Its shape does not change.'),
    'resize_part': ('Resize', 'The whole part is too small or too large, including its height.'),
    'turn': ('Rotate', 'The part is tilted or faces the wrong way.'),
    'widen': ('Widen or tighten', 'Too tight or too loose. The height does not change.'),
    'lengthen': ('Lengthen or shorten', 'The garment is too short, or touches the ground.'),
    'push_off': ('Push off the body', 'Skin shows through the fabric.'),
    'on_top': ('Put on top', 'Two garments clip through each other.'),
    'layer_move': ('Move one layer', 'A panel clips through another one of the same part. Only the connected piece you click moves.'),
    'lay': ('Lay on the fabric', 'A belt, a strap or a braid sinks into the garment it lies on.'),
    'smooth_out': ('Smooth', 'The fabric has folds or bumps that the original does not have.'),
    'softness': ('Rebuild the shape', 'The fabric follows the body too closely, or not enough. The part is recalculated.'),
    'hang': ('Hang straight', 'A loose garment sinks in below the chest or at the back, unlike the original.'),
    'brush': ('Push or pull', 'Just one small spot is wrong. Fix it with the mouse.'),
    'smooth_brush': ('Smooth Brush', 'A bump or a fold in one place. Rub it with the mouse until it is flat.'),
    'restore_brush': ('Restore Brush', 'A correction went too far in one place. Rub it with the mouse to go back to the converted shape.'),
    'original_shape': ('Keep original shape', 'A jewel or buckle is distorted.'),
    **own.TOOLS,
    'hide_skin': ('Hide the skin below', 'Skin pokes out during movement. Not for see-through fabric.'),
}


GROUPS = {
    **own.GROUPS,
    'Transform': ('move_part','turn','resize_part','axis_scale','twist','lean'),
    'Tailoring': ('widen','lengthen','flare','cinch','hem','train','hang'),
    'Sculpt': ('brush','smooth_brush','restore_brush','inflate','relax','flatten','pinch','smooth_out'),
    'Fit and layers': ('push_off','on_top','layer_move','lay','softness','original_shape','hide_skin'),
}

# Numeric ranges, initial values and units shared by the editor and history.
SCULPT = {
    'twist': (-60,60,10,'°',1), 'lean': own.LEAN,
    'flare': (-40,60,12,'%',1), 'cinch': (-35,35,8,'%',1),
    'hem': own.HEM, 'train': own.TRAIN,
    'inflate': (-8,8,1,'mm',.1), 'relax': (0,100,30,'%',1),
    'flatten': (0,100,40,'%',1), 'pinch': (-60,60,10,'%',1),
}
POINT_TOOLS = {"flatten", "pinch"}


def sculpt(p, x, op):
    """Coordinates in metres. Positive Y goes up, positive Z faces forward."""
    tool, amount = op['tool'], op['amount']
    centre = (x.min(0) + x.max(0)) * .5
    rel = x - centre
    if tool == 'axis_scale':
        return x + rel * (np.asarray(amount) / 100)
    if tool in POINT_TOOLS:
        index = op['centre'][1]
        offset = x - x[index]
        if tool == 'pinch':
            return x - offset * (amount / 100)
        normal = geo.normals_of(x, p.T, p.fabric.w)[index]
        return x - (offset @ normal)[:,None] * normal * (amount / 100)
    f = p.fabric
    if tool == 'relax':
        positions = f.average(x)
        return x + (f.smooth_out(positions, 4) - positions)[f.w] * (amount / 100)
    if tool == 'inflate':
        normals = geo.normals_of(x, p.T, f.w)
        return x + geo.unit(f.smooth_out(f.average(normals), 2))[f.w] * (amount / 1000)
    height = np.ptp(x[:,1])
    if height < 1e-7:
        return x
    down = (x[:,1].max() - x[:,1]) / height
    ramp = down**2 * (3 - 2*down)
    result = x.copy()
    if tool == 'twist':
        theta = np.radians(amount) * ramp
        a,b = np.cos(theta),np.sin(theta)
        result[:,0] = centre[0] + a*rel[:,0] - b*rel[:,2]
        result[:,2] = centre[2] + a*rel[:,2] + b*rel[:,0]
    elif tool == 'lean':
        result[:,0] += ramp * amount / 1000
    elif tool in ('flare','cinch'):
        profile = ramp if tool == 'flare' else -np.sin(np.pi*down)**2
        result[:,[0,2]] += rel[:,[0,2]] * (profile * amount / 100)[:,None]
    elif tool == 'hem':
        edge = np.clip((down-.65)/.35,0,1)
        # Limit upward travel so that neighbouring rows do not flip.
        result[:,1] += edge**2 * (3-2*edge) * min(amount/1000, height*.22)
    elif tool == 'train':
        back = (x[:,2].max()-x[:,2])/max(np.ptp(x[:,2]),1e-7)
        result[:,1] -= ramp * back * max(amount/1000, -height*.64)
    return result


def local_weight(T, X, op, p):
    """Weight 0..1 around the clicked point; 1 everywhere if the edit targets the whole part."""
    c = op.get('centre')
    if not c: return np.ones(len(p.Y))
    d = np.linalg.norm(X[p.id] - X[c[0]][c[1]], axis=1); r = op.get('reach', .08); u = np.clip((d - .5 * r) / (.7 * r), 0, 1); return 1 - u * u * (3 - 2 * u)


def smooth_deformation(p, X, rounds):
    """Smooth the deformation, not the garment: folds drawn by the author stay."""
    f = p.fabric; Y, x = f.average(p.Y), f.average(X); c = Y.mean(0); Y = Y - c; M = np.concatenate([np.ones((f.n, 1)), Y, x, np.einsum('ni,nj->nij', Y, Y).reshape(-1, 9), np.einsum('ni,nj->nij', x, Y).reshape(-1, 9)], 1); M = f.smooth_out(M, rounds)
    my, mx = M[:, 1:4], M[:, 4:7]; C = M[:, 7:16].reshape(-1, 3, 3) - np.einsum('ni,nj->nij', my, my); B = M[:, 16:].reshape(-1, 3, 3) - np.einsum('ni,nj->nij', mx, my); t = np.maximum(np.trace(C, axis1=1, axis2=2), 1e-10)
    k = np.clip(np.trace(B, axis1=1, axis2=2) / t, .2, 1.3); l = (.08 * t + 1e-9)[:, None, None]; J = np.linalg.solve(C + l * np.eye(3), np.transpose(B + l * k[:, None, None] * np.eye(3), (0, 2, 1))).transpose(0, 2, 1)
    z = mx + np.einsum('nij,nj->ni', J, Y - my); return X + (z - x)[f.w]


def clear_skin(T, shape_name, X, ids, margin=.001, bone_weights=None, rounds=6):
    """Push nearby fabric out of the skin, with a gradual transition."""
    S = T.target(shape_name)[1]
    for id in ids:
        p = T.component(id); f = p.fabric; nearby = (T.e[T.tr[id]] < .035) & (T.e[T.tr[id]] > -.0005); x = X[id]; w = 1. if bone_weights is None else bone_weights[id]
        for t in range(rounds):
            e, d, j = S.signed_distance(x, lambda a, b: (p.G[a] * S.G[b]).sum(1) > .15); k = (j >= 0) & nearby & (e < margin) & (e > -.03); b = np.where(k, margin - np.where(k, e, 0), 0); faces = p.T[nearby[p.T].all(1)]; b, N = T.centres(x, S, lambda a, b: (p.G[faces[a, 0]] * S.G[b]).sum(1) > .15, b, S.N[np.maximum(j, 0)], faces, np.ones(len(x), bool)); b = b * w
            if not (b > 5e-5).any(): break
            v = f.smooth_out(f.average(b[:, None] * N), 14 if t < 3 else 3, .6 * (f.average(b) > 0)); x = x + as_one_block(p, v)[f.w]
        X[id] = x
    return X


def rub_weight(p, x, a, b, reach, strength, near, small=False):
    """How strongly a brush going from a to b smooths each point (0..1). near: index of the point under the mouse; what faces the other way, like the back of a sleeve, is left alone. small: buckles and beads count too, each as one block."""
    f = p.fabric; X = f.average(x); d = b - a; t = np.clip((X - a) @ d / max(d @ d, 1e-12), 0, 1); u = np.clip(np.linalg.norm(X - a - t[:, None] * d, axis=1) / reach, 0, 1); w = strength * (1 - u * u) ** 2
    if not p.double: N = geo.unit(f.average(geo.normals_of(x, p.T, f.w))); w = w * np.clip((N @ N[f.w[near]] + .2) / .4, 0, 1); w = np.maximum(w, w[other_face(p)])       # both faces of a thick fabric move together
    if small: most = np.zeros(len(p.rigid)); np.maximum.at(most, f.lab, w)
    return np.where(p.rigid[f.lab], most[f.lab] if small else 0, w)[f.w]


def rub_rounds(p, x, reach):
    """Enough rounds for the smoothing to act at the scale of the brush, whatever the size of the triangles."""
    f = p.fabric; X = f.average(x); m = np.linalg.norm(X[f.a] - X[f.b], axis=1); return int(np.clip(2 * (.3 * reach / max(np.median(m), 1e-5)) ** 2, 1, 60)) if len(m) else 0


def restore(x, home, op):
    """Back to the converted shape, home, where the Restore Brush has passed."""
    k = np.asarray(op['where_at'], int); w = np.asarray(op['weight'], float)[:, None]; y = x.copy(); y[k] = np.where(w >= 1, home[k], x[k] + w * (home[k] - x[k])); return y


def _neighbours_on_edge(f, T):
    """Edges used for smoothing. Along the border of the fabric a point only follows the border: a hem or an opening does not shrink."""
    t = np.unique(np.sort(f.w[T], 1), axis=0); e = np.sort(np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [0, 2]]]), 1); e, n = np.unique(e[e[:, 0] != e[:, 1]], axis=0, return_counts=True); b = n == 1; border = np.zeros(f.n, bool); border[e[b]] = True
    i, j = np.concatenate([e[:, 0], e[:, 1]]), np.concatenate([e[:, 1], e[:, 0]]); k = ~border[i] | np.concatenate([b, b]); return i[k], j[k]


def rub(p, x, w, rounds, fixed=(), limit=np.inf):
    """Smooth the fabric itself where w > 0, like the Smooth brush of a sculpting program. fixed: points that must not move (seams between two parts). limit: longest move of one stroke."""
    f = p.fabric; w = f.average(w); w[f.w[np.asarray(fixed, int)]] = 0
    if not hasattr(p, 'links'): p.links = _neighbours_on_edge(f, p.T)
    i, j = p.links; k = w[i] > 0; i, j = i[k], j[k]
    if not len(i): return x
    X = f.average(x); Y = X.copy(); used, i = np.unique(i, return_inverse=True); n = np.bincount(i)[:, None]; h = .5 * w[used][:, None]
    for _ in range(rounds): q = Y[j]; Y[used] += h * (np.stack([np.bincount(i, q[:, c]) for c in range(3)], 1) / n - Y[used])
    v = Y - X; v *= np.minimum(1, limit / np.maximum(np.linalg.norm(v, axis=1), 1e-12))[:, None]
    if not p.double: o = other_face(p); v = np.where((o != np.arange(f.n))[:, None], .5 * (v + v[o]), v); v[w == 0] = 0
    return x + v[f.w]


def seam_points(T, id): q = T.tr[id]; s = T.seams; return s[(s >= q.start) & (s < q.stop)] - q.start


def _axes(T, p, x):
    """Centre and local axis of each point: arm, or leg for close-fitting fabric, otherwise the middle of the body."""
    G = p.G; arms = G[:, [1, 7, 9, 10, 11, 12, 13]].sum(1), G[:, [2, 8, 14, 15, 16, 17, 18]].sum(1); fine = np.clip((.03 - T.looseness_of()[T.tr[p.id]]) / .015, 0, 1); legs = (G[:, 3] + G[:, 5]) * fine, (G[:, 4] + G[:, 6]) * fine; tor = np.maximum(1 - sum(arms) - sum(legs), 0) + 1e-6; s = tor + sum(arms) + sum(legs)
    d = np.zeros_like(x); zc = np.median(x[:, 2]) * .3; d += tor[:, None] * (x - [0, 0, zc]) * [1, 0, 1]
    for w, c in zip(legs, (1, -1)): d += w[:, None] * (x - np.array(own.LEG) * [c, 1, 1]) * [1, 0, 1]
    for w, c in zip(arms, (1, -1)): a = np.array(own.SHOULDER) * [c, 1, 1]; u = geo.unit(np.array(own.ARM) * [c, 1, 1]); v = x - a; d += w[:, None] * (v - (v @ u)[:, None] * u)
    return d / s[:, None]


def _hollows(x, on, zc, n_a=72, n_h=36):
    """How far each point lies inside a fabric stretched straight from top to bottom, all around the body."""
    y = x[:, 1]; v = x[:, [0, 2]] - [0, zc]; r = np.linalg.norm(v, axis=1); a = (np.arctan2(v[:, 0], v[:, 1]) / (2 * np.pi) % 1) * n_a; lo, hi = y[on].min(), y[on].max(); h = np.clip((y - lo) / max(hi - lo, 1e-6), 0, 1) * (n_h - 1)
    R = np.full((n_a, n_h), -1.); ia = np.round(a).astype(int) % n_a; ih = np.round(h).astype(int); np.maximum.at(R, (ia[on], ih[on]), r[on]); H = np.zeros_like(R); have = np.zeros(n_a)
    for k in range(n_a):
        i = np.flatnonzero(R[k] > 0)
        if len(i) < 4: continue
        hull = []
        for j in i:       # upper outline of this vertical slice
            while len(hull) > 1 and (R[k, hull[-1]] - R[k, hull[-2]]) * (j - hull[-2]) <= (R[k, j] - R[k, hull[-2]]) * (hull[-1] - hull[-2]): hull.pop()
            hull.append(j)
        H[k] = np.maximum(np.interp(np.arange(n_h), hull, R[k, hull]) - np.interp(np.arange(n_h), i, R[k, i]), 0); have[k] = 1
    g = np.exp(-.5 * (np.arange(-4, 5) / 1.8) ** 2); n = sum(w * np.roll(have, s) for w, s in zip(g, range(-4, 5))); H = sum(w * np.roll(H, s, 0) for w, s in zip(g, range(-4, 5))) / np.maximum(n, 1e-9)[:, None]
    a0 = np.floor(a).astype(int); fa = a - a0; h0 = np.minimum(np.floor(h).astype(int), n_h - 2); fh = h - h0; q = lambda i, j: H[i % n_a, j]
    return ((1 - fa) * (1 - fh) * q(a0, h0) + fa * (1 - fh) * q(a0 + 1, h0) + (1 - fa) * fh * q(a0, h0 + 1) + fa * fh * q(a0 + 1, h0 + 1)) * on


def hang_straight(p, x, amount):
    """Fill the hollows that the original garment does not have; those drawn by the author stay."""
    torso = 1 - np.minimum(p.G[:, [1, 2, 7, 8]].sum(1), 1); on = (torso > .5) & (x[:, 1] < own.ARMPITS)
    if on.sum() < 50: return x
    zc = float(np.median(x[on, 2])) * .3; f = p.fabric; d = np.maximum(_hollows(x, on, zc) - .7 * _hollows(p.Y, on, float(np.median(p.Y[on, 2])) * .3), 0) * amount / 100
    v = x - [0, 0, zc]; v[:, 1] = 0; return x + as_one_block(p, f.smooth_out(f.average(d[:, None] * geo.unit(v)), 12))[f.w]


def follow(T, X, before, ids):
    """Whatever rests on a part (belt, chain, buckle) moves with it; small items stay rigid."""
    Dx = np.zeros_like(T.Y)
    for i in ids: Dx[T.tr[i]] = X[i] - before[i]
    co = T.co; sel = np.isin(co['pj'], [k for k, p in enumerate(T.part_list) if p.id in ids]) & (co['e'] < .008) & co['ext']
    for k, p in enumerate(T.part_list):
        m = sel & (T.pid[co['i']] == k)
        if p.id in ids or not m.any(): continue
        f = p.fabric; i = f.w[co['i'][m] - T.tr[p.id].start]; v = np.einsum('nk,nkc->nc', co['B'][m], Dx[co['I'][m]]); c = np.bincount(i, minlength=f.n); V = np.stack([np.bincount(i, v[:, a], f.n) for a in range(3)], 1) / np.maximum(c, 1)[:, None]; t = c > 0
        n = len(p.extent); part = np.bincount(f.lab, t, n) / np.maximum(np.bincount(f.lab, minlength=n), 1); mo = np.stack([np.bincount(f.lab, V[:, a], n) for a in range(3)], 1) / np.maximum(np.bincount(f.lab, t, n), 1)[:, None]; ok = part > .15
        V = np.where(t[:, None], V, mo[f.lab]); V = f.smooth_out(V, 25, .5 * t); V = np.where((p.extent < .12)[f.lab][:, None], mo[f.lab], V); X[p.id] = X[p.id] + np.where(ok[f.lab][:, None], V, 0)[f.w]
    return X


def connected(p, vertex):
    """Points of a part joined to this one by the fabric, seams included."""
    l = p.fabric.lab[p.fabric.w]; return l == l[vertex]


def apply_edit(T, shape_name, X, op):
    """Return new positions; X is not modified."""
    o = op['tool']; ids = op.get('ids', []); before = X; X = dict(X); P = [T.component(i) for i in ids]
    if o == 'hide_skin' or o in own.TOOLS: return X       # no point moves
    if o == 'lay':
        t = trims.nearest(T, X, *op['centre']); return X if t is None else trims.lay_parts(T, shape_name, X, more=op['amount'] / 1000, only=[t])
    if o == 'layer_move': x = X[ids[0]].copy(); x[connected(P[0], op['vertex'])] += np.asarray(op['amount']) / 1000; X[ids[0]] = x; return X
    if o == 'brush':
        x = X[ids[0]].copy(); x[np.asarray(op['where_at'], int)] += np.asarray(op['vec']).reshape(-1, 3); X[ids[0]] = x; return X
    if o == 'smooth_brush':
        w = np.zeros(len(X[ids[0]])); w[np.asarray(op['where_at'], int)] = op['weight']; X[ids[0]] = rub(P[0], X[ids[0]], w, op['rounds'], seam_points(T, ids[0]), op['limit']); X = clear_skin(T, shape_name, X, ids, .0006, {ids[0]: np.minimum(3 * w, 1)}, 3)
    elif o in SCULPT or o == 'axis_scale':
        for p in P: X[p.id] = sculpt(p, before[p.id], op)
    elif o == 'softness':
        n = T.adjust(shape_name, op['amount'], op.get('margin', 1.), {p.id: X[p.id] for p in T.part_list if p.id not in ids}); [X.__setitem__(i, n[i]) for i in ids]
    elif o == 'push_off': X = clear_skin(T, shape_name, X, ids, op['amount'] / 1000, {i: local_weight(T, before, op, T.component(i)) for i in ids})
    elif o == 'on_top': X = _put_on_top(T, shape_name, X, op)
    elif o == 'original_shape':
        for p in P: q = p.extent < op.get('dimension', .2); X[p.id] = _procrustes(p.Y, X[p.id], p.fabric.lab[p.fabric.w], q, np.full(len(p.Y), _scale(p, X[p.id]) * op.get('amount', 1.)))
    elif o == 'hang':
        for p in P: X[p.id] = hang_straight(p, smooth_deformation(p, X[p.id], max(int(.5 * op['amount']), 1)), op['amount'])
        X = clear_skin(T, shape_name, X, ids, .001, rounds=3)
        for p in P:       # what was under the garment goes back under it
            for q in T.part_list:
                m = (T.pid[T.co['i']] == T.part_list.index(p)) & (T.co['pj'] == T.part_list.index(q))
                if q.id not in ids and m.sum() > 30 and T.co['ext'][m].mean() > .5: X = _put_on_top(T, shape_name, X, dict(ids=[p.id], other=q.id, amount=1.))
    elif o == 'smooth_out':
        for p in P: X[p.id] = smooth_deformation(p, X[p.id], int(op['amount']))
        X = clear_skin(T, shape_name, X, ids, .0006, rounds=3)
    else:
        A = np.concatenate([X[p.id] for p in P]); c = A.mean(0); top_limit = A[:, 1].max()
        for p in P:
            x = X[p.id]
            if o == 'move_part': X[p.id] = x + np.asarray(op['amount']) / 1000
            elif o == 'resize_part': X[p.id] = c + (x - c) * (1 + op['amount'] / 100)
            elif o == 'turn':
                a = np.radians(op['amount']); R = np.eye(3)
                for k, (i, j) in enumerate(((1, 2), (2, 0), (0, 1))): r = np.eye(3); r[i, i] = r[j, j] = np.cos(a[k]); r[i, j] = -np.sin(a[k]); r[j, i] = np.sin(a[k]); R = r @ R
                X[p.id] = c + (x - c) @ R.T
            elif o == 'widen':
                w = np.ones(len(x))
                if op.get('region') is not None: h = [z[1] for z in AREAS][::-1]; v = np.zeros(len(h)); v[len(h) - 1 - op['region']] = 1; w = np.interp(x[:, 1], h, v); w = w * w * (3 - 2 * w)
                X[p.id] = x + _axes(T, p, x) * (w * op['amount'] / 100)[:, None]
            elif o == 'lengthen':
                br = p.G[:, [1, 2, 7, 8]].sum(1).mean() > .6; k = op['amount'] / 100
                if br: a = np.array(own.SHOULDER); u = geo.unit(np.array(own.ARM, float)); sg = np.where(x[:, :1] > 0, 1, -1) * [1, 0, 0] + [0, 1, 1]; t = ((x * sg - a) @ u); t0 = t.min(); X[p.id] = x + (np.maximum(t - t0, 0) * k)[:, None] * u * sg
                else: ref = min(top_limit, own.WAIST); y = x.copy(); b = np.maximum(ref - x[:, 1], 0); y[:, 1] -= k * b * np.clip(b / own.WAIST_BLEND, 0, 1); X[p.id] = y
    for i in ids:
        if o not in ('push_off',) and op.get('centre'): X[i] = before[i] + (X[i] - before[i]) * local_weight(T, before, op, T.component(i))[:, None]
    if o in ('widen', 'lengthen', 'move_part', 'resize_part', 'turn', 'push_off', 'hang'): X = follow(T, X, before, ids)
    if o in ('smooth_out', 'smooth_brush', 'softness', 'push_off', 'widen', 'hang', 'axis_scale', *SCULPT): X = trims.lay_parts(T, shape_name, X, parts=[i for i, p in enumerate(T.part_list) if p.id in ids], before=before)       # these move the fabric, a belt must stay on it
    return X


def _scale(p, X):
    t = p.fabric; a = np.linalg.norm(p.Y[t.rep][t.a] - p.Y[t.rep][t.b], axis=1); b = np.linalg.norm(X[t.rep][t.a] - X[t.rep][t.b], axis=1); return float(np.median(b / np.maximum(a, 1e-9))) if len(a) else own.SCALE


def _put_on_top(T, shape_name, X, op):
    """Move op['ids'] in front of op['other'], only pushing away from the body."""
    S = T.target(shape_name)[1]; q = T.component(op['other']); margin = op.get('amount', 1.) / 1000
    for id in op['ids']:
        p = T.component(id); f = p.fabric; w = local_weight(T, X, op, p); x = X[id]
        U = geo.Surface(X[q.id], q.T, q.G, .02); k, _ = S.g.closest(U.P); b = np.where((k >= 0)[:, None], S.N[np.maximum(k, 0)], U.N); s = np.sign((U.N * b).sum(1)); U.N = U.N * np.where(s == 0, 1, s)[:, None]
        edge = np.zeros(len(U.P), bool)
        for t in range(7):
            e, d, j = U.signed_distance(x, lambda a, c: (p.G[a] * U.G[c]).sum(1) > .2); fi = np.where(j >= 0, e, 0); lat = np.sqrt(np.maximum(np.where(j >= 0, d, 1) ** 2 - fi ** 2, 0)); m = (j >= 0) & (e < margin) & (e > -.018) & (lat < .004); b = np.where(m, margin - fi, 0) * w
            if not (b > 5e-5).any(): break
            v = f.smooth_out(f.average(b[:, None] * U.N[np.maximum(j, 0)]), 14 if t < 3 else 4, .6 * (f.average(b) > 0)); x = x + as_one_block(p, v)[f.w]
        X[id] = x
    return X


def describe(op, part_names):
    n = own.title(op) or txt(TOOLS[op['tool']][0]); v = op.get('amount'); q = ', '.join(part_names.get(i, i) for i in op.get('ids', [])); size = f" [{' / '.join(', '.join(l) for l in op['only'].values())}]" if op.get('only') else ''
    if op['tool'] in SCULPT or op['tool'] == 'axis_scale':
        unit = '%' if op['tool'] == 'axis_scale' else SCULPT[op['tool']][3]
        values = ' / '.join(f'{value:g}' for value in v) if isinstance(v,list) else f'{v:g}'
        return txt('{tool}: {part_list}', tool=n, part_list=q) + f' ({values} {unit})' + size
    d = '' if v is None or op['tool'] in ('softness', 'original_shape', 'smooth_out') else f' ({"/".join(f"{x:g}" for x in v) if isinstance(v, (list, tuple)) else f"{v:g}"}{" %" if op['tool'] in ('resize_part', 'widen', 'lengthen', 'hang') else "°" if op['tool'] == 'turn' else " mm"})'
    return txt('{tool}: {part_list}', tool=n, part_list=q) + d + size
