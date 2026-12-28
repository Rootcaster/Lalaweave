import unittest
from types import SimpleNamespace as NS

import numpy as np

from lalaweave import geo, layers, tools, interface as ui
from lalaweave.project import Project


class LayerTests(unittest.TestCase):
    def setUp(self):
        a = np.array([[0., .58, .07], [.01, .58, .07], [0., .59, .07]])
        x = np.vstack([a, a + [0, 0, .005]])
        t = np.array([[0, 1, 2], [3, 4, 5]])
        self.part = NS(id='top:0', place='top', Y=x, T=t, fabric=geo.Fabric(x, t))
        s = self.s = Project.__new__(Project)
        s.T = NS(part_list=[self.part], component=lambda i: self.part,
                 follows_chest=lambda i: i.startswith('top:'))
        s.pack = NS(is_oto=True)
        s.shape_list = ('Middy', 'Shini')
        s.part_names = {'top:0': 'Test'}
        s.base = {f: {'top:0': x.copy(), 'sho:0': x.copy()} for f in s.shape_list}
        s.cache, s.exam, s.pos, s.edits = {}, {}, 0, []

    def test_first_trials(self):
        """Edits saved by the first trials of beta 12 give the same result."""
        op = layers.current(dict(tool='layer_move', ids=['top:0'], shape='Shini', vertex=4, offset=[0, 0, 2]))
        self.assertEqual(op, dict(tool='layer_move', ids=['top:0'], vertex=4, amount=[0, 0, 2], only=dict(chest=['Shini'])))
        self.s.add_edit(op)
        x = self.part.Y
        np.testing.assert_array_equal(self.s.state('Middy')['top:0'], x)
        np.testing.assert_allclose(self.s.state('Shini')['top:0'][3:], x[3:] + [0, 0, .002])
        fit = layers.current(dict(tool='layer_fit', ids=['top:0'], shape='Shini', vertex=4, clearance=15.))
        self.assertIn('Shini', tools.describe(fit, {}))

    def test_layer_panel(self):
        app = ui.QApplication.instance() or ui.application()
        w = ui.MainWindow()
        w.thumbnail = lambda *args: ui.QPixmap()
        w.draw = w.refresh = lambda: None
        w.p = self.s
        w.c_shape.blockSignals(True)
        w.c_shape.addItems(self.s.shape_list)
        w.c_shape.setCurrentText('Shini')
        w.X = self.s.state('Shini')
        w.choose_part(self.part.id)
        w.on_click(self.part.id, 4, self.part.Y[4])
        w.pick_tool('layer_fit')
        scope = next(c for c in w.advanced.findChildren(ui.QCheckBox) if 'Shini' in c.text() and c.parent())
        scope.click()
        actions = w.tool_actions.itemAt(0).layout()
        w.run_job = lambda fn, done: done(fn(None))
        actions.itemAt(0).widget().click()
        self.assertGreater(w.tmp['top:0'][4, 2], self.part.Y[4, 2])
        actions.itemAt(1).widget().click()
        self.assertEqual(self.s.edits[0]['only'], dict(chest=['Shini']))
        np.testing.assert_array_equal(self.s.state('Middy')['top:0'], self.part.Y)
        w.p = None
        w.close()
