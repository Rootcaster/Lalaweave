"""Small before/after drawings for the help, made of simple shapes (no game model)."""
import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPainter, QPixmap
from . import geo
from .renderer import Camera, RenderItem, Studio
SKIN, FABRIC, OTHER_SIDE, OR = (.88, .74, .66), (.36, .55, .78), (.80, .42, .40), (.86, .70, .30)


def tube(profile, n=48, m=60):
    """Shape of revolution: profile(t) -> (radius, height)."""
    t, a = np.meshgrid(np.linspace(0, 1, m), np.linspace(0, 2 * np.pi, n + 1), indexing='ij'); r, y = profile(t); P = np.stack([r * np.sin(a), y, r * np.cos(a) * .8], -1).reshape(-1, 3); i = np.arange((m - 1) * (n + 1)).reshape(m - 1, n + 1)[:, :-1].ravel(); w = n + 1
    return P, np.concatenate([np.stack([i, i + w, i + 1], 1), np.stack([i + 1, i + w, i + w + 1], 1)])


def _body(t): return .10 + .035 * np.exp(-((t - .72) / .2) ** 2) - .035 * np.exp(-((t - .35) / .14) ** 2), .62 - .55 * t
def _skirt(t): return .088 + .075 * t ** .7, .42 - .27 * t


def drawing(tool, w=150, h=150):
    im = QImage(2 * w + 26, h, QImage.Format_RGB32); im.fill(0xfff0ede8); q = QPainter(im); cam = Camera((0, .29, 0), .66, 18, 10); cP, cT = tube(_body)
    def viewer(P, x, shade=FABRIC, more=()):
        o = [RenderItem(A, B, geo.normals_of(A, B, geo.weld_vertices(A)), c) for A, B, c in [(cP, cT, SKIN), (*P, shade), *more]]; q.drawImage(x, 0, Studio.shared().image(o, cam, w, h))
    P, T = tube(_skirt); a = P.copy(); b = P.copy(); y = (.42 - P[:, 1]) / .27; more_a = more_b = (); cut = T; ang = np.arctan2(P[:, 0], P[:, 2]); R = np.array([1, 0, 1])
    if tool == 'axis_scale': b *= [1.28,.95,1]
    elif tool == 'twist':
        a[:,0] *= 1.3
        b[:,0] = a[:,0]*np.cos(y) - a[:,2]*np.sin(y)
        b[:,2] = a[:,0]*np.sin(y) + a[:,2]*np.cos(y)
    elif tool == 'lean': b[:,0] += .065*y
    elif tool == 'flare': b *= 1 + .32*y[:,None]**2*R
    elif tool == 'cinch': b *= 1 - .14*np.sin(np.pi*y)[:,None]**2*R
    elif tool == 'hem': b[:,1] += .045*np.clip((y-.65)/.35,0,1)
    elif tool == 'train': b[:,1] -= .11*y**2*(1-np.cos(ang))/2
    elif tool == 'inflate': b *= 1+.18*R
    elif tool == 'relax': a *= 1+.055*np.sin(14*ang)[:,None]*R
    elif tool == 'flatten': a[:,2] += .095*np.exp(-((ang-.95)**2+(y-.55)**2)/.045)
    elif tool == 'pinch':
        centre = P[np.argmin((ang-.9)**2+(y-.55)**2)]
        b -= (P-centre)*np.exp(-((ang-.9)**2+(y-.55)**2)/.16)[:,None]*.85
    elif tool == 'move_part': a[:, 1] -= .09; a[:, 0] += .05
    elif tool == 'resize_part': a = (P - [0, .42, 0]) * .8 + [0, .42, 0]; b = P * 1.
    elif tool == 'turn': c, s = np.cos(.35), np.sin(.35); a = (P - [0, .35, 0]) @ np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]]) + [0, .35, 0]
    elif tool == 'widen': a *= [.84, 1, .84]; b *= [1.12, 1, 1.12]
    elif tool == 'lengthen': a[:, 1] = .42 - y * .17; b[:, 1] = .42 - y * .33
    elif tool == 'push_off': a = P * (1 - .16 * np.exp(-((y - .35) / .25) ** 2)[:, None] * R)
    elif tool == 'on_top':
        U, V = tube(lambda t: (.093 + .02 * t, .56 - .17 * t)); a = P.copy(); u = U * [.93, 1, .93]; more_a = ((u * (1 + .09 * np.sin(5 * np.arctan2(U[:, 0], U[:, 2]))[:, None] * R), V, OTHER_SIDE),); more_b = ((U * [1.12, 1, 1.12], V, OTHER_SIDE),)
    elif tool == 'layer_move':       # a flap that had sunk into the skirt
        U, V = tube(lambda t: (.118 + .03 * t, .36 - .13 * t)); k = np.arctan2(U[:, 0], U[:, 2]); V = V[(np.abs(k[V] - .35) < .75).all(1)]; more_a = ((U * (1.0 + .05 * np.sin(4 * k + 9 * U[:, 1] / .13))[:, None] * R + U * [0, 1, 0], V, OR),); more_b = ((U * [1.05, 1, 1.05], V, OR),)
    elif tool == 'lay':
        U, V = tube(lambda t: (.124 + .008 * t, .335 - .035 * t)); u = U * (1 - .09 * (np.sin(7 * np.arctan2(U[:, 0], U[:, 2])) > .3)[:, None] * R); more_a = ((u, V, OTHER_SIDE),); more_b = ((U * [1.03, 1, 1.03], V, OTHER_SIDE),)
    elif tool == 'smooth_out': a = P * (1 + .05 * (np.sin(17 * ang) * np.sin(31 * y))[:, None] * R)
    elif tool == 'softness': a = P * (1 + .22 * np.exp(-((y - .55) / .13) ** 2)[:, None] * R)
    elif tool == 'hang': a = P * (1 - .2 * np.exp(-((y - .5) / .2) ** 2)[:, None] * R)
    elif tool == 'brush': a = P + np.exp(-((ang - .5) ** 2 / .06 + (y - .5) ** 2 / .02))[:, None] * [.05, 0, .07]
    elif tool == 'smooth_brush': a = P * (1 + .3 * (np.exp(-((ang - .3) ** 2 / .1 + (y - .5) ** 2 / .03)) * (1 + .4 * np.sin(40 * y)))[:, None] * R)
    elif tool == 'restore_brush':       # two bumps, the brush takes one of them back
        bump = lambda c, h: (.3 * np.exp(-((ang - c) ** 2 / .1 + (y - h) ** 2 / .02)))[:, None] * R; b = P * (1 + bump(-.45, .72)); a = b + P * bump(.45, .42)
    elif tool == 'original_shape':
        k = tube(lambda t: (.045 + .014 * np.cos(2 * np.pi * t), .014 * np.sin(2 * np.pi * t)), 32, 14); f = lambda s: ((k[0] @ np.array([[1, 0, 0], [0, 0, 1], [0, 1, 0]])) * s + [0, .36, .125], k[1], OR); more_a = (f([.55, 1.5, 1.]),); more_b = (f([1, 1, 1]),)
    elif tool == 'remove':       # a pouch taken off
        U, V = tube(lambda t: (.034 * np.sin(np.pi * np.clip(t, .02, .98)) ** .35, .36 - .09 * t), 24, 16); more_a = ((U + [.03, 0, .115], V, OR),)
    elif tool == 'erase': cut = T[y[T].mean(1) < .55 + .04 * np.sin(5 * ang[T].mean(1))]
    elif tool == 'hide_skin': a = P * (1 - .09 * (np.sin(4 * ang + 1) > .8)[:, None] * R)
    viewer((a, T), 0, FABRIC, more_a); viewer((b, cut), w + 26, FABRIC, more_b); f = q.font(); f.setPixelSize(22); q.setFont(f); q.setPen(Qt.darkGray); q.drawText(w, 0, 26, h, Qt.AlignCenter, '→'); q.end(); return QPixmap.fromImage(im)
