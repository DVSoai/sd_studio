"""Live BiliBili channel pagination, uniqueness and back-navigation (isolated queue)."""
import os
import sys
import tempfile
from pathlib import Path
import time

os.environ["QT_QPA_PLATFORM"] = "windows"
root = Path(__file__).resolve().parents[1] / "bin"
release = root / "Release"
sys.path.insert(0, str(release/"qt_video"))
from video_page import QApplication, VideoPage, QTimer, QPushButton, QPlainTextEdit

state = Path(tempfile.mkdtemp(prefix="bi-qt-", dir=root))
print(state)
os.environ["SD_STUDIO_QT_VIDEO_TEST_STATE"] = str(state)
app = QApplication([])
app.setQuitOnLastWindowClosed(False)
page = VideoPage(release/"SD Studio.exe")
page.loaded_once = True
page.resize(1728,940)
page.show()
page.load=lambda:None
page.sources["BiliBili"].click()
del page.load
def scan():
    dialog=app.activeModalWidget()
    dialog.findChild(QPlainTextEdit).setPlainText("https://space.bilibili.com/2")
    next(b for b in dialog.findChildren(QPushButton) if b.text()=="Quét kênh / bộ").click()
QTimer.singleShot(150,scan)
page.link_button.click()
def wait_catalog():
    deadline=time.monotonic()+130
    while page.catalog_pending and time.monotonic()<deadline:
        app.processEvents()
        time.sleep(.01)
    app.processEvents()
    assert page.series,page.status.text()
wait_catalog()
print("Initial cache",len(page.clip_pages))
seen=set()
while True:
    wait_catalog()
    ids=[c["id"] for c in page.series]
    assert len(ids)<=16 and len(set(ids))==len(ids) and not set(ids)&seen
    seen.update(ids)
    print(page.page_label.text(),len(ids))
    page.grab().save(str(state/("page%d.png"%page.page)))
    if not page.has_next:break
    page.next.click()
assert len(seen)==page.clip_count and len(seen)>16
if os.getenv("SD_EXPECT_CHANNEL_COUNT"):
    assert len(seen)==int(os.environ["SD_EXPECT_CHANNEL_COUNT"])
while page.page>1:
    page.prev.click()
    assert not page.catalog_pending
print("PASS",len(seen))
while page.workers:app.processEvents()
