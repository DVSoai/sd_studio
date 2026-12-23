"""Opt-in real Hongguo selection, progress, and result test (isolated queue)."""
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

source = "Huolong" if "--huolong" in sys.argv else "Hongguo"
state = Path(tempfile.mkdtemp(prefix=source.lower()+"-qt-", dir=root))
print(state)
os.environ["SD_STUDIO_QT_VIDEO_TEST_STATE"] = str(state)
app = QApplication([])
app.setQuitOnLastWindowClosed(False)
page = VideoPage(release/"SD Studio.exe")
page.loaded_once = True
page.resize(1728,940)
page.show()
def query(**payload):
    replies=[]
    page.request(payload,replies.append)
    deadline=time.monotonic()+90
    while not replies and time.monotonic()<deadline:
        app.processEvents()
        time.sleep(.01)
    assert replies and replies[0]["ok"],replies
    return replies[0]

if source=="Huolong":
    items=query(action="huolong-page",query="开心锤锤")["series"]
    series=dict(next(x for x in items if x["episodes"]>=3),source=source)
else:
    items=query(action="hongguo-page",query="公路求生榜一")["series"]
    series=dict(next(x for x in items if x["id"]=="7717682679008742424"),source=source)
query(action="queue-add",numbers=[3],**series)
print(series["title"])
started = time.monotonic()
timer = QTimer()
def poll():
    if time.monotonic()-started > 140:
        app.exit(1)
        return
    for w in app.topLevelWidgets():
        if not w.isVisible():
            continue
        if w.windowTitle().startswith("Hàng đợi tải video"):
            print("Unexpected queue")
            app.exit(1)
            return
        if isinstance(w,Episodes):
            w.range.setText("1-2")
            w.check_range()
            w.grab().save(str(state/"episodes.png"))
            print("Selected",w.selected_numbers())
            if w.selected_numbers()!=[1,2]:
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
timer.start(60)
page.show_episodes(series)
assert app.exec()==0
while page.workers:
    app.processEvents()
jobs=json.loads((state/"film-queue.json").read_text("utf-8-sig"))
assert [j["Status"] for j in jobs].count("Hoàn tất")==2 and len(jobs)==3 and jobs[2]["Status"]=="Đang chờ",jobs
assert not Path(jobs[2]["Path"]).exists() and all(Path(j["Path"]).exists() for j in jobs[:2])
assert (state/"progress.png").exists()
print("PASS real",source,"Qt")
