"""Overlapping layers on Lalafell outfits. Positions are in metres."""
import numpy as np
from . import geo, tools


def labels(part):
    return part.fabric.lab[part.fabric.w]


def change(outfit, shape, points, op):
    """Tools of this program, then those of every program."""
    return restore(outfit, points, op) if op.get('tool') == 'layer_fit' else tools.apply_edit(outfit, shape, points, op)


def current(op):
    """An edit saved by the first trials of beta 12, as it is written now."""
    op = dict(op)
    if 'shape' in op: op['only'] = {'chest': [op.pop('shape')]}
    if 'offset' in op: op['amount'] = op.pop('offset')
    return op


def restore(outfit, points, op):
    """Give overlapping panels the same smooth displacement from their original
    positions. Keep the selected outer panel and small details slightly ahead."""
    panel = outfit.component(op['ids'][0])
    groups = labels(panel)
    selected = groups[op['vertex']]
    # The largest top mesh supplies samples even when a small trim was clicked.
    parts = [p for p in outfit.part_list if p.place == 'top']
    main = max(parts, key=lambda p: len(p.Y))
    x, y, z = main.Y.T
    mask = (y > .50) & (y < .69) & (z > .015) & (abs(x) < .112)
    base = main.Y[mask]
    if not len(base):
        return points
    motion = points[main.id][mask] - base
    stride = max(1, (len(base) + 4095) // 4096)
    base, motion = base[::stride], motion[::stride]
    result = dict(points)
    for part in parts:
        a, b, c = (part.Y * 1000).T
        w = (np.clip((c-10)/34, 0, 1) * np.clip((b-538)/23, 0, 1)
             * np.clip((672-b)/40, 0, 1) * np.clip((133-abs(a))/42, 0, 1))
        w = w*w*(3-2*w)
        active = np.flatnonzero(w > .001)
        if not len(active):
            continue
        out = points[part.id].copy()
        lab = labels(part)
        # Small detached fasteners should follow the outer layer.
        small = np.bincount(lab)[lab] < 180
        outer = small | (lab == selected if part is panel else part is not main)
        for start in range(0, len(active), 256):
            k = active[start:start+256]
            logw = -geo.d2(part.Y[k], base) / .031**2 + motion[:, 2] / .009
            weights = np.exp(logw - logw.max(1, keepdims=True))
            shift = weights @ motion / weights.sum(1)[:, None]
            shift[:, 2] += (op['clearance']/1000 * np.exp(-((b[k]-582)/46)**4)
                            * np.clip((c[k]-20)/38, 0, 1) + .002*outer[k])
            out[k] += (part.Y[k] + shift - out[k])*w[k, None]
        result[part.id] = out
    return result
