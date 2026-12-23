"""Opt-in real MangoTV selection, progress, and result test (isolated queue)."""
import os
import sys
import tempfile
from pathlib import Path
import json
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
root = Path(__file__).resolve().parents[1] / "bin"
release = root / "Release"
sys.path.insert(0, str(release/"qt_video"))
from video_page import QApplication, VideoPage, Episodes, QTimer, QPushButton, QPlainTextEdit

state = Path(tempfile.mkdtemp(prefix="mango-qt-", dir=root))
print(state)
os.environ["SD_STUDIO_QT_VIDEO_TEST_STATE"] = str(state)
app = QApplication([])
app.setQuitOnLastWindowClosed(False)
page = VideoPage(release/"SD Studio.exe")
page.source = "MangoTV"
series = dict(source="MangoTV", id="912602", title="Cảng không bao giờ ngủ",
              address="https://www.mgtv.com/b/912602/24871825.html")
started = time.monotonic()
timer = QTimer()
def poll():
    if time.monotonic()-started > 150:
        app.exit(1)
        return
    for w in app.topLevelWidgets():
        if not w.isVisible():
            continue
        if isinstance(w,Episodes):
            w.range.setText("1, 3")
            w.check_range()
            print("Selected",w.selected_numbers())
            if w.selected_numbers()!=[1,3]:
                w.reject()
                app.exit(1)
                return
            next(b for b in w.findChildren(QPushButton) if b.text()=="Tải ngay").click()
        elif w.windowTitle()=="Tiến độ tải video" and 0<w.bar.value()<100:
            if not (state/"progress.png").exists():
                w.grab().save(str(state/"progress.png"))
        elif w.windowTitle()=="Kết quả tải video":
            timer.stop()
            next(b for b in w.findChildren(QPushButton) if b.text()=="Xem chi tiết").click()
            w.grab().save(str(state/"result.png"))
            print(w.findChild(QPlainTextEdit).toPlainText())
            app.quit()
timer.timeout.connect(poll)
timer.start(150)
page.show_episodes(series)
assert app.exec()==0
while page.workers:
    app.processEvents()
jobs=json.loads((state/"film-queue.json").read_text("utf-8-sig"))
assert [j["Status"] for j in jobs]==["Hoàn tất","Lỗi"],jobs
assert "một phần tập" in jobs[1]["Error"]
assert Path(jobs[0]["Path"]).exists() and not Path(jobs[1]["Path"]).exists()
assert (state/"progress.png").exists()
print("PASS real MangoTV Qt")

