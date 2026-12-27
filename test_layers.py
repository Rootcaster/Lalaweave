import unittest
from types import SimpleNamespace
from unittest.mock import patch
import numpy as np


class LayerTests(unittest.TestCase):
    def test_layers_go_back_outwards(self):
        """A jacket that went behind its belt comes back in front of it, in a gentle slope; the belt, and an outfit in order, do not move. Two fabrics that disagree do not push each other without end."""
        from lalaweave import geo
        from lalaweave.outfit import ORDER, Outfit
        k = 21; g = np.linspace(0, .2, k); x, y = map(np.ravel, np.meshgrid(g, g)); belt = np.stack([x, y, 0 * x], 1); c = (np.arange(k - 1)[:, None] * k + np.arange(k - 1)).ravel(); F = np.concatenate([np.stack([c, c + 1, c + k + 1], 1), np.stack([c, c + k + 1, c + k], 1)]); n = len(belt); up = np.tile([0., 0, 1], (n, 1)); Y = np.concatenate([belt, belt + [0, 0, .004]]); I = F[[np.flatnonzero((F == j).any(1))[0] for j in range(n)]]
        parts = [SimpleNamespace(id=j, T=F, N=up, fabric=geo.Fabric(belt, F), rigid=np.zeros(1, bool)) for j in 'ab']
        def outfit(ext): return SimpleNamespace(Y=Y, part_list=parts, tr=dict(a=slice(0, n), b=slice(n, 2 * n)), lab=np.repeat([0, 1], n), seams=[], both=dict(i=np.arange(n, 2 * n), I=I, B=(I == np.arange(n)[:, None]).astype(float), direction=np.ones(n), ext=ext, e=np.full(n, .004)), St_n=lambda X, co: up[:len(co['i'])], _gaps=lambda X: Outfit._gaps(o, X), T=np.concatenate([F, F + n]), _worth=lambda X, Z: Outfit._worth(o, X, Z))
        S = SimpleNamespace(N=up[:1], g=SimpleNamespace(closest=lambda X: (np.zeros(len(X), int), None))); run = lambda X, movable=np.ones(2 * n, bool): Outfit._outward(o, X, S, movable, np.ones(2 * n)); near = np.linalg.norm(belt[:, :2] - .1, axis=1); bad = Y.copy(); bad[n:, 2] = np.where(near < .025, -.002, .004)
        with patch('lalaweave.outfit.other_face', lambda p: np.arange(p.fabric.n)), patch('lalaweave.outfit.as_one_block', lambda p, v: v):
            o = outfit(np.ones(n, bool)); self.assertIs(run(Y), Y); Z = run(bad); self.assertTrue((Z[n:, 2] > 0).all()); self.assertTrue((Z >= bad).all()); self.assertTrue(np.array_equal(Z[:n], belt)); push = (Z - bad)[n:, 2]; self.assertLess(np.abs(push[F] - push[np.roll(F, 1, 1)]).max(), .0016); self.assertLess(push[near > .08].max(), 1e-4)
            self.assertTrue(np.array_equal(run(bad, np.zeros(2 * n, bool)), bad)); o = outfit(np.arange(n) % 2 == 0); self.assertLessEqual((run(bad) - bad).max(), ORDER[1] + 1e-9)

    def test_same_jacket_on_two_pieces(self):
        """A jacket carried twice, on the top and on the wrists: the copies are never compared, the shirt is compared with both."""
        from lalaweave.outfit import _never_together
        part = lambda place, n: SimpleNamespace(place=place, Y=np.zeros((n, 3)), T=np.arange(n)[:, None].repeat(3, 1)); r = _never_together([part('top', 5), part('top', 9), part('top', 3), part('wrs', 9), part('wrs', 3)])       # shirt, jacket, zip, jacket, zip
        self.assertEqual(r.astype(int).tolist(), [[0, 0, 0, 0, 0], [0, 0, 0, 1, 1], [0, 0, 0, 1, 1], [0, 1, 1, 0, 0], [0, 1, 1, 0, 0]]); self.assertFalse(_never_together([part('top', 5), part('top', 5), part('dwn', 7)]).any())

    def test_a_push_leaves_no_bump(self):
        """The fabric around a push follows it in a slope, including points that already had a small push of their own."""
        from lalaweave.geo import Fabric
        g = np.linspace(0, .2, 21); x, y = map(np.ravel, np.meshgrid(g, g)); P = np.stack([x, y, 0 * x], 1); c = (np.arange(20)[:, None] * 21 + np.arange(20)).ravel(); f = Fabric(P, np.concatenate([np.stack([c, c + 1, c + 22], 1), np.stack([c, c + 22, c + 21], 1)]))
        Q = f.average(P); d = np.linalg.norm(Q[:, :2] - .1, axis=1); H = np.where(d < .005, .004, np.where(d < .012, .0005, 0)); h = f.slope(H, Q)
        self.assertTrue((h >= H).all()); self.assertEqual(h.max(), .004); self.assertLess(np.abs(h[f.a] - h[f.b]).max(), .0018); self.assertLess(h[d > .06].max(), 1e-4)

    def sheets(self, *l):
        """Outfit made of flat square pieces: (place, height, size, points per side)."""
        from lalaweave import geo
        from lalaweave.outfit import Outfit, Part
        o = Outfit.__new__(Outfit); o.part_list = []
        for i, (place, z, size, k) in enumerate(l):
            g = np.linspace(-size / 2, size / 2, k); x, y = map(np.ravel, np.meshgrid(g, g)); c = (np.arange(k - 1)[:, None] * k + np.arange(k - 1)).ravel(); p = Part.__new__(Part); p.id, p.place, p.Y, p.T = f'{place}:{i}', place, np.stack([x, y, 0 * x + z], 1), np.concatenate([np.stack([c, c + 1, c + k + 1], 1), np.stack([c, c + k + 1, c + k], 1)]); p.fabric = geo.Fabric(p.Y, p.T); p.N = geo.normals_of(p.Y, p.T, p.fabric.w); p.G = np.eye(7)[np.zeros(len(p.Y), int)]; p.rigid = np.zeros(1, bool); o.part_list.append(p)
        o.Y = np.concatenate([p.Y for p in o.part_list]); n = np.cumsum([0] + [len(p.Y) for p in o.part_list]); o.tr = {p.id: slice(a, b) for p, a, b in zip(o.part_list, n, n[1:])}; body = o.part_list[0].Y * [2, 2, 0]; o.Ssrc = geo.Surface(body, o.part_list[0].T, None); o.d = o.Y[:, 2].copy(); o._order_layers(); return o

    def test_jacket_on_the_earrings(self):
        """Some mods put a jacket on the earrings: it is a layer like any other. A ring is not."""
        self.assertGreater(len(self.sheets(('top', .002, .2, 21), ('ear', .006, .2, 19)).both['i']), 400); self.assertEqual(len(self.sheets(('top', .002, .2, 21), ('rir', .006, .02, 5)).both['i']), 0)

    def test_pairs_agree_with_the_original(self):
        """Before anything has moved, no layer asks to be pushed, even beside large triangles."""
        o = self.sheets(('top', .002, .2, 4), ('dwn', .005, .19, 21), ('glv', .009, .18, 9)); r, _ = o._gaps(o.Y); self.assertGreater(len(r), 100); self.assertTrue((r > .5 * o.both['e']).all()); self.assertFalse(o._crossed(o.Y).any())

    def test_a_push_has_to_mend_something(self):
        """A jacket pushed away from a belt that came through it stays pushed. A push that mends nothing, or hides one fabric behind another, is undone."""
        o = self.sheets(('top', .002, .2, 21), ('dwn', .006, .2, 19)); o.seams = np.zeros(0, int); q, r = o.tr['top:0'], o.tr['dwn:1']; near = np.linalg.norm(o.Y[:, :2], axis=1) < .05; bad = o.Y.copy(); bad[r, 2] -= .006 * near[r]; good = o.Y.copy()
        self.assertTrue(np.array_equal(o._worth(bad, good), good)); self.assertTrue(np.array_equal(o._worth(good, bad), good)); more = good.copy(); more[r, 2] += .003 * near[r]; self.assertTrue(np.array_equal(o._worth(good, more), good)); self.assertTrue(np.array_equal(o._worth(good, good), good))
