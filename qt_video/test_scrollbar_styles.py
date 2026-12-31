"""Exercise each dark Qt scrollbar style separately, including optional dialog overrides."""
import os
import unittest
from pathlib import Path
from types import CodeType

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QDialog, QScrollBar, QVBoxLayout

ROOT = Path(__file__).resolve().parents[1]


def style_strings(code):
    # Keep local and dialog-specific styles separate. A TV-only rule should
    # never hide a regression in the default download page.
    for value in code.co_consts:
        if isinstance(value, CodeType):
            yield from style_strings(value)
        elif isinstance(value, str) and "QScrollBar" in value and "::handle" in value:
            yield value


class ScrollbarStyles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.archive = None
        if os.environ.get("SD_TEST_RELEASE") == "1":
            from PyInstaller.archive.readers import CArchiveReader
            exe = ROOT / "bin/Release/SD Studio.exe"
            cls.archive = CArchiveReader(str(exe)).open_embedded_archive("PYZ.pyz")

    def styles(self, name):
        if self.archive:
            code = self.archive.extract(name)
        else:
            path = ROOT / ("editor" if name == "studio_editor" else "qt_video") / (name + ".py")
            code = compile(path.read_bytes(), str(path), "exec")
        styles = list(style_strings(code))
        self.assertTrue(styles, name)
        return styles

    def check_bar(self, root_id, sheet, orientation, override=""):
        dialog = QDialog(objectName=root_id)
        dialog.setAttribute(Qt.WA_DontShowOnScreen)
        dialog.setStyleSheet(sheet)
        bar = QScrollBar(orientation)
        if override:
            bar.setStyleSheet(override)
        QVBoxLayout(dialog).addWidget(bar)
        vertical = orientation == Qt.Vertical
        dialog.resize(*(80, 300) if vertical else (300, 80))
        bar.setRange(0, 100)
        bar.setPageStep(20)
        dialog.show()
        try:
            self.app.processEvents()
            for value in (0, 50, 100):
                bar.setValue(value)
                self.assertEqual(bar.value(), value)
                image = bar.grab().toImage()
                self.assertFalse(image.isNull())
                length = image.height() if vertical else image.width()
                # Sample both ends of the track away from the handle and arrows.
                positions = []
                if value > 0:
                    positions.extend(range(length // 10, length // 4))
                if value < 100:
                    positions.extend(range(3 * length // 4, 9 * length // 10))
                for pos in positions:
                    x, y = (image.width() // 2, pos) if vertical else (pos, image.height() // 2)
                    color = image.pixelColor(x, y)
                    self.assertFalse(color.alpha() > 0 and color.lightness() > 220,
                                     (value, pos, color.name()))
        finally:
            dialog.close()

    def test_dark_tracks(self):
        ids = {"assistant_chat": "chatRoot", "general_settings": "prefs", "picture_editor": "photo",
               "shelf_ui": "shelf", "studio_workspace": "desktop"}
        for name in ("assistant_chat", "comic_production", "general_settings", "media_picker",
                     "picture_editor", "resource_center", "studio_theme", "subtitle_page",
                     "shelf_ui", "fast_edit", "manga_page", "video_page", "link_dialog",
                     "studio_workspace", "automation_page", "comic_page", "studio_editor"):
            with self.subTest(module=name):
                styles = self.styles(name)
                base = styles[0]
                if name == "automation_page":
                    base = self.styles("subtitle_page")[0] + base
                self.assertTrue("QScrollBar:vertical" in base or "QScrollBar:horizontal" in base)
                for axis in (Qt.Vertical, Qt.Horizontal):
                    if axis == Qt.Horizontal and "QScrollBar:horizontal" not in base:
                        continue
                    if axis == Qt.Vertical and "QScrollBar:vertical" not in base:
                        continue
                    self.check_bar(ids.get(name, ""), base, axis)
                if name in ("fast_edit", "video_page"):
                    for local in styles[1:]:
                        self.check_bar(ids.get(name, ""), base, Qt.Vertical, local)
