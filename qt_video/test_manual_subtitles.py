"""Reference cases for the two manual subtitle tools in build 224."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox, QPushButton
from manual_subtitles import (LANGUAGES, Hero, TranscriptPage, SubtitleWorkspace,
                              SubtitleEditDialog, source_lines)


class ManualTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.path = self.root/"Phim 01.srt"
        self.data = ("1\n00:00:04.008 --> 00:00:05,999\nXin chào\nbạn\n\n"
                     "2\n00:00:00,123 --> 00:00:00,132\nVâng\n")
        self.path.write_text(self.data,"utf-8-sig")
        self.msg = self.enterContext(patch.object(QMessageBox,"information"))
        self.shelf = self.enterContext(patch("media_picker.remember"))
        self.w = SubtitleWorkspace(self.root)
        self.addCleanup(self.w.deleteLater)

    def load(self):
        self.w.source.setText(str(self.path))
        self.w.load_source()

    def test_defaults(self):
        self.assertEqual(self.w.source_language.count(),16)
        self.assertEqual(self.w.source_language.currentData(),"zh")
        self.assertEqual(self.w.context.count(),5)
        self.assertEqual(self.w.selected_targets(),[("vi","Tiếng Việt")])
        self.assertEqual(self.w.table.item(0,1).text(),"Chưa chọn SRT")
        self.assertFalse(self.w.findChild(Hero).art.isNull())
        for b in self.w.findChildren(QPushButton):
            if b.text() in ("Chọn thư mục","Chọn tệp","Mở thư mục","Lưu các bản SRT"):
                self.assertFalse(b.icon().isNull())

    def test_full_export(self):
        self.load()
        self.w.set_all_targets(True)
        self.assertEqual(self.w.table.rowCount(),16)
        self.w.drafts = {code:["Câu hai\n第二行","Câu thứ nhất"] for code,_ in LANGUAGES}
        self.w.save_subtitles()
        self.shelf.assert_called_once()
        kind,files = self.shelf.call_args.args
        self.assertEqual(kind,3)
        self.assertEqual(len(files),16)
        for code,_ in LANGUAGES:
            path = self.root/f"Phim 01.{code}.srt"
            self.assertIn(path,files)
            self.assertTrue(path.read_bytes().startswith(b"\xef\xbb\xbf"))
            self.assertEqual(source_lines(path),[(123,132,"Câu thứ nhất"),(4008,5999,"Câu hai\n第二行")])
        self.assertEqual(self.path.read_text("utf-8-sig"),self.data)

    def test_incomplete(self):
        self.load()
        self.w.targets["zh-Hant"].setChecked(True)
        self.w.drafts["vi"] = ["Một"," "]
        self.w.save_subtitles()
        self.assertEqual(self.msg.call_args.args[1],"Bản dịch chưa hoàn tất")
        dest = self.root/"本 dịch"
        self.w.output_folder.setText(str(dest))
        self.w.drafts["zh-Hant"] = ["甲","乙"]
        self.w.save_subtitles()
        self.assertEqual([p.name for p in dest.iterdir()],["Phim 01.zh-Hant.srt"])
        self.w.set_all_targets(False)
        self.w.save_subtitles()
        self.assertEqual(self.msg.call_args.args[1],"Chưa chọn ngôn ngữ")

    def test_drafts(self):
        self.load()
        self.w.drafts["vi"] = ["I","II"]
        self.w.set_all_targets(False)
        self.w.targets["vi"].setChecked(True)
        self.assertEqual(self.w.table.item(0,1).text(),"2/2 câu")
        self.path.write_text(self.data.replace("Vâng","Khác"),"utf-8-sig")
        self.load()
        self.assertEqual(self.w.drafts["vi"],["I","II"])
        self.path.write_text(self.data.split("\n\n")[0],"utf-8-sig")
        self.load()
        self.assertFalse(self.w.drafts)

    def test_table_edit(self):
        self.load()
        seen = []
        def fill(accept):
            d = QApplication.activeModalWidget()
            if not isinstance(d,SubtitleEditDialog):
                if d:
                    d.reject()
                return
            flags = [bool(d.table.item(0,i).flags() & Qt.ItemIsEditable) for i in range(3)]
            seen.append((flags,d.table.rowHeight(0),d.table.item(0,2).text()))
            d.table.item(0,2).setText("  Bình minh  " if accept else "Hủy")
            d.accept() if accept else d.reject()
        for accept in (True,False):
            QTimer.singleShot(50,lambda a=accept:fill(a))
            self.w.edit_target(0)
        self.assertEqual(seen,[([False,False,True],62,""),([False,False,True],62,"Bình minh")])
        self.assertEqual(self.w.drafts["vi"],["Bình minh",""])

    def test_invalid_source(self):
        self.load()
        self.path.write_text("1\ninvalid --> 00:00:00,123\nBad\n","utf8")
        self.load()
        self.assertFalse(self.w.layers)
        self.w.save_subtitles()
        self.assertEqual(self.msg.call_args.args[1],"Chưa có SRT")
        self.shelf.assert_not_called()

    def test_transcript(self):
        t = TranscriptPage(self.root)
        self.addCleanup(t.deleteLater)
        self.assertFalse(t.findChild(Hero).art.isNull())
        target = self.root/"lời thoại.txt"
        with patch.object(QFileDialog,"getSaveFileName",return_value=(str(target),"")) as save:
            t.save()
            save.assert_not_called()
            t.text.setPlainText("  Chào bạn!\n你好。")
            t.save()
            self.assertEqual(target.read_bytes(),"  Chào bạn!\n你好。".encode("utf-8-sig"))
        with patch("manual_subtitles.QDesktopServices.openUrl",return_value=True) as opened:
            t.source.setText(str(target))
            t.play()
            opened.assert_not_called()
            wav = Path(__file__).resolve().parents[1]/"bin/sd-guest-sample.wav"
            if wav.is_file():
                t.source.setText(str(wav))
                t.play()
                self.assertEqual(Path(opened.call_args.args[0].toLocalFile()),wav)

    def test_keep_existing(self):
        self.load()
        self.w.drafts["vi"] = ["A","B"]
        target = self.root/"Phim 01.vi.srt"
        target.write_bytes(b"keep")
        with patch.object(QMessageBox,"question",return_value=QMessageBox.No):
            self.w.save_subtitles()
        self.assertEqual(target.read_bytes(),b"keep")
        self.shelf.assert_not_called()


if __name__=="__main__":
    unittest.main()
