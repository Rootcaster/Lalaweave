import unittest
from types import SimpleNamespace
import numpy as np
from lalaweave.drape import drape


class DrapeTest(unittest.TestCase):
    def setUp(self):
        grid = np.linspace(-.03, .03, 25)
        x, y = np.array(np.meshgrid(grid, grid)).reshape(2, -1)
        self.X = np.column_stack((x, y, .1 + .002*np.exp(-(x*x+y*y)/.00001)))
        n = len(x)
        f = SimpleNamespace(rep=np.arange(n), w=np.arange(n), n=n, lab=np.zeros(n,int))
        self.part = SimpleNamespace(place='top', fabric=f, rigid=[False], _guess_name=lambda:'Top')
        self.skin = dict(P=np.array([[0.,0.,.098]]), W=np.ones((1,1)), bone_names=['iv_c_mune_l'])

    def test_patch(self):
        before = self.X.copy()
        mask = drape(self.X, self.part, self.skin, np.ones(len(before),bool), 1.)
        np.testing.assert_array_equal(self.X[~mask], before[~mask])
        np.testing.assert_array_equal(self.X[:,:2], before[:,:2])
        self.assertAlmostEqual(self.X[len(before)//2,2], .1, places=5)

    def test_skip(self):
        for place, rigid in [('top',True), ('dwn',False)]:
            self.part.place, self.part.rigid = place, [rigid]
            self.assertFalse(drape(self.X,self.part,self.skin,np.ones(len(self.X),bool),1.).any())

    def test_finish_bridges_relief_after_collisions(self):
        from unittest.mock import patch
        from lalaweave.drape import finish
        side = (np.array([0., 0., .098]), np.eye(3), np.zeros(6))
        skin = np.array([[0., 0., .102]])
        old = self.X.copy()
        with patch('lalaweave.drape.smooth', return_value=SimpleNamespace(sides=[side])):
            finish(self.X, self.part, 'test', skin, 1.)
        self.assertGreater(self.X[len(old)//2, 2], .103)
        np.testing.assert_array_equal(self.X[0], old[0])
        np.testing.assert_array_equal(self.X[:, :2], old[:, :2])
        np.testing.assert_array_equal(skin, [[0., 0., .102]])
