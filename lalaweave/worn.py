"""What an animation moves: the fabric and the skin of the result, with the weights of the pack."""
import numpy as np
from . import bodies, fit_lower, men, project


def worn(s, shape_name, X, quick):
    """What an animation moves: {part: (points, names of the bones, weights)}, the skin, and whether this skin is the one of the pack."""
    kept = s.T.__dict__.setdefault('worn', {}); known = project._known_bones(shape_name == men.SHAPE); r = {}
    for p in s.T.part_list:       # an edit changes one part: the others are not computed again
        f = shape_name if p.place in s.T.per_shape else s.shape_list[0]; x = X[p.id]; k = kept.get((p.id, f))
        if k is None or not np.array_equal(k[0], x): k = kept[p.id, f] = x, *project._follow_body(s.T, p, f, x, known)
        r[p.id] = k
    return r, worn_skin(s, shape_name, X, quick), not quick


def worn_skin(s, shape_name, X, quick):
    """Skin of the result with its weights: [(points, triangles, names of the bones, weights)]. quick: fast preview before the hidden triangles are raycast."""
    T = s.T; r = []
    for pl in s.choice:
        f = shape_name if pl in T.per_shape else s.shape_list[0]; ms = project._new_skin(s, pl, f, X, {}, quick)
        if pl == 'dwn' and ms:
            cloth = []
            for p in T.part_list:
                if p.place == 'dwn':
                    for m, k in zip(p.ms, p.starts): c = m.copy(); c.set(0, X[p.id][k:k + m.vc]); cloth.append(c)
            fit_lower.stabilise(cloth, ms)
        r += [(m.P, m.tris, m.bones, m.weights()) for m in ms]
    for pl in bodies.PLACES:
        if pl not in s.choice and not project._carried(T, pl): k = bodies.target_skin(shape_name, pl); r.append((k['P'], k['T'], list(k['bone_names']), k['W']))
    return r
