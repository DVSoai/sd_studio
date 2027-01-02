"""Fast Edit regression tests using an isolated profile and no online services."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root/"editor"))
from fast_edit import FastEdit, MODES, save, QMessageBox
from PySide6.QtWidgets import QApplication


class FastProjectTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name)
        env = patch.dict(os.environ, {"SD_STUDIO_QT_VIDEO_TEST_STATE":str(path)})
        env.start()
        self.addCleanup(env.stop)
        self.p = path/"batch.sdfast"
        save(self.p, dict(version=1, records=[], output=str(path)))
        host = SimpleNamespace(projects=SimpleNamespace(exe=root/"bin/Release/SD Studio.exe"))
        self.w = FastEdit(host)
        self.addCleanup(self.dispose_editor)
        self.w.load(self.p)
        self.w.add([str(path/f"{i}.mp4") for i in range(3)])

    def dispose_editor(self):
        from PySide6.QtCore import QEvent
        # unittest has no outer Qt event loop to drain deferred deletes.
        self.w.hide()
        self.w.deleteLater()
        self.app.sendPostedEvents(self.w, QEvent.Type.DeferredDelete)

    def test_names_dialog_per_film(self):
        from PySide6.QtWidgets import QDialog,QPlainTextEdit
        w=self.w
        w.all.setChecked(True)
        def confirm(d):
            d.findChild(QPlainTextEdit).setPlainText("张明|章明 => Trương Minh")
            return 1
        with patch.object(QDialog,"exec",confirm):
            w.edit_film_names()
        for i,row in enumerate(w.records):
            self.assertEqual("terms" in row["options"],i==w.index)
        self.assertNotIn("terms",w.new_options)
        w.apply({"rate":130})
        self.assertIn("terms",w.record()["options"])

    def test_empty_controls_and_queue(self):
        w=self.w
        self.assertTrue(w.run.isEnabled())
        w.toggle_delete()
        self.assertTrue(w.clear_queue.isHidden())
        self.assertFalse(w.pick_all.isHidden())
        w.cancel_selection()
        with patch("fast_edit.QMessageBox.question",return_value=QMessageBox.Yes):
            w.clear_queue.click()
        self.assertFalse(w.records)
        self.assertFalse(w.pick_delete.isEnabled())
        self.assertFalse(w.clear_queue.isEnabled())
        self.assertFalse(w.run.isEnabled())
        self.assertEqual(w.strip.rows,["sub","video","voice"])
        self.assertTrue(w.fit.isHidden())
        w.level.setValue(47)
        self.assertEqual(w.options["musicVolume"],47)
        w.music_level.setValue(33)
        self.assertEqual(w.level.value(),33)
        w.lock(True)
        self.assertGreater(w.foot.height(),w.reopen.height())
        w.lock(False)
        self.assertEqual(w.foot.height(),42)

    def test_disk_retry_only_interrupted_video(self):
        w=self.w
        w.job=1
        w.records[0].update(state="Hoàn tất",result="completed.mp4")
        w.records[1].update(artifact={"directory":str(self.p.parent)},error="write failed")
        with patch.object(w,"read"),patch("fast_edit.QTimer.singleShot") as schedule:
            for resume in (True,False):
                w.pending=[2]
                w.busy=w.disk_full=True
                w.cancelled=False
                with patch("system_limits.prompt_space",return_value=resume) as prompt:
                    w.finished(1)
                    prompt.assert_called_once_with(w,w.output.text(),checkpoint=str(self.p.parent))
                self.assertEqual(w.pending,[1,2] if resume else [])
                self.assertEqual(w.cancelled,not resume)
                self.assertEqual(w.records[0]["result"],"completed.mp4")
                schedule.assert_called_once_with(0,w,w.next_job)
                schedule.reset_mock()
        w.busy=False

    def test_login_after_both_web_sources_failed(self):
        w=self.w
        w.host.open_settings=lambda n:None
        for provider in ("gemini-web","chatgpt-web"):
            rec=w.records[1]
            rec.update(waiting_for_ai=True,error="Gemini Web / ChatGPT Web",checked=True)
            with patch.object(w,"begin") as begin:
                w.resume_after_login(rec)
                w.session_ready("unrelated")
                begin.assert_not_called()
                w.session_ready(provider)
                w.session_ready(provider)
                begin.assert_called_once_with([1])

    def test_explicit_login_resume_only_once(self):
        w=self.w
        rec=w.records[1]
        rec.update(waiting_for_ai=True,error="Gemini Web")
        w.host.open_settings=lambda n:None
        with patch.object(w,"begin") as begin:
            w.session_ready("gemini-web")
            begin.assert_not_called()
            w.resume_after_login(rec)
            w.session_ready("chatgpt-web")
            begin.assert_not_called()
            w.session_ready("gemini-web")
            w.session_ready("gemini-web")
            begin.assert_called_once_with([1])
            w.resume_after_login(rec)
            rec["checked"]=False
            w.session_ready("gemini-web")
            begin.assert_called_once_with([1])

    def test_undo_label(self):
        w=self.w
        w.change("speed",1.5)
        self.assertIn("Đổi tốc độ",w.undo_btn.toolTip())
        w.restore(False)
        self.assertIn("Đổi tốc độ",w.redo_btn.toolTip())
        w.restore(True)
        self.assertEqual(w.options["speed"],1.5)

    def test_delete_checkboxes_independent(self):
        w=self.w
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QMessageBox
        w.queue.item(1).setCheckState(Qt.Unchecked)
        w.toggle_delete()
        w.queue.item(0).setCheckState(Qt.Checked)
        self.assertFalse(w.records[1]["checked"])
        with patch.object(QMessageBox,"question",return_value=QMessageBox.Yes):
            w.toggle_delete()
        self.assertEqual(len(w.records),2)
        self.assertFalse(w.records[0]["checked"])

    def test_noop_and_name_preserve_result(self):
        w=self.w
        for rec in w.records:rec.update(result="old",state="ok")
        count=len(w.undo)
        w.change("fps",30)
        self.assertEqual(len(w.undo),count)
        w.change("presetName","new")
        self.assertTrue(all(rec["result"]=="old" for rec in w.records))

    def test_import_and_filter_values(self):
        from fast_style import canvas_size,filter_values
        w=self.w
        conf=dict(voice_model="capcut-direct",filter_id="sepia",speed=.5,trim_start=3,project_texts=[{"text":"Demo"}],editor_tools=dict(video_transform=dict(aspect="9:16")))
        c=w.import_rnc(dict(kind="rinachi-fast-edit",version=1,title="test",records=[],config=conf))["options"]
        self.assertEqual(c["start"],3)
        self.assertEqual(c["projectTexts"][0]["text"],"Demo")
        self.assertEqual(c["engine"],"capcut-direct")
        self.assertTrue(filter_values(c))
        self.assertEqual(canvas_size(c,1920,1080),(1080,1920))
        self.assertEqual(canvas_size(dict(rotation=90),1920,1080),(1080,1920))

    def test_fine_queue_progress_and_log(self):
        w=self.w
        w.pending=[1]
        w.batch=[0,1]
        w.records[0].pop("result",None)
        w.graph.setStage(29+11*4/11,"review",False)
        w.show_total(w.graph.weighted()/2)
        self.assertEqual(w.overall.text(),"25.9% · 0 / 2 video hoàn tất")
        w.records[0]["result"]="ok.mp4"
        w.show_total(50)
        self.assertEqual(w.overall.text(),"50.0% · 1 / 2 video hoàn tất")
        w.log_event("Đã tạo giọng · 4/11 phần…")
        self.assertTrue(w.log.toPlainText().endswith("Da tao giong | 4/11 phan..."))
        w.progress_info(dict(options=dict(subtitles=False)))
        self.assertEqual(w.sub_count.text(),"Không gắn phụ đề")

    def test_stage_weights_and_footer(self):
        w=self.w
        for value,total in ((6.97,10.2),(15.13,19.8),(17,22),(29,42),(40,69),(45,70),(99,99),(100,100)):
            w.graph.setStage(value,"review_summary",False)
            self.assertAlmostEqual(w.graph.weighted(),total)
        w.graph.setStage(45,"voiceover",True)
        self.assertEqual(w.graph.weighted(),2)
        self.assertIsNot(w.progress_badge,w.badge)
        w.toggle_log()
        self.assertTrue(w.log.isHidden())
        w.toggle_log()
        self.assertFalse(w.log.isHidden())

    def test_reject_ai_errors_and_retry_bad_cache(self):
        from timeline_review import write_review,ReviewOptions
        from review_guard import validate_part
        error="I encountered an error doing what you asked. Could you try again?"
        good="Hứa Niên vừa tới cổng thành thì thấy người bạn đang chờ."
        tip=" (Mẹo nhỏ: Khi đăng nhập tài khoản Google, bạn có thể lưu lại lịch sử.)"
        for msg in (error,good+tip,good+" Nếu bạn đăng nhập vào tài khoản Google, bạn có thể lưu lại lịch sử trò chuyện.",
                    good+" Đăng nhập tài khoản Google giúp bạn lưu lịch sử trò chuyện.",good+" 黑三","I seem to be encountering an error. Can I try something else for you?",
                    "This is a long sentence in English.",good+" Could you try again with the same question?"):
            with self.assertRaises(ValueError):validate_part(msg,"vi")
        cache=self.p.with_suffix(".txt")
        cache.write_text(error,"utf8")
        def done(*args):pass
        done.cache=lambda *args:cache
        opts=ReviewOptions("subtitle","","","","","vi","capcut",False,self.p.parent,writer_mode="online")
        with patch("timeline_review.configured_narration",side_effect=[error,good+tip]) as writer:
            self.assertEqual(write_review([(0,"A")],opts,40,done),good)
            self.assertEqual(writer.call_count,2)
            self.assertEqual(cache.read_text("utf8"),good)
        cache.unlink()
        with patch("timeline_review.configured_narration",return_value=error):
            with self.assertRaises(ValueError):write_review([(0,"A")],opts,40,done)
        self.assertFalse(cache.exists())

    def test_reject_duplicate_and_short_review_before_tts(self):
        from review_guard import validate_script
        good="Hứa Niên vừa tới cổng thành thì thấy người bạn đang chờ."
        for part in (good,"Chưa xong.",""):
            with self.assertRaises(ValueError):
                validate_script(SimpleNamespace(words=good+"\n\n"+part,windows=[(0,90000,0,12),(90000,180000,12,25)]),"vi")

    def test_final_captions_require_each_window(self):
        from fast_review_check import check_review
        from subtitle_tracks import write_cues
        import json
        first="Hứa Niên vừa tới cổng thành thì thấy người bạn đang chờ."
        second="Anh bước đến gần và nhận ra có người theo dõi mình."
        words=first+"\n\n"+second
        folder=self.p.parent
        (folder/"Loi-dan.txt").write_text(words,"utf8")
        (folder/".review-script.json").write_text(json.dumps(dict(words=words,start=0,windows=[[0,90000,0,7],[90000,180000,7,15]])),"utf8")
        path=folder/"Fast Edit.srt"
        write_cues(path,[(0,15000,first),(90000,110000,second)])
        self.assertEqual(check_review(folder,True),2)
        path.unlink()
        write_cues(path,[(0,15000,first),(90000,90500,second)])
        with self.assertRaises(ValueError):check_review(folder,True)
        path.unlink()
        write_cues(path,[(0,15000,first),(90000,110000,first)])
        with self.assertRaises(ValueError):check_review(folder,True)

    def test_summary_strict_limit(self):
        from timeline_review import write_review,ReviewOptions
        opts=ReviewOptions("subtitle","","","","","vi","capcut",False,self.p.parent,writer_mode="online",review_mode="summary")
        # Isolate the 100-unit budget from the separate 34-unit sentence limit.
        text=" ".join(" ".join(["giọng"]*25)+"." for _ in range(4))
        with patch("timeline_review._global_pace",return_value=.0042),patch(
                "timeline_review.configured_narration",return_value=text) as writer:
            self.assertEqual(write_review([(0,"x")],opts,400,windows=[(0,25000,0,1)]),text)
            self.assertEqual(writer.call_count,1)

    def test_fast_audio_tail_221(self):
        import json
        from timeline_project import probe
        from tempfile import TemporaryDirectory
        from pathlib import Path
        with TemporaryDirectory() as tmp, patch("timeline_project.subprocess.run") as run:
            media=Path(tmp)/"film.mp4"
            media.touch()
            run.return_value.returncode=0
            def source(audio,container):
                run.return_value.stdout=json.dumps(dict(format=dict(duration=container),streams=[
                    dict(codec_type="video",width=480,height=200,avg_frame_rate="12/1",duration="1129.750"),
                    dict(codec_type="audio",duration=audio)]))
                return probe(media,include_audio_tail=True)[1]
            self.assertEqual(source("1129.790","1129.790"),1129790)
            self.assertEqual(probe(media)[1],1129750)
            self.assertEqual(source("1135","1135"),1129750)
            self.assertEqual(source("1129.750","1129.790"),1129750)
            self.assertEqual(source("N/A","1129.790"),1129750)

    def test_gemini_review_request_221(self):
        from timeline_review import configured_narration,ReviewOptions
        for mode in ("detailed","summary"):
            opts=ReviewOptions("subtitle","zh","","film-review-fast-v3","BV074_streaming","vi","capcut",False,
                               self.p.parent,writer_mode="online",review_mode=mode)
            with patch("timeline_review.request_prose") as request:
                from dataclasses import replace
                configured_narration([(0,"xin chào")],replace(opts,review_duration_ms=102708),400)
                prompt=request.call_args.args[1]
                self.assertIn("400 tiếng Việt",prompt)
                self.assertNotIn("340 đến",prompt)
                import json
                data=json.loads(prompt.split("\n\n")[-1])
                if mode=="detailed":
                    self.assertEqual(data["target_length"],400)
                    self.assertEqual(data["duration_seconds"],102.71)
                    self.assertEqual(data["length_unit"],"spoken words separated by spaces")
                else:
                    self.assertNotIn("duration_seconds",data)

    def test_fixed_calibration_221(self):
        import timeline_review as r
        opts=r.ReviewOptions("subtitle","zh","","","BV074_streaming","vi","capcut",False,self.p.parent)
        with patch.object(r,"_READING_RATES",{}),patch.object(r,"_pace_cache_file",return_value=None),patch.object(
                r,"render_voice",return_value="test") as speak,patch.object(r,"probe",return_value=("audio",8400)):
            r.measure_summary_voice(opts)
            measured=r._global_pace(opts)
            self.assertAlmostEqual(measured,len(speak.call_args.args[0].split())/8400)
            r._save_global_pace(opts,.003)
            r.measure_summary_voice(opts)
            self.assertEqual(r._global_pace(opts),measured)
            self.assertEqual(speak.call_count,1)

    def test_review_prompt_progress_221(self):
        from timeline_review import write_review,ReviewOptions
        opts=ReviewOptions("subtitle","zh","","","BV074_streaming","vi","capcut",False,self.p.parent,writer_mode="online")
        messages=[]
        def done(*args): pass
        done.log=messages.append
        text="Cánh cửa mở ra, mọi người bước vào nhà."
        with patch("timeline_review._global_pace",return_value=.004),patch(
                "timeline_review.configured_narration",return_value=text) as writer:
            self.assertEqual(write_review([(0,"x")],opts,400,done,[(0,25000,0,1)]),text)
            self.assertIn("target of 95 Vietnamese words",writer.call_args.args[1].context)
            self.assertEqual(writer.call_args.args[2],95)
            self.assertEqual(messages,["Review 1/1 · 1 câu nguồn · 25.000s · mục tiêu 95 tiếng",
                                       "Viết Review phần 1/1 · lượt 1","Đã nhận phản hồi Review phần 1/1"])

    def test_summary_window_rewrites_over_budget(self):
        from timeline_review import write_review,ReviewOptions
        opts=ReviewOptions("subtitle","","","","","vi","capcut",False,self.p.parent,writer_mode="online",review_mode="summary")
        good="Hứa Niên vừa tới cổng thành thì thấy người bạn đang chờ."
        lines=[(i*1000,str(i)) for i in range(12)]
        with patch("timeline_review.configured_narration",side_effect=[good*80,good]) as writer:
            result=write_review(lines,opts,400,windows=[(0,120000,0,12)])
            _,revision,target=writer.call_args_list[1].args
            self.assertEqual(target,writer.call_args_list[0].args[2])
            self.assertEqual(revision.rewrite_cap,round(target*1.15))
            self.assertTrue(revision.voice_to_rewrite)
        self.assertEqual(result,good)
        self.assertEqual(writer.call_count,2)

    def test_master_speech_preserves_frames(self):
        import numpy as np
        from speech_master import master_pcm
        raw=(np.sin(np.arange(24017)*.1)*2000).astype("<i2").tobytes()
        result=master_pcm(raw)
        self.assertEqual(len(result),len(raw))
        peak=np.abs(np.frombuffer(result,dtype="<i2").astype(float)).max()
        self.assertGreater(peak,10000)
        self.assertLessEqual(peak,28837)
        with self.assertRaises(ValueError):master_pcm(bytes(960))

    def test_rnc_text_fx_and_motion(self):
        cfg={"project_texts":[{"text":"Chào","text_effects":{"glow_intensity":33,"outline_width":4}}],
             "editor_tools":{"watermark":{"marks":[{"text":"A","settings":{"motion":"drift","interval":4}}]}}}
        data=self.w.import_rnc(dict(kind="rinachi-fast-edit",version=1,title="test",records=[],config=cfg))["options"]
        self.assertEqual(data["projectTexts"][0]["glow"],33)
        self.assertEqual(data["projectTexts"][0]["border"],4)
        self.assertEqual(data["marks"][0]["settings"]["motion"],"drift")

    def test_review_windows_by_time(self):
        from timeline_review import narration_windows
        plan=narration_windows([(i*125532+1000,"sample") for i in range(9)],1129790)
        self.assertEqual(len(plan),9)
        self.assertEqual(plan[-1],(1004258,1129790,8,9))
        self.assertEqual(narration_windows([(0,"a"),(260000,"b")],390000),
                         [(0,65000,0,1),(260000,325000,1,2)])

    def test_summary_joins_measured_audio(self):
        import wave
        from timeline_review import render_review_passages
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            def take(speech,out,tempo,pcm):
                with wave.open(str(out),"wb") as f:
                    f.setparams((1,2,24000,0,"NONE",""))
                    f.writeframes(b"\x01\x00"*24000)
            opts=SimpleNamespace(review_mode="summary",review_density=100,review_pause=105,
                                 writer_provider="extract",voice_speed=100,configured_pacing=False)
            script=SimpleNamespace(words="first\n\nsecond",windows=[(0,60000,0,1),(60000,120000,1,2)],span=120000)
            with patch("review_guard.validate_script"),patch("timeline_review.render_voice"),patch(
                    "timeline_review.probe",return_value=(0,1000)),patch("timeline_review.fit_review_take",take):
                render_review_passages(script,opts,root,root/"test.wav")
            self.assertEqual(script.windows,[(0,1000,0,0),(1105,2105,0,0)])
            with wave.open(str(root/"test.wav")) as audio:
                self.assertEqual(audio.getnframes(),2105*24)
                audio.setpos(24000)
                self.assertEqual(audio.readframes(105*24),bytes(105*48))

    def test_review_pcm_budget(self):
        import wave
        from timeline_review import ReviewOptions,ReviewScript,render_review_passages
        for factor in (.5,1.,1.1,1.18,1.3,2.):
            with self.subTest(factor=factor),tempfile.TemporaryDirectory() as tmp:
                base=Path(tmp)
                opts=ReviewOptions("subtitle","","","","","vi","capcut",False,base,writer_mode="online",
                                   configured_pacing=True,review_mode="summary")
                phrase="Anh đi qua cánh đồng xanh rồi trở về ngôi nhà cũ."
                script=ReviewScript(0,1000,[],phrase,[(0,1000,0,1)])
                def fit(speech,path,speed,limit=None,pcm=True):
                    with wave.open(str(path),"wb") as f:
                        f.setparams((1,2,24000,0,"NONE",""))
                        f.writeframes(b"\x01\x00"*round(24000*(factor if speech==phrase else .8)/speed))
                with patch("timeline_review.render_voice",side_effect=lambda t,*args:t),patch(
                     "timeline_review.fit_review_take",fit),patch("timeline_review._save_global_pace"),patch(
                     "timeline_review.configured_narration",return_value="Anh về nhà.") as writer,patch("review_guard.validate_script"):
                    render_review_passages(script,opts,base,base/"out.wav")
                    self.assertEqual(writer.call_count,int(factor>1.18))
                    with wave.open(str(base/"out.wav")) as f:self.assertLessEqual(f.getnframes(),24000)
                    self.assertEqual(script.words,"Anh về nhà." if factor>1.18 else phrase)

    def test_summary_budget_219(self):
        from timeline_review import summary_limit,narration_windows
        opts=SimpleNamespace(review_pause=105,review_density=100,voice_speed=100)
        windows=[(0,100000,0,2),(100000,200000,2,4)]
        self.assertEqual(summary_limit(windows,0,opts,.005),475)
        opts.review_density=50
        self.assertEqual(summary_limit(windows,1,opts,.005),238)
        opts.voice_speed=120
        self.assertEqual(summary_limit(windows,1,opts,.005),285)
        self.assertEqual(len(narration_windows([(i*10000,'x') for i in range(60)],600000)),6)
        self.assertEqual(len(narration_windows([(i*10000,'x') for i in range(110)],1100000)),8)

    def test_detailed_review_windows(self):
        from timeline_review import narration_windows
        plan=narration_windows([(i*102708+100,"sample") for i in range(11)],1129790,detailed=True)
        self.assertEqual(len(plan),11)
        self.assertEqual(plan[0],(0,102708,0,1))
        self.assertEqual(plan[-1][1],1129790)

    def test_web_dialogue_ids(self):
        from translation_engine import parse, prompt
        text=prompt({"id":"gemini-web"},["a","a"],"vi","Vietnamese")
        self.assertIn("L001|a\nL002|a",text)
        self.assertEqual(parse("L001|Xin chào\nL002|Xin chào",2),["Xin chào"]*2)
        for broken in ("JSON","L001|a","L001|a\nL001|b","L001|a\nL002|"):
            with self.assertRaises(ValueError):parse(broken,2)

    def test_stage_identity(self):
        from fast_artifacts import fingerprint
        x=dict(source=str(self.p),options=dict(mode="review",rate=100,filter="sepia"))
        key=fingerprint(x)
        x["options"].update(filter="noir",marks=[dict(text="mark")],musicVolume=33)
        self.assertEqual(key,fingerprint(x))
        x["options"]["rate"]=105
        self.assertNotEqual(key,fingerprint(x))

    def test_selection_counts_and_restore(self):
        from PySide6.QtCore import Qt
        w=self.w
        for r in w.records:r["ms"]=3000
        w.queue.item(1).setCheckState(Qt.Unchecked)
        self.assertIn("2 video",w.status.text())
        self.assertIn("00:00:06",w.status.text())
        w.all.setChecked(False)
        w.queue.setCurrentRow(2)
        self.assertTrue(w.persist())
        w.load(self.p)
        self.assertFalse(w.all.isChecked())
        self.assertEqual(w.index,2)
        self.assertFalse(w.records[1]["checked"])

    def test_result_dialog_partial(self):
        from PySide6.QtWidgets import QDialog,QListWidget,QPushButton,QLabel
        w=self.w
        w.batch=[0,1]
        w.cancelled=False
        w.records[0]["result"]=str(self.p)
        w.records[1]["error"]="Thử lỗi"
        def inspect(d):
            choices=d.findChild(QListWidget)
            self.assertEqual(choices.count(),2)
            self.assertIn("Thử lỗi",choices.item(1).text())
            button=next(b for b in d.findChildren(QPushButton) if b.text()=="Phát video")
            self.assertTrue(button.isEnabled())
            choices.setCurrentRow(1)
            self.assertFalse(button.isEnabled())
        with patch.object(QDialog,"exec",inspect):w.result_dialog()

    def test_import_plain_rnc_without_overwrite(self):
        import json
        source=self.p.with_suffix(".rnc")
        raw=dict(kind="rinachi-fast-edit",version=1,title="Import",records=[dict(path="clip.mp4",config=dict(mode="review",voice_rate=110))])
        source.write_text(json.dumps(raw),"utf8")
        self.w.load(source)
        self.assertNotEqual(self.w.path,self.p)
        self.assertEqual(self.w.path.suffix,".sdfast")
        self.assertEqual(self.w.options["rate"],110)
        self.assertEqual(json.loads(source.read_text("utf8")),raw)
        with self.assertRaises(ValueError):self.w.import_rnc(raw|dict(records=raw["records"]*5001))

    def test_new_config_isolated(self):
        self.w.all.setChecked(False)
        self.w.change("rate",127)
        self.w.add([str(self.p.parent/"new.mp4")])
        self.assertNotEqual(self.w.options.get("rate"),127)

    def test_modes_history(self):
        w = self.w
        w.all.setChecked(False)
        for i, mode in enumerate(MODES):
            w.queue.setCurrentRow(i)
            w.modes[mode].click()
        w.change("size",41)
        w.restore(False)
        self.assertNotIn("size",w.options)
        w.restore(True)
        self.assertTrue(w.persist())
        w.load(self.p)
        self.assertEqual([r["options"]["mode"] for r in w.records], list(MODES))
        self.assertEqual(w.records[2]["options"]["size"],41)
        self.assertFalse(w.dirty)
        for i in range(9):
            w.inspect(i)

    def test_independent_srt_retry_and_reuse(self):
        w = self.w
        w.change("srt","single.srt")
        self.assertEqual(sum("srt" in r["options"] for r in w.records),1)
        for i in (0,2):
            w.records[i].update(result=str(self.p),project="saved")
        w.records[1]["error"]="missing"
        with patch.object(w,"begin") as run:
            w.start_stop()
            run.assert_called_once_with([1])
            w.records[1]["result"]=str(self.p)
            with patch.object(QMessageBox,"question",return_value=QMessageBox.Yes):
                w.start_stop()
            run.assert_called_with([0,1,2],reuse=True)
        w.change("brightness",.1)
        self.assertTrue(all("result" not in r for r in w.records))
        self.assertEqual(w.records[0]["project"],"saved")
        w.change("speed",1.1)
        self.assertNotIn("project",w.records[0])


    def test_clip_and_line_limits(self):
        from fast_style import adjusted,split_cues
        cfg=dict(start=2,end=7,speed=2,columns=12,lines=2)
        source=[(0,1200,"skip"),(1500,8000,"Một hai ba bốn năm sáu bảy tám chín mười một hai ba bốn")]
        rows=list(split_cues(adjusted(source,cfg,2500),cfg))
        self.assertGreater(len(rows),1)
        self.assertEqual((rows[0][0],rows[-1][1]),(0,2500))
        self.assertTrue(all(a[1]==b[0] for a,b in zip(rows,rows[1:])))
        for a,b,t in rows:
            self.assertLess(a,b)
            self.assertLessEqual(len(t.splitlines()),2)
            self.assertTrue(all(len(line)<=12 for line in t.splitlines()))

    def test_styles_serialized(self):
        from fast_style import template,caption,TITLE_TEMPLATES
        from timeline_project import TimelineProject
        self.assertEqual(len(TITLE_TEMPLATES),10)
        proj=TimelineProject("Test")
        track=proj.add_track()
        for i,k in enumerate(TITLE_TEMPLATES):
            clip=proj.add_text("ABC","Arial","#ffffff",500,track,i*500)
            caption(clip,template(k)|dict(italic=True,background=True,padding=21,spacing=1.3))
        path=self.p.with_suffix(".rncclone")
        proj.save(path)
        saved=TimelineProject.load(path)
        for clip in saved.clips:
            self.assertTrue(clip.watermark.italic)
            self.assertTrue(clip.watermark.background)
            self.assertEqual(clip.text_effects["background_padding"],21)

    def test_timeline_selection_and_seek(self):
        from PySide6.QtTest import QTest
        from PySide6.QtCore import QPoint,Qt
        w=self.w
        t=w.strip
        w.seek.setMaximum(120000)
        w.options.update(start=10,end=110,speed=2)
        t.reload()
        t.resize(1106,t.height())
        self.assertEqual(t.height(),174)
        self.assertFalse(w.delete_layer.isEnabled())
        with patch.object(w,"seek_to") as seek:
            QTest.mouseClick(t,Qt.LeftButton,Qt.NoModifier,QPoint(594,110))
            seek.assert_called_with(60000)
            self.assertEqual(t.selected,{"video"})
            self.assertEqual(w.volume_layer.currentIndex(),1)
            self.assertTrue(w.delete_layer.isEnabled())
            QTest.mouseClick(t,Qt.LeftButton,Qt.ShiftModifier,QPoint(594,73))
            self.assertEqual(t.selected,{"sub","video"})
            QTest.mouseClick(t,Qt.LeftButton,Qt.ControlModifier,QPoint(594,110))
            self.assertEqual(t.selected,{"sub"})
            QTest.mouseClick(t,Qt.LeftButton,Qt.NoModifier,QPoint(594,147))
            self.assertFalse(t.selected)
            self.assertFalse(w.delete_layer.isEnabled())
            QTest.keyClick(t,Qt.Key_A,Qt.ControlModifier)
            self.assertEqual(t.selected,{"sub","video","placeholder"})
            QTest.mouseClick(t,Qt.LeftButton,Qt.NoModifier,QPoint(594,9))
            self.assertFalse(t.selected)
        self.assertFalse(t.grab().isNull())
        w.setAttribute(Qt.WA_DontShowOnScreen)
        from PySide6.QtCore import QEvent, QObject
        # No application-wide event traffic before display or after hiding.
        probe = QObject()
        seen = []
        original = FastEdit.eventFilter
        def observe(page, obj, event):
            if page is w and obj is probe and event.type() == QEvent.User:
                seen.append(page.isVisible())
            return original(page, obj, event)
        with patch.object(FastEdit, "eventFilter", observe), patch.object(w, "toggle") as toggle:
            self.app.sendEvent(probe, QEvent(QEvent.User))
            for _ in range(2):
                w.show()
                self.app.sendEvent(probe, QEvent(QEvent.User))
                QTest.keyClick(w.body, Qt.Key_Space)
                w.hide()
                self.app.sendEvent(probe, QEvent(QEvent.User))
            self.assertEqual(seen, [True, True])
            self.assertEqual(toggle.call_count, 2)

    def test_timeline_voice_bounds_and_undo(self):
        from PySide6.QtCore import QPointF
        w=self.w
        w.seek.setMaximum(100000)
        t=w.strip
        t.reload()
        t.resize(1106,t.height())
        t.voice_ms=40000
        t.enabled_rows.add("voice")
        self.assertEqual(t.bar_width("voice"),400)
        self.assertEqual(t.hit_row(QPointF(490,146)),"voice")
        self.assertIsNone(t.hit_row(QPointF(510,146)))
        t.choose("voice")
        self.assertEqual(w.volume_layer.currentIndex(),2)
        self.assertFalse(t.grab().isNull())
        t.choose("video")
        w.delete_layer.click()
        self.assertNotIn("video",t.enabled_rows)
        w.restore(False)
        self.assertIn("video",t.enabled_rows)
        w.restore(True)
        self.assertNotIn("video",t.enabled_rows)

    def test_multi_delete_preserves_queue(self):
        w=self.w
        w.all.setChecked(False)
        w.batch_change(dict(text="Dòng tiêu đề",logo="logo.png"),1)
        w.strip.choose("text")
        w.strip.choose("video",True)
        w.remove_layer()
        self.assertFalse(w.options["showVideo"])
        self.assertEqual(w.options["text"],"")
        self.assertEqual(len(w.records),3)
        self.assertNotIn("showVideo",w.records[1]["options"])
        w.restore(False)
        self.assertEqual(w.options["text"],"Dòng tiêu đề")
        self.assertTrue(w.options.get("showVideo",True))



    def test_text_is_shared_and_independently_editable(self):
        from PySide6.QtWidgets import QPlainTextEdit
        from fast_style import TITLE_TEMPLATES
        w=self.w
        w.all.setChecked(False)
        w.add_title("title")
        w.add_title(list(TITLE_TEMPLATES)[1])
        first,second=w.options["projectTexts"]
        w.strip.choose(second["id"])
        w.scroll.widget().findChild(QPlainTextEdit).setPlainText("Độc lập")
        for r in w.records:
            self.assertEqual(r["options"]["projectTexts"][0],first)
            self.assertEqual(r["options"]["projectTexts"][1]["text"],"Độc lập")
        w.remove_layer(first["id"])
        self.assertEqual(len(w.options["projectTexts"]),1)
        w.restore(False)
        w.persist()
        w.load(self.p)
        self.assertEqual(w.strip.rows[:2],[first["id"],second["id"]])
        self.assertEqual(w.options["projectTexts"][1]["text"],"Độc lập")

    def test_titles_limit_and_legacy(self):
        from fast_style import text_rows,validate_titles,new_title
        self.assertEqual(text_rows(dict(text="A",textX=.2))[0]["sx"],.2)
        rows=[new_title("title") for _ in range(24)]
        validate_titles(dict(projectTexts=rows))
        for invalid in (rows+[new_title("title")],[rows[0],rows[0]]):
            with self.assertRaises(ValueError):
                validate_titles(dict(projectTexts=invalid))

    def test_chinese_dialogue(self):
        from subtitle_tracks import connected_dialogue
        rows=[(0,1000,"你好"),(1550,2400,"朋友！"),(2500,3100,"今天"),
              (5100,6500,"明天"),(6500,8000,"甲：等一下"),(8000,21000,"没问题")]
        self.assertEqual(connected_dialogue(rows),[(0,2400,"你好 朋友！"),*rows[2:]])

    def test_retry_short_scene_keeps_valid_narration(self):
        import timeline_review as review
        opts=review.ReviewOptions("subtitle","zh","","","BV074_streaming","vi-VN",
                                  "capcut",False,self.p.parent,writer_mode="online")
        lines=[(i*10000,"một dòng nguồn") for i in range(10)]
        valid=" ".join(f"Anh đến nhà thứ {i}." for i in range(44))
        with patch.object(review,"_global_pace",return_value=None), patch.object(
                review,"configured_narration",side_effect=[valid,"Sai chữ 中","quá ngắn","quá ngắn"]):
            self.assertEqual(review.write_review(lines,opts,425,windows=[(0,100000,0,10)]),valid)
        with patch.object(review,"configured_narration",return_value=valid+" 中"):
            with self.assertRaises(ValueError):
                review.write_review(lines,opts,425,windows=[(0,100000,0,10)])

    def test_review_timeline_lengths(self):
        import wave
        folder=self.p.parent
        (folder/".review-timing.json").write_text("[[0,500,0,0],[605,1000,0,0]]")
        (folder/"Review-phim.srt").write_text("1\\n00:00:00,000 --> 00:00:00,500\\nHello\\n")
        with wave.open(str(folder/"Review-phim.wav"),"wb") as dst:
            dst.setparams((1,2,24000,0,"NONE",""))
            dst.writeframes(bytes(48000))
        self.w.options["mode"]="review"
        self.w.record()["project"]=str(folder/"test")
        self.w.strip.reload()
        self.assertEqual(self.w.strip.cue_count,2)
        self.assertEqual(self.w.strip.voice_ms,1000)
        self.assertEqual(self.w.strip.rows[:4],["placeholder","sub","video","voice"])

    def test_translation_retry_keeps_short_names_in_context(self):
        from auto_worker import translate_checked
        calls=[]
        def run(batch):
            calls.append(batch)
            return batch if len(calls)<4 else [(a,b,"Nội dung") for a,b,_ in batch]
        source=[(10,900,"长安城 这里有很漂亮的花园 今天我们一起过去看看")]
        result=translate_checked(source,run,"vi")
        self.assertEqual([len(x) for x in calls],[1,1,2,2])
        self.assertEqual(calls[-1][0][2],"长安城 这里有很漂亮的花园")
        self.assertEqual(result,[(10,900,"Nội dung Nội dung")])

    def test_partial_translation_resume(self):
        from auto_worker import translate_checked
        from fast_artifacts import Stages
        source=[(0,1000,"第一"),(1100,2000,"第二")]
        calls=[]
        stages=Stages(dict(source=str(self.p),options=dict(mode="voiceover")),self.p.parent,lambda **_:None)
        def translator(batch):
            calls.append(batch)
            return [(a,b,"Câu đầu" if t=="第一" else t) for a,b,t in batch]
        with self.assertRaises(ValueError):translate_checked(source,translator,"vi",stages)
        self.assertEqual([len(x) for x in calls],[2,1,1])
        def resume(batch):
            self.assertEqual(batch,source[1:])
            return [(0,200,"Câu sau")]
        self.assertEqual(translate_checked(source,resume,"vi",stages),[(0,1000,"Câu đầu"),(1100,2000,"Câu sau")])

    def test_review_tracking_and_candidates(self):
        from review_package import select_reply,web_prompt,unpack
        prompt=web_prompt("instructions\n{}","{}",True)
        self.assertIn("Tracking marker:",prompt)
        text="1. KỊCH BẢN VOICE\nLời kể.\n2. CAPTION\nLời mô tả.\n3. GỢI Ý 3 TIÊU ĐỀ\n1. Một\n2. Hai\n3. Ba"
        info=dict(echo="wrong",first="Python\nprint(1)",reply="",blocks=[text])
        self.assertFalse(select_reply(info,"new",True))
        info["echo"]="new"
        self.assertEqual(unpack(select_reply(info,"new",True),"vi")[0],"Lời kể.")

    def test_screen_names_anchor_and_repetition(self):
        from fast_ocr import resolve
        src=["请进客厅","我们出发","王小明走了","请王小明进来","现在回家","今天晴天"]
        rows=[[i*2000,i*2000+1200,72,83,t,.94,[t]] for i,t in enumerate(src)]
        cues=[(i*2000,i*2000+1400,t) for i,t in enumerate(src)]
        cues[2]=(4000,5400,"王小名走了")
        fixed,names,changes=resolve(rows,cues,12000)
        self.assertEqual(fixed[2],(4000,5400,"王小明走了"))
        self.assertIn("王小明",names)
        self.assertTrue(changes)
        self.assertEqual(resolve(rows[:1],cues,12000),(cues,[],[]))
        self.assertEqual(resolve([],cues,12000),(cues,[],[]))

    def test_screen_variant_needs_independent_evidence(self):
        from fast_ocr import resolve
        rows=[[i*2000,i*2000+950,80,90,t,.91,[t]] for i,t in enumerate(
            ["请快回来","李少快走","请李少进来","我们回去","马上出发","不要说话"])]
        cues=[(a,b,t) for a,b,_,_,t,_,_ in rows]
        rows[3][4:]=["回去回去",.78,["回去回去","李少回去"]]
        self.assertNotIn("李少回去",[t for a,b,t in resolve(rows,cues,12000)[0]])
        rows.insert(4,[7150,7150,80,90,"李少回去",.81,["李少回去"]])
        self.assertIn("李少回去",[t for a,b,t in resolve(rows,cues,12000)[0]])

    def test_quiet_command_survives_music_filter(self):
        from fast_ocr import resolve
        rows=[[i*2000,i*2000+1100,80,90,t,.95,[t]] for i,t in enumerate(
              ["快点回来","不要说话","请你进来","走到门口","一起进去"]*2)]
        cues=[(a,b,t) for a,b,_,_,t,_,_ in rows]+[(27000,27600,"快点")]
        cues.extend((40000+i*2200,41900+i*2200,"唱歌") for i in range(4))
        fixed,_,_=resolve(rows,cues,50000,True,[0.0]*1600)
        self.assertIn((27000,27600,"快点"),fixed)
        self.assertNotIn("唱歌",[s for _,_,s in fixed])
        self.assertEqual(resolve(rows,cues,50000,False,[0.0]*1600)[0],cues)

    def test_screen_names_recover_gap(self):
        from fast_ocr import resolve
        rows=[[i*3000,i*3000+1400,90,100,t,.9,[t]] for i,t in enumerate(
            ["我叫李美玲","我们出发吧","请李美玲进来","不要说话了","快点出发吧","你们在哪里"])]
        cues=[(a,b,t) for a,b,_,_,t,_,_ in rows if a!=6000]
        fixed,names,_=resolve(rows,cues,18000)
        self.assertIn("李美玲",names)
        self.assertIn("请李美玲进来",[t for _,_,t in fixed])
        self.assertTrue(all(x[1]<=y[0] for x,y in zip(fixed,fixed[1:])))

    def test_confirmed_cue_ranges(self):
        from fast_names import FilmNames
        names=FilmNames("@cue 4 6 sửa\n@cue 7 9 bù")
        rows=[(0,1100,"trước"),(1100,1800,"sai"),(1900,2400,"sau")]
        self.assertEqual(list(names.align(rows,2,2,3000)),[(0,1000,"trước"),(1000,2000,"sửa"),(2000,2400,"sau"),(2500,3000,"bù")])
        with self.assertRaises(ValueError):FilmNames("@cue 1 5 x\n@cue 4 6 y")

    def test_film_names(self):
        from fast_names import FilmNames
        names=FilmNames("张明|章明 => Trương Minh|Chương Minh\n张明月|章明月 => Minh Nguyệt\n@end 7")
        self.assertEqual(list(names.align([(0,4000,"叫章明月"),(4000,5000,"章明")],1,2)),[(0,3000,"叫张明月")])
        self.assertEqual(names.target("CHƯƠNG MINH! Chương MinhAn"),"Trương Minh! Chương MinhAn")
        self.assertNotIn("章明",names.hint)
        for bad in ("x|y\nz|y","@end nan","@end -1","a => |b"):
            with self.assertRaises(ValueError):FilmNames(bad)

    def test_gemini_assistant_labels(self):
        from review_package import body_only
        from review_guard import clean_web_reply,validate_part,strip_assistant_labels
        self.assertEqual(body_only("Gemini said\n\nNội dung."),"Nội dung.")
        self.assertEqual(clean_web_reply("Gemini đã trả lời: Mở đầu."),"Mở đầu.")
        self.assertEqual(strip_assistant_labels("A.\n\nGemini said B."),"A.\n\nB.")
        self.assertEqual(body_only("Anh ấy hỏi Gemini để tìm đường."),"Anh ấy hỏi Gemini để tìm đường.")
        with self.assertRaises(ValueError):validate_part("Gemini said Người đàn ông bước tới.")

    def test_gemini_list_numbering(self):
        from review_package import unpack
        data="1. 1.\nKỊCH BẢN VOICE\nLời kể.\n2. 2.\nCAPTION\nMô tả.\n3. 3.\nGỢI Ý 3 HOOK KHÁC\n4. 4.\nMột.\n5. 5.\nHai.\n6. 6.\nBa."
        voice,extra=unpack(data,"vi")
        self.assertEqual(voice,"Lời kể.")
        self.assertEqual(extra,dict(caption="Mô tả.",hooks=["Một.","Hai.","Ba."]))

    def test_web_reply_with_extraneous_code(self):
        from review_package import unpack,body_only
        mixed='Python\nprint("extra")\nJSON\n{"voice":"Lời kể.", "caption":"Mô tả", "hooks":["Một","Hai","Ba"]}'
        self.assertEqual(unpack(mixed,"vi")[0],"Lời kể.")
        self.assertEqual(body_only(mixed),"Lời kể.")
        with self.assertRaises(ValueError):body_only("Python\nprint(3)")

    def test_visual_and_normalization_options(self):
        from review_guard import validate_visual
        with self.assertRaises(ValueError):validate_visual("Trong khung hình này, một người đi tới.","visual_scenes")
        validate_visual("Bức ảnh trong khung hình này thuộc về mẹ.","chinese_movie_story")
        conf=dict(output_normalize=True,output_lufs=-17.5)
        c=self.w.import_rnc(dict(kind="rinachi-fast-edit",version=1,title="test",records=[],config=conf))["options"]
        self.assertTrue(c["output_normalize"])
        self.assertEqual(c["output_lufs"],-17.5)

    def test_song_tags_keep_offsets(self):
        from subtitle_timing import mask_lyrics,phrases
        s="Xin ♪hát♪ chào"
        self.assertEqual(mask_lyrics(s),"Xin       chào")
        self.assertEqual(mask_lyrics("Xin [hát] test").strip(),"Xin")
        self.assertFalse(mask_lyrics("🎶 nhạc").strip())
        words=[SimpleNamespace(word=w,start=i,end=i+.2) for i,w in enumerate(["Xin ","♪hát♪"," chào"])]
        seg=SimpleNamespace(start=0,end=2.2,text=s,words=words)
        self.assertEqual([(a,t) for a,b,t,_ in phrases(seg,True)],[(0,"Xin"),(2,"chào")])

    def test_music_detection_preserves_voiced_speech(self):
        from subtitle_timing import SongFilter
        import numpy as np
        x=np.arange(16000)/16000
        signal=np.concatenate([np.sin(x*2*np.pi*f) for f in (220,330)]).astype('f')
        self.assertTrue(SongFilter(signal,lambda x:np.zeros(40)).singing(0,2))
        self.assertFalse(SongFilter(signal,lambda x:np.ones(40)).singing(0,2))
        self.assertFalse(SongFilter(signal).singing(0,1))

    def test_review_intervals_and_conclusion(self):
        from timeline_review import narration_windows,short_take
        w=narration_windows([(0,"a"),(11000,"b"),(19000,"c"),(30000,"d")],40000,
                            intervals=[(0,10000),(10002,15000),(29000,40000)])
        self.assertEqual(w,[(0,15000,0,2),(29000,40000,3,4)])
        self.assertEqual(short_take("Mở đầu. Kết thúc.",2,True),"Kết thúc.")
        self.assertEqual(short_take("Mở đầu. Kết thúc.",2),"Mở đầu.")

    def test_tail_never_cuts_nonzero_samples(self):
        import wave
        from timeline_review import trim_silent_tail
        wav=self.p.with_suffix(".wav")
        for sample,n in [(1,500),(0,400)]:
            with wave.open(str(wav),"wb") as f:
                f.setparams((1,2,24000,0,"NONE",""))
                f.writeframes(b"\x01\x00"*400+bytes([sample,0])*100)
            self.assertEqual(trim_silent_tail(wav,400),n)
            with wave.open(str(wav)) as f:self.assertEqual(f.getnframes(),n)

    def test_review_package(self):
        from review_package import unpack,save_package,repeated_phrases
        text="VOICE\nMột nhóm người đang đi tìm lối thoát.\nCAPTION\nMột cuộc tìm kiếm.\nHOOKS\n1. Ai ở trong rừng?\n2. Họ sẽ đi đâu?\n3. Con đường nào an toàn?"
        voice,extra=unpack(text,"vi")
        self.assertNotIn("HOOKS",voice)
        self.assertEqual(len(extra["hooks"]),3)
        save_package(self.p.parent/"review-script.txt",voice,extra)
        with self.assertRaises(ValueError):unpack(text.split("3.")[0],"vi")
        self.assertTrue(repeated_phrases(voice) & repeated_phrases("Anh đến. "+voice))

    def test_credits_and_pause_boundary(self):
        from timeline_review import clean_transcript
        from subtitle_timing import phrases
        self.assertEqual(clean_transcript([(0,"Phụ đề bởi Solanya."),(10,"Đừng đi!")]),[(10,"Đừng đi!")])
        words=[SimpleNamespace(start=104,end=104.1,word="a"),SimpleNamespace(start=104.55,end=105,word="b")]
        self.assertEqual(len(list(phrases(SimpleNamespace(words=words,text="ab")))),2)

    def test_timed_fast_edit(self):
        import numpy as np
        from unittest.mock import Mock
        from subtitle_timing import captions
        from subtitle_tracks import connected_dialogue
        audio=np.zeros(16*16000)
        audio[1600:]=.01
        words=[SimpleNamespace(start=a,end=b,word=t) for a,b,t in
               [(0,6,"A"),(6,7,"B"),(7.5,8,"C.")]]
        model=Mock()
        model.transcribe.return_value=([SimpleNamespace(words=words,text="ABC.")],None)
        rows=list(captions(model,audio,"zh",recheck_missing=False)[0])
        self.assertEqual(model.transcribe.call_count,1)
        self.assertEqual([r.continues for r in rows],[True,False,False])
        self.assertAlmostEqual(rows[0].start,.09)
        cues=[(0,6000,"A"),(6010,13000,"B")]
        self.assertEqual(connected_dialogue(cues),cues)
        self.assertEqual(connected_dialogue(cues,{0}),[(0,13000,"A B")])

    def test_fast_speech_boundaries(self):
        from timeline_dubbing import fast_speech_room as room
        self.assertEqual(room(100,499,1800,3000,500),1199)
        self.assertEqual(room(100,500,1800,3000,500),900)
        self.assertEqual(room(100,499,600,3000,500),500)
        self.assertEqual(room(100,499,None,750,500),650)
        self.assertEqual(room(100,499,300,750,500),200)
        self.assertEqual(room(100,600,None,3000,0),500)

    def test_speech_onset(self):
        from subtitle_timing import speech_onset
        detect=lambda *args,**kw:[dict(start=32000,end=48000)]
        self.assertEqual(speech_onset([],10,13,"Go",detect),12)
        self.assertEqual(speech_onset([],10,13,"Already speaking",detect),10)
        self.assertEqual(speech_onset([],10,13,"Go",lambda *args,**kw:[]),10)

    def test_repeated_transcript(self):
        from subtitle_timing import check_repetitions
        rows=[SimpleNamespace(start=i,end=i+1,text="快") for i in range(5)]
        def detect(*args,**kwargs):
            return [{"start":0,"end":16000},{"start":64000,"end":80000}]
        self.assertEqual(list(check_repetitions(rows,[],detect)),[rows[0],rows[-1]])
        self.assertEqual(list(check_repetitions(rows[:3],[],detect)),rows[:3])

    def test_fit_spoken_line(self):
        import wave
        from speech_master import dialogue_filter
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"input.wav"
            with wave.open(str(p),"wb") as dst:
                dst.setparams((1,2,24000,0,"NONE",""))
                dst.writeframes(bytes(4800)+b"xx"*24000)
            chain=dialogue_filter(p,2000,1)
            self.assertIn("start_sample=2160",chain)
            self.assertIn("end_sample=24240",chain)
            self.assertNotIn("atempo",chain)
            self.assertIn("end_sample=9600",dialogue_filter(p,400,1))

    def test_capcut_qps(self):
        import asyncio
        import capcut_stream
        from unittest.mock import AsyncMock, Mock
        client=Mock()
        client.synth_text.side_effect=[RuntimeError("ExceededQPSQuota"),RuntimeError("bad voice")]
        module=SimpleNamespace(Synthesizer=lambda **kw:client,SynthOptions=dict)
        with tempfile.TemporaryDirectory() as temp, patch.dict(sys.modules,capcut_tts=module), \
                patch.object(capcut_stream,"direct_voices",return_value=[{"id":"BV074_streaming"}]), \
                patch.object(asyncio,"sleep",new_callable=AsyncMock) as sleep:
            with self.assertRaisesRegex(RuntimeError,"bad voice"):
                asyncio.run(capcut_stream.synthesize("", "BV074_streaming","Xin chào",Path(temp)/"test.wav"))
            sleep.assert_awaited_once_with(15)

    def test_virtual_frame_plan(self):
        from fast_canvas import frame_plan
        parts=dict(starts=[0,1.5,4.5],sources=[
            dict(path=path,start=t,duration=d)
            for path,t,d in zip("ABC",[0,1.5,4.5],[1.5,3,1.5])])
        plan=list(frame_plan("x.rnv",0,6,parts))
        self.assertEqual("".join(p for p,t in plan),"AABBBCC")
        self.assertAlmostEqual(plan[-1][1],1.025)
        self.assertTrue(all(p=="B" and .5<=t<2.5 for p,t in frame_plan("x.rnv",2,2,parts)))

if __name__ == "__main__":
    unittest.main()
