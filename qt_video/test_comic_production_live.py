import sys,os,shutil,tempfile,time,subprocess,json
from pathlib import Path
if __name__!="__main__":
    import unittest
    raise unittest.SkipTest("Run directly on a copied comic project")
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/'qt_video'),str(root/'editor')]
release=root/'bin/Release'
d=Path(tempfile.mkdtemp(dir=root/'bin',prefix='comic-video-'))
print(d,flush=True)
os.environ['LOCALAPPDATA']=str(d)
os.environ['QT_QPA_PLATFORM']='windows'
src=Path(sys.argv[1]).resolve()
path=d/'DESIRES.rcomic'
shutil.copy2(src,path)
shutil.copytree(src.with_suffix('.assets'),path.with_suffix('.assets'))
from PySide6.QtWidgets import QApplication,QMessageBox
from PySide6.QtCore import QSettings,Qt
if '--release' in sys.argv:
    import types
    from PyInstaller.archive.readers import CArchiveReader
    pyz=CArchiveReader(str(release/'SD Studio.exe')).open_embedded_archive("PYZ.pyz")
    for name in ("timeline_render","comic_engine","comic_page","comic_scroll","transition_ui","visual_effects_ui","studio_editor","comic_production"):
        mod=sys.modules[name]=types.ModuleType(name)
        mod.__file__=str(root/("editor" if name in ("studio_editor","transition_ui","visual_effects_ui","timeline_render") else "qt_video")/(name+".py"))
        exec(pyz.extract(name),mod.__dict__)
    print("Loaded Release comic modules")
from studio_workspace import Workspace
from video_page import VideoPage
app=QApplication([])
exe=release/'SD Studio.exe'
w=Workspace(VideoPage(exe),release/'action-icons',exe)
w.setAttribute(Qt.WA_DontShowOnScreen)
w.resize(1920,1032)
w.show()
def pump(n=10):
    for _ in range(n):app.processEvents();time.sleep(.02)
def fail(e):raise RuntimeError(str(e))
w.receive_state(dict(page="Dịch truyện",mangaRoot=str(d),editor=False,assistant=False,maximized=True))
c=w.comic
c.info=fail
c.cfg=QSettings(str(d/"comic.ini"),QSettings.IniFormat)
try:
    assert c.open(path)
    for region in c.data["pages"][0]["regions"]:region["hidden"]=True
    from PySide6.QtWidgets import QPushButton
    def trigger(button,text):
        next(a for a in button.menu().actions() if a.text()==text).trigger()
        pump()
    merge=next(b for b in c.toolbar.findChildren(QPushButton) if b.text()=="Ghép trang")
    c.pages.setCurrentRow(0)
    for name in ("Ghép trái–phải","Ghép trên–dưới"):
        trigger(merge,name)
        assert len(c.data["pages"])==23
        c.undo(False)
        assert len(c.data["pages"])==24
    trigger(c.export_menu,"Sản xuất video MP4")
    pump()
    v=c.production
    print("timeline",len(v.project.clips),v.project.duration,flush=True)
    assert v.project.duration==120000 and len(v.project.clips)==24
    w.grab().scaledToWidth(960,Qt.SmoothTransformation).save(str(root/'bin/p6production.png'))
    from timeline_project import Clip,new_id
    from export_dialog import ExportDialog
    from comic_production import SpeechDialog
    from timeline_render import clip_audio_filters
    voice=Clip(new_id(),v.project.tracks[0].id,"voice.wav","audio",1000,0)
    assert "atempo" not in clip_audio_filters(voice,export_gain="1")
    voice.speed=1.25
    assert "atempo=1.250000" in clip_audio_filters(voice,export_gain="1")
    options=ExportDialog(v,v.project,d/"sample.mp4",compact=True)
    assert options.options().size(1920,1080)==(1920,1080)
    options.reject()
    v.gallery.setCurrentRow(1)
    speech=SpeechDialog(v,False)
    assert [i for i in range(24) if speech.pages.item(i).checkState()==Qt.Checked]==[1]
    speech.pages.setCurrentRow(1)
    assert speech.script.toPlainText()==speech.lines[1]
    speech.show()
    pump()
    assert speech.pages.count()==24 and speech.lines[1]
    speech.reject()
    mixed=SpeechDialog(v,True)
    mixed.check(False)
    for idx in [0,1]:mixed.pages.item(idx).setCheckState(Qt.Checked)
    mixed.run(True)
    assert not mixed.task and "thoại đã dịch" in mixed.note.text()
    mixed.reject()
    if "--review" in sys.argv:
        dialog=SpeechDialog(v,True)
        dialog.profile.root.mkdir(parents=True,exist_ok=True)
        (dialog.profile.root/"ai-online-order.txt").write_text("gemini-web")
        assert dialog.pages.item(1).checkState()==Qt.Checked
        assert dialog.pages.item(2).checkState()==Qt.Unchecked
        dialog.check(False)
        dialog.pages.item(0).setCheckState(Qt.Checked)
        dialog.run(True)
        assert not dialog.task and "thoại đã dịch" in dialog.note.text()
        dialog.check(False)
        for idx in [1,2]:dialog.pages.item(idx).setCheckState(Qt.Checked)
        dialog.direction.setPlainText("Mỗi trang một câu ngắn.")
        dialog.show()
        pump(3)
        dialog.grab().save(str(root/"bin/review218.png"))
        dialog.run(True)
        end=time.monotonic()+700
        while dialog.task and time.monotonic()<end:pump()
        print(dialog.note.text())
        assert all(dialog.scripts.get(dialog.ids[idx],"").strip() for idx in [1,2])
        dialog.reject()
        assert c.save()
        assert len(json.loads(path.read_text("utf8"))["review_scripts"])>=2
    import wave
    with wave.open(str(d/"probe.wav"),"wb") as wav:
        wav.setparams((1,2,24000,0,"NONE","not compressed"))
        wav.writeframes(bytes(24000*2*5))
    v.place_voice(d/"probe.wav",[(0,0,2100),(1,2100,2400)],True,False,False)
    assert v.project.clips[0].duration==2100 and v.project.clips[2].start==4500
    v.undo()
    assert v.project.duration==120000
    v.select_clip(v.project.clips[0].id)
    from PySide6.QtWidgets import QListWidget
    from PySide6.QtCore import QTimer,QPoint
    from editor_catalog import EFFECT_GROUPS
    def accept_next():
        popup=app.activeModalWidget()
        if popup:popup.accept()
    def apply_menu(index,kind):
        menu=v.fx_menu.actions()[index].menu()
        choices=menu.actions()[0].defaultWidget()
        assert choices.count()==len(EFFECT_GROUPS[kind])
        menu.popup(QPoint(20,20))
        app.processEvents()
        QTimer.singleShot(100,accept_next)
        choices.itemClicked.emit(choices.item(0))
        pump(2)
        print(kind,choices.count(),v.status.text())
    apply_menu(0,"object")
    assert v.clip().motions[0].effect=="fade_in"
    def cancel_motion():
        modal=app.activeModalWidget()
        modal.set_duration(3)
        modal.reject()
    QTimer.singleShot(100,cancel_motion)
    v.motion_dialog("fade_in",0)
    assert v.clip().motions[0].duration==1200 and v.preview.project is v.project
    QTimer.singleShot(80,accept_next)
    QTimer.singleShot(240,accept_next)
    v.adjust_effect("object")
    assert len(v.clip().motions)==1
    v.undo()
    v.undo()
    apply_menu(1,"video")
    assert "grayscale" in v.clip().filters
    v.undo()
    apply_menu(2,"transition")
    assert v.project.transition_into(v.project.clips[1])
    v.undo()
    v.select_clip(v.project.clips[0].id)
    v.fields["opacity"].setValue(60)
    v.edit_field("opacity")
    assert v.clip().base["opacity"]==.6
    v.undo()
    def apply_scroll():
        from PySide6.QtWidgets import QDialogButtonBox
        app.activeModalWidget().findChild(QDialogButtonBox).button(QDialogButtonBox.Ok).click()
    QTimer.singleShot(100,apply_scroll)
    v.scroll_image()
    assert v.clip().keys["y"]
    v.undo()
    v.seek(2000)
    v.split_clip()
    assert len(v.project.clips)==25
    v.undo()
    assert len(v.project.clips)==24
    v.seek(0)
    if "--chapter" in sys.argv:
        v.select_clip(v.project.clips[0].id)
        apply_menu(0,"object")
    title=v.project.add_track()
    title.name="Chữ"
    v.project.clips.append(Clip(new_id(),title.id,"","text",3000,text="DESIRES",base={"x":.2,"y":.86,"font_size":48.}))
    v.changed()
    assert c.save()
    c.mode(0)
    pump()
    c.mode(2)
    v=c.production
    assert len(v.project.clips)==25 and len(v.project.tracks)==2
    pump()
    if '--export' in sys.argv:
        if "--voice" in sys.argv:
            from comic_production import SpeechDialog
            dialog=SpeechDialog(v,True)
            dialog.source.setCurrentIndex(dialog.source.findData("google"))
            if "--chapter" in sys.argv:
                dialog.align.setChecked(True)
                dialog.check(True)
                narration=Path(sys.argv[sys.argv.index("--chapter")+1]).read_text("utf8").splitlines()
                assert len(narration)==len(dialog.lines)
                for i,words in enumerate(dialog.lines):
                    dialog.pages.setCurrentRow(i)
                    dialog.script.setPlainText(narration[i])
                assert all(dialog.scripts.get(key,"").strip() for key in dialog.ids)
            else:
                dialog.check(False)
                for i,phrase in enumerate(["DESIRES. Chương một.","Câu chuyện bắt đầu ở một khu nghỉ dưỡng."]):
                    dialog.pages.item(i).setCheckState(Qt.Checked)
                    dialog.pages.setCurrentRow(i)
                    dialog.script.setPlainText(phrase)
            dialog.run(False)
            end=time.monotonic()+600
            while dialog.task and time.monotonic()<end:pump()
            assert dialog.result(),dialog.note.text()
            audio=[x for x in v.project.clips if x.kind=="audio"]
            assert len(audio)==(24 if "--chapter" in sys.argv else 2) and audio[0].path==audio[1].path and audio[1].trim==audio[0].duration
            if "--chapter" in sys.argv:
                images=[x for x in v.project.clips if x.kind=="image"]
                assert all((im.start,im.duration)==(a.start,a.duration) for im,a in zip(images,audio,strict=True))
                print("Full voice",len(audio),v.project.duration)
            assert c.save() and len(v.project.tracks)==3
            print("Audio layer OK",flush=True)
        target=d/'DESIRES.mp4'
        c.write_export("mp4",target)
        print("OUTPUT",target.stat().st_size,flush=True)
    print("PASS",flush=True)
finally:
    c.end_video()
    w.close()
