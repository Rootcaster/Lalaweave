import os
import unittest
from unittest.mock import Mock
from lalaweave import interface as ui
from lalaweave.eta import Estimate


class Navigation(unittest.TestCase):
    @unittest.skipUnless(os.getenv('QT_QPA_PLATFORM') == 'offscreen', 'offscreen Qt')
    def test_return_from_project(self):
        app = ui.QApplication.instance() or ui.application()
        w = ui.MainWindow()
        w.sections.button(1).click()
        w.go_to(w.p_outfit)
        w.sel = ('top:0',1)
        w.p = Mock()
        back = next(b for b in w.footer.findChildren(ui.QPushButton) if ui.txt('Library') in b.text())
        back.click()
        w.p.save_project.assert_called_once()
        self.assertIs(w.pages.currentWidget(), w.p_home)
        self.assertEqual(w.library.currentIndex(), 0)
        self.assertEqual(w.sections.checkedId(), 0)
        w.close()

    def test_countdown(self):
        e = Estimate([30,40,90])
        self.assertIn('00:30',e.update(10,0,100))
        self.assertIn('00:29',e.update(11,0,101))
        self.assertIn(ui.txt('Taking longer than expected · still working'),e.update(42,0,132))
        self.assertIn('00:',e.update(43,.5,133))
