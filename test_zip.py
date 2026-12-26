import tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile
from lalaweave import interface as ui

class ZipLibrary(unittest.TestCase):
    def test_members(self):
        app = ui.QApplication.instance() or ui.application()
        with tempfile.TemporaryDirectory() as d, patch.object(ui.config,'read_data',return_value={'last_folder':d}), patch.object(ui.config,'write_data'):
            path = Path(d)/'Test.ZIP'
            with ZipFile(path,'w') as z:
                for n in ['A/mod.PMP','B/mod.PMP','__MACOSX/._mod.PMP','readme']:
                    z.writestr(n,b'')
            (Path(d)/'bad.zip').write_bytes(b'not zip')
            (Path(d)/'single.pmp').touch()
            w = ui.MainWindow()
            w.list_files()
            self.assertEqual(w.files.count(),3)
            w.filter.setText('B/mod')
            with patch.object(ui,'read_pack') as read, patch.object(w,'run_job',side_effect=lambda fn,*a:fn(None)):
                w.open_selected()
                read.assert_called_once_with(str(path),'B/mod.PMP')
                with patch.object(ui.QInputDialog,'getItem',return_value=('',False)):
                    w.load_mod(path)
                self.assertEqual(read.call_count,1)
                with patch.object(ui.QInputDialog,'getItem',return_value=('A/mod.PMP',True)):
                    w.load_mod(path)
                read.assert_called_with(path,'A/mod.PMP')
            w.close()
