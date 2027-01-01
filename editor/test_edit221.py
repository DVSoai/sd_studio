from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest import TestCase
from unittest.mock import patch
from concurrent.futures import CancelledError
import json
import subprocess
import os
from PySide6.QtWidgets import QApplication
from timeline_project import TimelineProject, Clip, ffmpeg_tool
from keyframe_panel import scaled_keys
from animation_curves import evaluate
from edit_import import read_project
from editor_speech import request, grouped_dialogue
from preview_proxy import cached, build


class Edit221(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])


    def tearDown(self):
        # Flush deleteLater while the Qt event dispatcher still exists.
        from PySide6.QtCore import QEvent
        self.app.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    def test_filter_preflight(self):
        from timeline_render import preflight, ExportOptions
        project=TimelineProject("Filter",width=640,height=360)
        with patch("timeline_render.available_filters",return_value={"scale","crop"}):
            preflight("ffmpeg",project,[],ExportOptions(),["scale=640:360,crop=320:180"])
            with self.assertRaisesRegex(ValueError,"hflip"):
                preflight("ffmpeg",project,[],ExportOptions(),["scale=640:360,hflip"])

    def test_scene_observations(self):
        from editor_scenes import valid_observation
        self.assertFalse(valid_observation("00:00:02 00:00:04"))
        self.assertFalse(valid_observation("I cannot see the image."))
        self.assertFalse(valid_observation("the same " * 25))
        self.assertTrue(valid_observation("A person opens the door."))

    def test_live_waveform_and_caption_import(self):
        from timeline_render import title_layout, export_timeline, ExportOptions
        with TemporaryDirectory() as folder:
            d=Path(folder)
            audio=d/"tone.wav"
            subprocess.run([ffmpeg_tool("ffmpeg"),"-v","error","-f","lavfi","-i",
                            "sine=frequency=420:duration=1",str(audio)],check=True)
            uri="rinachi-live-waveform://wave"
            data=dict(version=2,width=640,height=360,
                tracks=[dict(id=i,name=i) for i in ("wave","title","sound")],
                media=[dict(path=uri,kind="image")],
                items=[
                    dict(kind="image",id="wave",track_id="wave",start=0,duration=1,path=uri,
                         visualizer=dict(live=True,preset_id="line",audio_item_id="tone",
                             width_scale=1.1,style=dict(wave_color="11ACEE",accent_color="#ABEEDD"))),
                    dict(kind="text",id="title",track_id="title",start=0,duration=1,
                         text="Tiếng Việt\nHai dòng",line_spacing=1.45,text_wrap=False,
                         editor_subtitle_path="speech.srt",subtitle_continues=True),
                    dict(kind="audio",id="tone",track_id="sound",start=0,duration=1,path="tone.wav")])
            path=d/"test.rnc"
            path.write_text(json.dumps(data),"utf8")
            project,warnings=read_project(path)
            self.assertFalse(warnings)
            project.save(d/"copy.rncclone")
            restored=TimelineProject.load(d/"copy.rncclone")
            wave,title,_=restored.clips
            self.assertEqual(wave.waveform.audio_id,"tone")
            self.assertEqual(wave.waveform.settings()["wave_color"],"#11ACEE")
            self.assertEqual(wave.base["scale"],1.1)
            self.assertEqual(title.editor_subtitle_path,"speech.srt")
            self.assertTrue(title.subtitle_continues)
            self.assertFalse(title.text_wrap)
            self.assertEqual(title.text_effects["line_spacing"],1.45)
            self.assertEqual(len(title_layout(title,0,640,360)[4]),2)
            export_timeline(restored,d/"wave.mp4",ExportOptions(fps=30,prefer_gpu=False))
            self.assertGreater((d/"wave.mp4").stat().st_size,1000)
            data["items"].pop()
            path.write_text(json.dumps(data),"utf8")
            self.assertIn("visualizer.audio_item_id",read_project(path)[1])


    def test_review_visual_source(self):
        from editor_scenes import scene_plan
        from review_dialog import ReviewDialog
        from timeline_review import prepare_review
        from studio_preferences import preference
        with TemporaryDirectory() as folder:
            p=TimelineProject("Review")
            track=p.add_track()
            clip=Clip("c",track.id,str(Path(folder)/"silent.mp4"),"video",40000,5000,trim=1200,speed=1.5)
            p.clips.append(clip)
            plan=list(scene_plan([clip]))
            self.assertEqual([t for t,_ in plan],[5000,25000])
            self.assertEqual([t for _,t,_ in plan[0][1]],[2.7,11.7,20.7,29.7])
            with patch("review_dialog.preference",side_effect=lambda k,*args: "visual_scenes" if k=="review-style" else preference(k,*args)):
                dialog=ReviewDialog(None,p,clip,[],Path(folder))
                clips,options=dialog.job()
                self.assertEqual(clips,[clip])
                self.assertEqual(options.source,"visual")
                dialog.close()
                dialog.deleteLater()
            from dataclasses import replace
            options=replace(options,writer_mode="local",writer_provider="extract",voice_language="en")
            with patch("editor_scenes.read_scenes",return_value=[(5000,"A boat moves across water.")]),patch("timeline_review.recognize") as stt:
                script=prepare_review(clips,options,90000,lambda message:None)
                stt.assert_not_called()
                self.assertEqual(script.words,"A boat moves across water.")
                self.assertEqual(script.span,40000)

    def test_review_repeated_gram_boundary(self):
        from review_package import repeated_phrases
        a="one two three four five six seven eight nine ten eleven"
        self.assertFalse(repeated_phrases(a+" red") & repeated_phrases(a+" blue"))
        self.assertTrue(repeated_phrases(a+" red here") & repeated_phrases(a+" red there"))

    def test_caption_roles(self):
        rows=[(0,500,"Chào"),(500,1000,"bạn."),(1200,1600,"你好"),(1620,2000,"朋友"),
              (2100,2600,"mình"),(2650,2900,"đây"),(3000,3500,"[An] Bạn ơi")]
        clip=Clip("c","a","movie.mp4","video",5000)
        original,dialogue,roles=grouped_dialogue(rows,rows,["","","","","male","female","female"],[clip])
        self.assertEqual([r[-1] for r in dialogue],["Chào bạn.","你好朋友","mình","đây","[An] Bạn ơi"])
        self.assertEqual(roles[-3:],["male","female","female"])
        self.assertEqual(original[0][:2],(0,1000))

    def test_retry(self):
        stop=Event()
        events=[]
        with patch.object(stop,"wait",return_value=False) as wait:
            def speak():
                if len(events)<4:
                    raise TimeoutError("timeout")
                return "done"
            self.assertEqual(request(speak,events.append,stop),"done")
            self.assertEqual([args[0][0] for args in wait.call_args_list],[10,20,40,60])
            with self.assertRaisesRegex(RuntimeError,"Hồ sơ Web"):
                request(lambda: (_ for _ in ()).throw(RuntimeError("session expired")),events.append,stop)
            self.assertEqual(wait.call_count,4)
            stop.set()
            with self.assertRaises(CancelledError):
                request(speak,events.append,stop)

    def test_reverse(self):
        clip=Clip("c","a","test.mp4","video",2000)
        keys=dict(scale=[dict(time=0,value=1,easing="bezier",bezier=[.1,.6,.8,.97]),
                         dict(time=1,value=1.4,easing="ease_in"),dict(time=2,value=.8)])
        reverse=scaled_keys(clip,keys,2000,reverse=True)
        for i in range(101):
            self.assertAlmostEqual(evaluate(keys["scale"],i/50,1),evaluate(reverse["scale"],2-i/50,1))

    def test_project_and_proxy(self):
        with TemporaryDirectory() as folder, patch.dict(os.environ,LOCALAPPDATA=folder):
            d=Path(folder)
            source=d/"video.mp4"
            subprocess.run([ffmpeg_tool("ffmpeg"),"-v","error","-f","lavfi","-i","testsrc2=s=320x180:r=25:d=2",
                            "-f","lavfi","-i","sine=d=2","-c:v","libx264","-c:a","aac",str(source)],check=True)
            path=d/"test.rnc"
            data=dict(version=2,title="Dự án",width=320,height=180,tracks=[
                dict(id="v",name="Video",audio_gain=1.1),dict(id="t",name="Chữ",locked=True)],
                items=[dict(id="a",track_id="v",kind="video",start=0,duration=1.5,trim_in=.2,
                            has_audio=True,path="video.mp4",keyframes=dict(scale=[dict(time=0,value=1)])),
                       dict(id="b",track_id="t",kind="text",start=.1,duration=.5,text="Đối chiếu",speaker_gender="female")])
            path.write_text(json.dumps(data),"utf8")
            project,warnings=read_project(path)
            self.assertFalse(warnings)
            project.save(d/"copy.rncclone")
            restored=TimelineProject.load(d/"copy.rncclone")
            c=restored.clips[0]
            self.assertEqual(c.trim,200)
            self.assertEqual(restored.clips[1].speaker_gender,"female")
            self.assertTrue(restored.tracks[0].locked)
            self.assertEqual(restored.tracks[1].gain,1.1)
            proxy=build(c,Event())
            self.assertEqual(cached(c),proxy)
            self.assertTrue(Path(c.path).samefile(source))
            self.assertEqual(build(c,Event()),proxy)
            c.trim=100
            self.assertNotEqual(cached(c),proxy)
            self.assertEqual(json.loads(path.read_text("utf8")),data)
            data["kind"]="rinachi-fast-edit"
            path.write_text(json.dumps(data),"utf8")
            with self.assertRaisesRegex(ValueError,"Fast Edit"):
                read_project(path)

    def test_local_history(self):
        from editor_speech import speech_files
        from PySide6.QtCore import QSettings
        with TemporaryDirectory() as folder:
            path = Path(folder)/"test.wav"
            path.write_bytes(b"sample")
            store = QSettings(str(Path(folder)/"temp.ini"),QSettings.IniFormat)
            with patch("PySide6.QtCore.QSettings",return_value=store):
                speech_files([path],"A")
                self.assertEqual(speech_files()[0][2],"A")
                path.write_bytes(b"replacement")
                self.assertEqual(speech_files(),[])
                speech_files([path],"B")
                self.assertEqual(speech_files(forget=[path.resolve()]),[])
                self.assertTrue(path.is_file())

    def test_linked_pair_and_overlays(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root/"sample.mp4").touch()
            path = root/"layers.rnc"
            edge = dict(effect_id="crossfade",duration=.75,pair_duration=1.5,
                        params={"curve":1},base_keyframes={"opacity":[]})
            video = dict(track_id="v",kind="video",path="sample.mp4",has_audio=True)
            data = dict(version=2,tracks=[dict(id="t",name="Logo"),dict(id="v",name="Layer 1")],
                        video_overlays=dict(subtitle_cover=dict(enabled=True,mode="color",
                            region=[.1,.8,.8,.1],source_spans=[[.2,.6]])),items=[
                dict(**video,id="a",start=0,duration=3,transition_out=dict(**edge,to_item_id="b")),
                dict(**video,id="b",start=2.25,duration=4,trim_in=3,
                     keyframes=dict(opacity=[dict(time=0,value=0)]),
                     transition_in=dict(**edge,from_item_id="a",timeline_before=dict(start=3.25,duration=3))),
                dict(id="l",track_id="t",kind="text",text="Brand",start=0,duration=6.25,fade_in=.5,
                     watermark=dict(role="project_logo",preset="nova",size_percent=22))])
            path.write_text(json.dumps(data),"utf8")
            p,warnings = read_project(path)
            self.assertFalse(warnings)
            a,b,logo = p.clips
            self.assertEqual([t.id for t in p.tracks],["v","t"])
            self.assertEqual(p.duration,6250)
            self.assertEqual(p.transitions[0].bounds(b),(2250,3000))
            self.assertEqual(b.start,2250)
            self.assertNotIn("opacity",b.keys)
            self.assertEqual(logo.logo["preset"],"Orbit")
            self.assertAlmostEqual(logo.value("opacity",250),.5)
            self.assertTrue(a.cover.active_at(p,350,a))
            self.assertFalse(a.cover.active_at(p,600,a))
            p.set_centered_transition(b,"",0)
            self.assertEqual((b.start,b.duration),(3250,3000))
            data["items"][0]["transition_out"]["to_item_id"]="missing"
            path.write_text(json.dumps(data),"utf8")
            with self.assertRaisesRegex(ValueError,"liên kết"):
                read_project(path)

    def test_key_file_scoped_to_one_import(self):
        from rnv import encode, ProjectKeyRequired
        with TemporaryDirectory() as folder, patch.dict(os.environ, RINACHI_RNV_KEY_HEX="", RINACHI_RNV_KEY_FILE=""):
            root=Path(folder)
            sample=root/"private.rnc"
            payload=dict(title="Private",version=2,tracks=[dict(id="t",name="Logo")],
                         items=[dict(id="a",kind="text",text="ABC",track_id="t",start=0,duration=2)])
            keyfile=root/"owner.key"
            keyfile.write_bytes(os.urandom(32))
            with patch.dict(os.environ,RINACHI_RNV_KEY_FILE=str(keyfile)):
                sample.write_bytes(encode(json.dumps(payload).encode()))
            original=sample.read_bytes()
            project,warnings=read_project(sample,key_file=keyfile)
            self.assertEqual(project.name,"Private")
            self.assertFalse(warnings)
            self.assertEqual(original,sample.read_bytes())
            with self.assertRaises(ProjectKeyRequired):
                read_project(sample)
            keyfile.write_bytes(os.urandom(32))
            with self.assertRaisesRegex(ValueError,"Sai khóa"):
                read_project(sample,key_file=keyfile)

    def test_crossfade_repeat_and_restore(self):
        from timeline_render import compose
        from PySide6.QtGui import QImage,QColor
        p=TimelineProject("Pair",width=640,height=360)
        t=p.add_track()
        a,b=[Clip(k,t.id,str(Path("source.mp4").resolve()),"video",3000,i*3000)
             for i,k in enumerate(("red","blue"))]
        p.clips=[a,b]
        def solid(c,time):
            im=QImage(640,360,QImage.Format_RGBA8888)
            im.fill(QColor(c.id))
            return im
        for size in (1500,1000,1500):
            p.set_centered_transition(b,"crossfade",size)
            p.validate()
            self.assertEqual((b.start,b.end),(3000-size//2,6000))
        for frame,blue in ((65,0),(75,89),(80,144),(90,252)):
            pixel=compose(p,frame*1000/30,solid).pixelColor(300,180)
            self.assertLessEqual(abs(pixel.blue()-blue),5)
        p.discard_linked_transitions(a)
        p.validate()
        self.assertEqual((b.start,b.end),(3000,6000))

    def test_protected_project_stays_local(self):
        from edit_session import EditSession
        from types import SimpleNamespace
        from PySide6.QtWidgets import QWidget,QFileDialog
        with TemporaryDirectory() as folder, patch.dict(os.environ,LOCALAPPDATA=folder,RINACHI_RNV_KEY_HEX="",RINACHI_RNV_KEY_FILE=""):
            path=Path(folder)/"dự án thử.rnc"
            original=b"RNCX"+bytes([1])+bytes(64)
            path.write_bytes(original)
            session=SimpleNamespace(proc=None,shell=QWidget())
            with patch("edit_session.QProcess") as proc, patch.object(QFileDialog,"getOpenFileName",return_value=("","")) as picker:
                with self.assertRaisesRegex(ValueError,"khóa"):
                    EditSession.open(session,path)
                picker.assert_not_called()
                EditSession.open(session,path,with_key=True)
                picker.assert_called_once()
                proc.assert_not_called()
                self.assertEqual(path.read_bytes(),original)

    def test_legacy_relative_project(self):
        with TemporaryDirectory() as folder:
            d=Path(folder)
            for name in ("a.mp4","b.mp4","overlay.png","sound.wav"):
                (d/name).touch()
            path=d/"legacy.rnc"
            data=dict(version=1,title="Legacy",width=640,height=360,
                clips=[dict(id="a",path="a.mp4",source_duration=3,trim_in=.25,has_audio=False),
                       dict(id="b",path="b.mp4",source_duration=3,transition="crossfade",transition_duration=.5,has_audio=False)],
                texts=[dict(text="Phụ đề",start=.4,duration=1)],
                overlays=[dict(path="overlay.png",duration=2)],
                audios=[dict(path="sound.wav",duration=2)])
            path.write_text(json.dumps(data),encoding="utf8")
            project,warnings=read_project(path)
            project.validate()
            self.assertEqual(len(project.tracks),4)
            project.save(d/"copy.rncclone")
            restored=TimelineProject.load(d/"copy.rncclone")
            self.assertEqual(len(restored.clips),5)
            b=next(c for c in restored.clips if c.id=="b")
            self.assertEqual(restored.transitions[0].bounds(b),(2250,2750))

    def test_saved_key_lifecycle(self):
        from edit_project_key import location, save_key, load_key, forget_key
        from rnv import encode, ProjectKeyRequired
        with TemporaryDirectory() as folder, patch.dict(os.environ, LOCALAPPDATA=folder,
                RINACHI_RNV_KEY_HEX="", RINACHI_RNV_KEY_FILE=""):
            d=Path(folder)
            path=d/"encrypted.rnc"
            keyfile=d/"owner.key"
            key=os.urandom(32)
            keyfile.write_bytes(key)
            payload=json.dumps(dict(title="Local",version=2,tracks=[dict(id="t",name="Text")],
                items=[dict(id="i",kind="text",track_id="t",text="SD",start=0,duration=1)])).encode()
            with patch.dict(os.environ,RINACHI_RNV_KEY_FILE=str(keyfile)):
                path.write_bytes(encode(payload))
            original=path.read_bytes()
            save_key(keyfile)
            keyfile.unlink()
            self.assertNotIn(key,location().read_bytes())
            self.assertNotIn(key.hex().encode(),location().read_bytes())
            self.assertEqual(read_project(path,key_loader=load_key)[0].name,"Local")
            self.assertEqual(encode(payload),payload)
            keyfile.write_bytes(b"invalid")
            with self.assertRaises(ValueError):
                save_key(keyfile)
            self.assertEqual(load_key(),key)
            keyfile.write_text(os.urandom(32).hex(),encoding="ascii")
            save_key(keyfile)
            with self.assertRaisesRegex(ValueError,"Sai khóa"):
                read_project(path,key_loader=load_key)
            keyfile.write_bytes(key)
            self.assertEqual(read_project(path,key_file=keyfile,key_loader=load_key)[0].name,"Local")
            self.assertNotEqual(load_key(),key)
            location().write_bytes(b"corrupt")
            with self.assertRaisesRegex(ValueError,"chọn lại"):
                read_project(path,key_loader=load_key)
            plain=d/"plain.rnc"
            plain.write_bytes(payload)
            self.assertEqual(read_project(plain,key_loader=load_key)[0].name,"Local")
            forget_key()
            self.assertIsNone(load_key())
            with self.assertRaises(ProjectKeyRequired):
                read_project(path,key_loader=load_key)
            self.assertEqual(path.read_bytes(),original)
            self.assertEqual(keyfile.read_bytes(),key)

    def test_project_key_button(self):
        from studio_workspace import Workspace, Projects
        from PySide6.QtWidgets import QPushButton
        from types import SimpleNamespace
        root=Path(__file__).resolve().parents[1]
        shell=SimpleNamespace(icons=root/"assets/studio/desktop/assets/icons")
        shell.icon=Workspace.icon.__get__(shell)
        shell.button=Workspace.button.__get__(shell)
        panel=Projects(shell,root/"bin/Release/SD Studio.exe")
        try:
            button=next(b for b in panel.findChildren(QPushButton) if b.text()=="Khóa .rnc")
            self.assertFalse(button.icon().isNull())
            with patch("edit_project_key.configure") as configure:
                button.click()
                configure.assert_called_once_with(panel)
        finally:
            panel.deleteLater()

    def test_scaled_crossfade_real_ffmpeg(self):
        # 224 tried to merge a 112x62 layer with a 320x180 alpha plane.
        from edit_exchange import write_copy
        from native_layers import imported_crossfades
        from timeline_project import Track, Transition
        with TemporaryDirectory() as temp:
            folder=Path(temp)
            source=folder/"source.mp4"
            cmd=[ffmpeg_tool("ffmpeg"),"-nostdin","-v","error","-xerror"]
            subprocess.run([*cmd,"-f","lavfi","-i","testsrc2=size=320x180:rate=30",
                            "-t","2","-c:v","libx264",str(source)],check=True,timeout=30)
            clips=[Clip(key,"v",str(source),"video",duration,start,base={"scale":.35})
                   for key,duration,start in (("a",1000,0),("b",1250,750))]
            project=TimelineProject("Pair",width=320,height=180,fps=30,tracks=[Track("v","Video")],
                                    clips=clips,media={str(source):["video",2000]})
            project.transitions=[Transition("a","b","crossfade",500,centered=True,
                                            paired=True,overlap_extension=250)]
            dest=folder/"pair.rnc"
            write_copy(project,dest)
            pair,warnings=read_project(dest)
            self.assertFalse(warnings)
            args,graph,frames=imported_crossfades(pair,[],0,folder)
            self.assertEqual(frames,60)
            raw=subprocess.check_output([*cmd,"-filter_complex_threads","2",*args,
                "-filter_complex",";".join(graph),"-map","[finalv]","-frames:v",str(frames),
                "-pix_fmt","rgb24","-f","rawvideo","-"],timeout=30)
            self.assertEqual(len(raw),320*180*3*frames)
            self.assertTrue(any(raw[25*320*180*3:26*320*180*3]))

    def test_native_mixed_aspect_alpha(self):
        from native_layers import imported_crossfades
        from timeline_project import Track,Transition
        with TemporaryDirectory() as temp:
            folder=Path(temp)
            cmd=[ffmpeg_tool("ffmpeg"),"-nostdin","-v","error","-xerror"]
            clips=[]
            for key,color,size,start in (("a","red","320x180",0),("b","blue","90x180",500)):
                path=folder/(key+".mp4")
                subprocess.run([*cmd,"-f","lavfi","-i",f"color={color}:size={size}:rate=30",
                                "-t","1","-c:v","libx264",str(path)],check=True,timeout=30)
                clips.append(Clip(key,"v",str(path),"video",1000,start,base={"scale":.5}))
            p=TimelineProject("Mixed",width=320,height=180,fps=30,tracks=[Track("v","Video")],
                              clips=clips,imported_layers=True)
            p.transitions=[Transition("a","b","crossfade",1000,centered=True,paired=True,overlap_extension=500)]
            args,graph,frames=imported_crossfades(p,[],0,folder)
            self.assertIn("alphaextract",";".join(graph))
            raw=subprocess.check_output([*cmd,"-filter_complex_threads","2",*args,
                "-filter_complex",";".join(graph),"-map","[finalv]","-frames:v",str(frames),
                "-pix_fmt","rgb24","-f","rawvideo","-"],timeout=30)
            self.assertEqual(len(raw),320*180*3*45)
            def pixel(x,n):
                pos=(n*180*320+90*320+x)*3
                return tuple(raw[pos:pos+3])
            self.assertGreater(pixel(110,27)[0],230)
            self.assertGreater(pixel(160,27)[2],180)
            self.assertLess(pixel(160,16)[2],40)
            self.assertLess(max(pixel(110,39)),15)

    def test_imported_crossfade_padding_after_reload(self):
        from timeline_render import past_overlap_source, direct_audio, ExportOptions
        from native_layers import imported_crossfades
        with TemporaryDirectory() as folder:
            d=Path(folder)
            (d/"film.mp4").touch()
            path=d/"pair.rnc"
            video=dict(track_id="v",kind="video",path="film.mp4",speed=1.6,has_audio=False,start=0)
            edge=dict(effect_id="crossfade",duration=.98,pair_duration=1.96,
                      base_keyframes={},params={"fade":1,"curve":1})
            data=dict(version=2,width=640,height=360,tracks=[dict(id="v",name="Video")],
                      media=[dict(kind="video",path="film.mp4",duration=2)],items=[
                dict(**video,id="a",duration=.98,transition_out=dict(**edge,to_item_id="b")),
                dict(**video,id="b",duration=2,trim_in=1.568,
                     transition_in=dict(**edge,from_item_id="a",overlap_extension=.75,
                                        timeline_before=dict(start=.98,duration=1.02)))])
            path.write_text(json.dumps(data),encoding="utf8")
            project,_=read_project(path)
            project.save(d/"pair.rncclone")
            p=TimelineProject.load(d/"pair.rncclone")
            self.assertTrue(p.imported_layers)
            self.assertEqual(p.transitions[0].overlap_extension,750)
            self.assertFalse(past_overlap_source(p,p.clips[1],1000))
            self.assertTrue(past_overlap_source(p,p.clips[1],31000/30))
            with patch("native_layers.probe",return_value=("video",2000,False,640,360,30)):
                args,graph,count=imported_crossfades(p,[],1,d)
                self.assertEqual(count,60)
                self.assertIn("stop_duration=0.750000","".join(graph))
                self.assertIn("alphamerge","".join(graph))
                for clip in p.clips:clip.base["scale"]=.35
                _,scaled,_=imported_crossfades(p,[],1,d)
                self.assertIn("scale=224:124,setsar=1", "".join(scaled))
                self.assertIn("scale=224:124:flags=fast_bilinear", "".join(scaled))
                p.transitions[0].params["zoom"]=.2
                self.assertIsNone(imported_crossfades(p,[],1,d))
            flags=direct_audio(None,p,[],d,"aac",ExportOptions(),None)[2]
            self.assertIn("44100",flags)
            self.assertEqual(direct_audio(None,p,[],d,"aac",ExportOptions(mute_source=True),None)[2],["-an"])
