import json
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile
from lalaweave import interface as ui
from lalaweave.pack import Pack


class Otopop(unittest.TestCase):
    def test_source_and_goal(self):
        app = ui.QApplication.instance() or ui.application()
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / 'mixed.pmp'
            with ZipFile(source, 'w') as z:
                files = {}
                for race in ('0201', '1101', '1201'):
                    files[f'chara/equipment/e1234/model/c{race}e1234_top.mdl'] = race
                    z.writestr(race, b'mt_c1101b0001_g.mtrl' if race != '0201' else b'')
                z.writestr('meta.json', json.dumps(dict(FileVersion=4, DefaultData=dict(Files=files))))
            p = Pack(source)
            self.assertTrue(p.is_oto)
            self.assertEqual([o['file_path'] for o in p.options['top']], ['1201'])
            w = ui.MainWindow()
            w.destination.setCurrentText('Otopop')
            self.assertEqual(w.goal(), ['Otopop'])
            w.pack = p
            w.fill_goal()
            self.assertFalse(w.destination.isEnabled())
            self.assertEqual(w.goal(), list(ui.SHAPES))
            w.close()
            p.z.close()

    def test_other_lalafell_bodies_are_left_out(self):
        """A mod made for the body of the game, Otopop and another one: only Otopop can be converted."""
        path = lambda pl: f'chara/equipment/e1234/model/c1101e1234_{pl}.mdl'
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / 'several.pmp'
            with ZipFile(source, 'w') as z:
                options = []
                for name, skin in (('Vanilla', b'a'), ('Otopop', b'g'), ('Other', b'b')):
                    z.writestr(name + '_top', b'mt_c1101b0001_' + skin + b'.mtrl'); z.writestr(name + '_sho', b'shoes without skin')
                    options.append(dict(Name=name, Files={path('top'): name + '_top', path('sho'): name + '_sho'}))
                z.writestr('necklace', b'')
                options.append(dict(Name='Choker', Files={'chara/accessory/a0106/model/c1101a0106_nek.mdl': 'necklace'}))
                z.writestr('meta.json', json.dumps(dict(FileVersion=4, Groups=[dict(Name='Races', Type='Multi', Options=options)])))
            p = Pack(source)
            self.assertEqual({k: [o['title'] for o in l] for k, l in p.options.items()}, dict(top=['Otopop'], sho=['Otopop'], nek=['Choker']))
            p.z.close()
