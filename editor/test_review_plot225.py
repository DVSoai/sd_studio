"""FE09. No account, external request or change to saved studio settings."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

from PySide6.QtCore import QEvent, Qt
from PySide6.QtWidgets import QApplication
from review_dialog import ReviewDialog
from review_language import layer_language
from review_plot import MAX_PLOT_CONTEXT, MAX_TXT, ReviewPlotDialog, read_context
from review_selection import SourceObjectSelectionDialog
from timeline_project import Clip, TimelineProject


class ReviewPlot225(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        env = patch.dict(os.environ, LOCALAPPDATA=tmp.name)
        env.start()
        self.addCleanup(env.stop)

    def dialog(self, w):
        w.setAttribute(Qt.WA_DontShowOnScreen)
        self.addCleanup(self.app.sendPostedEvents, w, QEvent.Type.DeferredDelete)
        self.addCleanup(w.deleteLater)
        w.show()
        self.app.processEvents()
        return w

    def test_decoding_and_binary_rejection(self):
        path = self.root / "notes.txt"
        for codec in ("utf-8-sig", "utf-16", "cp1258"):
            path.write_bytes("  Nga\u0300y\r\nmai ".encode(codec))
            self.assertEqual(read_context(path), "Ngày\nmai")
        for data in (b"\x00data", b"   ", b"x" * (MAX_TXT + 1)):
            path.write_bytes(data)
            with self.assertRaises(ValueError):
                read_context(path)

    def test_paragraphs_and_xml(self):
        path = self.root / "notes.docx"
        paragraph = "<p><r><t>xin</t><tab/><t>chào</t><br/><t>bạn</t></r></p>"
        xml = '<document xmlns="urn:word">' + paragraph * 2 + '</document>'
        with ZipFile(path, "w") as doc:
            doc.writestr("word/document.xml", xml)
        self.assertEqual(read_context(path), "xin\tchào\nbạn\nxin\tchào\nbạn")
        with ZipFile(path, "w") as doc:
            doc.writestr("word/document.xml", ("<!DOCTYPE document>"+xml).encode("utf-16"))
        with self.assertRaises(ValueError):
            read_context(path)

    def test_import_is_atomic(self):
        d = self.dialog(ReviewPlotDialog(None, "Gốc"))
        a, b = self.root/"a.txt", self.root/"b.txt"
        a.write_text("Một", encoding="utf8")
        b.write_text("Hai", encoding="utf-16")
        with patch("review_plot.QFileDialog.getOpenFileNames", return_value=([str(a), str(b)], "")):
            d.import_files()
            draft = d.editor.toPlainText()
            self.assertEqual(draft, "Gốc\n\nMột\n\nHai")
            b.write_text("b" * MAX_PLOT_CONTEXT)
            with patch("review_plot.QMessageBox.warning") as warn:
                d.import_files()
                warn.assert_called_once()
            self.assertEqual(d.editor.toPlainText(), draft)
        d.reject()
        self.assertEqual(d.context, "Gốc")

    def test_context_limit(self):
        d = self.dialog(ReviewPlotDialog(None, ""))
        d.editor.setPlainText("a" * (MAX_PLOT_CONTEXT + 1))
        self.assertFalse(d.apply.isEnabled())
        d.accept()
        self.assertEqual(d.context, "")
        d.editor.setPlainText("a" * MAX_PLOT_CONTEXT)
        d.apply.click()
        self.assertEqual(len(d.context), MAX_PLOT_CONTEXT)

    def test_language_summary(self):
        self.assertIn("Chưa đủ", layer_language(["SD", "17"]))
        self.assertIn("Đa ngôn ngữ", layer_language(["Xin chào", "Hello"]))
        self.assertIn("Tiếng Trung", layer_language(["春天来了"]))
        self.assertIn("Tiếng Nhật", layer_language(["春が来た"]))

    def test_mode_context_and_output(self):
        p = TimelineProject("Kiểm tra")
        item = p.add_text("Xin chào", "Segoe UI", "#ffffff", 8000, p.add_track(), 0)
        d = self.dialog(ReviewDialog(None, p, item, [], self.root))
        self.assertIn("Tiếng Việt", d.detected.text())
        self.assertFalse(d.language.isVisible())
        d.review_kind.setCurrentIndex(1)
        self.assertIn("Tóm tắt", d.kind_hint.text())
        d.subtitle_lines.setCurrentIndex(1)
        d.plot_context = "Người đưa thư trở về."
        d.refresh_settings()
        clips, options = d.job()
        self.assertEqual(clips, [item])
        self.assertEqual(options.review_mode, "summary")
        self.assertEqual((options.subtitle_lines, options.subtitle_width), (2, p.width))
        self.assertTrue(options.context.endswith(d.plot_context))
        self.assertEqual(d.scroll.horizontalScrollBar().maximum(), 0)
        self.assertFalse((self.root / "SD Studio/Profile/review-context.txt").exists())

    def selection_fixture(self):
        p = TimelineProject("Tác vụ thử")
        track = p.add_track()
        track.name = "Layer 4"
        a = p.add_text("SD", "Segoe UI", "#ffffff", 2200, track, 0)
        b = p.add_text("Trời\nmưa", "Segoe UI", "#ffffff", 1700, track, 3100)
        b.subtitle_continues = True
        c = p.add_text("Khác", "Segoe UI", "#ffffff", 700, p.add_track(), 0)
        video = Clip("media", track.id, str(self.root/"new.mp4"), "video", 3000,
                     61000, has_audio=True)
        p.clips.append(video)
        return self.dialog(ReviewDialog(None, p, a, [], self.root)), a, b, c, video

    def test_selection_filter_and_all_rows(self):
        parent, a, b, _, _ = self.selection_fixture()
        d = self.dialog(SourceObjectSelectionDialog(
            parent, "Layer 4", [a, b], {a.id}, media=False, activity="Review phim"))
        self.assertEqual(d.windowTitle(), "Tùy chỉnh chọn đối tượng")
        self.assertEqual(d.tree.topLevelItem(0).text(1), "00:00:00.000 – 00:00:02.200")
        for query in ("  TRỜI mưa ", "Phụ đề 2", "00:00:03.100"):
            d.search.setText(query)
            self.assertEqual([r.isHidden() for r in d.rows()], [True, False])
        d.select_none.click()
        self.assertFalse(d.apply.isEnabled())
        d.accept()
        self.assertTrue(d.isVisible())
        d.select_all.click()
        self.assertEqual(d.count.text(), "Đã chọn 2 / 2 đối tượng")
        d.apply.click()
        self.assertEqual(d.selected_ids, {a.id, b.id})

    def test_selection_layer_scope_and_continuation(self):
        d, a, b, c, media = self.selection_fixture()

        def keep_second(modal):
            modal.tree.topLevelItem(0).setCheckState(0, Qt.Unchecked)
            modal.apply.click()
            return modal.result()

        with patch.object(SourceObjectSelectionDialog, "exec", keep_second):
            d.edit_selection()
        selected, _ = d.job()
        self.assertEqual([(x.id, x.start, x.subtitle_continues) for x in selected],
                         [(b.id, 3100, False)])
        self.assertTrue(b.subtitle_continues)
        d.layer.setCurrentIndex(d.layer.findData(c.track))
        self.assertEqual(d.checked_ids(), {c.id})
        d.select_mode("audio")
        self.assertEqual(d.checked_ids(), {media.id})
        d.select_mode("subtitles")
        self.assertEqual(d.checked_ids(), {b.id})

        def choose_all(modal):
            self.assertEqual(modal.checked_ids(), {b.id})
            modal.select_all.click()
            if cancel:
                modal.reject()
            else:
                modal.accept()
            return modal.result()

        for cancel in (True, False):
            with patch.object(SourceObjectSelectionDialog, "exec", choose_all):
                d.edit_selection()
            self.assertEqual(d.checked_ids(), {b.id} if cancel else {a.id, b.id})
        self.assertFalse(d.choices)
        self.assertEqual(d.job()[0], [a, b])

    def test_selection_media(self):
        d, *_, media = self.selection_fixture()
        d.select_mode("audio")

        def inspect(modal):
            self.assertEqual(modal.tree.headerItem().text(2), "Tên tệp")
            row = modal.tree.topLevelItem(0)
            self.assertEqual(row.text(2), "new.mp4")
            self.assertEqual(row.toolTip(2), media.path)
            self.assertEqual(row.text(1), "00:01:01.000 – 00:01:04.000")
            modal.search.setText("NEW.MP4")
            self.assertFalse(row.isHidden())
            modal.reject()
            return modal.result()

        with patch.object(SourceObjectSelectionDialog, "exec", inspect):
            d.edit_selection()

