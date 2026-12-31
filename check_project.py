"""Quick checks without any body, mod or game file: history, packs inside a .zip, "None" options, changed mods, bodies to compare, textures. Usage: python check_project.py"""
import json, re, struct, tempfile, unittest
import numpy as np
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile
from lalaweave.pack import Pack
from lalaweave.project import Project, _same_variants, created_packs, forget, forget_packs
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

    def test_heels_whose_feet_share_one_texture(self):
        """Both feet drawn with the texture of the same one: each is still recognised as arched. In the texture of the game, where the two sides share one drawing, nothing is looked for in the mirror image."""
        from lalaweave import bodies
        v, z = (g.ravel() for g in np.meshgrid(np.linspace(0, 1, 14), np.linspace(0, 1, 30))); n = len(v); i = np.arange(n).reshape(30, 14); a, b, c, d = i[:-1, :-1].ravel(), i[1:, :-1].ravel(), i[1:, 1:].ravel(), i[:-1, 1:].ravel(); T = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])
        one = np.c_[.05 + .05 * v, .02 + .02 * np.sin(3 * v), -.08 + .2 * z]; u = np.c_[.05 + .3 * v, .1 + .3 * z]; left = u * [-1, 1] + [1, 0]; toe = np.tile(z > .7, 2).astype(float)
        def feet(P, right, left, layout): return dict(P=np.concatenate([P * [-1, 1, 1], P]), T=np.concatenate([T, T[:, ::-1] + n]), UV=np.concatenate([right, left]), W=np.c_[1 - toe, toe], bone_names=['j_asi_d_l', 'j_asi_e_l'], layout=layout)
        r = np.radians(25); R = np.array([[1, 0, 0], [0, np.cos(r), -np.sin(r)], [0, np.sin(r), np.cos(r)]]); body = feet(one, u, left, 'bibo'); angle = lambda p, k: np.degrees(np.arccos((np.trace(p[k][0]) - 1) / 2))
        for mirrored, uv in enumerate(((u, left), (u, u), (left, left))):
            skin = feet(one @ R.T, *uv, 'bibo'); p = bodies.foot_pose(body, skin); self.assertEqual(len(p), 4); [self.assertAlmostEqual(angle(p, k), 25, 3) for k in p]
            self.assertEqual(p.mirrored, bool(mirrored))
        game = feet(one, u, u, 'a')
        self.assertIsNone(bodies.foot_pose(game, feet(one @ R.T, left, left, 'a')))
        self.assertIsNone(bodies.foot_pose(body, feet(one, u, u, 'bibo')))

    def test_shoe_and_nails_on_recovered_pose(self):
        from lalaweave import geo, outfit
        P = np.array([[0., 0., 0.], [.006, 0., 0.], [0., .006, 0.]])
        T = np.array([[0, 1, 2]])
        S = geo.Surface(P, T)
        piece = SimpleNamespace(mat='sho_heels.mtrl', fabric=geo.Fabric(P, T))
        boot = P - [0., 0., .002]
        outfit._fit_shoe(piece, boot, S)
        self.assertTrue((boot[:, 2] > 0).all())
        piece.mat = 'sho_nails.mtrl'
        nail = P + [0., 0., .004]
        outfit._fit_shoe(piece, nail, S)
        self.assertTrue(((nail[:, 2] > 0) & (nail[:, 2] < .001)).all())
        np.testing.assert_allclose(nail - nail[0], P)
        far = P + [0., 0., .1]
        outfit._fit_shoe(piece, far, S)
        np.testing.assert_array_equal(far, P + [0., 0., .1])

    def test_phrases(self):
        """Never the phrase of the last launch, and the same one until the program is closed."""
        from lalaweave import phrases
        kept = {}
        with patch.object(phrases, '_now', None), patch.object(phrases.config, 'read_data', lambda: dict(kept)), patch.object(phrases.config, 'write_data', kept.update):
            for _ in range(20): before = kept.get('phrase'); phrases._now = None; now = phrases.phrase(); self.assertNotEqual(now, before); self.assertEqual((phrases.phrase(), kept['phrase']), (now, now))

    def test_smooth_brush(self):
        """The brush flattens a bump where it passes, and nothing else: neither the rest, nor the hem, nor the back of a sleeve, nor a seam."""
        from lalaweave import geo, tools
        def part(P, F): f = geo.Fabric(P, F); return SimpleNamespace(id='a', Y=P, T=F, N=geo.normals_of(P, F, f.w), fabric=f, double=False, rigid=np.zeros(f.lab.max() + 1, bool))
        n = 41; x = np.linspace(-.05, .05, n); i = lambda a, b: a * n + b; F = np.array([t for a in range(n - 1) for b in range(n - 1) for t in ((i(a, b), i(a + 1, b), i(a + 1, b + 1)), (i(a, b), i(a + 1, b + 1), i(a, b + 1)))]); flat = np.array([(a, b, 0.) for a in x for b in x]); r = np.linalg.norm(flat, axis=1); P = flat + np.exp(-(r / .005) ** 2)[:, None] * [0, 0, .004]
        p = part(P, F); c = n * n // 2; w = tools.rub_weight(p, P, P[c], P[c], .02, 1., c); k = tools.rub_rounds(p, P, .02); Q = tools.rub(p, P, w, k); self.assertLess(Q[:, 2].max(), .002); self.assertTrue((Q[r > .021] == P[r > .021]).all()); self.assertTrue((tools.rub(p, P, w, k, [c])[c] == P[c]).all())
        e = i(0, n // 2); H = tools.rub(p, P, tools.rub_weight(p, P, P[e], P[e], .02, 1., e), k); self.assertLess(np.abs(H[:n, 0] + .05).max(), 1e-9)       # a straight hem stays where it is
        T = SimpleNamespace(component=lambda j: p, part_list=[p], tr=dict(a=slice(0, len(P))), seams=np.array([c])); j = np.flatnonzero(w > 0); op = dict(tool='smooth_brush', ids=['a'], where_at=j.tolist(), weight=w[j].tolist(), rounds=k, limit=.001)
        with patch.object(tools, 'clear_skin', lambda T, s, X, *a: X), patch.object(tools.trims, 'lay_parts', lambda T, s, X, **a: X): X = dict(a=P); Z = tools.apply_edit(T, 'x', X, op); self.assertTrue(X['a'] is P and (Z['a'][c] == P[c]).all() and (Z['a'] != P).any()); self.assertLessEqual(np.linalg.norm(Z['a'] - P, axis=1).max(), .001 + 1e-9)
        u = np.linspace(0, 2 * np.pi, n); tube = np.array([(.01 * np.sin(a), y, .01 * np.cos(a)) for a in u for y in x]); q = part(tube, F); w = tools.rub_weight(q, tube, tube[n // 2], tube[n // 2], .04, 1., n // 2); self.assertGreater(w[n // 2], .9); self.assertEqual(w[tube[:, 2] < -.005].max(), 0)

    def test_belt_stays_on_the_fabric(self):
        """A belt of the same part, with long triangles, does not cut through the curved fabric below it, and what is laid on it follows. Even on the earrings: some mods put a jacket there."""
        from lalaweave import geo, trims
        def strip(r, y0, y1, n, m): a = np.linspace(-1, 1, n); y = np.linspace(y0, y1, m); i = lambda u, v: u * m + v; return np.array([(r * np.sin(u), v, r * np.cos(u)) for u in a for v in y]), np.array([t for u in range(n - 1) for v in range(m - 1) for t in ((i(u, v), i(u + 1, v), i(u + 1, v + 1)), (i(u, v), i(u + 1, v + 1), i(u, v + 1)))])
        body, cloth, belt = strip(.09, 0, .3, 41, 31), strip(.1, 0, .3, 41, 31), strip(.1035, .14, .16, 9, 2); P = np.concatenate([cloth[0], belt[0]]); F = np.concatenate([cloth[1], belt[1] + len(cloth[0])]); fabric = geo.Fabric(P, F); lab = fabric.lab[fabric.w]; S = geo.Surface(*body, None, .03)
        part = SimpleNamespace(id='a', place='ear', fabric=fabric, rigid=np.zeros(2, bool)); co = dict(i=np.zeros(0, int), I=np.zeros((0, 3), int), B=np.zeros((0, 3)), direction=np.zeros(0), ext=np.zeros(0, bool), e=np.zeros(0)); T = SimpleNamespace(Y=P, T=F, lab=lab, pid=np.zeros(len(P), int), part_list=[part], tr=dict(a=slice(0, len(P))), Ssrc=S, target=lambda s: (None, S), seams=np.zeros(0, int), co=co, St_n=lambda X: np.zeros((0, 3)))
        t, = trims.find(T); self.assertEqual(len(t.vertices), 18); X = P.copy(); b = lab == lab[-1]; X[b] *= [.97, 1, .97]; self.assertGreater(trims.buried(T, 'x', X, t)[0], .2); Z = trims.lay(T, 'x', X); self.assertLess(trims.buried(T, 'x', Z, t)[0], .01); self.assertTrue((Z[~b] == X[~b]).all()); self.assertLessEqual(np.linalg.norm(Z - X, axis=1).max(), trims.FAR + 1e-9)
        again = trims.lay(T, 'x', Z); self.assertTrue((again == Z).all()); X2 = X.copy(); L2 = trims.lay(T, 'x', X, only=[t]); self.assertLess(trims.buried(T, 'x', L2, t)[0], trims.buried(T, 'x', X, t)[0]); self.assertGreater(trims.noticeable(T, 'x', X, t), 0); self.assertEqual(trims.noticeable(T, 'x', Z, t), 0); self.assertTrue((X == X2).all()); self.assertIs(trims.nearest(T, dict(a=X), 'a', int(np.linalg.norm(X[~b] - X[b][8], axis=1).argmin())), t)

    def test_buckle_is_not_a_ribbon(self):
        """A solid object laid on the fabric has a back: lifting its points one by one would tear it, so it is left alone."""
        from lalaweave import geo, trims
        def sheet(r, w, y0, y1, n, m, back=False): a = np.linspace(-w, w, n); y = np.linspace(y0, y1, m); i = lambda u, v: u * m + v; t = np.array([t for u in range(n - 1) for v in range(m - 1) for t in ((i(u, v), i(u + 1, v), i(u + 1, v + 1)), (i(u, v), i(u + 1, v + 1), i(u, v + 1)))]); return np.array([(r * np.sin(u), v, r * np.cos(u)) for u in a for v in y]), t[:, ::-1] if back else t
        def outfit(*pieces):
            P = np.concatenate([p for p, _ in pieces]); o = np.cumsum([0] + [len(p) for p, _ in pieces]); F = np.concatenate([f + k for (_, f), k in zip(pieces, o)]); lab = np.repeat([0] + [1] * (len(pieces) - 1), [len(p) for p, _ in pieces]); return SimpleNamespace(Y=P, T=F, lab=lab, pid=np.zeros(len(P), int), part_list=[SimpleNamespace(id='a', rigid=np.zeros(2, bool))], Ssrc=geo.Surface(*sheet(.09, 1, 0, .3, 41, 31), None, .03))
        cloth, front, back, panel = sheet(.1, 1, 0, .3, 41, 31), sheet(.104, .4, .14, .16, 9, 3), sheet(.1015, .4, .14, .16, 9, 3, True), sheet(.104, .4, .1, .2, 9, 5); self.assertEqual(len(trims.find(outfit(cloth, panel))), 0); self.assertEqual(len(trims.find(outfit(cloth, front))), 1); self.assertEqual(len(trims.find(outfit(cloth, front, back))), 0)

    def test_history(self):
        p = Project.__new__(Project); p.T = SimpleNamespace(follows_chest=lambda i: i.startswith('top')); p.shape_list = ('Middy', 'Shini'); p.base = {f: {'top:0': 0, 'glv:0': 0} for f in p.shape_list}; p.edits = [dict(amount=1)] * 1100; p.cache, p.pos = {}, 1100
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

    def test_each_size_has_its_own_identifier(self):
        """Penumbra refuses a whole mod in which two options share an identifier."""
        f = self.d / 'ids.pmp'; ids = [f'00000000-0000-4000-8000-00000000000{i}' for i in range(3)]
        top = [dict(Id=ids[0], Name='-Omit-', Files={}), dict(Id=ids[1], Name='Small', Files={MODEL.format('top'): 'small.mdl'}), dict(Id=ids[2], Name='Medium', Files={MODEL.format('top'): 'medium.mdl'})]
        with ZipFile(f, 'w') as z: z.writestr('meta.json', json.dumps(dict(Name='I', FileVersion=4, Groups=[dict(Id='00000000-0000-4000-8000-000000000009', Name='Dress', Type='Single', Options=top)]))); z.writestr('small.mdl', b'small'); z.writestr('medium.mdl', b'medium')
        found = []
        for _ in range(2): g = self.groups(Pack(f), 1, ('Middy', 'Vanilla', 'Shini'))[1]; found.append([o['Id'] for o in g[0]['Options']]); (self.d / 'out.pmp').unlink()
        self.assertEqual(len(set(found[0])), 4); self.assertEqual(found[0][0], ids[0]); self.assertEqual(found[0], found[1])       # the same ones at the next export

    def test_shape_order(self):
        base, g = self.groups(Pack(write_pack(self.d / 'o.pmp', 'O')), 1, ('Middy', 'Vanilla', 'Shini')); self.assertEqual([o['Name'] for o in g[0]['Options']], ['-Omit-', 'Vanilla', 'Middy', 'Shini'])
        for o in g[0]['Options'][1:]: self.assertTrue(all(v.endswith(f"top_{o['Name']}.mdl") for k, v in o['Files'].items() if k.endswith('.mdl')))

    def test_empty_option_that_shows_the_default_model(self):
        p = Pack(write_pack(self.d / 'b.pmp', 'B', default='small.mdl')); base, g = self.groups(p, 2); self.assertEqual([o['Name'] for o in g[0]['Options']], ['Middy', 'Shini']); self.assertTrue(base['Manipulations'])

    def test_combined_boxes_that_bring_nothing(self):
        """Boxes that work together keep their files in containers: their names have none, and the pack is written all the same."""
        f = write_pack(self.d / 'g.pmp', 'M')
        with ZipFile(f) as z: meta = json.loads(z.read('meta.json'))
        meta['Groups'] += [dict(Name='Boxes', Type='Combining', Options=[dict(Name='A')], Containers=[dict(Files={}), dict(Files={'chara/x.tex': 'x.tex'})]), dict(Name='Nothing', Type='Combining', Options=[dict(Name='B')], Containers=[dict(Files={}), dict(Files={})])]
        with ZipFile(f, 'w') as z: z.writestr('meta.json', json.dumps(meta)); z.writestr('small.mdl', b'small'); z.writestr('medium.mdl', b'medium'); z.writestr('x.tex', b't')
        out = self.d / 'go.pmp'; Pack(f).write_data(out, dict(top=0), dict(top=dict(Medium=b'new')), '1')
        with ZipFile(out) as z: g = {k['Name']: k for k in (json.loads(z.read(n)) for n in z.namelist() if n.startswith('group_'))}; self.assertEqual(z.read('x.tex'), b't')
        self.assertNotIn('Nothing', g); self.assertEqual([c['Files'] for c in g['Boxes']['Containers']], [{}, {'chara/x.tex': 'x.tex'}]); self.assertEqual(g['Boxes']['Options'], [dict(Name='A')])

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
        from lalaweave import opacity, textures
        tex = lambda b: struct.pack('<IIHHHH', 0, 0x1450, 8, 8, 1, 1) + bytes(12) + struct.pack('<13I', 80, *[0] * 12) + bytes([b, 0, 0, 255]) * 64
        names = b'chara/x_n.tex\0character.shpk\0'; mtrl = struct.pack('<IHHHHBBBB', 0, 0, 0, len(names), 14, 1, 0, 0, 0) + struct.pack('<HH', 0, 0) + names + struct.pack('<4HI', 0, 0, 0, 1, 0) + struct.pack('<IIB3x', textures.NORMAL, 0, 0)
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
        """A newly opened project starts with a clean manual selection."""
        from unittest.mock import MagicMock
        from lalaweave import interface
        w = MagicMock()
        w.sel, w.tool, w.hidden_items = ('necklace', 0), 'pinch', {'necklace'}
        p = MagicMock()
        p.shape_list = ['Middy']
        p.pack.title = 'B'
        interface.MainWindow.show_outfit(w, p)
        self.assertIsNone(w.sel)
        self.assertIsNone(w.tool)
        self.assertFalse(w.hidden_items)
        w.refresh.assert_called_once()
        p.check.assert_not_called()

    def test_list_of_outfits(self):
        source = write_pack(self.d / 'mod.pmp', 'M'); made = [self.d / 'v1.pmp', self.d / 'v2.pmp']; [ZipFile(m, 'w').writestr('lalaweave/top.mdl', b'x') for m in made]
        f = self.d / 'M.json'; f.write_text(json.dumps(dict(source=str(source), exports=[str(source), *map(str, made), str(self.d / 'moved.pmp')]))); self.assertEqual(created_packs(json.loads(f.read_text())), made)       # never the original mod, nor a missing file
        forget_packs(f, made[:1]); self.assertEqual(created_packs(json.loads(f.read_text())), made[1:]); a = forget(f); f.write_text('{}'); b = forget(f)
        self.assertFalse(f.exists()); self.assertTrue(a.exists() and b.exists() and a != b and source.exists() and all(m.exists() for m in made))

    def test_enabled_option_wins(self):
        """As in Penumbra: the chosen variant, then an enabled option, then what the mod always puts, then the options left aside."""
        from lalaweave import pictures
        o = lambda **k: dict(Files=dict(k)); g = dict(Type='Single', DefaultSettings=1, Options=[o(a='off', b='off', c='off', d='off'), o(a='on', b='on')]); p = SimpleNamespace(options=dict(top=[dict(option=o(a='chosen'))]), problem=o(a='always', b='always', c='always'), groups=[g], part_names={n: n for n in ('off', 'on', 'chosen', 'always')})
        self.assertEqual(pictures._files(p, 'top', 0), dict(a='chosen', b='on', c='always', d='off'))

    def test_textures(self):
        from lalaweave import pictures, textures
        def tex(rgba): return struct.pack('<IIHHHH', 0, 0x1450, 2, 2, 1, 1) + bytes(12) + struct.pack('<13I', 80, *[0] * 12) + bytes([rgba[2], rgba[1], rgba[0], rgba[3]]) * 4
        def mtrl(folder):
            names = [f'chara/{folder}/{n}.tex' for n in ('n', 'id')]; s = b''.join(n.encode() + b'\0' for n in names) + b'character.shpk\0'; at = [0, len(names[0]) + 1, len(names[0]) + len(names[1]) + 2]; table = np.zeros((32, 32), '<f2'); table[2, :3] = 1, 0, 0; table[3, :3] = 0, 0, 1
            return struct.pack('<IHHHHBBBB', 0, 0, 2048, len(s), at[2], 2, 0, 0, 0) + struct.pack('<4H', at[0], 0, at[1], 0) + s + table.tobytes() + struct.pack('<4HI', 0, 0, 0, 2, 0x10) + struct.pack('<IIBBBB', textures.NORMAL, 0, 0, 0, 0, 0) + struct.pack('<IIBBBB', textures.INDEX, 0, 1, 0, 0, 0)
        m = 'chara/equipment/e0001/material/v000%d/mt_c0201e0001_top_a.mtrl'; data = {'1.mtrl': mtrl('lost'), '2.mtrl': mtrl('ok'), 'n.tex': tex((128, 128, 90, 255)), 'id.tex': tex((17, 255, 0, 255))}; o = dict(Files={m % 1: '1.mtrl', m % 2: '2.mtrl', 'chara/ok/n.tex': 'n.tex', 'chara/ok/id.tex': 'id.tex'})
        p = SimpleNamespace(options=dict(top=[dict(option=o, eq='e0001')]), problem={}, groups=[], part_names={k: k for k in data}, read=data.__getitem__); part = SimpleNamespace(place='top', mat='/mt_c0201e0001_top_a.mtrl')
        with patch('lalaweave.pictures._from_game', lambda p: None):
            t = pictures.dress(p, dict(top=0), part); self.assertEqual(t.colour[5, 5].tolist(), [255, 0, 0, 90]); self.assertTrue(t.see_through and not t.one_sided); o['Files'].pop(m % 2); self.assertIsNone(pictures.dress(p, dict(top=0), part))

    def test_notes_of_this_version(self):
        """Every version has its patch notes in the three languages, shown by GitHub on its page, and its place in the changelog and in the application sheet."""
        from lalaweave import config, updates
        d = Path(__file__).parent; s = (d / 'packaging' / 'release_notes.md').read_text(encoding='utf-8'); self.assertEqual(s.splitlines()[0], f'# Patch notes · {config.VERSION}'); self.assertIsNotNone(updates.version_key(config.VERSION))
        for l in ('English', 'Français', 'Deutsch'): self.assertIn('\n- ', s.split(f'\n## {l}\n')[1].split('\n## ')[0], l)
        self.assertIn(f'version="{config.VERSION.replace("-", "~")}"', (d / 'packaging' / 'io.github.rootcaster.Lalaweave.metainfo.xml').read_text(encoding='utf-8'))
        c = (d / 'CHANGELOG.md').read_text(encoding='utf-8'); self.assertEqual(re.findall(r'(?m)^## \[(\d[^]]*)\]', c)[0], config.VERSION); self.assertIn(f'\n[{config.VERSION}]: ', c)

    def test_compared_bodies_do_not_stay_in_memory(self):
        """Dozens of installed bodies are compared with the outfit: none of them may stay loaded, unless it was in use before."""
        from lalaweave import bodies
        P = np.random.default_rng(0).random((40, 3)); c = bodies.Catalogue(); c.f = [Path(f'top_Rue+_{i}.npz') for i in range(5)]; c.c = {c.f[1]: dict(P=P + .02)}
        with patch('lalaweave.bodies._load', lambda f: dict(P=P + .01 * int(f.stem[-1]))): best, error = c.choose('top', dict(P=P))
        self.assertEqual(best, c.f[0]); self.assertLess(error, 1e-3); self.assertEqual(list(c.c), [c.f[1]])

    def test_atr_shp_and_multi_textures_kept(self):
        """Atr and Shp manipulations survive export instead of being stripped, and Multi garment textures are promoted."""
        f = self.d / 'm.pmp'
        atr = dict(Type='Atr', Manipulation=dict(Attribute='atr_tv_a', Entry=False, Slot='Body', Id='553', GenderRaceCondition=201)); cat = dict(Type='Atr', Manipulation={**atr['Manipulation'], 'GenderRaceCondition': 801}); kept = dict(Type='Atr', Manipulation={**atr['Manipulation'], 'Attribute': 'atr_tv_b'}); said = dict(Type='Atr', Manipulation={**kept['Manipulation'], 'GenderRaceCondition': 1201, 'Entry': True})
        shp = dict(Type='Shp', Manipulation=dict(Shape='shp_kat', Entry=True, ConnectorCondition='Wrists'))
        opts = [dict(Name='Hat', Files={'chara/hat.tex': 'hat.tex'}), dict(Name='Dress', Files={MODEL.format('top'): 't.mdl', 'chara/t.tex': 't.tex'}, Manipulations=[atr, shp, cat, kept, said])]
        with ZipFile(f, 'w') as z:
            z.writestr('meta.json', json.dumps(dict(Name='M', FileVersion=4, Groups=[dict(Name='Install', Type='Multi', DefaultSettings=3, Options=opts)])))
            for fn in ('hat.tex', 't.mdl', 't.tex'): z.writestr(fn, fn.encode())
        out = self.d / 'mo.pmp'; Pack(f).write_data(out, dict(top=0), dict(top=dict(Middy=b'new')), '1')
        with ZipFile(out) as z:
            base = json.loads(z.read('default_mod.json')); g = [json.loads(z.read(n)) for n in z.namelist() if n.startswith('group_')]
        self.assertIn('chara/t.tex', base['Files'])
        types = {m['Type'] for m in base['Manipulations']}
        self.assertTrue({'Atr', 'Shp', 'Eqdp'} <= types)
        self.assertEqual([(m['Manipulation']['Attribute'], m['Manipulation']['GenderRaceCondition']) for m in base['Manipulations'] if m['Type'] == 'Atr'], [('atr_tv_a', 1201), ('atr_tv_a', 801), ('atr_tv_b', 201), ('atr_tv_b', 1201)])
        self.assertEqual([o['Name'] for o in g[0]['Options']], ['Hat'])


if __name__ == '__main__': unittest.main()
