import unittest
import numpy as np
from lalaweave import fit_lower, mdl


def strip(body=False, height=.331):
    p = np.array([(x, height, z) for z in np.linspace(-.06,.06,25)
                  for x in (-.006,0,.006)])
    tris = [(i,j,k) for a in range(len(p)-3) if a%3 != 2
            for i,j,k in [(a,a+1,a+3),(a+1,a+4,a+3)]]
    return mdl.new_mesh('fluxhd_female' if body else 'cloth',p,tris,p[:,[0,2]],
                        ['j_kosi','iv_wareme_l'] if body else ['j_kosi'],
                        np.tile([.5,.5] if body else [1.],(len(p),1)))


class FitLower(unittest.TestCase):
    def test_fitted_export(self):
        cloth,skin=strip(),strip(True,.332)
        original=cloth.P.copy()
        self.assertTrue(fit_lower.stabilise([cloth],[skin]))
        self.assertTrue(np.allclose(skin.weights().sum(1),1))
        self.assertTrue(np.all(skin.weights(['j_kosi'])[skin.P[:,2]<-.02]>.99))
        self.assertGreater((original-cloth.P)[:,1].max(),.002)
        self.assertTrue(np.isfinite(cloth.P).all())

    def test_unchanged(self):
        toggle=strip()
        toggle.subs=[(0,len(toggle.tris),['atr_dv_a'])]
        for clothes in ([strip(height=.30)], [toggle], [strip(),strip()], []):
            skin=strip(True,.332)
            before=mdl.write([*clothes,skin])
            self.assertFalse(fit_lower.stabilise(clothes,[skin]))
            self.assertEqual(before,mdl.write([*clothes,skin]))
