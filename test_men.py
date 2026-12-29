"""Clothes made for men, and FluxHD2 for Lalafell men. python -m unittest test_men"""
import json, os, tempfile, unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from zipfile import ZipFile
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import numpy as np
from lalaweave import bodies, men
from lalaweave.pack import Pack
from lalaweave.project import Project, Shapes

TOP = 'chara/equipment/e6164/model/c{}e6164_top.mdl'


class Men(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.d = Path(t.name)
    def mod(self, title, *options):
        f = self.d / f'{title}.pmp'
        with ZipFile(f, 'w') as z: z.writestr('meta.json', json.dumps(dict(Name=title, FileVersion=4, Groups=[dict(Name='Coat', Type='Single', Options=[dict(Name=n, Files={TOP.format(r): m}) for n, r, m in options])]))); [z.writestr(m, m) for m in {m for *_, m in options}]
        return f

    def test_names(self):
        for name, family in (('The Body SE', 'TBSE'), ('TBSE+', 'TBSE'), ('The Body SE-X IVCS2', 'TBSE-X'), ('[HS] The Body SE-X ALT (For Midlanders)', 'TBSE-X ALT'), ('SE TBSE_X', 'TBSE-X'), ('BOUND [TBSEXQZ]', 'TBSE-X'), ('Bara Body Edit - The Body SE', 'TBSE Bara'), ('TBSE-F', None), ('Tee TBSE-H', None), ('Rue+', None), ('Bibo+', None)): self.assertEqual(men.family_of(name), family, name)

    def test_whose_clothes(self):
        p = Pack(self.mod('Women', ('A', '0201', 'small.mdl'))); self.assertEqual((p.race, list(p.races)), ('0201', ['0201']))
        p = Pack(self.mod('TBSE coat', ('A', '0101', 'small.mdl'))); self.assertEqual((p.race, list(p.races), p.region_of(dict(top=0))), ('0101', ['0101'], 'TBSE'))
        f = self.mod('Both', ('Rue', '0201', 'small.mdl'), ('TBSE-X', '0101', 'medium.mdl')); p = Pack(f); self.assertEqual((p.race, [o['title'] for o in p.options['top']]), ('0201', ['Rue']))       # as before the men were known
        p = Pack(f, race='0101'); self.assertEqual((p.race, [o['title'] for o in p.options['top']], p.region_of(dict(top=0))), ('0101', ['TBSE-X'], 'TBSE-X'))
        p = Pack(self.mod('Suit (TBSE+)', ('A', '0201', 'small.mdl'), ('B', '0101', 'medium.mdl'))); self.assertEqual((p.race, list(p.races)), ('0101', ['0201', '0101'])); self.assertEqual(Pack(self.mod('Suit Rue+ and TBSE', ('A', '0201', 'small.mdl'), ('B', '0101', 'medium.mdl'))).race, '0201')
        with self.assertRaises(ValueError): Pack(self.mod('Giants', ('A', '0901', 'small.mdl')))

    def test_suggested_variant(self):
        c = [dict(group=dict(Name='Top'), title=t) for t in ('TBSE-X Highlander', 'TBSE-Q', 'HR3 Medium', 'TBSE-X', 'TBSE-X Lewd')]; self.assertEqual(min(c, key=men.rank)['title'], 'TBSE-X'); c.append(dict(group=dict(Name='Top'), title='TBSE')); self.assertEqual(min(c, key=men.rank)['title'], 'TBSE')

    def test_pack_for_men(self):
        """Only the men get the model, and the rule that announces it. For the women, nothing changes."""
        for shapes, races, gender in ((('Male',), {'1101'}, 'Male'), (('Middy',), {'1101', '1201'}, 'Female')):
            p = Pack(self.mod('TBSE coat', ('A', '0101', 'small.mdl'))); out = self.d / f'{gender}.pmp'; p.write_data(out, dict(top=0), dict(top={s: b'x' for s in shapes}), '1')
            with ZipFile(out) as z: base, meta = (json.loads(z.read(n)) for n in ('default_mod.json', 'meta.json'))
            self.assertEqual({k.split('/c')[-1][:4] for k in base['Files'] if k.endswith('.mdl')}, races); rule = next(m['Manipulation'] for m in base['Manipulations'] if m['Type'] == 'Eqdp'); self.assertEqual((rule['Gender'], rule['Race'], rule['SetId']), (gender, 'Lalafell', '6164')); self.assertEqual(meta['Name'].endswith('male)'), gender == 'Male')

    def test_bodies_stay_apart(self):
        """The bodies for men never answer for a woman's outfit, nor the reverse."""
        (self.d / 'sources').mkdir(); [(self.d / 'sources' / f'{n}.npz').touch() for n in ('top_Rue+_1', 'top_TBSE_2', 'top_TBSE-X_3', 'top_TBSE Bara_4')]
        with patch.object(bodies, 'DATA', self.d):
            self.assertEqual([f.stem for f in bodies.Catalogue().f], ['top_Rue+_1']); self.assertEqual([f.stem for f in bodies.Catalogue(True).f], ['top_TBSE-X_3', 'top_TBSE_2', 'top_TBSE Bara_4']); self.assertEqual(bodies.installed(), {'rue'})

    def test_missing_body(self):
        """A man's outfit without TBSE, or an old FluxHD2: the user is told what to install."""
        with patch.object(bodies, 'DATA', self.d), patch.object(men.config, 'guess_folders', lambda: ('', '')):
            men.require(False, False)
            for a, b, word in ((True, False, 'TBSE'), (False, True, 'FluxHD2')):
                with self.assertRaises(ValueError) as e: men.require(a, b)
                self.assertIn(word, str(e.exception))

    def test_crotch_is_closed(self):
        """A round hole at the crotch is filled, a hole elsewhere is not."""
        a = np.linspace(0, 2 * np.pi, 13)[:-1]; ring = lambda r, y: np.c_[r * np.cos(a), y + r * np.sin(a), np.full(12, .08)]; T = np.array([t for i in range(12) for j in [(i + 1) % 12] for t in ((i, j, 12 + j), (i, 12 + j, 12 + i))])
        for y, more in ((.9, 1), (.5, 0)):
            P = np.concatenate([ring(.02, y), ring(.09, y)]); skin = dict(P=P, T=T, W=np.ones((24, 1)), bone_names=['j_kosi'], UV=P[:, :2]); self.assertEqual(len(men._outlines(skin)), 2); p = men._filled(skin); self.assertEqual(len(p['P']) - 24, 2 * more)       # this ring has two rims

    def test_shapes_remember_the_race(self): s = Shapes(['Male'], '0101'); self.assertEqual((s, s.race, json.dumps(s)), (['Male'], '0101', '["Male"]'))

    def test_window(self):
        """The destination follows the outfit, and can be changed: any outfit can go to a woman or to a man."""
        from lalaweave.interface import MEN, OTOPOP, WOMEN, MainWindow
        from lalaweave.widgets import QApplication, application
        self.app = QApplication.instance() or application(); w = MainWindow(); w.pack = SimpleNamespace(race='0101', is_oto=False); w.fill_goal(); self.assertEqual((w.goal(), w.goal().race), (['Male'], '0101')); self.assertTrue(all(c.isHidden() for c in w.c_shapes.values()))
        w.destination.setCurrentIndex(w.destination.findData(WOMEN)); self.assertEqual((w.goal(), w.goal().race), (list(bodies.SHAPES), '0101')); w.destination.setCurrentIndex(w.destination.findData(OTOPOP)); self.assertEqual(w.goal(), ['Otopop'])
        w.pack = SimpleNamespace(race='0201', is_oto=False); w.fill_goal(); self.assertEqual(w.goal(), list(bodies.SHAPES)); w.destination.setCurrentIndex(w.destination.findData(MEN)); self.assertEqual((w.goal(), w.goal().race), (['Male'], '0201')); w.close()


if __name__ == '__main__': unittest.main()
