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
