import json
import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch
import numpy as np
from lalaweave import geo, illustrations, tools


class ManualTools(unittest.TestCase):
    def setUp(self):
        x, faces = illustrations.tube(illustrations._skirt, 24, 21)
        self.part = SimpleNamespace(id='dwn:0', T=faces, Y=x, fabric=geo.Fabric(x,faces))
        self.model = SimpleNamespace(component=lambda key:self.part, part_list=[self.part])
        p = patch.object(tools.trims, 'lay_parts', lambda T, shape, X, **k: X); p.start(); self.addCleanup(p.stop)       # no belt here

    def run_tool(self, name, value, local=False):
        p = self.part
        x = p.Y.copy()
        op = dict(tool=name, amount=value, ids=[p.id])
        if local:
            op.update(centre=[p.id,250],reach=.05)
        result = tools.apply_edit(self.model,'Middy',{p.id:x},json.loads(json.dumps(op)))[p.id]
        self.assertTrue(np.array_equal(x,p.Y))
        self.assertTrue(np.isfinite(result).all())
        if local:
            far = np.linalg.norm(x-x[250],axis=1)>.061
            np.testing.assert_array_equal(x[far], result[far])
        return result

    def test_controls(self):
        for key,(lo,hi,start,unit,step) in tools.SCULPT.items():
            with self.subTest(tool=key):
                np.testing.assert_allclose(self.run_tool(key,0,key in tools.POINT_TOOLS), self.part.Y,atol=1e-12)
                for amount in (lo,hi,start):
                    self.run_tool(key,amount,True)
                self.assertGreater(np.abs(self.run_tool(key,start,key in tools.POINT_TOOLS)-self.part.Y).max(),1e-7)
        np.testing.assert_allclose(np.ptp(self.run_tool('axis_scale',[10,-20,30]),0),np.ptp(self.part.Y,0)*[1.1,.8,1.3])

    def test_top_stays_fixed(self):
        for name in ('lean','twist','train','hem','flare','cinch'):
            np.testing.assert_allclose(self.run_tool(name,10)[:25],self.part.Y[:25],atol=1e-12)

    def test_groups(self):
        self.assertCountEqual([k for g in tools.GROUPS.values() for k in g],tools.TOOLS.keys())

    @unittest.skipUnless(os.getenv('QT_QPA_PLATFORM')=='offscreen','offscreen Qt')
    def test_editor(self):
        from lalaweave import interface as ui
        app=ui.QApplication.instance() or ui.application()
        w=ui.MainWindow()
        self.assertEqual(w.mod_toggle.text(),ui.txt('Mod options'))
        self.assertEqual(w.editor_split.indexOf(w.options),0)
        self.assertEqual(w.editor_split.indexOf(w.advanced),2)
        self.assertIn(ui.txt('Workshop'),[l.text() for l in w.advanced.findChildren(ui.QLabel)])
        self.assertFalse(hasattr(w.v2,'circles'))
        self.assertFalse(hasattr(w,'guide_fix'))
        w.compare_box.click()
        self.assertTrue(w.v1.isHidden())
        w.thumbnail=lambda *args:ui.QPixmap()
        w._drawing=lambda *args:ui.QPixmap()
        w.draw=lambda:None
        w.p=SimpleNamespace(T=SimpleNamespace(part_list=[self.part]),part_names={self.part.id:'Test'},pos=0)
        w.X={self.part.id:self.part.Y}
        w.choose_part(self.part.id)
        w.search.setText(ui.txt(tools.TOOLS['twist'][0]))
        matches=[b for _,_,buttons in w.catalog for b in buttons if not b.isHidden()]
        self.assertEqual(len(matches),1)
        matches[0].click()
        w.mod_toggle.click()
        self.assertTrue(w.options.isHidden())
        w.mod_toggle.click()
        self.assertFalse(w.options.isHidden())
        self.assertEqual(w.tool,'twist')
        self.assertEqual(w.tool_actions.count(),1)
        w.pick_tool(None)
        w.search.clear()
        self.assertEqual(sum(not b.isHidden() for _,_,bs in w.catalog for b in bs),len(tools.TOOLS))
        w.list_parts()
        self.assertIsNone(w.sel)
        w.p=None
        w.close()

    @unittest.skipUnless(os.getenv('QT_QPA_PLATFORM')=='offscreen','offscreen Qt')
    def test_manual_top_selection(self):
        from lalaweave import interface as ui
        app = ui.QApplication.instance() or ui.application()
        w = ui.MainWindow()
        pack = SimpleNamespace(title='Test', notice=[], inside=[], pack_path='test.pmp',
                               internal=None, options={'top':[{'title':'A'},{'title':'B'}]},
                               suggest=lambda pl:0, garments=lambda pl:[0,0])
        w.show_choices(pack)
        self.assertFalse(hasattr(w, 'b_best'))
        self.assertEqual(w._chosen()[0], {'top':0})
        w.combos['top'].setCurrentIndex(1)
        self.assertEqual(w._chosen()[0], {'top':1})
        for box in w.c_shapes.values():
            box.setChecked(False)
        self.assertFalse(w.convert_action.isEnabled())
        next(iter(w.c_shapes.values())).setChecked(True)
        self.assertTrue(w.convert_action.isEnabled())
        w.close()
