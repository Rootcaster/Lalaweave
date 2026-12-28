"""Edits limited to some sizes, and the tool that moves one connected piece."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch
import numpy as np
from lalaweave import geo, own, project, sizes, tools
LEGS = hasattr(project, 'Shape')       # has this program several sizes of legs?
Shape = getattr(project, 'Shape', lambda chest, legs=None: chest)


def part(id):
    """Two loose triangles: two pieces of the same fabric, one 5 mm in front of the other. The second one is sewn to a third triangle by two doubled points."""
    a = np.array([[0., .58, .07], [.01, .58, .07], [0., .59, .07]]); b = a + [0, 0, .005]; Y = np.vstack([a, b, [b[1], b[2], [.01, .59, .075]]]); T = np.arange(9).reshape(3, 3)
    return NS(id=id, place=id[:3], Y=Y, T=T, fabric=geo.Fabric(Y, T), double=np.zeros(9, bool), UV=np.zeros((9, 2)))


class Sizes(unittest.TestCase):
    def outfit(self, dress=False):
        """Chests S and L; legs a, b and c, where b gives the dress the same model as a. A top or a dress, trousers, and gloves that fit everyone."""
        p = project.Project.__new__(project.Project); l = [part('top:0'), part('dwn:0'), part('glv:0')]; same = dict(a='a', b='a', c='a')
        p.T = NS(part_list=l, component=lambda i: next(q for q in l if q.id == i), follows_chest=lambda i: i.startswith('top'), legs_like=dict(top=dict(a='a', b='a', c='c') if dress else same, dwn=dict(a='a', b='b', c='c'), glv=same)); p.choice = dict(top=0, dwn=0, glv=0)
        if LEGS: p.goal = dict(top=dict(S=0, L=0), dwn=dict(a=0, b=0, c=0)); p.shape_list = (p.shape(),); p._list_shapes()
        else: p.shape_list = ('S', 'L')
        p.base = {f: {q.id: q.Y.copy() for q in l} for f in p.shape_list}; p.cache, p.exam, p.looks, p._faces, p.pos, p.edits, p.part_names = {}, {}, {}, {}, 0, [], {q.id: q.id for q in l}; p.pack = NS(is_oto=False); return p
    def moved(self, p, f):
        """Parts that this size shows elsewhere than before the edits."""
        X = p.state(f); return {i for i in X if np.abs(X[i] - p.T.component(i).Y).max() > 1e-9}
    def add(self, p, id, f, only=True, **k):
        o = dict(dict(tool='layer_move', ids=[id], vertex=4, amount=[0, 0, 2.]), **k); p.add_edit(json.loads(json.dumps(dict(o, only=p.scope(id, f)) if only else o)))

    def test_connected_piece(self):
        """Only the piece clicked moves, with what is sewn to it; nothing moves by zero."""
        p = self.outfit(); f = p.shape_list[0]; Y = part('top:0').Y; self.add(p, 'top:0', f, False); X = p.state(f)['top:0']; np.testing.assert_array_equal(X[:3], Y[:3]); np.testing.assert_allclose(X[3:], Y[3:] + [0, 0, .002])
        p.undo(); np.testing.assert_array_equal(p.state(f)['top:0'], Y); p.redo(); np.testing.assert_array_equal(p.state(f)['top:0'], X)
        self.add(p, 'top:0', f, False, amount=[0, 0, 0]); np.testing.assert_array_equal(p.state(f)['top:0'], X); self.assertTrue(tools.describe(p.edits[0], {'top:0': 'Coat'}).endswith('Coat (0/0/2 mm)'))
    def test_one_chest(self):
        for only, other in ((True, set()), (False, {'top:0'})):
            p = self.outfit(); self.add(p, 'top:0', Shape('L', 'a'), only); self.assertEqual(self.moved(p, Shape('L', 'a')), {'top:0'}); self.assertEqual(self.moved(p, Shape('S', 'a')), other)
        p = self.outfit(); self.add(p, 'top:0', Shape('L', 'a')); self.assertEqual(p.edits[0]['only'], dict(chest=['L'])); self.assertTrue(tools.describe(p.edits[0], {}).endswith('[L]'))
        if LEGS: self.assertEqual(self.moved(p, Shape('L', 'c')), {'top:0'})
        self.assertEqual(p.scope('glv:0', Shape('L', 'a')), {})
    @unittest.skipUnless(LEGS, 'one size of legs')
    def test_one_size_of_legs(self):
        p = self.outfit(); self.assertEqual(p.scope('dwn:0', Shape('L', 'b')), dict(legs=['b'])); self.add(p, 'dwn:0', Shape('L', 'b'))
        self.assertEqual({(c, l) for c in 'SL' for l in 'abc' if self.moved(p, Shape(c, l))}, {('S', 'b'), ('L', 'b')})       # these trousers, whatever the chest
    @unittest.skipUnless(LEGS, 'one size of legs')
    def test_dress(self):
        """A dress has a model per pair; legs that share the same one share the edit too."""
        p = self.outfit(True); self.assertEqual(p.scope('top:0', Shape('L', 'b')), dict(chest=['L'], legs=['a', 'b'])); self.add(p, 'top:0', Shape('L', 'b'))
        self.assertEqual({(c, l) for c in 'SL' for l in 'abc' if self.moved(p, Shape(c, l))}, {('L', 'a'), ('L', 'b')}); self.assertTrue(tools.describe(p.edits[0], {}).endswith('[L / a, b]'))
        p = self.outfit(True); self.add(p, 'top:0', Shape('S', 'c')); self.assertEqual({(c, l) for c in 'SL' for l in 'abc' if self.moved(p, Shape(c, l))}, {('S', 'c')})
    def test_shared_parts_stay(self):
        """A tool may also push the neighbours: an edit made for one chest never changes what every chest shares, even on the first size."""
        with patch.object(tools, 'apply_edit', lambda T, f, X, o: {i: x + .001 for i, x in X.items()}):
            for f in (Shape('S', 'a'), Shape('L', 'a')):
                p = self.outfit(); self.add(p, 'top:0', f); [self.assertEqual(self.moved(p, g), {'top:0'} if g == f else set()) for g in (Shape('S', 'a'), Shape('L', 'a'))]
            p = self.outfit(); self.add(p, 'top:0', Shape('L', 'a'), False); self.assertEqual(self.moved(p, Shape('S', 'a')), {'top:0', 'dwn:0', 'glv:0'})       # former edits: as before
    def test_hidden_skin(self):
        p = self.outfit(); f, g = Shape('S', 'a'), Shape('L', 'a'); self.add(p, 'top:0', f, tool='hide_skin'); self.assertEqual([sizes.hiding(p, *x) for x in (('top', f), ('top', g), ('dwn', f))], [{'top:0'}, set(), set()])
        p = self.outfit(); self.add(p, 'top:0', f, False, tool='hide_skin'); self.assertEqual([sizes.hiding(p, *x) for x in (('top', g), ('dwn', f))], [{'top:0'}] * 2); p.undo(); self.assertEqual(sizes.hiding(p, 'top', f), set())
    def test_saved_format(self):
        """The first edit that former versions do not know keeps a copy of the outfit they can open. A file from the future is refused."""
        old = dict(tool='move_part', ids=['top:0'], amount=[0, 0, 1]); new = dict(old, only=dict(chest=['L'])); self.assertEqual([sizes.format_of(l) for l in ([], [old], [old, new], [dict(tool='layer_move')])], [1, 1, 2, 2])
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / 'Dress.json'; kept = lambda: sorted(x.name for x in Path(d).glob('before/*')); sizes.keep_former(f, [new]); f.write_text('{"edits": []}'); sizes.keep_former(f, [old]); self.assertEqual(kept(), []); sizes.keep_former(f, [new]); self.assertEqual(kept(), ['Dress.json']); self.assertEqual((Path(d) / 'before/Dress.json').read_text(), '{"edits": []}')
            f.write_text('{"format": 2}'); sizes.keep_former(f, [new]); self.assertEqual(len(kept()), 1); f.write_text('{}'); sizes.keep_former(f, [new]); self.assertEqual(kept(), ['Dress 2.json', 'Dress.json'])
            f.write_text('{"format": 9, "source": "x"}'); self.assertRaisesRegex(ValueError, '.', project.Project.open_project, f)
        sizes.check_format({}); sizes.check_format(dict(format=2))

    @unittest.skipUnless(os.getenv('QT_QPA_PLATFORM') == 'offscreen', 'offscreen Qt')
    def test_window(self):
        from lalaweave import interface as ui
        app = ui.QApplication.instance() or ui.application(); w = ui.MainWindow(); p = w.p = self.outfit(); w.thumbnail = lambda *a: ui.QPixmap(); w._drawing = lambda *a: ui.QPixmap(); w.draw = w.refresh = lambda: None; w.shape_name = lambda: Shape('L', 'a'); w.X = p.state(Shape('L', 'a')); texts = lambda: ' '.join(x.text() for x in w.advanced.findChildren(ui.QLabel) if x.parent())
        w.choose_part('glv:0'); self.assertFalse(w.head.findChildren(ui.QCheckBox)); self.assertIn(ui.txt('Part shared by every size: an edit shows on all of them.'), texts())
        w.choose_part('top:0'); self.assertIn('L', w.size_box.text()); self.assertFalse(w.size_box.isChecked()); w.size_box.click(); w.pick_tool('layer_move'); self.assertNotIn('v', w.inputs); w.on_click('top:0', 4, p.T.component('top:0').Y[4]); self.assertTrue(w.size_box.isChecked()); w.inputs[2].setValue(3)
        RI = ui.renderer.RenderItem; q = p.T.component('top:0'); r, parts = w.mark_piece([RI(q.Y, q.T, q.Y, (0, 0, 0)), RI(q.Y, q.T, q.Y, (1, 1, 1))], ['top:0', 'skin'], False); self.assertEqual((parts, [len(o.T) for o in r]), (['top:0', 'top:0', 'skin'], [1, 2, 3]))
        g = w.edit(); self.assertEqual(g, dict(tool='layer_move', ids=['top:0'], amount=[0, 0, 3], vertex=4, only=dict(chest=['L']))); w.do_edit(g); self.assertEqual(p.edits, [g]); self.assertEqual((self.moved(p, Shape('L', 'a')), self.moved(p, Shape('S', 'a'))), ({'top:0'}, set()))
        w.do_edit(dict(tool='hide_skin', ids=['top:0'])); self.assertEqual(p.edits[1]['only'], dict(chest=['L'])); w.size_box.click(); w.do_edit(dict(tool='hide_skin', ids=['top:0'])); self.assertNotIn('only', p.edits[2])
        for t in own.TOOLS: w.one_size = True; self.assertNotIn('only', w.limited(dict(tool=t, ids=['top:0'])))
        w.p = None; w.close()


if __name__ == '__main__': unittest.main()
