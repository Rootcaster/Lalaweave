"""What an animation moves: the fabric and the skin of the result, with the weights of the pack."""
import numpy as np
from . import bodies, geo, mdl, project


def worn(s, shape_name, X, quick):
    """What an animation moves, read in the models of the pack: {part: (points, names of the bones, weights)}, the skin with its weights, and whether this skin is the one of the pack."""
    T = s.T; fabric = {}; skin = []
    for pl in s.choice:
        parts = {p.mat.split('/')[-1]: p for p in T.part_list if p.place == pl}; found = {}
        for m in mdl.read(project.model(s, pl, shape_name if pl in T.per_shape else s.shape_list[0]))[0]:
            if m.vc and len(m.tris): (found.setdefault(m.mat.split('/')[-1], []) if m.mat.split('/')[-1] in parts else skin).append(m)
        for k, l in found.items(): names = sorted({b for m in l for b in m.bones}); fabric[parts[k].id] = np.concatenate([m.P for m in l]), names, np.concatenate([m.weights(names) for m in l])
    r = [(m.P, m.tris, m.bones, m.weights()) for m in skin]; bare = [geo.Surface(k['P'], k['T'], None, .03) for k in T.skins.values() if k is not None]
    for pl in bodies.PLACES:
        if pl in s.choice or any((S.g.closest(T.cat.read_data(T.bodies[pl])['P'][::7])[1] < .004).mean() >= .3 for S in bare): continue       # already with a dress or trousers
        k = bodies.target_skin(shape_name, pl); r.append((k['P'], k['T'], list(k['bone_names']), k['W']))
    return fabric, r, True
