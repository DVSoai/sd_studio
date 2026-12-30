"""Qt hub acceptance test. Runs against a private collection with real local media."""
import os
import subprocess
import tempfile
import time
from pathlib import Path
from shutil import copyfile
import sys

from PySide6.QtCore import Qt, QTimer, QItemSelectionModel
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
from PySide6.QtGui import QFontInfo, QFontMetrics


def run():
    base=Path(__file__).resolve().parents[1]
    release=base/'bin/Release'
    if '--release' in sys.argv:
        import release_modules
        for name in ('video_library','video_merge','shelf_ui','rnv_player'):
            c=release_modules.archive.extract(name)
            file=base/('editor' if name=='rnv_player' else 'qt_video')/(name+'.py')
            assert c==compile(file.read_text("utf8"),c.co_filename,'exec',dont_inherit=True),name
            print("MATCH",name)
    from video_library import Library
    from rnv_player import Player
    app=QApplication.instance() or QApplication([])
    output=base/'bin/kh04'/('release' if '--release' in sys.argv else 'preview')
    output.mkdir(parents=True,exist_ok=True)

    def wait(cond):
        start=time.monotonic()
        while not cond():
            app.processEvents()
            time.sleep(.01)
            assert time.monotonic()-start<12
        app.processEvents()

    with tempfile.TemporaryDirectory() as d:
        root=Path(d)
        os.environ['SD_STUDIO_QT_VIDEO_TEST_STATE']=str(root)
        folder=root/'Output'/'Hongguo'
        folder.mkdir(parents=True)
        ff=release/'HongguoBridge/ffmpeg.exe'
        def make(source,dest):
            subprocess.run([ff,'-v','error','-f','lavfi','-i',source,'-t','1','-threads','1',dest],check=True)
        make('testsrc2=s=480x320:r=25',folder/'Mẫu màu.mp4')
        make('sine=f=330:r=24000',folder/'Kiểm thử âm thanh.wav')
        make('testsrc=s=360x240:r=1',folder/'Bảng màu.png')
        (folder/'Phụ đề mẫu.srt').write_text('1\n00:00:00,000 --> 00:00:01,000\nKiểm tra phụ đề\n','utf8')
        for i in (1,2):
            copyfile(folder/'Mẫu màu.mp4',folder/f'Bến cảng - Tập {i:02}.mp4')
        for n,color in enumerate(['royalblue','turquoise','orange','indigo','darkcyan']):
            make('color=c='+color+':s=320x200:r=10',folder/f'Kiểm tra video {n}.mp4')
        h=Library(None,release)
        h.resize(1536,974)
        h.setAttribute(Qt.WA_DontShowOnScreen)
        h.show()
        def snap(name):
            app.processEvents()
            print(name,h.width(),h.height(),h.summary.text(),h.list.gridSize(),flush=True)
            assert h.grab().save(str(output/('Kho-'+name+'.png')))
        wait(lambda:not h.loading and h.list.count()==7)
        h.sort.setCurrentIndex(2)
        wait(lambda:all(not h.list.item(i).icon().isNull() for i in range(7)))
        h.list.setCurrentRow(0,QItemSelectionModel.NoUpdate)
        assert len(h.current())==2
        if app.platformName()=='windows':
            font=h.headline.font()
            text='Kho · BỘ SƯU TẬP · Tải về · Đã ghép · Ảnh · Thư mục · Xem trước · Phụ đề · Chỉnh sửa ảnh'
            assert all(QFontMetrics(font).inFontUcs4(ord(ch)) for ch in text)
            print('PASS Vietnamese',app.platformName(),QFontInfo(font).family(),flush=True)
        snap('video')
        h.views[1].click()
        wait(lambda:not h.list.item(0).icon().isNull())
        snap('list')
        h.views[0].click()
        h.search.setText('Hongguo')
        assert h.list.count()==7
        h.search.clear()
        app.processEvents()
        QTest.mouseClick(h.list.viewport(),Qt.LeftButton,pos=h.list.visualItemRect(h.list.item(0)).center())
        wait(lambda:h.series is not None)
        assert h.list.count()==2
        h.mergebtn.click()
        h.all_btn.click()
        assert len(h.chosen())==2
        h.cancel_mode.click()
        assert not h.chosen()
        h.back.click()
        h.tabs[2].click()
        assert not h.list.count() and h.empty.isVisible()
        h.tabs[0].click()
        h.resize(1000,660)
        wait(lambda:not h.right.isVisible())
        snap('compact')
        h.resize(1536,974)
        for k in [1,2,3,0]:
            h.media_tabs.button(k).click()
            wait(lambda:not h.loading)
            if k:
                tree=h.files.tree
                assert tree.topLevelItemCount()==1
                if k==2:wait(lambda:not h.files.art.pixmap().isNull())
                snap(['','audio','image','sub'][k])
                h.files.query.setText('khong_khop')
                assert not tree.topLevelItemCount()
            else:
                assert h.list.count()==7
        h.search.setText('Mẫu màu')
        assert h.list.count()==1
        events=[]
        timer=QTimer(interval=25)
        started=time.monotonic()
        def check_movie():
            player=app.activeModalWidget()
            if isinstance(player,Player):
                if player.position>200 and player.active and player.active.item.videoSink().videoFrame().isValid():
                    events.append(player.position)
                    player.reject()
                elif time.monotonic()-started>12:
                    player.reject()
        timer.timeout.connect(check_movie)
        timer.start()
        h.overlay.click()
        timer.stop()
        assert events,events
        print('PASS play from cover, first valid frame sampled at',events[0])
        h.pool.waitForDone()
        h.close()
        app.processEvents()
        print("PASS hub, tabs, search, preview, mode, selection, compact layout")


if __name__=='__main__':
    run()
