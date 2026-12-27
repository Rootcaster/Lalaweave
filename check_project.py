"""Quick checks without any body, mod or game file: history, packs inside a .zip, "None" options, changed mods, bodies to compare, textures. Usage: python check_project.py"""
import json, struct, tempfile, unittest
import numpy as np
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile
from lalaweave.pack import Pack
from lalaweave.project import Project, _same_variants, best_top, created_packs, forget, forget_packs
MODEL = 'chara/equipment/e0553/model/c0201e0553_{}.mdl'


def write_pack(f, name, none='-Omit-', default=None, reverse=False, medium=b'medium'):
    top = [dict(Name=none, Files={}), dict(Name='Small', Files={MODEL.format('top'): 'small.mdl'}), dict(Name='Medium', Files={MODEL.format('top'): 'medium.mdl'})]; meta = dict(Name=name, FileVersion=4, Groups=[dict(Name='Dress', Type='Single', Options=top[::-1] if reverse else top)])
    if default: meta['DefaultData'] = dict(Files={MODEL.format('top'): default})
    with ZipFile(f, 'w') as z: z.writestr('meta.json', json.dumps(meta)); z.writestr('small.mdl', b'small'); z.writestr('medium.mdl', medium)
    return f


class Checks(unittest.TestCase):
    def setUp(self): t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.d = Path(t.name)
    def groups(self, pack, i, shapes=('Middy', 'Shini')):
        out = self.d / 'out.pmp'; pack.write_data(out, dict(top=i), dict(top={s: b'x' for s in shapes}), '1')
        with ZipFile(out) as z: return json.loads(z.read('default_mod.json')), [json.loads(z.read(n)) for n in sorted(z.namelist()) if n.startswith('group_')]

    def test_history(self):
        p = Project.__new__(Project); p.T = SimpleNamespace(follows_chest=lambda i: i.startswith('top')); p.shape_list = ('Middy', 'Shini'); p.base = {f: {'top:0': 0, 'glv:0': 0} for f in p.shape_list}; p.edits = [dict(amount=1)] * 1100; p.cache, p.exam, p.pos = {}, {}, 1100
        with patch('lalaweave.project.tools.apply_edit', lambda T, f, X, o: {k: v + o['amount'] * (1 if f == 'Middy' else 2) for k, v in X.items()}):
            self.assertEqual(p.state('Shini'), {'top:0': 2200, 'glv:0': 1100})       # gloves: always those of the first shape
            p.undo(); p.add_edit(dict(amount=3)); self.assertFalse(p.redo()); self.assertEqual(p.state('Shini'), {'top:0': 2204, 'glv:0': 1102}); self.assertEqual(p.state('Middy', 0)['top:0'], 0); self.assertLess(len(p.cache), 60)

    def test_pack_inside_zip(self):
        with ZipFile(self.d / 'all.zip', 'w') as z:
            for n in ('Rue', 'YAB'): z.write(write_pack(self.d / f'{n}.pmp', n), f'{n}.pmp')
        self.assertEqual(Pack(self.d / 'all.zip').title, 'Rue'); self.assertEqual(Pack(self.d / 'all.zip', 'YAB.pmp').title, 'YAB')
        with self.assertRaises(ValueError): Pack(self.d / 'all.zip', 'absent.pmp')

    def test_none_option(self):
        base, g = self.groups(Pack(write_pack(self.d / 'a.pmp', 'A')), 1); self.assertEqual([o['Name'] for o in g[0]['Options']], ['-Omit-', 'Middy', 'Shini']); self.assertEqual(g[0]['DefaultSettings'], 1)
        self.assertFalse(g[0]['Options'][0]['Files'] or g[0]['Options'][0]['Manipulations'] or base['Files'] or base['Manipulations']); self.assertTrue(all(o['Files'] and o['Manipulations'] for o in g[0]['Options'][1:]))
        with self.assertRaises(FileExistsError): self.groups(Pack(self.d / 'a.pmp'), 1)

    def test_shape_order(self):
        base, g = self.groups(Pack(write_pack(self.d / 'o.pmp', 'O')), 1, ('Middy', 'Vanilla', 'Shini')); self.assertEqual([o['Name'] for o in g[0]['Options']], ['-Omit-', 'Vanilla', 'Middy', 'Shini'])
        for o in g[0]['Options'][1:]: self.assertTrue(all(v.endswith(f"top_{o['Name']}.mdl") for k, v in o['Files'].items() if k.endswith('.mdl')))

    def test_empty_option_that_shows_the_default_model(self):
        p = Pack(write_pack(self.d / 'b.pmp', 'B', default='small.mdl')); base, g = self.groups(p, 2); self.assertEqual([o['Name'] for o in g[0]['Options']], ['Middy', 'Shini']); self.assertTrue(base['Manipulations'])

    def test_changed_mod(self):
        f = write_pack(self.d / 'c.pmp', 'C'); p = Pack(f); d = dict(source=str(f), choice=dict(top=1), prints=dict(top=p.fingerprint('top', 1)), variants=dict(top='Medium')); p.z.close(); self.assertEqual(_same_variants(d), dict(top=1))
        write_pack(f, 'C', reverse=True); self.assertEqual(_same_variants(d), dict(top=0))
        write_pack(f, 'C', medium=b'new'); self.assertRaises(ValueError, _same_variants, d); d.pop('prints'); self.assertEqual(_same_variants(d), dict(top=1))

    def test_bodies_to_compare(self):
        names = ('Jacket Tre S', 'Jacket Yab M', 'Jacket Rue M (Yiggles)', 'Jacket Rue L', 'Jacket Yab M Buff', 'Shirt Tre S', 'Jacket Bibo M'); f = self.d / 'd.pmp'
        with ZipFile(f, 'w') as z:
            z.writestr('meta.json', json.dumps(dict(Name='D', FileVersion=4, Groups=[dict(Name='Top - Non-buff', Type='Single', Options=[dict(Name=n, Files={MODEL.format('top'): f'{i}.mdl'}) for i, n in enumerate(names)])])))
            for i in range(len(names)): z.writestr(f'{i}.mdl', bytes([i if i != 6 else 1]))
        p = Pack(f); everything = {'tre', 'yab', 'rue', 'bibo'}
        with patch('lalaweave.pack.bodies.installed', lambda: everything): self.assertEqual(p.suggest('top'), 0); self.assertEqual(p.same_top(3), [0, 1, 2, 3]); self.assertEqual(p.same_top(4), [4]); self.assertEqual(p.same_top(5), [5])       # never another garment, never the same model twice
        with patch('lalaweave.pack.bodies.installed', lambda: {'rue', 'yab'}): self.assertEqual(p.suggest('top'), 1)       # Tre+ is not installed
        with patch('lalaweave.pack.bodies.installed', set): self.assertEqual(p.suggest('top'), 0)

    def test_best_top(self):
        class Fake:
            scores = {}
            def __init__(self, path, choice, shapes, say, member): self.i, self.shape_list, self.T = choice['top'], shapes, SimpleNamespace(); say('x')
            def convert_all(self):
                if self.scores[self.i] is None: raise ValueError('unreadable')
                return self
            def check(self, f): return [], self.scores[self.i]
        p = Pack(write_pack(self.d / 'e.pmp', 'E'))
        for scores, now, best in (({0: 5., 1: 2.}, 0, 1), ({0: 2., 1: 2.05}, 1, 0), ({0: None, 1: 3.}, 0, 1)):
            Fake.scores = scores
            with patch('lalaweave.project.Project', Fake): self.assertEqual(best_top(p, dict(top=now), ['Middy'])[0].i, best)
        Fake.scores = {0: None, 1: None}
        with patch('lalaweave.project.Project', Fake): self.assertRaises(ValueError, best_top, p, dict(top=0), ['Middy'])

    def test_jacket_worn_as_a_jewel(self):
        J = 'chara/accessory/a0103/model/c0201a0103_wrs.mdl'; f = self.d / 'f.pmp'
        with ZipFile(f, 'w') as z:
            z.writestr('meta.json', json.dumps(dict(Name='F', FileVersion=4, Groups=[dict(Name='Size', Type='Single', Options=[dict(Name=n, Files={MODEL.format('top'): f't{n}.mdl', J: f'j{n}.mdl'}) for n in ('Small', 'Medium')])])))
            for n in ('Small', 'Medium'): z.writestr(f't{n}.mdl', f't{n}'); z.writestr(f'j{n}.mdl', f'j{n}')
        p = Pack(f); self.assertEqual((p.suggest('top'), p.suggest('wrs'), p.with_top('wrs', 0)), (1, 1, 0)); out = self.d / 'fo.pmp'
        p.write_data(out, dict(top=1, wrs=1), {k: {s: b'x' for s in ('Middy', 'Shini')} for k in ('top', 'wrs')}, '1')
        with ZipFile(out) as z: base = json.loads(z.read('default_mod.json')); g = [json.loads(z.read(n)) for n in z.namelist() if n.startswith('group_')]
        self.assertEqual(len(g), 1); self.assertEqual([o['Name'] for o in g[0]['Options']], ['Middy', 'Shini']); self.assertTrue(all(len(o['Files']) == 4 and J.replace('c0201', 'c1201') in o['Files'] for o in g[0]['Options']))
        self.assertIn(dict(Entry=32, Gender='Female', Race='Lalafell', SetId='103', Slot='Wrists'), [m['Manipulation'] for m in base['Manipulations']])

    def test_opacity_needs_proof(self):
        import struct
        import numpy as np
        from lalaweave import opacity
        tex = lambda b: struct.pack('<IIHHHH', 0, 0x1450, 8, 8, 1, 1) + bytes(12) + struct.pack('<13I', 80, *[0] * 12) + bytes([b, 0, 0, 255]) * 64
        names = b'chara/x_n.tex\0character.shpk\0'; mtrl = struct.pack('<IHHHHBBBB', 0, 0, 0, len(names), 14, 1, 0, 0, 0) + struct.pack('<HH', 0, 0) + names + struct.pack('<4HI', 0, 0, 0, 1, 0) + struct.pack('<IIB3x', opacity.NORMAL, 0, 0)
        def ask(files, attributes=(), shown=''):
            pack = SimpleNamespace(read=files.__getitem__, provided=lambda f: [k for k in files if f(k)]); mesh = SimpleNamespace(get=lambda u: np.array([[.1, .1], [.8, .1], [.1, .8]]), tris=np.array([[0, 1, 2]] * 4), subs=[(0, 3, ()), (3, 1, attributes)])
            return bool(opacity.opaque(pack, SimpleNamespace(T=mesh.tris, mat='/mt_a.mtrl', ms=[mesh]), shown)[-1])       # the optional piece is the last triangle
        M = 'chara/material/mt_a.mtrl'; N = 'chara/x_n.tex'
        self.assertTrue(ask({M: mtrl, N: tex(255)})); self.assertFalse(ask({M: mtrl, N: tex(120)})); self.assertFalse(ask({M: mtrl})); self.assertFalse(ask({M: mtrl, N: tex(255)}, ('atr_tv_a',))); self.assertTrue(ask({M: mtrl, N: tex(255)}, ('atr_tv_a',), 'ab')); self.assertFalse(ask({M: mtrl.replace(b'character.shpk', b'characterglass'), N: tex(255)}))

    def test_skin_seen_through_an_opening(self):
        import numpy as np
        from lalaweave import geo
        c = np.array([(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]) * .05; box = np.array([(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)])
        seen = lambda T: bool(geo.seen_from_outside(np.zeros((1, 3)), np.array([[0, 0, 1.]]), [(c[T], 0.)])[0]); self.assertFalse(seen(box)); self.assertTrue(seen(box[:-2]))

    def test_models_without_textures(self):
        import io
        def pack(name, options):
            b = io.BytesIO()
            with ZipFile(b, 'w') as z:
                z.writestr('meta.json', json.dumps(dict(Name=name, FileVersion=4, Groups=[dict(Name='G', Type='Multi', Options=options)])))
                for o in options:
                    for v in o['Files'].values(): z.writestr(v, b'/mt_c0201e0001_top_lace.mtrl\0' if v.endswith('.mdl') else name.encode())
            return b.getvalue()
        top = MODEL.format('top'); folder = top.split('/model/')[0]; material = folder + '/material/v0001/mt_c0201e0001_top_lace.mtrl'; f = self.d / 'g.zip'; imc = dict(Type='Imc', Manipulation=dict(Entry=1023, PrimaryId=1, EquipSlot='Body', Variant=1))
        with ZipFile(f, 'w') as z: z.writestr('a/Models only.pmp', pack('Models only', [dict(Name='A', Files={top: 'a.mdl'})])); z.writestr('a/Original.pmp', pack('Original', [dict(Name='A', Files={top: 'a.mdl', material: 'x.mtrl'}, Manipulations=[imc])]))
        p = Pack(f, 'a/Models only.pmp'); self.assertEqual(len(p.notice), 1); self.assertIn('Original', p.notice[0]); out = self.d / 'go.pmp'; p.write_data(out, dict(top=0), dict(top=dict(Middy=b'x')), '1')
        with ZipFile(out) as z: base = json.loads(z.read('default_mod.json')); self.assertEqual(z.read(base['Files'][material].replace('\\', '/')), b'Original')
        self.assertEqual([m['Type'] for m in base['Manipulations']], ['Imc', 'Eqdp']); g = self.d / 'g.pmp'; g.write_bytes(pack('Models only', [dict(Name='A', Files={top: 'a.mdl'})])); self.assertEqual(len(Pack(g).notice), 1)
        self.assertEqual(Pack(f, 'a/Original.pmp').notice, [])

    def test_different_garments(self):
        def square(x): return SimpleNamespace(vc=3, mat='/mt_c0201e0001_top_a.mtrl', tris=np.array([[0, 1, 2]]), UV=np.array([[x, 0.], [x + .3, 0.], [x, .9]]), el=lambda u: True)
        models = {'small.mdl': [square(0)], 'medium.mdl': [square(0), square(.5)]}; p = Pack(write_pack(self.d / 'h.pmp', 'H')); names = {p.read(k): v for k, v in models.items()}
        with patch('lalaweave.pack.mdl.read', lambda b: (names[b], {})): self.assertEqual(p.garments('top'), [1, 0]); self.assertEqual(p.suggest('top'), 1); self.assertEqual(p.same_top(1), [1])
        names[b'small'] = models['medium.mdl']; p._garments.clear()
        with patch('lalaweave.pack.mdl.read', lambda b: (names[b], {})): self.assertEqual(p.garments('top'), [0, 0]); self.assertEqual(sorted(p.same_top(1)), [0, 1])

    def test_second_outfit_forgets_the_first(self):
        """The problems of the previous outfit may name parts that the new one does not have."""
        from unittest.mock import MagicMock
        from lalaweave import interface
        W = next(c for c in vars(interface).values() if isinstance(c, type) and hasattr(c, 'show_outfit')); w = MagicMock(); w.problem_list = ['necklace']; seen = []; w.mode = lambda *a, **k: seen.append(list(w.problem_list))
        p = MagicMock(); p.auto = []; p.shape_list = ['Middy']; p.pack.title = 'B'; W.show_outfit(w, p); self.assertEqual(seen, [[]])

    def test_list_of_outfits(self):
        source = write_pack(self.d / 'mod.pmp', 'M'); made = [self.d / 'v1.pmp', self.d / 'v2.pmp']; [ZipFile(m, 'w').writestr('lalaweave/top.mdl', b'x') for m in made]
        f = self.d / 'M.json'; f.write_text(json.dumps(dict(source=str(source), exports=[str(source), *map(str, made), str(self.d / 'moved.pmp')]))); self.assertEqual(created_packs(json.loads(f.read_text())), made)       # never the original mod, nor a missing file
        forget_packs(f, made[:1]); self.assertEqual(created_packs(json.loads(f.read_text())), made[1:]); a = forget(f); f.write_text('{}'); b = forget(f)
        self.assertFalse(f.exists()); self.assertTrue(a.exists() and b.exists() and a != b and source.exists() and all(m.exists() for m in made))

    def test_textures(self):
        from lalaweave import textures
        def tex(rgba): return struct.pack('<IIHHHH', 0, 0x1450, 2, 2, 1, 1) + bytes(12) + struct.pack('<13I', 80, *[0] * 12) + bytes([rgba[2], rgba[1], rgba[0], rgba[3]]) * 4
        def mtrl(folder):
            names = [f'chara/{folder}/{n}.tex' for n in ('n', 'id')]; s = b''.join(n.encode() + b'\0' for n in names) + b'character.shpk\0'; at = [0, len(names[0]) + 1, len(names[0]) + len(names[1]) + 2]; table = np.zeros((32, 32), '<f2'); table[2, :3] = 1, 0, 0; table[3, :3] = 0, 0, 1
            return struct.pack('<IHHHHBBBB', 0, 0, 2048, len(s), at[2], 2, 0, 0, 0) + struct.pack('<4H', at[0], 0, at[1], 0) + s + table.tobytes() + struct.pack('<4HI', 0, 0, 0, 2, 0x10) + struct.pack('<IIBBBB', textures.NORMAL, 0, 0, 0, 0, 0) + struct.pack('<IIBBBB', textures.INDEX, 0, 1, 0, 0, 0)
        m = 'chara/equipment/e0001/material/v000%d/mt_c0201e0001_top_a.mtrl'; data = {'1.mtrl': mtrl('lost'), '2.mtrl': mtrl('ok'), 'n.tex': tex((128, 128, 90, 255)), 'id.tex': tex((17, 255, 0, 255))}; o = dict(Files={m % 1: '1.mtrl', m % 2: '2.mtrl', 'chara/ok/n.tex': 'n.tex', 'chara/ok/id.tex': 'id.tex'})
        p = SimpleNamespace(options=dict(top=[dict(option=o, eq='e0001')]), problem={}, groups=[], part_names={k: k for k in data}, read=data.__getitem__); part = SimpleNamespace(place='top', mat='/mt_c0201e0001_top_a.mtrl')
        with patch('lalaweave.textures._from_game', lambda p: None):
            t = textures.dress(p, dict(top=0), part); self.assertEqual(t.colour[5, 5].tolist(), [255, 0, 0, 90]); self.assertTrue(t.see_through and not t.one_sided); o['Files'].pop(m % 2); self.assertIsNone(textures.dress(p, dict(top=0), part))

    def test_patch_notes_of_this_version(self):
        """Every version comes with its own patch notes, in the three languages: GitHub shows them on the release page."""
        from lalaweave import config
        s = (Path(__file__).parent / 'packaging' / 'release_notes.md').read_text(encoding='utf-8'); self.assertEqual(s.splitlines()[0], f'# Patch notes · {config.VERSION}')
        for l in ('English', 'Français', 'Deutsch'): self.assertIn('\n- ', s.split(f'\n## {l}\n')[1].split('\n## ')[0], l)

    def test_compared_bodies_do_not_stay_in_memory(self):
        """Dozens of installed bodies are compared with the outfit: none of them may stay loaded, unless it was in use before."""
        from lalaweave import bodies
        P = np.random.default_rng(0).random((40, 3)); c = bodies.Catalogue(); c.f = [Path(f'top_Rue+_{i}.npz') for i in range(5)]; c.c = {c.f[1]: dict(P=P + .02)}
        with patch('lalaweave.bodies._load', lambda f: dict(P=P + .01 * int(f.stem[-1]))): best, error = c.choose('top', dict(P=P))
        self.assertEqual(best, c.f[0]); self.assertLess(error, 1e-3); self.assertEqual(list(c.c), [c.f[1]])


if __name__ == '__main__': unittest.main()
