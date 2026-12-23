"""Opt-in real link dialog selection, progress, and result test (isolated queue)."""
import os
import sys
import tempfile
from pathlib import Path
import json
import time

os.environ.setdefault("QT_QPA_PLATFORM","windows")
root = Path(__file__).resolve().parents[1] / "bin"
release = root / "Release"
sys.path.insert(0, str(release/"qt_video"))
from video_page import QApplication, VideoPage, Episodes, QTimer, QPushButton, QPlainTextEdit

state = Path(tempfile.mkdtemp(prefix="check-profiles-link-", dir=root))
print(state)
os.environ["SD_STUDIO_QT_VIDEO_TEST_STATE"] = str(state)
app = QApplication([])
app.setQuitOnLastWindowClosed(False)
page = VideoPage(release/"SD Studio.exe")
page.loaded_once = True
page.resize(1728,940)
page.show()
from PySide6.QtWidgets import QLabel,QMessageBox,QFileDialog
from unittest.mock import patch

def pump(seconds):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        app.processEvents()
        time.sleep(.02)

def button(w,name):
    return next(b for b in w.findChildren(QPushButton) if b.text()==name)

def enter():
    d=app.activeModalWidget()
    d.grab().save(str(state/"entry.png"))
    assert len(d.icons)==12 and all(not i.pixmap(20,20).isNull() for i in d.icons.values())
    def directory():
        w=app.activeModalWidget()
        w.grab().save(str(state/"sites.png"))
        assert sum(b.text()=="Mở website" for b in w.findChildren(QPushButton))==12
        w.reject()
    QTimer.singleShot(250,directory)
    button(d,"Nguồn hỗ trợ").click()
    txt=state/"links.txt"
    txt.write_text("https://www.youtube.com/watch?v=abc1234\nhttps://www.tiktok.com/@street_food619",encoding="utf-8-sig")
    with patch.object(QFileDialog,"getOpenFileName",return_value=(str(txt),"")):
        button(d,"Nhập danh sách").click()
    assert d.box.toPlainText()==txt.read_text(encoding="utf-8-sig")
    button(d,"Quét kênh / bộ").click()
    assert d.isVisible()
    button(d,"Gợi ý").menu().actions()[0].trigger()

def fail(*args):
    sys.__excepthook__(*args)
    app.exit(2)
sys.excepthook=fail
QTimer.singleShot(300,enter)
page.link_button.click()
deadline=time.monotonic()+225
while page.catalog_pending and time.monotonic()<deadline:pump(.1)
print(page.status.text(),page.page_label.text(),len(page.series))
assert len(page.series)==16 and page.clip_count==100
pump(3)
page.grab().save(str(state/"catalog.png"))
print("cover",page.series[0]["cover"][:30])
for _ in range(6):page.next.click();pump(.12)
print(page.page_label.text())
assert len(page.series)==4
for _ in range(6):page.prev.click();pump(.12)
assert page.page==1
for name,expected in [("Thêm hàng đợi",True),("Bỏ hàng đợi",False)]:
    button(page.grid.itemAt(0).widget(),name).click()
    pump(1.5)
    print(name,len(page.queued_ids))
    assert bool(page.queued_ids)==expected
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

            app.exit(0)
timer=QTimer()
timer.timeout.connect(poll)
timer.start(140)
QTimer.singleShot(360000,lambda:app.exit(3))
card=page.grid.itemAt(0).widget()
next(b for b in card.findChildren(QPushButton) if b.text()=="Tải").click()
assert app.exec()==0
while page.workers:app.processEvents()
jobs=json.loads((state/"direct-links.json").read_text("utf-8-sig"))
assert len(jobs)==1 and jobs[0]["Status"]=="Hoàn tất"
assert not json.loads((state/"film-queue.json").read_text("utf-8-sig"))
print(jobs[0]["Path"])
assert (state/"progress.png").exists() and Path(jobs[0]["Path"]).exists()
print("PASS real link Qt")
