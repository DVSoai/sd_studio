"""Opt-in real iQIYI selection, progress, and result test (isolated queue)."""
import os
import sys
import tempfile
from pathlib import Path
import json
import time

os.environ["QT_QPA_PLATFORM"] = "offscreen"
root = Path(__file__).resolve().parents[1] / "bin"
release = root / "Release"
sys.path.insert(0, str(release/"qt_video"))
from video_page import QApplication, VideoPage, Episodes, QTimer, QPushButton, QPlainTextEdit

state = Path(tempfile.mkdtemp(prefix="iqiyi-qt-", dir=root))
print(state)
os.environ["SD_STUDIO_QT_VIDEO_TEST_STATE"] = str(state)
app = QApplication([])
app.setQuitOnLastWindowClosed(False)
page = VideoPage(release/"SD Studio.exe")
page.loaded_once = True
page.resize(1728,940)
page.show()
page.sources["iQIYI"].click()
def wait_catalog():
    deadline = time.monotonic()+60
    while page.catalog_pending and time.monotonic()<deadline:
        app.processEvents()
        time.sleep(.01)
    assert page.series, page.status.text()
    app.processEvents()
wait_catalog()
assert page.source=="iQIYI" and len(page.series)==16 and page.grid.count()==16
page.grab().save(str(state/"catalog.png"))
from PySide6.QtWidgets import QLineEdit
def search():
    dialog=app.activeModalWidget()
    dialog.grab().save(str(state/"search.png"))
    dialog.findChild(QLineEdit).setText("Luo Xiaohei")
    next(b for b in dialog.findChildren(QPushButton) if b.text()=="Tìm video").click()
QTimer.singleShot(200,search)
page.search_now()
wait_catalog()
assert page.series[0]["id"]=="19rrk2kkw5"

series = page.series[0]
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
assert Path(jobs[0]["Path"]).exists()
assert (state/"progress.png").exists()
print("PASS real iQIYI Qt")
