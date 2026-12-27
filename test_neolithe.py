import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from lalaweave import bodies, pack


class NeolitheTests(TestCase):
    def test_metadata_resolves_renamed_files_and_limits_paths(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            folder = root / 'Neolithe'
            (folder / 'files').mkdir(parents=True)
            for name in ['top', 'hands', 'extra']:
                (folder / 'files' / (name + '.mdl')).touch()
            (root / 'outside.mdl').touch()
            files = {
                r'chara\equipment\e0000\model\c0201e0000_top.mdl': r'files\top.mdl',
                'chara/equipment/e0279/model/c0201e0279_glv.mdl': 'files/hands.mdl',
                'chara/equipment/e0279/model/c0201e0279_top.mdl': 'files/extra.mdl',
                'chara/equipment/e0000/model/c0201e0000_dwn.mdl': '../outside.mdl',
                'chara/equipment/e0000/model/c0101e0000_sho.mdl': 'files/extra.mdl',
            }
            meta = dict(Groups=[dict(Options=[dict(Name='Medium', Files=files)])])
            (folder / 'meta.json').write_text(json.dumps(meta), encoding='utf-8-sig')
            self.assertEqual([(f.stem, slot) for f, slot, _ in bodies._neolithe_models(folder)],
                             [('top', 'top'), ('hands', 'glv')])

    def test_variant_selection(self):
        p = object.__new__(pack.Pack)
        p.options = {'top': [dict(group={}, title=n) for n in ('Tre Small', 'Néolithe Medium')]}
        p.title, p.internal, p.pack_path = 'Cute', None, Path('Cute.pmp')
        self.assertEqual(p.region_of({'top': 1}), 'Neolithe')
        self.assertIsNone(p.region_of({'top': 0}))
        p.internal = 'Cute - Neolithe.pmp'
        self.assertEqual(p.region_of(), 'Neolithe')
        self.assertLess(pack.top_rank(p.options['top'][1], {'neolithe'}),
                        pack.top_rank(p.options['top'][0], {'neolithe'}))

    def test_family_isolation(self):
        cat = bodies.Catalogue()
        neo, old = Path('top_Neolithe_1.npz'), Path('top_Rue+_1.npz')
        cat.f = [neo, old]
        with patch.object(cat, 'title', return_value='Medium'):
            self.assertEqual(cat.choose('top', family='Neolithe')[0], neo)
            self.assertEqual(cat.choose('top')[0], old)
            self.assertEqual(cat.choose('top', family='Rue+')[0], old)

    def test_generic_variant_with_metadata(self):
        p = object.__new__(pack.Pack)
        p.title, p.internal, p.pack_path = 'Example', None, Path('Example.pmp')
        p.meta = {'Description': 'Default, Buff, Neolithe'}
        p.options = {'top': [dict(group={}, title='Default M')]}
        self.assertIsNone(p.region_of({'top': 0}))
        p.options['top'].append(dict(group={}, title='Neobelly M'))
        self.assertEqual(p.region_of({'top': 0}), 'Neolithe')
        p.options['top'].append(dict(group={}, title='Rue Medium'))
        self.assertIsNone(p.region_of({'top': 0}))

    def test_material_dependency(self):
        p = object.__new__(pack.Pack)
        p.options = {}
        p.problem, p.groups, p.inside, p.notice = {}, [], [], []
        p.meta = {'Description': 'The original mod is needed for the materials and textures.'}
        with patch.object(pack, 'MATERIAL') as pattern:
            p.options = {'top': [{'file_path': 'coat.mdl'}]}
            p.read = lambda n: b''
            pattern.findall.return_value = [b'mt_c0201e6218_top_b.mtrl']
            p._complete()
        self.assertEqual(len(p.notice), 1)

    def test_hip_size(self):
        p = object.__new__(pack.Pack)
        p.options = {'top': [dict(group={}, title=t) for t in ('Hips S - Chest M', 'Hips M - M')]}
        p._garments = {'top': [0,0]}
        self.assertEqual(p.suggest('top'), 1)

    def test_one_piece_hip_reference(self):
        p = object.__new__(pack.Pack)
        p.options = {'top': [dict(group={}, title=t) for t in
                             ('Hips M - M', 'Neobelly Hips S - Chest M', 'Buff Hips L - Chest XS')]}
        self.assertIsNone(p.combined_hips({'top': 0, 'dwn': 0}))
        self.assertEqual(p.combined_hips({'top': 0}), ('medium', False))
        self.assertEqual(p.combined_hips({'top': 1}), ('small', True))
        self.assertEqual(p.combined_hips({'top': 2}), ('large', False))
        cat = bodies.Catalogue()
        titles = {Path('dwn_Neolithe_a.npz'): 'Neolithe · neobelly legs · SFW Medium',
                  Path('dwn_Neolithe_b.npz'): 'Neolithe · default legs · SFW Medium',
                  Path('dwn_Neolithe_c.npz'): 'Neolithe · neobelly legs · SFW Small'}
        cat.f = list(titles)
        with patch.object(cat, 'title', side_effect=titles.get):
            for i in (0, 1):
                ref, _ = cat.choose('dwn', family='Neolithe', hips=p.combined_hips({'top': i}))
                self.assertEqual(ref, cat.f[i+1])

    def test_explicit_port_with_unlabelled_sizes(self):
        p = object.__new__(pack.Pack)
        p.title, p.internal, p.pack_path = 'Example', None, Path('Example.pmp')
        p.options = {'top': [dict(group={}, title='M')]}
        p.meta = {'Description': 'Port for Neolithe\r\n\r\nINFORMATION'}
        self.assertEqual(p.region_of({'top': 0}), 'Neolithe')
        p.meta['Description'] = 'Thanks to Lye for Neolithe'
        self.assertIsNone(p.region_of({'top': 0}))
        p.meta['Description'] = 'Port for Neolithe'
        p.options['top'].append(dict(group={}, title='Rue Medium'))
        self.assertIsNone(p.region_of({'top': 1}))
