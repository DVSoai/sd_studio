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
        self.addCleanup(self.w.deleteLater)
        self.w.load(self.p)
        self.w.add([str(path/f"{i}.mp4") for i in range(3)])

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

    def test_summary_window_rewrites_over_budget(self):
        from timeline_review import write_review,ReviewOptions
        opts=ReviewOptions("subtitle","","","","","vi","capcut",False,self.p.parent,writer_mode="online",review_mode="summary")
        good="Hứa Niên vừa tới cổng thành thì thấy người bạn đang chờ."
        lines=[(i*1000,str(i)) for i in range(12)]
        with patch("timeline_review.configured_narration",side_effect=[good*80,good]) as writer:
            result=write_review(lines,opts,400,windows=[(0,120000,0,12)])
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
                         [(0,130000,0,1),(260000,390000,1,2)])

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
