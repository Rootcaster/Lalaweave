import unittest
from unittest.mock import patch
import numpy as np
from lalaweave import geo


class Nearest(unittest.TestCase):
    def test_dense_fabric_is_shared_out(self):
        """Few pairs at once on a very dense fabric, and the same points found."""
        r = np.random.default_rng(3); P = np.r_[r.normal(0, .01, (4000, 3)), r.uniform(-.2, .2, (500, 3))]; Q = np.r_[r.normal(0, .02, (2000, 3)), r.uniform(-.3, .3, (300, 3))]; allow = lambda i, j: (i + j) % 3 > 0
        whole = geo.Grid(P, .05).closest(Q, allow); most = []; pairs = geo.Grid.pairs
        def counted(self, q): i, j = pairs(self, q); most.append((len(i), len(q))); return i, j
        with patch.object(geo, 'PAIRS', 50_000), patch.object(geo.Grid, 'pairs', counted): shared = geo.Grid(P, .05).closest(Q, allow)
        for a, b in zip(whole, shared): np.testing.assert_array_equal(a, b)
        self.assertLess(max(n for n, q in most if q > 1), 60_000)
        g = geo.Grid(P, .05)
        for n in (0, 1, 1500, 1501): s = g._shares(Q[:n]); self.assertEqual([i for k in s for i in range(k.start, k.stop)], list(range(n)))


if __name__ == '__main__': unittest.main()
