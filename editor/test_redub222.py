import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch
import wave

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from redub_session import Session, merge, is_voice
from subtitle_tracks import parse_srt, write_cues
from subtitle_dubbing import DubbingDialog, CueEdit, DragStrip, stamp
from timeline_project import TimelineProject, Clip
from fast_artifacts import ready


def wav(path, samples):
    with wave.open(str(path),"wb") as w:
        w.setparams((1,2,24000,0,"NONE",""))
        w.writeframes(samples)


def read(path):
    with wave.open(str(path),"rb") as w:
        return w.readframes(w.getnframes())


class Redub222(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.path=self.root/"voice.wav"
        self.original=b"\x23\x01"*24000
        wav(self.path,self.original)
        self.p=p=TimelineProject("Test")
        self.audio=p.add_track()
        self.audio.name="Lồng tiếng"
        self.text=p.add_track()
        self.text.name="Phụ đề dịch"
        self.rows=[(0,380,"Chào"),(600,1000,"Tạm biệt")]
        for a,b,text in self.rows:
            p.add_text(text,"Arial","#ffffff",b-a,self.text,a)
        self.clip=Clip("wav",self.audio.id,str(self.path),"audio",1000,0,has_audio=True)
        p.clips.append(self.clip)
        self.owner=SimpleNamespace(project=p,snapshot=Mock(),changed=Mock(),audio_directory=lambda:self.root)

    def import_job(self):
        return dict(source="film.mp4",options=dict(mode="voiceover",engine="edge",speaker="test")),dict(
            cues=[dict(start=a/1000,end=b/1000,text=t) for a,b,t in self.rows],
            narration=dict(path="voice.wav",duration=1,start=0))

    def test_import_fast_independent_voice_history(self):
        from fast_artifacts import import_record_audio,Stages
        job,art=self.import_job()
        wav(self.root/"old.wav",b"\0\0"*24000)
        original=dict(cues={"fast-cue-0":"Trước","fast-cue-1":"Tạm biệt"},
                      voice_items=[dict(path="old.wav",duration=1)])
        art["_subtitle_dubbing_history"]={"captions":{"entries":[original,{},dict(original,voice_items=[art["narration"]])]}}
        self.assertEqual(import_record_audio(job,{"artifact":art},self.root,self.root/"Imports"),1)
        self.path.unlink()
        (self.root/"old.wav").unlink()
        s=Session(SimpleNamespace(record=lambda:job))
        self.assertEqual(read(s.folder/s.wav),self.original)
        self.assertEqual(s.rows,self.rows)
        self.assertEqual(len(s.history),2)
        self.assertEqual(s.history[0]["texts"][0],"Trước")
        self.assertEqual(read(Path(s.history[0]["artifact"]["directory"])/s.wav),b"\0\0"*24000)
        self.assertEqual(Stages(job,self.root,Mock()).previous,s.folder)
        job["options"]["rate"]=115
        self.assertIsNone(Stages(job,self.root,Mock()).previous)

    def test_import_fast_invalid_does_not_register_checkpoint(self):
        from fast_artifacts import import_record_audio
        for voice in ("missing.wav","voice.mp4",r"\\server\share\file.wav"):
            job,art=self.import_job()
            art["narration"]["path"]=voice
            with self.assertRaises(ValueError):
                import_record_audio(job,{"artifact":art},self.root,self.root/"Imports")
            self.assertNotIn("artifact",job)
        self.assertFalse(list((self.root/"Imports").iterdir()))

    def test_import_fast_review_offset(self):
        from fast_artifacts import import_record_audio
        job,art=self.import_job()
        job["options"]["mode"]="review"
        art["narration"].update(start=.2,duration=.8,trim_in=.2)
        import_record_audio(job,{"artifact":art},self.root,self.root/"Imports")
        s=Session(SimpleNamespace(record=lambda:job))
        self.assertEqual(read(s.folder/s.wav),b"\0"*9600+self.original[9600:])
        self.assertEqual(s.rows,self.rows)
        self.assertEqual(json.loads((s.folder/".review-timing.json").read_text())[1][:2],[600,1000])

    def test_clone_default_and_local_language(self):
        from redub_session import default_voice
        ref=self.root/"test-profile"/"reference.wav"
        for mode,prefix in (("voiceover","voiceover-"),("review","review-")):
            data={prefix+"local-language":"zh",prefix+"reference-enabled":"1",prefix+"reference":str(ref)}
            with patch("redub_session.speech_source",return_value=("chatterbox","")), \
                 patch("redub_session.preference",side_effect=lambda k:data.get(k,"")), \
                 patch("voice_profiles.profiles",return_value=[(ref,"Test",6,"")]):
                self.assertEqual(default_voice({"mode":mode}),("chatterbox","profile:test-profile","zh",100))
                data[prefix+"reference-enabled"]="0"
                self.assertEqual(default_voice({"mode":mode}),("chatterbox","zh","zh",100))

    def test_sherpa_rate_once(self):
        from redub_session import synthesize
        with patch("dubbing_local_voice.use_sherpa",return_value=True), \
             patch("dubbing_local_voice.synthesize_local",return_value=self.path) as local, \
             patch("redub_session.ff"),patch("redub_session.master_pcm",return_value=self.original), \
             patch("redub_session.dialogue_filter",return_value="anull") as fit:
            synthesize("Test",("kokoro","0","en",125),1200,self.root)
            self.assertEqual(local.call_args.kwargs["rate"],125)
            self.assertEqual(fit.call_args.args[2],1)

    def test_mix_mono_gain(self):
        self.clip.base["volume"]=0.5
        self.clip.duration=500
        path=self.root/"gain.wav"
        merge([self.clip],path,1000)
        import numpy as np
        pcm=np.frombuffer(read(path),"<i2")
        self.assertAlmostEqual(float(pcm[:12000].mean()),0x123/2,delta=1)
        self.assertFalse(pcm[12000:].any())

    def test_gaps_overlap_and_trim(self):
        other=Clip("second","v",str(self.path),"audio",250,100,trim=1,has_audio=True)
        self.clip.duration=200
        target=self.root/"new.wav"
        merge([other,self.clip],target,480)
        self.assertEqual(read(target),self.original[:4800]+b"\x46\x02"*2400+self.original[:7200]+bytes(130*48))

    def test_edit_and_restore(self):
        s=Session(self.owner,self.text)
        s.rows[0]=(0,380,"Xin chào")
        s.pending.add(0)
        s.commit()
        self.assertEqual(read(self.path),self.original)
        self.assertEqual(s.pending,{0})
        with patch("redub_session.synthesize",return_value=b"\x80\x02"*24000) as voice:
            target=s.generate(self.root,{0},lambda _:None)
            self.assertEqual(voice.call_args.args[2],600)
        s.commit({0},target)
        self.assertEqual(read(s.clips[0].path)[600*48:],self.original[600*48:])
        self.assertEqual(s.pending,set())
        self.assertEqual(read(self.path),self.original)
        self.assertTrue(is_voice(s.clips[0],self.audio))
        dest=self.root/"edit.rncclone"
        self.p.save(dest)
        self.owner.project=TimelineProject.load(dest)
        s=Session(self.owner,self.text)
        self.assertEqual(s.rows[0][2],"Xin chào")
        s.commit(restore=1)
        self.assertEqual(s.pending,{0})
        s.commit(restore=0)
        self.assertEqual(s.rows,self.rows)
        self.assertEqual(s.clips[0].path,str(self.path))
        self.assertEqual(self.owner.snapshot.call_count,4)

    def test_history_limit_and_lock(self):
        s=Session(self.owner,self.text)
        for i in range(33):
            s.rows[0]=(0,380,str(i))
            s.commit()
        self.assertEqual(len(s.history),30)
        self.assertEqual(s.history[0]["texts"][0],"Chào")
        self.text.locked=True
        with self.assertRaises(ValueError):
            s.commit()
        self.text.locked=False
        s.commit(clear=True)
        self.assertEqual(len(s.history),1)

    def test_fast_text_save_and_restore(self):
        write_cues(self.root/"aligned.srt",self.rows)
        write_cues(self.root/"spoken.srt",self.rows)
        item=dict(options=dict(mode="voiceover",translate=False),source="sample.mp4",
                  artifact=dict(key="sample",directory=str(self.root),done=["generated"]))
        host=Mock(record=lambda:item,index=0)
        s=Session(host)
        s.rows[1]=(600,1000,"Hẹn gặp lại")
        s.pending.add(1)
        s.commit()
        dest=Path(item["artifact"]["directory"])
        self.addCleanup(shutil.rmtree,dest)
        self.assertTrue(ready(dest,item["options"]))
        self.assertEqual(read(dest/"voice.wav"),self.original)
        self.assertEqual(parse_srt(dest/"spoken.srt")[1][2],"Hẹn gặp lại")
        self.assertEqual(parse_srt(self.root/"spoken.srt"),self.rows)
        s=Session(host)
        s.commit(restore=0)
        self.assertEqual(s.rows,self.rows)
        self.assertEqual(s.folder,self.root)

    def test_fast_review_takes(self):
        self.path.rename(self.root/"Review-phim.wav")
        words="Một người bước vào căn phòng rồi đặt chiếc cốc lên bàn."
        script=dict(start=0,words=words,windows=[[0,1000,0,1]])
        (self.root/".review-script.json").write_text(json.dumps(script))
        (self.root/".review-timing.json").write_text(json.dumps(script["windows"]))
        write_cues(self.root/"Review-phim.srt",[(0,833," ".join(words.split()[:10])),(833,1000," ".join(words.split()[10:]))])
        item=dict(options=dict(mode="review"),source="sample.mp4",
                  artifact=dict(key="test",directory=str(self.root),done=["generated"]))
        host=Mock(record=lambda:item,index=0)
        s=Session(host)
        self.assertEqual(len(s.rows),1)
        s.rows[0]=(0,1000,words.replace("cốc","ly"))
        s.commit()
        self.addCleanup(shutil.rmtree,s.folder)
        self.assertIn("ly",(s.folder/"Loi-dan.txt").read_text("utf8"))

    def test_visibility(self):
        self.p.subtitles_visible=False
        title=self.p.add_track()
        self.p.add_text("Nhãn","Arial","#ffffff",500,title,0)
        dest=self.root/"test.rncclone"
        self.p.save(dest)
        result=TimelineProject.load(dest)
        self.assertEqual([t.id for t,_,_ in result.presentation_tracks(100,exporting=True)],[self.audio.id,title.id])

    def test_history_clear_keeps_unsaved_edits_out_of_project(self):
        s=Session(self.owner,self.text)
        s.rows[0]=(0,380,"Đã lưu")
        s.commit()
        self.assertIn("Chào",s.history[-1]["details"][0])
        s.rows[0]=(0,380,"Bản nháp")
        s.pending.add(0)
        s.commit(clear=True)
        self.assertEqual(s.history[0]["texts"][0],"Đã lưu")
        self.assertEqual(s.texts[0].text,"Đã lưu")
        self.assertEqual(s.rows[0][2],"Bản nháp")
        self.assertEqual(s.pending,{0})

    def test_voice_media_scope(self):
        from redub_session import is_voice_asset
        linked={"d:/studio/music.wav"}
        for f in ("d:/studio/music.wav","D:/VideoEditor/Voiceovers/part.wav",
                  "d:/FILMREVIEW/1.wav","D:/audio/cue-d42.wav","Review_Unified_2026.wav",
                  "Long-tieng-0.wav","voiceover-part.wav"):
            self.assertTrue(is_voice_asset("audio",f,linked),f)
            self.assertFalse(is_voice_asset("video",f,linked))
        self.assertFalse(is_voice_asset("audio","d:/sfx/door.wav",linked))

    def test_source_lookup_tied_overlap(self):
        orig=self.p.add_track()
        orig.name="Phụ đề gốc"
        self.p.add_text("A","Arial","#ffffff",190,orig,0)
        self.p.add_text("Z","Arial","#ffffff",190,orig,190)
        session=Session(self.owner,self.text)
        self.assertEqual(session.original(0),"A")
        self.assertEqual(session.original(1),"")

    def test_mask_eof_on_fractional_frame(self):
        from timeline_project import Transition
        from timeline_render import mask_expired
        c=Clip("next","video","test.png","image",1000,250)
        self.p.fps=30
        self.p.imported_layers=True
        edge=Transition("first","next","parallax",1500,paired=True)
        self.p.transitions=[edge]
        for effect in ("iris_in","parallax"):
            edge.effect=effect
            self.assertFalse(mask_expired(self.p,c,36*1000/30))
            self.assertTrue(mask_expired(self.p,c,37*1000/30))
        edge.effect="whip_left"
        self.assertFalse(mask_expired(self.p,c,37*1000/30))
        edge.effect="parallax"
        self.p.imported_layers=False
        self.assertFalse(mask_expired(self.p,c,37*1000/30))

    def test_dialog_paging(self):
        for n in range(27):
            self.p.add_text(f"Câu {n}","Arial","#ffffff",300,self.text,1000+500*n)
        from PySide6.QtWidgets import QWidget
        parent=QWidget()
        parent.project=self.p
        parent.audio_directory=lambda:self.root
        dlg=DubbingDialog(parent,[self.text])
        self.addCleanup(dlg.scratch.cleanup)
        self.assertEqual(len(dlg.cards),25)
        with patch.object(dlg,"play_at") as play:
            dlg.hear[0].click()
            play.assert_called_once_with(0,380)
            dlg.jump.setText("00:13,25")
            dlg.go()
            self.assertEqual(dlg.slider.value(),13250)
            self.assertEqual(dlg.page,1)
            self.assertIn(26,dlg.cards)
            self.assertEqual(play.call_count,1)
            dlg.jump.setText("0.5:3")
            dlg.go()
            self.assertEqual(dlg.slider.value(),13250)
            self.assertIn("Nhập",dlg.status.text())
        dlg.prev.click()
        dlg.next.click()
        self.assertEqual(len(dlg.cards),4)
        dlg.session.pending={0,2}
        dlg.edited.click()
        self.assertEqual(set(dlg.cards),{0,2})
        dlg.search.setText("Chào")
        self.assertEqual(list(dlg.cards),[0])
        cue=CueEdit(dlg,0)
        self.assertEqual(cue.speed.maximum(),150)
        self.assertEqual(stamp(3601020),"01:00:01.02")
        self.assertGreater(cue.pick.count(),20)
        cue.reject()
        dlg.session.pending.clear()
        dlg.reject()
        parent.deleteLater()

    def test_batch_failure_preserves_audio_and_project(self):
        s=Session(self.owner,self.text)
        s.pending={0,1}
        with patch("redub_session.synthesize",side_effect=[b"\x80\x00"*2400,ValueError("Mất kết nối")]):
            with self.assertRaisesRegex(ValueError,"Mất kết nối"):
                s.generate(self.root,s.pending,lambda _:None)
        self.assertEqual(read(self.path),self.original)
        self.assertEqual(s.pending,{0,1})
        self.owner.snapshot.assert_not_called()

    def test_history_missing_audio(self):
        s=Session(self.owner,self.text)
        s.rows[0]=(0,380,"Mới")
        s.commit()
        self.path.rename(self.root/"moved.wav")
        with self.assertRaises(ValueError):
            s.commit(restore=0)
        self.assertEqual(s.rows[0][2],"Mới")
        self.assertEqual(self.p.clips[0].text,"Mới")

    def test_fast_and_editor_toolbar(self):
        from PySide6.QtWidgets import QPushButton
        toolbar=DragStrip()
        toolbar.setAttribute(Qt.WA_DontShowOnScreen)
        for i in range(10):
            toolbar.row.addWidget(QPushButton(f"Mục {i}"))
        toolbar.bind()
        toolbar.resize(320,36)
        toolbar.show()
        self.app.processEvents()
        self.assertGreater(toolbar.bar.maximum(),0)
        toolbar.right.click()
        self.assertGreater(toolbar.bar.value(),0)
        toolbar.left.click()
        self.assertEqual(toolbar.bar.value(),0)
        toolbar.close()

    def test_tts_config_immutable(self):
        from redub_session import synthesize
        with patch("redub_session.render_voice",side_effect=RuntimeError("Test")) as render:
            with self.assertRaisesRegex(RuntimeError,"Test"):
                synthesize("Thử giọng",("vieneu","","vi",100),1000,self.root)
            self.assertTrue(render.call_args.args[1].configured_pacing)
