"""Run with a desktop OpenGL context."""
import os
import unittest
import numpy as np
from unittest.mock import patch
from lalaweave import interface as ui


class ComparisonTest(unittest.TestCase):
    @unittest.skipUnless(os.getenv('TRAME_TEST_GL'), 'requires OpenGL')
    def test_comparison_after_job(self):
        app = ui.QApplication.instance() or ui.application()
        w = ui.MainWindow()
        w.compare_box.click()
        self.assertTrue(w.v1.isHidden())
        w.X = {'top': np.array([[0.,.4,0.],[.1,.4,0.],[0.,.5,0.]])}
        def render(x):
            return [ui.renderer.RenderItem(x['top'], np.array([[0,1,2]]),
                    np.tile([0.,0.,1.],(3,1)),(.6,.4,.5))], ['top']
        w.render_items = render
        w.mode = lambda **kw: None
        seen = []
        def accept(dialog):
            seen.append(len(dialog.button_list))
            dialog.button_list[0].click()
        from PySide6.QtCore import QEventLoop
        loop = QEventLoop()
        def done(result):
            w.compare(result,'top',0)
            loop.quit()
        with patch.object(ui.QDialog,'exec',accept), patch.object(w,'show_error') as error:
            w.run_job(lambda job:[('Test',[],w.X)],done,'Preparing several versions',can_cancel=True)
            ui.QTimer.singleShot(4000,loop.quit)
            loop.exec()
            error.assert_not_called()
        self.assertEqual(seen,[2])
        self.assertFalse(w.busy)
        self.assertFalse(w.wait_timer.isActive())
        self.assertEqual(w.pages.currentWidget(),w.p_outfit)
        alert = object()
        def dismiss(dialog):
            button = next(b for b in dialog.findChildren(ui.QPushButton) if b.text() == ui.txt('False positive'))
            button.click()
            return dialog.result()
        with patch.object(ui.QDialog,'exec',dismiss), patch.object(w,'change_alert') as hide, patch.object(w,'do_edit') as edit:
            w.compare([], 'top', 0, alert)
            hide.assert_called_once_with(alert)
            edit.assert_not_called()
        w.close()
