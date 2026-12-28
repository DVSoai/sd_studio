"""Isolated Qt library test with two real, generated clips."""
import os
import tempfile
import time
import sys
import shutil
from unittest.mock import patch
import json
from pathlib import Path
import subprocess
os.environ["QT_QPA_PLATFORM"]="offscreen"
from PySide6.QtWidgets import QApplication,QWidget
from video_library import Library,scan

def wait(predicate):
    deadline=time.monotonic()+90
    while not predicate():
        app.processEvents()
        time.sleep(.02)
        assert time.monotonic()<deadline,(lib.summary.text(),lib.list.count(),len(lib.rows),len(scan(root,0)))


if __name__=="__main__":
    app=QApplication([])
    release=Path(__file__).resolve().parents[1]/"bin/Release"
    with tempfile.TemporaryDirectory() as temp:
        root=Path(temp)
        os.environ["SD_STUDIO_QT_VIDEO_TEST_STATE"]=str(root)
        folder=root/"Output"/"Hongguo"
        folder.mkdir(parents=True)
        live=len(sys.argv)==3
        if live:
            for n,src in enumerate(sys.argv[1:],1):
                shutil.copyfile(src,folder/f"Demo - Tập {n:03}.mp4")
        else:
            for n in [1,2]:
                subprocess.run([release/"HongguoBridge/ffmpeg.exe","-loglevel","error","-f","lavfi","-i",
                    f"color=c={'red' if n==1 else 'blue'}:s=320x180:r=10","-t","1","-c:v","libx264",folder/f"Demo - Tập {n:03}.mp4"],check=True)
        def fail(*args):
            raise AssertionError(str(args[-1]))
        patch("video_library.QMessageBox.warning",side_effect=fail).start()
        parent=QWidget()
        lib=Library(parent,release)
        lib.open()
        lib.search.setText("Demo")
        wait(lambda:lib.list.count()==1 and not lib.list.item(0).icon().isNull())
        assert len(lib.current())==2
        assert list((root/"Cache/shelf-covers").glob("*.jpg"))
        lib.range.setText("2-2")
        lib.select_range()
        assert [x["ep"] for x in lib.chosen()]==[2]
        lib.clear_selection()
        assert lib.list.count()==2
        lib.range.setText("1-2")
        lib.select_range()
        assert len(lib.chosen())==2
        lib.search.setText("002")
        assert lib.list.count()==1
        assert len(lib.chosen())==2, "search lost selection"
        lib.change("grid",False)
        lib.search.clear()
        assert lib.list.count()==2
        lib.list.selectAll()
        files=[x["path"] for x in lib.chosen()]
        assert len(files)==2
        from PySide6.QtCore import QTimer
        from video_library import MergeDialog
        from PySide6.QtCore import QModelIndex
        preview=MergeDialog(lib,files)
        assert preview.order.model().moveRow(QModelIndex(),0,QModelIndex(),2)
        assert preview.order.item(0).text().startswith("01  ·  "+files[1].stem)
        preview.order.setCurrentRow(1)
        preview.up.click()
        assert preview.order.item(0).text().startswith("01  ·  "+files[0].stem)
        preview.options[1].click()
        assert preview.destination.text().endswith(".mp4")
        preview.destination.setText(str(files[0]))
        with patch("video_library.QMessageBox.warning") as warning:
            preview.accept()
            warning.assert_called_once()
            assert not preview.result()
        preview.reject()
        print("PASS reorder model, up, suffix, overwrite protection")
        for idx in (0,1):
            def configure():
                dlg=app.activeModalWidget()
                assert isinstance(dlg,MergeDialog)
                dlg.down.click()
                dlg.options[idx].click()
                target=root/("Đã ghép"+(".mp4" if idx else ".rnv"))
                with patch("video_library.QFileDialog.getSaveFileName",return_value=(str(target),"")):
                    dlg.pick()
                dlg.start.click()
            QTimer.singleShot(0,configure)
            lib.merge()
            wait(lambda:not lib.busy and not lib.loading)
            if idx:
                dlg=app.activeModalWidget()
                assert dlg.job.success,dlg.job.error
                dlg.stop.click()
            lib.list.selectAll()
        items=scan(root,0)
        assert sum(x["done"] for x in items)==2
        merged=[x["path"] for x in items if x["section"]==1]
        assert len(merged)==2
        virtual=next(x for x in merged if x.suffix==".rnv")
        assert list(map(Path,json.loads(lib.tool("rnv.py","expand",virtual))))==files[::-1]
        def pixel(p):
            return subprocess.check_output([release/"HongguoBridge/ffmpeg.exe","-v","error","-i",p,"-frames:v","1","-vf","scale=32:18","-pix_fmt","rgb24","-f","rawvideo","-"])
        assert pixel(root/"Đã ghép.mp4")==pixel(files[1])!=pixel(files[0])
        if live:
            def inspect(p):
                data=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_entries",
                    "stream=codec_type,codec_name,width,height:format=duration","-of","json",p]))
                return float(data["format"]["duration"]),data["streams"]
            duration,streams=inspect(root/"Đã ghép.mp4")
            expected=sum(inspect(p)[0] for p in files)
            assert abs(duration-expected)<0.5,(duration,expected)
            assert streams==inspect(files[0])[1]==inspect(files[1])[1]
            assert {"video","audio"}<={s["codec_type"] for s in streams}
            print("PASS real A/V",duration,expected,streams)
        print("PASS manual order, custom location, actual first frame")
        project=root/"demo.rncclone"
        lib.tool("shelf_project.py",project,files=files)
        assert project.is_file()
        print("PASS project, virtual and physical merge, processing status")
        lib.close()
        lib.pool.waitForDone()
        app.processEvents()
        print("PASS library grouping, thumbnail, episode range, search, list")
