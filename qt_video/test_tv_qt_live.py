"""Opt-in real Phim truyền hình selection, progress, and result test (isolated queue)."""
import os
import sys
import tempfile
from pathlib import Path
import json
import time

os.environ["QT_QPA_PLATFORM"] = "windows"
root = Path(__file__).resolve().parents[1] / "bin"
release = root / "Release"
sys.path.insert(0, str(release/"qt_video"))
from video_page import QApplication, VideoPage, Episodes, QTimer, QPushButton, QPlainTextEdit

state = Path(tempfile.mkdtemp(prefix="tv-qt-", dir=root))
print(state)
os.environ["SD_STUDIO_QT_VIDEO_TEST_STATE"] = str(state)
app = QApplication([])
app.setQuitOnLastWindowClosed(False)
page = VideoPage(release/"SD Studio.exe")
page.loaded_once = True
page.resize(1728,940)
page.show()
page.sources["Phim truyền hình"].click()
def wait_catalog():
    deadline = time.monotonic()+60
    while page.catalog_pending and time.monotonic()<deadline:
        app.processEvents()
        time.sleep(.01)
    assert page.series, page.status.text()
    app.processEvents()
wait_catalog()
assert page.source=="Phim truyền hình" and len(page.series)==16 and page.grid.count()==16
until=time.monotonic()+2
while time.monotonic()<until:
    app.processEvents()
    time.sleep(.01)
page.grab().save(str(state/"catalog.png"))
from PySide6.QtWidgets import QComboBox
assert not any(w.isVisible() and w.findText("Anime · Dub")>=0 for w in page.findChildren(QComboBox))
assert any(b.text()=="Phim bộ" and b.isChecked() and not b.isEnabled() for b in page.findChildren(QPushButton))
assert not page.topic_button.isEnabled()
from PySide6.QtWidgets import QLineEdit
from PySide6.QtCore import Qt
def search():
    dialog=app.activeModalWidget()
    dialog.grab().save(str(state/"search.png"))
    dialog.findChild(QLineEdit).setText("Bluey")
    next(b for b in dialog.findChildren(QPushButton) if b.text()=="Tìm video").click()
QTimer.singleShot(200,search)
page.search_now()
wait_catalog()
print(page.query,[(x["id"],x["title"]) for x in page.series[:4]])
assert any("bluey" in x["original"].lower() for x in page.series)

series = page.series[0]
assert series["cover"] and series["episodes"]>0
started = time.monotonic()
timer = QTimer()
def poll():
    if time.monotonic()-started > 360:
        app.exit(1)
        return
    for w in app.topLevelWidgets():
        if not w.isVisible():
            continue
        if isinstance(w,Episodes):
            if time.monotonic()-started<2:
                continue
            assert w.table.horizontalHeaderItem(2).textAlignment() == Qt.AlignCenter
            assert all(w.table.item(row,2).textAlignment()==Qt.AlignCenter for row in range(w.table.rowCount()))
            assert len(w.episodes)==153 and w.visible_rows==50 and w.season.count()==4
            w.season.setCurrentIndex(2)
            assert len(w.matching)==52 and w.episodes[w.matching[0]]["title"]=="Dance Mode"
            assert len(w.selected_numbers())==50
            w.more_rows()
            assert w.visible_rows==52
            w.range.setText("1-2")
            w.check_range()
            assert w.selected_numbers()==[53,54]
            w.season.setCurrentIndex(0)
            w.range.setText("1")
            w.check_range()
            w.grab().save(str(state/"episodes.png"))
            print("Selected",w.selected_numbers())
            if w.selected_numbers()!=[1]:
                w.reject()
                app.exit(1)
                return
            next(b for b in w.findChildren(QPushButton) if b.text()=="Tải ngay").click()
        elif w.windowTitle()=="Tiến độ tải video" and 0<w.bar.value()<100:
            if not (state/"progress.png").exists():
                assert w.name=="Bluey - S01E01" and w.meta.text()=="www.tvmaze.com"
                assert w.table.focusPolicy() == Qt.NoFocus
                assert not w.table.findChildren(QLineEdit)
                w.grab().save(str(state/"progress.png"))
        elif w.windowTitle()=="Kết quả tải video":
            timer.stop()
            success = "Đã tải xong video" in [l.text() for l in w.findChildren(__import__("PySide6.QtWidgets",fromlist=["QLabel"]).QLabel)]
            w.grab().save(str(state/"result.png"))
            print(w.findChild(QPlainTextEdit).toPlainText())
            app.exit(0 if success else 1)
timer.timeout.connect(poll)
timer.start(150)
page.show_episodes(series)
assert app.exec()==0
while page.workers:
    app.processEvents()
jobs=json.loads((state/"film-queue.json").read_text("utf-8-sig"))
assert [j["Status"] for j in jobs]==["Hoàn tất"],jobs
assert jobs[0]["Url"].endswith("?season=1&episode=1")
assert "S01E01" in jobs[0]["Path"]
assert Path(jobs[0]["Path"]).exists()
assert (state/"progress.png").exists()
print("PASS real Phim truyền hình Qt")
