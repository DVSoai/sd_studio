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

    def test_final_extension_and_reject_overwrite(self):
        w = self.w
        w.change([Cue(0,1000,'Lời thử')],0)
        raw = self.dir/'Bản thử.mp4'
        raw.write_bytes(b'media')
        final = raw.with_suffix('.ass')
        final.write_bytes(b'previous')
        from PySide6.QtWidgets import QMessageBox
        with patch('subtitle_page.QFileDialog.getSaveFileName',return_value=(str(raw),'Phụ đề có kiểu chữ ASS (*.ass)')), \
                patch.object(QMessageBox,'question',side_effect=[QMessageBox.No,QMessageBox.Yes]) as question:
            w.export()
            self.assertEqual(final.read_bytes(),b'previous')
            self.assertEqual(question.call_args.args[-1],QMessageBox.No)
            self.assertIn(final.name,question.call_args.args[2])
            w.export()
        self.assertEqual(raw.read_bytes(), b'media')
        self.assertIn('Dialogue: ',final.read_text('utf8'))
        self.assertEqual(w.file,str(final))

    def test_decline_wav_keeps_both(self):
        from PySide6.QtWidgets import QMessageBox
        w=self.w
        w.change([Cue(0,1000,'A')],0)
        dest=self.dir/'pair.srt'
        wav=dest.with_suffix('.wav')
        for p in (dest,wav):p.write_bytes(b'old')
        with patch('subtitle_page.QFileDialog.getSaveFileName',return_value=(str(dest),'Phụ đề SubRip (*.srt)')), \
                patch.object(QMessageBox,'question',side_effect=[QMessageBox.Yes,QMessageBox.No]) as q:
            w.export(dict(engine='configured'))
            self.assertEqual(q.call_count,2)
        self.assertIsNone(w.job)
        for p in (dest,wav):self.assertEqual(p.read_bytes(),b'old')

    def test_reference_link_rejected(self):
        w=self.w
        ref=self.dir/'ref.wav'
        ref.write_bytes(b'reference')
        w.media=str(ref)
        (self.dir/'link.wav').hardlink_to(ref)
        with self.assertRaises(ValueError):
            w.stage_export(self.dir/'link.srt',dict(engine='configured'))
        self.assertEqual(ref.read_bytes(),b'reference')

    def test_race_and_rollback(self):
        w=self.w
        w.change([Cue(0,1000,'Hello')],0)
        dest=self.dir/'a.srt'
        wav=dest.with_suffix('.wav')
        dest.write_bytes(b'previous')
        w.stage_export(dest,dict(engine='configured'))
        wav.write_bytes(b'created while busy')
        w.receive(dict(done=True))
        self.assertEqual(wav.read_bytes(),b'created while busy')
        self.assertEqual(dest.read_bytes(),b'previous')
        w.stage_export(dest,dict(engine='configured'))
        (Path(w.stage.name)/'source.wav').write_bytes(b'new')
        original=Path.replace
        def fail(src,target):
            if src.name=='source.wav':raise PermissionError('busy')
            return original(src,target)
        with patch.object(Path,'replace',fail):
            w.receive(dict(done=True))
        self.assertEqual(wav.read_bytes(),b'created while busy')
        self.assertEqual(dest.read_bytes(),b'previous')

    def test_blank_style_and_literal_characters(self):
        w=self.w
        style=dict(w.styling(),font=' , ',fill='#ab32cd')
        cues=[Cue(105,915,'  Tiếng Việt\r\n{\\b1}  '),Cue(0,1000,'   ')]
        ass=caption_text(cues,style)
        self.assertIn('Default,Arial,64,&H00CD32AB',ass)
        self.assertIn(r'Tiếng Việt\N｛＼b1｝',ass)
        self.assertIn('00:00:00.10,00:00:00.92',ass)
        self.assertEqual(ass.count('Dialogue:'),1)
        self.assertEqual(read_srt(caption_text(cues))[0].text,'Tiếng Việt\n{\\b1}')
        with self.assertRaises(ValueError):w.stage_export(self.dir/'a.txt')

    def test_pages_continuations(self):
        from auto_subtitles import format_subtitle_cues
        data=[(0,1000,'A\nBB\nCCC\nDDDD'),(1000,1300,' '),(2000,1800,'B')]
        for limit,expected in ((0,4),(1,4),(2,2),(3,2),(10,2)):
            rows=format_subtitle_cues(data,54,1280,max_lines=limit,mark_continuations=True)
            self.assertEqual(len(rows),expected)
            self.assertEqual(rows.continuations,set(range(expected-1)))
            self.assertEqual(rows[-1][1],1000)
            self.assertTrue(all(a[1]==b[0] for a,b in zip(rows,rows[1:])))
        self.assertEqual(format_subtitle_cues(data,54,1280,max_lines=2),
                         [(0,300,'A\nBB'),(300,1000,'CCC\nDDDD')])
        self.assertFalse(format_subtitle_cues(data,54).continuations)

    def test_same_start_and_unicode(self):
        from auto_subtitles import format_subtitle_cues
        rows=format_subtitle_cues([(0,700,'BB'),(0,600,'😀'),(300,800,'越南')],54,1280)
        self.assertEqual(rows,[(0,100,'😀'),(100,300,'BB'),(300,800,'越南')])

    def test_logo_exclusion(self):
        from types import SimpleNamespace
        from subtitle_tracks import export_srt
        from auto_subtitles import generate_subtitles
        clips=[SimpleNamespace(kind='text',start=0,end=2000,text=k,**{k:{}})
               for k in ('logo','watermark','waveform')]
        clips.append(SimpleNamespace(kind='text',start=100,end=500,text='Chào'))
        dest=self.dir/'timeline.srt'
        export_srt(dest,clips)
        self.assertEqual(read_srt(dest.read_text('utf8')),[Cue(100,500,'Chào')])
        self.assertEqual(generate_subtitles(clips,False,'vi','',None),[(100,500,'Chào')])
        with self.assertRaises(FileExistsError):export_srt(dest,clips)

    def test_group_only_same_speaker(self):
        from editor_speech import phrases
        a=dict(start=0,end=1000,text="Một.",indices=[0],continues=True,speaker="A")
        b=dict(start=1000,end=2000,text="Hai.",indices=[1],speaker="A")
        self.assertEqual(len(phrases([a,b])),1)
        self.assertEqual(len(phrases([a,dict(b,speaker="B")])),2)
        self.assertEqual(len(phrases([dict(a,continues=False),b])),2)
