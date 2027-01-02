"""Local regression tests for project exchange, scheduling, transport and space prompts."""
import json
import os
from pathlib import Path
import socket
import ssl
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.error import URLError

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QDialogButtonBox
from PySide6.QtNetwork import QSslSocket
from PySide6.QtGui import QImage

from edit_exchange import write_copy
from edit_import import read_project
from timeline_project import Clip, TimelineProject, Track, Transition
from studio_transport import verified_context, verified_qt_configuration, network_diagnostic
from system_limits import full_disk, prompt_space, cpu_budget


class Exchange224(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def test_ocr_names_per_scene(self):
        from fast_names import FilmNames
        names=FilmNames("雪年 => Tuyết Niên")
        observed=["霍雪年","白羽","韩松","韩松","别"]
        hint=names.hints_for(["霍雪年别走","韩松"],observed,"vi")
        self.assertNotIn("白羽",hint)
        self.assertNotIn("霍雪年",hint)
        self.assertEqual(hint.count("韩松"),1)
        self.assertEqual(names.hints_for(["白","羽"],observed,"vi"),names.hint)

    def test_autosave_space_224(self):
        import auto_worker,auto_library,io,errno
        from types import SimpleNamespace
        node=dict(kind="library-save",value="",id="save")
        for action in (b"resume",b"stop"):
            with TemporaryDirectory() as folder:
                d=Path(folder)
                item={"v":"input.mp4"}
                stdin=SimpleNamespace(buffer=io.BytesIO(action+b"\n"))
                with patch.object(auto_worker,"block_options",return_value={"folder":folder}), \
                     patch.object(auto_worker,"event") as event,patch.object(auto_worker.sys,"stdin",stdin), \
                     patch.object(auto_library,"store",side_effect=[OSError(errno.ENOSPC,"full"),"stored.mp4"]) as store:
                    if action==b"resume":
                        auto_worker.execute(node,item,d,{"_space_pipe":True})
                        self.assertEqual(item["stored"],"stored.mp4")
                        self.assertEqual(store.call_count,2)
                    else:
                        with self.assertRaises(InterruptedError):
                            auto_worker.execute(node,item,d,{"_space_pipe":True})
                        self.assertEqual(store.call_count,1)
                    self.assertTrue(any("space_request" in c.kwargs for c in event.call_args_list))

    def test_store_resume_after_copy(self):
        import auto_worker,auto_library,io,errno
        from types import SimpleNamespace
        from timeline_project import ffmpeg_tool
        import subprocess
        with TemporaryDirectory() as tmp,patch.dict(os.environ,SD_STUDIO_QT_VIDEO_TEST_STATE=tmp):
            d=Path(tmp)
            folder=d/"library"
            src=d/"input.mp4"
            cmd=[ffmpeg_tool("ffmpeg"),"-nostdin","-v","error","-xerror"]
            subprocess.run([*cmd,"-f","lavfi","-i","testsrc2=size=128x72:rate=24",
                            "-t","1","-c:v","libx264",str(src)],check=True,timeout=30)
            node=dict(kind="library-save",options=dict(folder=str(folder)),value="",id="save")
            item=dict(v=str(src))
            stdin=SimpleNamespace(buffer=io.BytesIO(b"resume\n"))
            change=auto_library.change
            saved=[]
            def index(*args,**kw):
                saved.append(kw["path"].stat().st_mtime_ns)
                if len(saved)==1:raise OSError(errno.ENOSPC,"no space left on device")
                return change(*args,**kw)
            with patch.object(auto_library,"change",side_effect=index),patch.object(auto_worker,"event") as event, \
                    patch.object(auto_worker.sys,"stdin",stdin):
                auto_worker.execute(node,item,d/"save",{"_space_pipe":True})
            self.assertEqual(len(saved),2)
            self.assertEqual(saved[0],saved[1])
            self.assertEqual([Path(item["stored"])],list(folder.resolve().glob("*.mp4")))
            self.assertEqual(Path(item["stored"]).read_bytes(),src.read_bytes())
            self.assertEqual(auto_library.verified(item["stored"]),item["stored"])
            self.assertEqual(sum("space_request" in c.kwargs for c in event.call_args_list),1)

    def test_independent_rncx_roundtrip(self):
        from edit_exchange import new_owner_key
        from timeline_project import Motion
        from rnv import MAGIC
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            src=root/"clip.png"
            im=QImage(320,180,QImage.Format_RGB32)
            im.fill(0x3366ff)
            self.assertTrue(im.save(str(src)))
            p=TimelineProject("SD",tracks=[Track("v","Video")])
            a,b=[Clip(k,"v",str(src),"image",1000,t) for k,t in (("a",0),("b",800))]
            p.clips=[a,b]
            a.motions=[Motion("blur_in",100,450)]
            a.set_key("x",0,.3,"linear")
            a.set_key("x",500,.6,"linear")
            key=new_owner_key(root/"owner.key")
            with self.assertRaises(FileExistsError):new_owner_key(root/"owner.key")
            with self.assertRaises(ValueError):write_copy(p,root/"invalid.rnc",key=b"")
            self.assertFalse((root/"invalid.rnc").exists())
            for i,kind in enumerate(("full","centered","paired")):
                b.start=1000 if kind=="centered" else 800
                p.transitions=[Transition("a","b","crossfade",200 if kind=="full" else 400,
                    centered=kind!="full",paired=kind=="paired",overlap_extension=200 if kind=="paired" else None)]
                path=root/f"exchange{i}.rnc"
                write_copy(p,path,key=key)
                self.assertTrue(path.read_bytes().startswith(MAGIC))
                with self.assertRaises(ValueError):read_project(path,key_loader=lambda:os.urandom(32))
                q,warnings=read_project(path,key_file=root/"owner.key")
                self.assertFalse(warnings)
                self.assertEqual(q.transitions,p.transitions)
                self.assertTrue(q.imported_layers and q.exclusive_text_end)
                self.assertEqual(q.clips[0].keys,a.keys)
                self.assertEqual(q.clips[0].motions,a.motions)
                self.assertEqual(q.clips[1].start,b.start)
            p.transitions=[]
            p.clips=[a]
            p.comic_scroll_state=dict(images={"a":dict(start=0,duration=800,track="v",keys={},base={},
                crop="",crop_edges=(0,0,0,0))},extra=[])
            write_copy(p,root/"scroll.rnc")
            q,_=read_project(root/"scroll.rnc")
            self.assertEqual(p.comic_scroll_state,q.comic_scroll_state)

    def test_native_watermark_end_and_style(self):
        from video_overlays import Watermark
        from timeline_project import Motion
        from timeline_render import compose
        with TemporaryDirectory() as temp:
            path=Path(temp)/"mark.rnc"
            c=Clip("wm","w","","text",1400)
            c.text="SD"
            c.motions=[Motion("fade_in",0,520)]
            c.watermark=Watermark("drift",1.)
            p=TimelineProject("Stamp",tracks=[Track("w","Text")],clips=[c],width=320,height=180,fps=30)
            write_copy(p,path)
            q,notes=read_project(path)
            self.assertFalse(notes)
            self.assertEqual(q.clips[0].style,c.style)
            self.assertEqual(q.clips[0].motions,c.motions)
            for t in (120,400,1360,1400):
                self.assertEqual(compose(p,t,lambda *_:None),compose(q,t,lambda *_:None))
            raw=json.loads(path.read_bytes())
            del raw["sd_exclusive_text_end"]
            path.write_text(json.dumps(raw),"utf8")
            source=read_project(path)[0]
            self.assertTrue(source.imported_layers)
            self.assertFalse(source.exclusive_text_end)

    def test_rncx_scroll_restore_and_native_frames(self):
        from comic_scroll import apply_project
        from edit_exchange import new_owner_key
        from timeline_project import Motion
        from timeline_render import compose
        from video_overlays import Watermark
        from PySide6.QtGui import QPainter, QColor
        with TemporaryDirectory() as temp:
            root=Path(temp)
            owner=root/"owner.key"
            key=new_owner_key(owner)
            frames={}
            p=TimelineProject("Scroll",tracks=[Track("v","Still")],width=320,height=180,fps=30)
            for i,ident in enumerate(("a","b")):
                path=root/(ident+".png")
                image=QImage(160,240,QImage.Format_RGB32)
                image.fill(QColor("navy" if i else "orange"))
                painter=QPainter(image)
                painter.fillRect(10,30,140,65,QColor("white"))
                painter.end()
                self.assertTrue(image.save(str(path)))
                frames[ident]=image
                p.clips.append(Clip(ident,"v",str(path),"image",1000,i*1000))
            def check(project,stem):
                dest=root/(stem+".rnc")
                write_copy(project,dest,key=key)
                copy,notes=read_project(dest,key_file=owner)
                self.assertFalse(notes)
                saved=root/(stem+".rncclone")
                copy.save(saved)
                copy=TimelineProject.load(saved)
                def image(c,t):return frames[c.id]
                for t in range(0,project.duration,40):
                    self.assertEqual(compose(project,t,image),compose(copy,t,image),(stem,t))
                return copy
            rolled=check(apply_project(p,"scroll",timing="keep"),"scroll")
            reset=apply_project(rolled,"clear_scroll")
            self.assertEqual([(c.track,c.start,c.duration) for c in reset.clips],[("v",0,1000),("v",1000,1000)])
            a,b=p.clips
            a.motions=[Motion("blur_in",0,560)]
            p.tracks.append(Track("w","Mark"))
            mark=Clip("mark","w","","text",1400)
            mark.text="SD"
            mark.motions=[Motion("fade_in",0,520)]
            mark.watermark=Watermark("drift",1.)
            p.clips.append(mark)
            p.transitions=[Transition("a","b","crossfade",400,centered=True)]
            check(p,"centered")
            b.start=800
            p.transitions=[Transition("a","b","crossfade",200)]
            check(p,"overlap")

    def test_copy(self):
        with TemporaryDirectory() as temp:
            dest=Path(temp)/"copy.rnc"
            png=Path(temp)/"clip.png"
            image=QImage(64,64,QImage.Format_RGB32)
            image.fill(0)
            self.assertTrue(image.save(str(png)))
            a=Clip("a","v",str(png),"image",1000)
            b=Clip("b","v",str(png),"image",1250,750)
            a.set_key("x",0,.50,"linear")
            a.set_key("x",700,.65,"linear")
            b.set_key("opacity",90,.6,"linear")
            p=TimelineProject("Kiểm tra",tracks=[Track("v","Ảnh")],clips=[a,b])
            p.transitions=[Transition("a","b","crossfade",500,centered=True,paired=True,overlap_extension=250)]
            self.assertEqual(write_copy(p,dest),[])
            payload=json.loads(dest.read_bytes())
            self.assertEqual(payload["version"],2)
            incoming=payload["items"][1]
            self.assertEqual(incoming["transition_in"]["from_item_id"],"a")
            self.assertEqual(incoming["keyframes"]["opacity"][0]["value"],0)
            q,notes=read_project(dest)
            self.assertFalse(notes)
            self.assertEqual(q.transitions,p.transitions)
            self.assertEqual(q.clips[0].keys,a.keys)
            self.assertEqual([pt["time"] for pt in incoming["keyframes"]["opacity"]],
                             [0.,.083333,.166667,.25])
            self.assertEqual(q.clips[1].keys,b.keys)
            self.assertEqual(b.keys["opacity"][0]["time"],.09)
            with self.assertRaises(FileExistsError):
                write_copy(p,dest)
            self.assertEqual(json.loads(dest.read_bytes()),payload)
            a.crop="16:9"
            a.set_key("scale",0,.75,"linear")
            a.set_key("scale",1000,1.25,"linear")
            cropped=Path(temp)/"crop.rnc"
            write_copy(p,cropped)
            copy=read_project(cropped)[0].clips[0]
            self.assertEqual(copy.crop_edges,(0,0,21.875,21.875))
            from timeline_render import crop_rectangles
            for clip in (a,copy):
                source,visible=crop_rectangles(clip,64,64,p.width,p.height)
                self.assertAlmostEqual(source.height(),36)
                self.assertAlmostEqual(visible.width()*clip.value("scale",500),p.width)
            self.assertEqual(a.crop,"16:9")
            a.crop_edges=(48,48,0,0)
            with self.assertRaises(ValueError):
                write_copy(p,Path(temp)/"bad.rnc")
            self.assertFalse((Path(temp)/"bad.rnc").exists())

    def test_motion_baked_before_transition(self):
        from timeline_project import Motion
        from timeline_render import clip_transform
        with TemporaryDirectory() as temp:
            png=Path(temp)/"original.png"
            image=QImage(320,180,QImage.Format_RGB32)
            image.fill(0xffaa33)
            self.assertTrue(image.save(str(png)))
            a=Clip("a","v",str(png),"image",1000)
            b=Clip("b","v",str(png),"image",1250,750)
            a.motions=[Motion("fade_in",0,800)]
            b.motions=[Motion("fade_in",250,1000,reverse=True)]
            b.set_key("x",0,.2,"linear")
            b.set_key("x",1250,.8,"linear")
            p=TimelineProject("Motion",tracks=[Track("v","Images")],clips=[a,b])
            p.transitions=[Transition("a","b","crossfade",500,centered=True,paired=True,overlap_extension=250)]
            dest=Path(temp)/"animation.rnc"
            write_copy(p,dest)
            copy,notes=read_project(dest)
            self.assertFalse(notes)
            self.assertEqual(copy.transitions,p.transitions)
            for original,converted in zip(p.clips,copy.clips):
                self.assertTrue(original.motions)
                self.assertFalse(converted.motions)
                for key in ("x","y","scale","rotation","opacity"):
                    self.assertGreaterEqual(len(converted.keys[key]),25)
                for t in (0,250,350,450,750,original.duration):
                    for x,y in zip(clip_transform(original,t),clip_transform(converted,t)):
                        self.assertAlmostEqual(x,y,delta=.002)

    def test_crop_units_muted_clip_and_color_filter(self):
        from edit_exchange import has_scaled_mask
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            video=root/"a.mp4"
            video.touch()
            clip=Clip("a","v",str(video),"video",2000,has_audio=True,muted=True,
                      crop_edges=(5,15,12,23),effect="grayscale",base={"volume":.65,"scale":.35})
            clip.set_key("volume",500,.25,"linear")
            clip.set_key("opacity",500,.8,"linear")
            p=TimelineProject("test",tracks=[Track("v","V")],clips=[clip])
            self.assertTrue(has_scaled_mask(p))
            dest=root/"c.rnc"
            write_copy(p,dest)
            data=json.loads(dest.read_text("utf8"))
            row=data["items"][0]
            self.assertEqual([row["crop_"+k] for k in ("left","top","right","bottom")],[.05,.12,.15,.23])
            self.assertEqual(row["volume"],0)
            self.assertNotIn("volume",row["keyframes"])
            q,notes=read_project(dest)
            self.assertFalse(notes)
            loaded=q.clips[0]
            self.assertTrue(loaded.muted)
            self.assertEqual(loaded.base["volume"],.65)
            self.assertEqual(loaded.keys,clip.keys)
            self.assertEqual(loaded.filters,clip.filters)
            self.assertEqual(loaded.crop_edges,clip.crop_edges)
            row.update(crop_left=5,crop_top=15,crop_right=12,crop_bottom=23)
            dest.write_text(json.dumps(data),encoding="utf8")
            self.assertEqual(read_project(dest)[0].clips[0].crop_edges,clip.crop_edges)

    def test_ffmpeg_environment(self):
        from system_limits import ffmpeg_environment,storage_folders
        with TemporaryDirectory() as tmp, patch.dict(os.environ,{"LOCALAPPDATA":tmp},clear=True):
            root=Path(tmp)
            env=ffmpeg_environment()
            self.assertEqual(Path(env["CUDA_CACHE_PATH"]),root/"SD Studio"/"cache"/"cuda")
            self.assertNotIn("CUDA_CACHE_PATH",os.environ)
            self.assertEqual(storage_folders(root/"a"/"b.mp4",root/"b")[0],root)
            os.environ.update(CUDA_CACHE_PATH=tmp,CUDA_CACHE_DISABLE="1")
            env=ffmpeg_environment()
            self.assertEqual((env["CUDA_CACHE_PATH"],env["CUDA_CACHE_DISABLE"]),(tmp,"1"))

    def test_trimmed_video_source_and_text(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            media=str(root/"video.mp4")
            Path(media).touch()
            clip=Clip("clip","v",media,"video",2000,trim=1568,speed=1.6)
            title=Clip("title","t","","text",1800,text="Hà Nội",base={"font_size":62.})
            title.set_key("font_size",1000,96,"linear")
            project=TimelineProject("Đoạn ngắn",tracks=[Track("v","Video"),Track("t","Text")],
                                    clips=[clip,title],media={media:["video",2000]})
            dest=root/"trimmed.rnc"
            write_copy(project,dest)
            copy,notes=read_project(dest)
            self.assertFalse(notes)
            self.assertEqual(copy.media[str(Path(media).resolve())],["video",2000])
            self.assertEqual(copy.clips[1].base["font_size"],62)
            self.assertEqual(copy.clips[1].keys,title.keys)
            self.assertEqual(copy.clips[1].style,title.style)
            self.assertFalse(copy.clips[1].text_effects.get("imported_points"))

    def test_tls(self):
        context=verified_context()
        self.assertTrue(context.check_hostname)
        self.assertEqual(context.verify_mode,ssl.CERT_REQUIRED)
        config=verified_qt_configuration()
        self.assertEqual(config.peerVerifyMode(),QSslSocket.VerifyPeer)
        self.assertTrue(config.caCertificates())

    def test_diagnostic(self):
        err=URLError(socket.gaierror("secret.domain"))
        self.assertEqual(network_diagnostic(err),"URLError / DNS_LOOKUP_FAILED")
        err.__cause__=err
        self.assertEqual(network_diagnostic(err),"URLError")
        self.assertEqual(network_diagnostic(ssl.SSLCertVerificationError()),"TLS_VERIFY_FAILED")

    def test_disk(self):
        err=OSError(28,"write")
        self.assertTrue(full_disk(err))
        self.assertFalse(full_disk(OSError(13,"access")))
        def click():
            dlg=self.app.activeModalWidget()
            dlg.findChild(QDialogButtonBox).buttons()[0].click()
            if dlg.isVisible():
                dlg.reject()
        for free,accepted in ((63,False),(64,True)):
            with patch("system_limits.shutil.disk_usage") as usage:
                usage.return_value.free=free*1024**2
                QTimer.singleShot(0,click)
                self.assertEqual(prompt_space(None,Path.cwd()),accepted)

    def test_first_full_folder_226(self):
        from PySide6.QtWidgets import QLabel
        seen=[]
        def close():
            dlg=self.app.activeModalWidget()
            seen.extend(v.text() for v in dlg.findChildren(QLabel) if " MB trống" in v.text())
            dlg.reject()
        with patch("system_limits.storage_folders",return_value=[Path("first"),Path("second")]), \
             patch("system_limits.shutil.disk_usage") as usage:
            usage.return_value.free=63*1024**2
            QTimer.singleShot(0,close)
            self.assertFalse(prompt_space(None,Path("first")))
            usage.assert_called_once_with(Path("first"))
        self.assertEqual(seen,["Cần dọn thêm dung lượng (ít nhất 64 MB trống).\nfirst · còn 0.06 GB"])

    def test_space_resume_editor_from_qt(self):
        import errno,time
        from system_limits import space_gate
        from studio_editor import Editor
        from types import SimpleNamespace
        from threading import Event, Thread
        editor=SimpleNamespace(voice_stop=Event(),storage_gate=space_gate(None),speech_progress=lambda text:None)
        calls=[]
        dialog_titles=[]
        result=[]
        def synth(source,options):
            calls.append(source)
            if len(calls)==1:
                raise OSError(errno.ENOSPC,"no space left on device")
            return "ok"
        def run():
            result.append(Editor.render_speech_job(editor,synth,"voice",SimpleNamespace(directory=Path.cwd())))
        def respond():
            dialog=self.app.activeModalWidget()
            if dialog and dialog.findChild(QDialogButtonBox):
                dialog_titles.append(dialog.windowTitle())
                buttons=dialog.findChild(QDialogButtonBox)
                next(b for b in buttons.buttons() if buttons.buttonRole(b)==QDialogButtonBox.AcceptRole).click()
        job=Thread(target=run,daemon=True)
        timer=QTimer()
        timer.timeout.connect(respond)
        timer.start(30)
        limit=QTimer()
        limit.setSingleShot(True)
        limit.timeout.connect(editor.voice_stop.set)
        limit.start(4000)
        job.start()
        deadline=time.monotonic()+5
        try:
            while job.is_alive() and time.monotonic()<deadline:
                self.app.processEvents()
                time.sleep(.01)
        finally:
            timer.stop()
            limit.stop()
            editor.voice_stop.set()
        self.assertEqual(result,["ok"])
        self.assertEqual(calls,["voice","voice"])
        self.assertEqual(len(dialog_titles),1)
        self.assertIn("Hết dung lượng",dialog_titles[0])

    def test_space_one_prompt_per_active_job(self):
        from system_limits import space_gate
        from threading import Event, Thread
        import time
        # Observe workers reaching the wait without racing Qt event delivery.
        waiting=[]
        class WaitEvent(Event):
            def wait(self,timeout=None):
                from threading import current_thread
                waiting.append(current_thread().ident)
                return super().wait(timeout)
        with patch("threading.Event",WaitEvent):
            gate=space_gate(None)
        stop=Event()
        results=[]
        def run(token):
            results.append(gate.ask(Path.cwd(),OSError(28,"full"),token))
        with patch("system_limits.prompt_space",return_value=True) as prompt:
            workers=[Thread(target=run,args=(token,),daemon=True) for token in (stop,stop,Event())]
            for job in workers:job.start()
            limit=time.monotonic()+3
            while len(set(waiting))<3 and time.monotonic()<limit:time.sleep(.005)
            self.app.processEvents()
            for job in workers:job.join(1)
            self.assertEqual(results,[True]*3)
            self.assertEqual(prompt.call_count,2)
            self.assertFalse(gate.requests)
            # A later failure must not reuse a completed decision.
            prompt.return_value=False
            job=Thread(target=run,args=(stop,),daemon=True)
            job.start()
            while job.is_alive() and time.monotonic()<limit:
                self.app.processEvents()
                time.sleep(.005)
            self.assertEqual(results,[True]*3+[False])
            self.assertEqual(prompt.call_count,3)

    def test_space_cancel_from_worker(self):
        from system_limits import space_gate
        from threading import Event, Thread
        import time
        gate=space_gate(None)
        stopped=Event()
        result=[]
        job=Thread(target=lambda:result.append(gate.ask(Path.cwd(),OSError(28,"full"),stopped)),daemon=True)
        job.start()
        QTimer.singleShot(100,stopped.set)
        deadline=time.monotonic()+4
        while job.is_alive() and time.monotonic()<deadline:
            self.app.processEvents()
            time.sleep(.01)
        self.assertEqual(result,[False])
        self.assertFalse(gate.open)

    def test_cpu(self):
        n,cpu,mask=cpu_budget()
        self.assertTrue(1<=cpu<=n)
        if mask:self.assertEqual(mask.bit_count(),cpu)
        for n,expected in ((2,2),(4,4),(8,7),(20,18),(32,30)):
            with patch.object(os,"cpu_count",return_value=n),patch.object(os,"name","posix"):
                self.assertEqual(cpu_budget(),(n,expected,0))
