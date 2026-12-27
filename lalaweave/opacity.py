"""Which triangles of a garment are fully opaque. In case of doubt the answer is always no: a wrong yes would leave a hole in the skin."""
import numpy as np
from . import pictures
from .textures import decode


def _blue(data):
    """Blue channel of a .tex file, or None if the format is unknown or has no such channel."""
    if data[4:8] in (b'\x20\x61\0\0', b'\x30\x62\0\0', b'\x30\x11\0\0'): return None
    a = decode(data); return None if a is None else a[..., 2]


def opaque(pack, part, shown=''):
    """One boolean per triangle of the part. shown: letters of the optional pieces that are always displayed. Every version of its material and texture must be opaque there."""
    T = part.T; no = np.zeros(len(T), bool)
    try:
        maps = pictures.opacity_maps(pack, part)
        if not maps: return no
        uv = np.concatenate([m.get(4)[:, :2] for m in part.ms])[T]; k = 5; B = np.array([(i, j, k - i - j) for i in range(k + 1) for j in range(k + 1 - i)]) / k; P = np.einsum('sk,nkc->nsc', B, uv) % 1; r = ~no
        for f in maps:
            a = _blue(f)
            if a is None: return no
            h, w = a.shape; r &= (a[np.minimum((P[..., 1] * h).astype(int), h - 1), np.minimum((P[..., 0] * w).astype(int), w - 1)] >= 250).all(1)
        i = 0
        for m in part.ms:       # pieces that can be hidden in the game
            for a, c, names in m.subs:
                if any(pictures.can_hide(n, shown) for n in names): r[i + a:i + a + c] = False       # counted in triangles
            i += len(m.tris)
        return r
    except Exception: return no
