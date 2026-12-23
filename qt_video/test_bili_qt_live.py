"""Opt-in real BiliBili selection, progress, and result test (isolated queue)."""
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

state = Path(tempfile.mkdtemp(prefix="bi-qt-", dir=root))
print(state)
os.environ["SD_STUDIO_QT_VIDEO_TEST_STATE"] = str(state)
app = QApplication([])
app.setQuitOnLastWindowClosed(False)
page = VideoPage(release/"SD Studio.exe")
page.loaded_once = True
page.resize(1728,940)
page.show()
page.sources["BiliBili"].click()
def wait_catalog():
    deadline = time.monotonic()+60
    while page.catalog_pending and time.monotonic()<deadline:
        app.processEvents()
        time.sleep(.01)
    assert page.series, page.status.text()
    app.processEvents()
wait_catalog()
from PySide6.QtWidgets import QLineEdit,QLabel,QMessageBox
def pump(seconds):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        app.processEvents()
        time.sleep(.02)
pump(1)
print(page.page_label.text(),page.grid.count())
page.grab().save(str(state/"catalog.png"))
assert page.grid.count() and page.find_button.isVisible()
assert len(page.series)==16
assert len([b for b in page.findChildren(QPushButton) if b.isVisible() and b.objectName()=="videoFilterButton" and not b.icon().isNull()])==10
def search():
    d=app.activeModalWidget()
    d.findChild(QLineEdit).setText("猫咪")
    next(b for b in d.findChildren(QPushButton) if b.text()=="Tìm / Quét").click()
QTimer.singleShot(150,search)
page.find_button.click()
wait_catalog()
print("search",len(page.series),page.series[0]["title"])
assert len(page.series)==16
pump(1)
page.grab().save(str(state/"search.png"))
def scan():
    dialog=app.activeModalWidget()
    dialog.findChild(QPlainTextEdit).setPlainText("https://www.bilibili.com/video/BV1qL4y1e7yM")
    dialog.grab().save(str(state/"link.png"))
    next(b for b in dialog.findChildren(QPushButton) if b.text()=="Quét kênh / bộ").click()
QTimer.singleShot(120,scan)
page.link_button.click()
wait_catalog()
assert len(page.series)==1 and page.series[0]["id"]=="BV1qL4y1e7yM"
print(page.series[0]["title"])
pump(1)
assert page.bi_count.isVisible()
for label,expected in [("Thêm hàng đợi",True),("Bỏ hàng đợi",False)]:
    card=page.grid.itemAt(0).widget()
    next(b for b in card.findChildren(QPushButton) if b.text()==label).click()
    pump(2)
    assert ("BV1qL4y1e7yM" in page.queued_ids)==expected
    print(label,"PASS")
def poll():
    for w in app.topLevelWidgets():
        if not w.isVisible():continue
        if isinstance(w,QMessageBox):
            print("message",w.text())
            w.reject()
            app.exit(2)
        if w.windowTitle()=="Tiến độ tải video" and 0<w.bar.value()<100:
            if not (state/"progress.png").exists():w.grab().save(str(state/"progress.png"))
        if w.windowTitle()=="Kết quả tải video":
            timer.stop()
            print([l.text() for l in w.findChildren(QLabel)])
            w.grab().save(str(state/"result.png"))
            print(w.findChild(QPlainTextEdit).toPlainText())
            app.exit(0)
timer=QTimer()
timer.timeout.connect(poll)
timer.start(140)
QTimer.singleShot(360000,lambda:app.exit(3))
card=page.grid.itemAt(0).widget()
next(b for b in card.findChildren(QPushButton) if b.text()=="Tải").click()
assert app.exec()==0
while page.workers:app.processEvents()
jobs=json.loads((state/"film-queue.json").read_text("utf-8-sig"))
assert len(jobs)==1 and jobs[0]["Status"]=="Hoàn tất",jobs
print(jobs[0]["Path"])
assert (state/"progress.png").exists() and Path(jobs[0]["Path"]).exists()
print("PASS real BiliBili Qt")
