import os
import unittest
from unittest.mock import Mock
from PySide6.QtTest import QTest
from PySide6.QtCore import QPoint, Qt
from lalaweave import interface as ui


@unittest.skipUnless(os.getenv('QT_QPA_PLATFORM') == 'offscreen', 'offscreen Qt')
class Sliders(unittest.TestCase):
    def test_force(self):
        app = ui.QApplication.instance() or ui.application()
        w = ui.MainWindow()
        w.sel = ('top:1', 0)
        w.tool = 'hang'
        w._drawing = lambda _: ui.QPixmap()
        w.preview = Mock()
        w._settings()
        q = w.card.findChild(ui.QSlider)
        b = w.inputs['v']
        self.assertEqual((q.minimum(),q.value(),q.maximum()), (0,12,18))
        self.assertEqual(w.edit()['amount'],70)
        q.setParent(None)
        q.resize(320,36)
        q.show()
        app.processEvents()
        QTest.mousePress(q, Qt.LeftButton, pos=QPoint(210,18))
        QTest.mouseMove(q,QPoint(319,18))
        QTest.mouseRelease(q,Qt.LeftButton,pos=QPoint(319,18))
        self.assertEqual(w.edit()['amount'],100)
        QTest.keyClick(q, Qt.Key_Left)
        self.assertEqual(b.value(),95)
        b.setValue(10)
        self.assertEqual(q.value(),0)
        b.setValue(70)
        self.assertEqual(q.value(),12)
        QTest.qWait(450)
        w.preview.assert_called_once()
        q.close()
        w.close()
