import unittest
from pathlib import Path
from unittest.mock import patch
from lalaweave import bodies


class PartialCatalogue(unittest.TestCase):
    def setUp(self):
        self.cat = bodies.Catalogue()
        self.cat.f = [Path('top_Bibo+_test.npz')]

    def test_unused_hands_use_game_mesh_only_in_memory(self):
        mesh = {'P': object()}
        with patch.object(bodies.sqpack, 'ROOT', 'game/'), \
             patch.object(bodies.sqpack, 'read', return_value=b'model') as read, \
             patch.object(bodies, 'read_skin', return_value=mesh):
            ref, score = self.cat.choose('glv', unused=True)
            self.assertIsNone(score)
            self.assertIs(self.cat.read_data(ref), mesh)
            self.assertNotIn(ref, self.cat.f)
            self.assertEqual(ref, self.cat.choose('glv', unused=True)[0])
            read.assert_called_once_with('chara/equipment/e0000/model/c0201e0000_glv.mdl')

    def test_missing_required_reference(self):
        with patch.object(self.cat, '_game_reference') as game:
            for skin in (None, {'P': []}):
                with self.assertRaisesRegex(ValueError, 'sho'):
                    self.cat.choose('sho', skin)
            self.cat.f = []
            with self.assertRaisesRegex(ValueError, 'top'):
                self.cat.choose('top', unused=True)
            game.assert_not_called()

    def test_missing_game_data(self):
        with patch.object(bodies.sqpack, 'ROOT', 'game/'), \
             patch.object(bodies.sqpack, 'read', side_effect=OSError):
            with self.assertRaisesRegex(ValueError, 'dwn'):
                self.cat.choose('dwn', unused=True)

    def test_existing_reference_has_priority(self):
        with patch.object(self.cat, 'title', return_value='Medium'), \
             patch.object(self.cat, '_game_reference') as game:
            self.assertEqual(self.cat.choose('top', unused=True), (self.cat.f[0], None))
            game.assert_not_called()

    def test_alternate_slots_are_independent(self):
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as root:
            folder = Path(root)
            for slot in ('top','dwn','glv','sho'):
                (folder / f'c0201e0279_{slot}.mdl').touch()
            self.assertEqual(bodies._source_models(folder), [])
            (folder / 'c0201e0000_top.mdl').touch()
            for slot in ('glv','sho'):
                standard = folder / f'c0201e0000_{slot}.mdl'
                standard.touch()
                other = 'sho' if slot == 'glv' else 'glv'
                self.assertCountEqual([f.name for f in bodies._source_models(folder)],
                    ['c0201e0000_top.mdl', standard.name, f'c0201e0279_{other}.mdl'])
                standard.unlink()

    def test_standard_catalogue_preserves_choices(self):
        import numpy as np
        std = Path('glv_Rue+_test.npz')
        alt = Path('glv_Bibo+_test_e0279.npz')
        self.cat.c = {std: {'P':np.ones((2,3))}, alt: {'P':np.zeros((2,3))}}
        with patch.object(self.cat, 'title', return_value='Medium'):
            for skin in (None, self.cat.c[alt]):
                self.cat.f = [alt, std]
                self.assertEqual(self.cat.choose('glv', skin, 'Bibo+')[0], std)
                self.cat.f = [alt]
                self.assertEqual(self.cat.choose('glv', skin, 'Bibo+')[0], alt)


class Preparation(unittest.TestCase):
    def test_landmarks_follow_fluxhd2(self):
        import tempfile
        import numpy as np
        from unittest.mock import Mock
        mesh = dict(P=np.zeros((3, 3)), T=np.array([[0, 1, 2]]), W=np.zeros((3, 0)), bone_names=[], UV=np.zeros((3, 2)))
        targets = {name: {k: v.copy() for k, v in mesh.items()} for name in bodies.SHAPES}
        cat = Mock()
        cat.read_data.return_value = mesh
        choice = {place: Path(place) for place in bodies.PLACES}
        with tempfile.TemporaryDirectory() as d, patch.object(bodies, 'DATA', Path(d)), \
             patch.object(bodies, 'target', side_effect=targets.get), patch.object(bodies, 'Field'), \
             patch.object(bodies, 'fit_bodies', return_value={'X': mesh['P']}) as fit:
            bodies.landmarks(cat, choice, 'Vanilla')
            bodies.landmarks(cat, choice, 'Vanilla')
            self.assertEqual(fit.call_count, 2)  # Middy and Vanilla, once each
            targets['Vanilla']['P'][0, 0] += .01
            bodies.landmarks(cat, choice, 'Vanilla')
            self.assertEqual(fit.call_count, 3)
            targets['Middy']['T'][0] = [2, 1, 0]
            bodies.landmarks(cat, choice, 'Vanilla')
            self.assertEqual(fit.call_count, 5)

    def test_setup_prunes_only_after_success(self):
        import tempfile
        import numpy as np
        with tempfile.TemporaryDirectory() as d, patch.object(bodies, 'DATA', Path(d)), \
             patch.object(bodies.sqpack, 'ROOT', ''), patch.object(bodies.sqpack, '_idx', {}), \
             patch.object(bodies.sqpack, 'read', return_value=b'skeleton'), \
             patch.object(bodies, '_skeleton', return_value=([], [], [])), \
             patch.object(bodies, 'read_skin', return_value=dict(P=np.zeros((800, 3)), T=np.zeros((1, 3)), W=np.zeros((800, 1)), bone_names=['a'], UV=np.zeros((800, 2)))):
            root = Path(d)
            (root / 'game/sqpack/ffxiv').mkdir(parents=True)
            for shape in bodies.SHAPES:
                folder = root / 'FluxHD2' / shape
                folder.mkdir(parents=True)
                (folder / 'c1201e0000_top.mdl').touch()
            for place in ('glv', 'sho', 'dwn'):
                folder = root / 'FluxHD2/closed'
                folder.mkdir(exist_ok=True)
                (folder / f'c1201e0000_{place}.mdl').touch()
            old = root / 'sources/top_Rue+_1234567890.npz'
            old.parent.mkdir()
            old.touch()
            old.with_suffix('.txt').touch()
            with self.assertRaises(ValueError):
                bodies.run_setup(root, root, lambda s: None)
            self.assertTrue(old.exists())
            (root / 'Bibo+').mkdir()
            (root / 'Bibo+/c0201e0000_top.mdl').touch()
            self.assertEqual(bodies.run_setup(root, root, lambda s: None), 1)
            self.assertFalse(old.exists())
            self.assertFalse(old.with_suffix('.txt').exists())
            self.assertEqual(bodies.installed(), {'bibo'})

    def test_missing_parts_come_from_another_folder(self):
        """The first folder of a body may hold a top alone: the other parts are taken from the next ones."""
        import tempfile
        import numpy as np
        def skin(raw, pattern=None):
            return dict(P=np.full((800, 3), float(raw)), T=np.zeros((1, 3)), W=np.zeros((800, 1)), bone_names=['a'], UV=np.zeros((800, 2))) if raw else None
        with tempfile.TemporaryDirectory() as d, patch.object(bodies, 'DATA', Path(d)), \
             patch.object(bodies.sqpack, 'ROOT', ''), patch.object(bodies.sqpack, '_idx', {}), \
             patch.object(bodies.sqpack, 'read', return_value=b'skeleton'), \
             patch.object(bodies, '_skeleton', return_value=([], [], [])), patch.object(bodies, 'read_skin', side_effect=skin):
            root = Path(d); (root / 'game/sqpack/ffxiv').mkdir(parents=True)
            for shape in (*bodies.SHAPES, 'closed'):
                (root / 'FluxHD2' / shape).mkdir(parents=True)
                for place in ('top',) if shape != 'closed' else ('glv', 'sho', 'dwn'): (root / 'FluxHD2' / shape / f'c1201e0000_{place}.mdl').touch()
            def body(name, **parts):
                (root / name).mkdir()
                for place, value in parts.items(): (root / name / f'c0201e0000_{place}.mdl').write_text(str(value))
            body('Bibo+ Z top only', top=1); body('Bibo+ M', top=2, dwn=3, glv=4, sho=5); body('Bibo+ A', top=6, dwn=7, glv=8, sho=9)
            bodies.run_setup(root, root, lambda s: None); found = {}
            for f in (root / 'sources').glob('*.npz'): found.setdefault(f.name[:3], []).append(float(bodies._load(f)['P'][0, 0]))
            self.assertEqual(found, dict(top=[1.], dwn=[3.], glv=[4.], sho=[5.]))
