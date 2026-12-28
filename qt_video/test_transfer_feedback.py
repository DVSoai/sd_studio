"""Isolated Qt test for direct links and shared queue results."""
import os
import sys
import json
import tempfile
import time
import subprocess
import threading
from pathlib import Path
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from functools import partial

os.environ["QT_QPA_PLATFORM"]="offscreen"
release=Path(__file__).resolve().parents[1]/"bin/Release"
sys.path.insert(0,str(Path(__file__).resolve().parent))
from video_page import QApplication, VideoPage, QLabel, action_icon, STYLE
from transfer_dialog import TransferDialog, show_result, THEME
from types import SimpleNamespace

app=QApplication([])
app.setQuitOnLastWindowClosed(False)

def wait_until(condition):
    deadline=time.monotonic()+40
    while not condition():
        assert time.monotonic()<deadline
        app.processEvents()
        time.sleep(.01)

with tempfile.TemporaryDirectory(prefix="sd-feedback-") as temp:
    root=Path(temp)
    os.environ["SD_STUDIO_QT_VIDEO_TEST_STATE"]=temp
    subprocess.run([str(release/"HongguoBridge/ffmpeg.exe"),"-loglevel","error","-f","lavfi","-i",
        "color=c=blue:s=32x32:r=1","-t","1","-c:v","mpeg4",str(root/"test.mp4")],check=True)
    with ThreadingHTTPServer(("127.0.0.1",0),partial(SimpleHTTPRequestHandler,directory=temp)) as server:
        threading.Thread(target=server.serve_forever,daemon=True).start()
        address=f"http://127.0.0.1:{server.server_port}/test.mp4"
        page=VideoPage(release/"SD Studio.exe")
        page.loaded_once=True
        for name in ["sidebar-collapse","stop","download","open","toolbar-video-library","delete","settings","refresh"]:
            assert not action_icon(name).isNull(),name
        for done,failed,warnings,left,heading in [
            (2,0,[],0,"Đã tải xong video"),
            (0,2,[],0,"Tải video chưa thành công"),
            (1,1,[],0,"Lượt tải còn mục chưa xong"),
            (1,0,[],2,"Lượt tải còn mục chưa xong"),
            (1,0,["Chất lượng thấp"],0,"Đã tải xong, có lưu ý"),
            (0,0,[],0,"Không có video mới")]:
            result=show_result(page,action_icon,STYLE+THEME,"Thử",done,failed,[],warnings,False,temp,left)
            assert heading in [x.text() for x in result.findChildren(QLabel)]
            result.close()
        direct=TransferDialog(SimpleNamespace(page=page,request_stop=lambda:None),
            dict(title="Thử",source="Hongguo",selection={"old":1,"new":2}),action_icon,STYLE)
        direct.planned(dict(existing=[dict(url="old",status="Hoàn tất")]))
        assert list(direct.selection)==["new"]
        direct.update_item(dict(url="new",progress="45 40000 3000"))
        assert direct.bar.value()==45 and direct.done.text()=="0 / 1"
        direct.update_item(dict(url="new",progress="Hoàn tất"))
        assert direct.done.text()=="1 / 1"
        direct.complete(False,[]).close()
        print("PASS icons, six result cases, excluding completed episodes")
        def add(file):
            replies=[]
            page.request(dict(action="links-add",text=address+"?id="+file,output=str(root/file)),replies.append)
            wait_until(lambda: replies)
            assert replies[0]["ok"], replies
            return replies[0]
        add("waiting.mp4")
        page.links_added(add("now.mp4"))
        queue=page.queue_dialog
        assert queue.transfer.isVisible() and not queue.isVisible()
        queue.transfer.hide()
        assert not queue.transfer.bubble.isHidden()
        queue.transfer.bubble.click()
        assert queue.transfer.isVisible() and queue.transfer.bubble.isHidden()
        queue.transfer.hide()
        page.show_queue()
        wait_until(lambda: queue.transfer is None or queue.transfer.isVisible())
        wait_until(lambda: not queue.running)
        assert (root/"now.mp4").is_file() and not (root/"waiting.mp4").exists()
        assert queue.result_dialog.isVisible() and not queue.isVisible()
        queue.result_dialog.accept()
        queue.show()
        queue.start_all()
        wait_until(lambda: not queue.running)
        assert not queue.isVisible() and queue.result_dialog.isVisible()
        assert "Lượt tải hàng đợi" in [x.text() for x in queue.result_dialog.findChildren(QLabel)]
        assert (root/"waiting.mp4").read_bytes()==(root/"test.mp4").read_bytes()
        wait_until(lambda: not page.workers)
        server.shutdown()
        print("PASS direct link scope, progress, shared queue and result")
