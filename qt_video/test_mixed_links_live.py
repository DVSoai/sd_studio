"""Opt-in real link dialog selection, progress, and result test (isolated queue)."""
import os
import sys
import tempfile
from pathlib import Path
import json

os.environ["QT_QPA_PLATFORM"] = "windows"
root = Path(__file__).resolve().parents[1] / "bin"
release = root / "Release"
sys.path.insert(0, str(release/"qt_video"))
from video_page import QApplication, VideoPage, QTimer, QPushButton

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

def button(w,name):
    return next(b for b in w.findChildren(QPushButton) if b.text()==name)


def enter():
    d=app.activeModalWidget()
    txt=state/"input.txt"
    from test_links_matrix_live import cases
    txt.write_text("\n".join(c[0] for c in cases.values()),encoding="utf-8-sig")
    with patch.object(QFileDialog,"getOpenFileName",return_value=(str(txt),"")):
        button(d,"Nhập danh sách").click()
    button(d,"Tải ngay").click()
QTimer.singleShot(120,enter)
page.link_button.click()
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
QTimer.singleShot(900000,lambda:app.exit(3))
assert app.exec()==0
while page.workers:app.processEvents()
jobs=json.loads((state/"direct-links.json").read_text("utf-8-sig"))
assert len(jobs)==12 and all(x["Status"]=="Hoàn tất" for x in jobs),[x["Status"] for x in jobs]
print(jobs[0]["Path"])
assert all(Path(j["Path"]).exists() for j in jobs)
print("PASS Qt 12 sources")
