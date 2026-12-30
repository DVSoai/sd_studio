"""Integration test for a local DESIRES copy. Run directly with qt_video and editor on PYTHONPATH."""
import os,sys,tempfile,zipfile,hashlib,time
from pathlib import Path
from unittest.mock import patch

def main():
    root=Path(__file__).resolve().parents[1]/"bin"
    src=root/"desires-221-full"/"R221.rcomic"
    original=hashlib.sha256(src.read_bytes()).digest()
    with tempfile.TemporaryDirectory(prefix="sd-ma06-",ignore_cleanup_errors=True) as tmp:
        d=Path(tmp)
        os.environ["LOCALAPPDATA"]=str(d)
        from PySide6.QtWidgets import QApplication,QMessageBox
        from PySide6.QtCore import Qt,QSettings,QPointF
        from PySide6.QtGui import QImage,QColor
        from PySide6.QtTest import QTest
        from studio_workspace import Workspace
        from video_page import VideoPage
        import comic_engine as eng
        eng.ROOT=d/"projects"
        app=QApplication([])
        exe=root/"Release"/"SD Studio.exe"
        w=Workspace(VideoPage(exe),exe.parent/"action-icons",exe)
        w.setAttribute(Qt.WA_DontShowOnScreen)
        w.resize(1920,1032)
        w.show()
        w.receive_state(dict(page="Dịch truyện",mangaRoot=str(d),editor=False,assistant=False,maximized=True))
        c=w.comic
        c.cfg=QSettings(str(d/"test.ini"),QSettings.IniFormat)
        def error(msg):raise AssertionError(str(msg))
        c.info=error
        def pump():
            for _ in range(10):
                app.processEvents()
                time.sleep(.015)
        def shot(name):
            if os.getenv("MA06_SHOTS"):
                assert c.grab().save(str(Path(os.environ["MA06_SHOTS"])/("ma06-"+name+".png")))
        try:
            assert c.open(src)
            c.mode(2)
            pump()
            v=c.production
            assert v
            v.seek(0)
            pump()
            shot("production")
            p=v.project
            print(p.duration,len(p.clips),v.words.count(),v.summary.text())
            from PySide6.QtCore import QTimer
            from PySide6.QtWidgets import QPushButton
            def panel(name,fn,click=None):
                captured=[]
                def interact():
                    dialog=app.activeModalWidget()
                    if not dialog:return
                    try:
                        if os.getenv("MA06_SHOTS"):
                            assert dialog.grab().save(str(Path(os.environ["MA06_SHOTS"])/("ma06-"+name+".png")))
                        if click:
                            button=next(b for b in dialog.findChildren(QPushButton) if b.text()==click and b.isVisible())
                            button.click()
                        captured.append(dialog.windowTitle())
                    finally:dialog.reject()
                QTimer.singleShot(450,interact)
                fn()
                pump()
                assert captured,name
            panel("scroll",v.scroll_image,"Áp dụng cuộn")
            assert v.project.comic_scroll_state
            c.undo(False)
            assert not v.project.comic_scroll_state
            c.undo(True)
            assert v.project.comic_scroll_state
            c.undo(False)
            panel("transitions",lambda:v.scroll_image(1),"Áp dụng chuyển cảnh")
            assert len(v.project.transitions)==23
            c.undo(False)
            assert not v.project.transitions
            panel("advanced",v.advanced)
            panel("review",v.speech_dialog)
            assert len(c.data["review_scripts"])==24
            assert v.inspector.isHidden()
            p=v.project
            print("apply from UI, undo/redo and advanced panel OK")
            from comic_layers import page_subtitles
            from comic_scroll import apply_project,TRANSITIONS
            from timeline_render import compose,export_timeline
            from export_options import ExportOptions
            from copy import deepcopy
            import threading,subprocess
            from PySide6.QtWidgets import QFileDialog
            assert len(p.clips)==48 and len(p.tracks)==2 and v.words.count()==117
            assert p.duration==151056
            rows=page_subtitles(c.data,p)
            audio=sorted((x for x in p.clips if x.kind=="audio"),key=lambda x:x.start)
            assert len(rows)==len(audio)==24 and len({x.path for x in audio})==1
            print("page vs voice offsets",[(r.start-x.start,r.end-x.end) for r,x in zip(rows,audio)])
            assert all(max(abs(r.start-x.start),abs(r.end-x.end))<=2 for r,x in zip(rows,audio))
            assert all(Path(x.path).resolve().is_relative_to(d.resolve()) for x in p.clips)
            out=Path(os.environ["MA06_SHOTS"]) if os.getenv("MA06_EXPORT") else d
            srt=out/"MA06-DESIRES.srt"
            with patch.object(QFileDialog,"getSaveFileName",return_value=(str(srt),"")):
                v.export_srt()
            assert srt.read_text("utf8").count(" --> ")==24
            for effect in TRANSITIONS:
                changed=apply_project(p,"transition",effect=effect)
                assert len(changed.transitions)==23 and page_subtitles(c.data,changed)==rows
                assert not apply_project(changed,"clear_transition").transitions
            print("transitions OK",len(TRANSITIONS))
            for up in (True,False):
                scrolling=apply_project(p,"scroll",up=up,timing="keep")
                cues=page_subtitles(c.data,scrolling)
                assert len(cues)==24 and all(a.end==b.start for a,b in zip(cues,cues[1:]))
                reset=apply_project(scrolling,"clear_scroll")
                assert len(reset.tracks)==2 and page_subtitles(c.data,reset)==rows
            print("continuous both directions + reset OK")
            check=deepcopy(p)
            check.clips=sorted((x for x in p.clips if x.kind=="image"),key=lambda x:x.start)[:2]
            check.width,check.height=640,360
            sc=apply_project(check,"scroll",timing="seconds",seconds=2)
            def frame(project,ms):
                return compose(project,ms,lambda clip,t:QImage(clip.path),preview=True)
            if os.getenv("MA06_CAMERA") or os.getenv("MA06_EXPORT"):
                import numpy as np
                temp=d/"scroll.mp4"
                export_timeline(sc,temp,ExportOptions(),cancel=threading.Event())
                raw=subprocess.check_output(["ffmpeg","-v","error","-i",str(temp),"-f","rawvideo","-pix_fmt","rgb24","-"])
                frames=np.frombuffer(raw,dtype=np.uint8).reshape((-1,360,640,3))
                errors=[]
                for i,data in enumerate(frames):
                    image=frame(sc,round(i*1000/sc.fps)).convertToFormat(QImage.Format_RGB888)
                    expected=np.frombuffer(image.bits(),dtype=np.uint8).reshape(data.shape)
                    errors.append(float(np.abs(data.astype(float)-expected).mean()))
                print("camera",len(errors),"frames, mean/max RGB MAE",sum(errors)/len(errors),max(errors))
                assert len(errors)==60 and max(errors)<10
            if os.getenv("MA06_EXPORT"):
                target=out/"MA06-DESIRES.mp4"
                assert not target.exists()
                from export_dialog import ExportDialog
                from export_progress import ExportProgress
                def run_dialog(dialog):
                    dialog.setAttribute(Qt.WA_DontShowOnScreen)
                    dialog.show()
                    pump()
                    dialog.path.setText(str(target))
                    pump()
                    assert dialog.destination()==target and dialog.confirm.isEnabled()
                    dialog.grab().save(str(out/"ma06-export.png"))
                    print("export",dialog.options().sample_rate,dialog.options().prefer_gpu,dialog.options().fps)
                    dialog.confirm.click()
                    return dialog.result()
                def invisible_progress(dialog):
                    dialog.setAttribute(Qt.WA_DontShowOnScreen)
                    return super(ExportProgress,dialog).show()
                with patch.object(ExportDialog,"exec",run_dialog),patch.object(ExportProgress,"show",invisible_progress):
                    v.export()
                pending,progress=v.pending,v.video_progress
                assert pending and progress
                last=0
                while v.pending is not None:
                    pump()
                    if time.monotonic()-last>10:
                        print(progress.percent.text(),progress.log.toPlainText().split("\n")[-1][:140],flush=True)
                        last=time.monotonic()
                pump()
                progress.grab().save(str(out/"ma06-completed.png"))
                (out/"ma06-export.log").write_text(progress.log.toPlainText(),"utf8")
                pending.result()
                assert progress.finished_export
                progress.accept()
                print("DESIRES",target,target.stat().st_size)
            v.seek(rows[5].start)
            c.save()
            assert c.data["video_position"]==rows[5].start
            v.words.setCurrentRow(0)
            v.edit_dialogue()
            assert c.dialogues.currentRow()==v.words.item(0).data(Qt.UserRole+1)[1]
            c.mode(2)
            pump()
            assert c.production.position==rows[5].start
            assert page_subtitles(c.data,c.production.project)==rows
            c.mode(0)
            assert hashlib.sha256(src.read_bytes()).digest()==original
            print("SRT, editing & protected original OK")
        finally:
            c.path=None
            w.close()
if __name__=="__main__":main()
