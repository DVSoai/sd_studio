import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PySide6.QtGui import QIcon
from PySide6.QtCore import Qt, QPoint
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from subtitle_document import Cue, caption_text, read_srt, parse_time
from subtitle_page import SubtitlePage


class SubtitleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def icon(self,*args):
        return QIcon()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.events = []
        self.w = SubtitlePage(self,self.events.append,self.dir/'draft.json')
        self.w.setAttribute(Qt.WA_DontShowOnScreen)
        self.w.resize(1090,640)
        self.w.show()
        self.app.processEvents()

    def tearDown(self):
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()
        self.tmp.cleanup()

    def test_history(self):
        w = self.w
        w.add()
        w.text.setPlainText("Chào bạn")
        w.seek(800)
        w.split_btn.click()
        self.assertEqual(w.rows,[Cue(0,800,'Chào bạn'),Cue(800,2200,'Chào bạn')])
        w.undo.click()
        self.assertEqual(len(w.rows),1)
        w.redo.click()
        w.delete_btn.click()
        self.assertEqual(w.rows,[Cue(0,800,'Chào bạn')])
        w.inputs[1].setText('00:00:00.000')
        w.apply_btn.click()
        self.assertEqual(w.rows[0].end,800)

    def test_drag(self):
        w = self.w
        w.add()
        surface = w.line.viewport()
        for x,y in [(174,204),(2,44),(117,143)]:
            QTest.mousePress(surface,Qt.LeftButton,pos=QPoint(x,45))
            QTest.mouseMove(surface,QPoint(y,45))
            QTest.mouseRelease(surface,Qt.LeftButton,pos=QPoint(y,45))
        self.assertEqual(w.rows[0],Cue(800,2900,''))
        w.seek(1000)
        w.add()
        self.assertEqual(w.line.lanes,[0,1])

    def test_paste_and_draft(self):
        w = self.w
        w.seek(220)
        with patch('subtitle_page.QInputDialog.getMultiLineText',return_value=('Xin\n\nchào',True)):
            w.paste()
        self.assertEqual(w.rows[1],Cue(2720,5220,'chào'))
        w.margin.setValue(109)
        w.save()
        w.rows.clear()
        w.restore()
        self.assertEqual(w.rows[0],Cue(220,2720,'Xin'))
        self.assertEqual(w.styling()['margin'],109)

    def test_files(self):
        w = self.w
        w.change([Cue(100,1900,'Việt\nNam'),Cue(100,1300,'')],0)
        self.assertEqual(read_srt(caption_text(w.rows)),w.rows[:1])
        self.assertEqual(parse_time("00:01:02,075"),62075)
        path = self.dir/'a.ass'
        w.stage_export(path)
        self.assertIn(r'Việt\NNam',path.read_text(encoding="utf-8-sig"))
        w.media = str(self.dir/'a.wav')
        Path(w.media).write_bytes(b'reference')
        with self.assertRaises(ValueError):
            w.stage_export(path,dict(engine='google'))
        self.assertEqual(Path(w.media).read_bytes(),b'reference')

    def test_failed_voice_preserves_original(self):
        w = self.w
        path = self.dir/'a.srt'
        path.write_bytes(b'original')
        w.change([Cue(0,2000,'Hello')],0)
        w.stage_export(path,dict(engine='google',speed=100,voice='google:en'))
        w.receive({'done':True})
        self.assertEqual(path.read_bytes(),b'original')
        self.assertTrue(w.body.isEnabled())
        self.assertFalse(path.with_suffix('.wav').exists())
