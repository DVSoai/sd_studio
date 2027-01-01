"""Regression cases for the Review and Web changes. No live AI accounts."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from profile_store import Profile
from translation_engine import translate
import web_sessions as web


class Changes224(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.profile=Profile(self.root,self.root)
        self.profile.saved.update({"voiceover-web-browsers":"2","voiceover-web-tabs":"4"})
        self.job=dict(source="zh",target="vi",delivery="voiceover",routes=[dict(id=web.GEM)],webSize=2,
                      rows=["早上好","火车","谢谢","明天"])
    def test_visual_profile(self):
        from timeline_review import ReviewOptions,configured_narration,review_context
        for style in ("visual_scenes","visual_video_review","street_food_south_asia"):
            opts=ReviewOptions("subtitle","zh","","film-review-fast-v3","","vi","piper",False,self.root,
                               writer_mode="online",style=style)
            with patch("timeline_review.request_prose") as send:
                configured_narration([(0,"People walking")],opts,20)
                prompt=send.call_args.args[1]
                self.assertIn("observations",prompt)
                self.assertNotIn("Infer the genre",prompt)
                self.assertNotIn("Hán",prompt)
        self.assertEqual(review_context("visual_video_review"),review_context("visual_scenes"))

    def test_health_and_recovery(self):
        state=web.state_file(self.profile,web.GEM)
        with patch("web_sessions.time.time",return_value=10000):
            for wait in (0,90,180,300,300):
                web._health(state,1,"network")
                self.assertEqual(state.value("until/1"),10000+wait if wait else 0)
            web._health(state,1,"ok")
            self.assertEqual(state.value("errors/1"),0)
            self.assertEqual(web.available_sources(state,[1,2],{2}),[1])
            self.assertEqual(web.available_sources(state,[1,2],{1,2}),[0])
            web._health(state,1,"challenge")
            self.assertEqual(web.available_sources(state,[1],set()),[])

    def test_window(self):
        win=web.WebWindow(8)
        self.assertEqual(win.limit,4)
        for count,limit in ((4,6),(6,8)):
            for _ in range(count):win.success()
            self.assertEqual(win.limit,limit)
        win.failed("quota",isolated=True)
        self.assertEqual((win.limit,win.cooldown),(8,0))
        win.failed("network")
        win.failed("timeout")
        self.assertEqual(win.limit,4)
        self.assertGreater(win.cooldown,0)
        self.assertEqual(web.WebWindow(2).limit,2)

    def test_waves(self):
        calls=[]
        def lane(path,key,slot,prompts,tabs,release):
            calls.append(tuple(prompts))
            return [("ok",p) for p in prompts]
        with patch.object(web,"run_lane",lane),patch.object(web.WebWindow,"admit"):
            prompts=[str(i) for i in range(18)]
            self.assertEqual(web.reply(self.profile,web.GEM,prompts,self.root),prompts)
            self.assertEqual(sorted(map(len,calls)),[3,3,4,4,4])
            self.assertEqual(set(calls[0]),set(prompts[:4]))

    def test_stale_source(self):
        for i in (1,2):(web.folder(self.profile,web.GEM,i)/"Default").mkdir(parents=True)
        state=web.state_file(self.profile,web.GEM)
        def change():
            # Inject one concurrent quota event, not another event on every retry.
            if not state.value("errors/1",0):web._health(state,1,"quota")
        with patch.object(web.WebWindow,"admit",side_effect=change),patch.object(web,"run_lane",return_value=[("ok","yes")]) as lane:
            self.assertEqual(web.reply(self.profile,web.GEM,["a"],self.root),["yes"])
            self.assertEqual([c.args[2] for c in lane.call_args_list],[2])
            self.assertEqual(state.value("errors/1"),1)

    def test_browser_failure(self):
        (web.folder(self.profile,web.GEM,1)/"Default").mkdir(parents=True)
        with patch.object(web.WebWindow,"admit"),patch.object(web,"run_lane",side_effect=[OSError("busy"),[("ok","guest")]]) as lane:
            self.assertEqual(web.reply(self.profile,web.GEM,["a"],self.root),["guest"])
            self.assertEqual([c.args[2] for c in lane.call_args_list],[1,0])
            state=web.state_file(self.profile,web.GEM)
            self.assertEqual(state.value("reason/1"),"browser")
            self.assertEqual(state.value("profile_dir/1"),str(web.folder(self.profile,web.GEM,1)))

    def test_multi_prompt_partial(self):
        replies=[["L001|Xin chào\nL002|火车","L001|Cảm ơn\nL002|Ngày mai"],["L001|火车"],["L001|Tàu"]]
        with patch("translation_engine.reply",side_effect=replies) as call:
            result=translate(self.profile,self.job,self.root)
        self.assertEqual(result["lines"],["Xin chào","Tàu","Cảm ơn","Ngày mai"])
        self.assertEqual([len(c.args[2]) for c in call.call_args_list],[2,1,1])
        self.assertTrue(all(c.args[2][0].endswith("L001|火车") for c in call.call_args_list[1:]))
        self.assertIn("tự sửa câu lẻ"," ".join(result["messages"]))

    def test_preserve_other_tabs_on_repair_failure(self):
        self.job["routes"].append({"id":"google"})
        replies=[["L001|Xin chào\nL002|火车","L001|Cảm ơn\nL002|Ngày mai"],ValueError("Mất kết nối")]
        with patch("translation_engine.reply",side_effect=replies),patch("translation_engine.google",return_value=["Tàu"]) as fallback:
            self.assertEqual(translate(self.profile,self.job,self.root)["lines"],["Xin chào","Tàu","Cảm ơn","Ngày mai"])
            self.assertEqual(fallback.call_args.args[0],["火车"])

    def test_quota_after_partial_tab(self):
        self.job["routes"].append({"id":"google"})
        with patch.object(web,"run_lane",return_value=[("ok","L001|Chào bạn\nL002|Tàu"),("quota","")]),patch(
                "translation_engine.google",return_value=["Cảm ơn","Ngày mai"]) as fallback:
            result=translate(self.profile,self.job,self.root)
            self.assertEqual(result["lines"],["Chào bạn","Tàu","Cảm ơn","Ngày mai"])
            self.assertEqual(fallback.call_args.args[0],["谢谢","明天"])

    def test_long_sentence_repair_preserves_ending(self):
        import timeline_review as review
        opts=review.ReviewOptions("subtitle","zh","","","BV074_streaming","vi","capcut",False,self.root,writer_mode="online")
        lines=[(i*8000,"một dòng nguồn") for i in range(10)]
        long="Anh bước vào nhà. "+("ông nói rất chậm và rõ ràng "*6).strip()+". Ngay sau đó mọi người rời đi."
        fixed="Anh bước vào nhà. Ông nói rất chậm và rõ ràng. Ngay sau đó mọi người rời đi."
        with patch.object(review,"configured_narration",side_effect=[long,fixed]) as fn:
            result=review.write_review(lines,opts,400,windows=[(0,100000,0,10)])
        self.assertEqual(result,fixed)
        revision=fn.call_args.args[1]
        self.assertEqual(revision.voice_to_rewrite,long)
        self.assertFalse(revision.package_request)
        self.assertTrue(revision.validation_errors)
        self.assertEqual(review.short_take(long,100),long)

    def test_overflow_keeps_package_after_one_repair(self):
        import timeline_review as review
        opts=review.ReviewOptions("subtitle","zh","","","BV074_streaming","vi","capcut",False,
                                  self.root,writer_mode="online")
        lead="Chiều nay trời đổ mưa. Nam vội về nhà."
        long=lead+" Anh vội đóng cửa."
        data=dict(caption="Phố trong mưa",hooks=["Ai đã tới?", "Nam về nhà", "Cơn mưa chiều"])
        package={}
        log=[]
        requests=[]
        def request(options,prompt):
            requests.append(json.loads(prompt.split("\n\n")[-1])["cues"][0])
            return long if options.voice_to_rewrite else json.dumps(dict(data,voice=long),ensure_ascii=False)
        def progress(*args):pass
        progress.log=log.append
        with patch.object(review,"request_prose",request),patch.object(review,"summary_limit",return_value=10):
            text=review.write_review([(0,"雨")],opts,30,progress,[(0,10000,0,1)],package)
        self.assertEqual(text,lead)
        self.assertEqual(package,data)
        self.assertEqual(len(requests),2)
        self.assertEqual(requests[1]["max_spoken_units"],12)
        self.assertEqual(requests[1]["target_length"],10)
        self.assertEqual(requests[1]["sentence_target_units"],[10,16])
        self.assertEqual(requests[1]["voice_to_rewrite"],long)
        self.assertTrue(any("trọn nghĩa" in x for x in log))

    def test_overflow_end_preserves_last_sentences(self):
        import timeline_review as review
        opts=review.ReviewOptions("subtitle","zh","","","voice","vi","capcut",False,self.root,
                                  writer_mode="online",review_mode="summary")
        tail="Lan trở về quê. Mẹ đứng đợi bên đường."
        long="Trời đang đổ mưa. "+tail
        with patch.object(review,"configured_narration",side_effect=["Mở cửa.",long,long]) as fn, \
             patch.object(review,"summary_limit",return_value=10):
            text=review.write_review([(0,"甲"),(10000,"乙")],opts,20,windows=[(0,10000,0,1),(10000,20000,1,2)])
        self.assertEqual(text,"Mở cửa.\n\n"+tail)
        self.assertEqual(fn.call_count,3)

    def test_overflow_invalid_cut_retries_instead_of_splitting(self):
        import timeline_review as review
        opts=review.ReviewOptions("subtitle","zh","","","voice","vi","capcut",False,self.root,writer_mode="online")
        long="Cả nhóm cùng bước vào rừng tìm dấu chân của người đi trước."
        good="Cả nhóm vào rừng."
        with patch.object(review,"configured_narration",side_effect=[long,long,good]) as fn, \
             patch.object(review,"summary_limit",return_value=10):
            text=review.write_review([(0,"甲")],opts,20,windows=[(0,10000,0,1)])
        self.assertEqual(text,good)
        self.assertEqual(fn.call_count,3)
        self.assertFalse(fn.call_args.args[1].voice_to_rewrite)

    def test_overflow_boundaries_and_refused_repair(self):
        import timeline_review as review
        opts=review.ReviewOptions("subtitle","zh","","","voice","vi","capcut",False,self.root,writer_mode="online")
        line="Vừa thấy mẹ, cô liền chạy tới ôm lấy bà thật chặt."
        with patch.object(review,"summary_limit",return_value=10):
            with patch.object(review,"configured_narration",return_value=line) as fn:
                self.assertEqual(review.write_review([(0,"甲")],opts,20,windows=[(0,10000,0,1)]),line)
                self.assertEqual(fn.call_count,1)
            with patch.object(review,"configured_narration",side_effect=[line+" Cô bật khóc.",""]) as fn:
                self.assertEqual(review.write_review([(0,"甲")],opts,20,windows=[(0,10000,0,1)]),line)
                self.assertEqual(fn.call_count,2)
        invalid="Cô đến. "+("đi "*35).strip()+". Bà đợi."
        self.assertEqual(review.short_take(invalid,40,check_sentences=True),"Cô đến.")
        self.assertEqual(review.short_take(invalid,40,True,check_sentences=True),"Bà đợi.")

    def test_spoken_lines(self):
        from timeline_review import narration_lines,long_sentence
        line="Anh bước vào nhà rồi ngồi xuống chiếc ghế ở góc phòng"
        text=narration_lines("\n".join([line]*4),"vi-VN","chinese_movie_story")
        self.assertFalse(long_sentence(text,"vi"))
        self.assertEqual(text.count("."),3)

    def test_review_leading_pad_changes_pace_and_not_voice(self):
        import wave
        import timeline_review as review
        wav=self.root/"calibration.wav"
        # Eleven quiet blocks, one preserved block and 8.362 seconds of speech.
        with wave.open(str(wav),"wb") as out:
            out.setparams((1,2,24000,0,"NONE",""))
            out.writeframes(bytes(2400*2)+b"\x04\x01"*240+b"\x05\x01"*(8362*24))
        trim,ms=review.take_timing(wav)
        self.assertEqual((trim,ms),(2400,8372))
        opts=review.ReviewOptions("subtitle","zh","","","voice","vi","capcut",False,self.root)
        with patch.object(review,"_READING_RATES",{}),patch.object(review,"_pace_cache_file",return_value=None),patch.object(
                review,"render_voice",return_value=wav):
            review.measure_summary_voice(opts)
            rate=review._global_pace(opts)
        self.assertAlmostEqual(rate,43/8372)
        windows=review.narration_windows([(i*102708+100,"sample") for i in range(11)],1129790,detailed=True)
        for i in (0,7):
            self.assertEqual(review.summary_limit(windows,i,opts,rate),501)
            self.assertEqual(review.summary_limit(windows,i,opts,43/8472),495)

    def test_ocr_terms_restricted_to_current_chapter(self):
        import timeline_review as review
        opts=review.ReviewOptions("subtitle","zh","","","voice","vi","capcut",False,self.root,
                                  writer_mode="online",review_density=50,ocr_names=("霍雪年","韩松","白羽"))
        rows=[(0,"霍雪年"),(5000,"今天"),(10000,"韩松")]
        windows=[(0,5000,0,1),(5000,10000,1,2),(10000,15000,2,3)]
        hints={}
        def ask(opts,prompt):
            idx=json.loads(prompt.split("\n\n")[-1])["cues"][0]["part_index"]
            hints[idx]=opts.context.split('{"version":',1)[0]
            return {"1/3":"Trời sáng.","2/3":"Mưa rơi.","3/3":"Em về."}[idx]
        with patch.object(review,"request_prose",ask),patch.object(review,"_global_pace",return_value=.005):
            review.write_review(rows,opts,300,lambda *args:None,windows)
        self.assertEqual({k:[w for w in opts.ocr_names if w in text] for k,text in hints.items()},
                         {"1/3":["霍雪年"],"2/3":[],"3/3":["韩松"]})

    def test_review_chapter_anchor_and_sources(self):
        import timeline_review as review
        opts=review.ReviewOptions("subtitle","zh","","","voice","vi","capcut",False,self.root,
                                  writer_mode="online",review_density=50)
        rows=[(0,"A"),(10,"A"),(5000,"B"),(10000,"C")]
        self.assertEqual(review.clean_transcript(rows,keep_repeated=True),rows)
        plan=review.narration_windows(rows,150000,detailed=True)
        self.assertEqual(plan,[(0,50000,0,4)])
        windows=[(0,5000,0,2),(5000,10000,2,3),(10000,15000,3,4)]
        prompts={}
        written=[]
        def ask(opts,prompt):
            row=json.loads(prompt.split("\n\n")[-1])["cues"][0]
            idx=row["part_index"]
            if idx!="1/3":
                self.assertIn(1,written)
            prompts[idx]=row
            return {"1/3":"Trời sáng.","2/3":"Mưa rơi.","3/3":"Em về."}[idx]
        def done(stage,i,count):written.append(i)
        with patch.object(review,"request_prose",ask),patch.object(review,"_global_pace",return_value=.005):
            result=review.write_review(rows,opts,300,done,windows)
        self.assertEqual(result,"Trời sáng.\n\nMưa rơi.\n\nEm về.")
        self.assertEqual(written,[1,2,3])
        self.assertEqual(prompts["1/3"]["source_dialogue"],["A","A"])
        self.assertEqual(prompts["2/3"]["prior_dialogue"],["A","A"])
        self.assertEqual(prompts["2/3"]["upcoming_dialogue"],["C"])
        self.assertEqual(prompts["2/3"]["duration_seconds"],2.5)
        self.assertEqual(prompts["3/3"]["review_phase"],"conclusion")


class ImportedNames224(unittest.TestCase):
    def test_locked_cue_does_not_disable_dialogue_repairs(self):
        from fast_ocr import reconcile
        source=[(0,400,""),(500,1100,"原文"),(1200,1400,"甲"),(1400,1600,"乙")]
        detected=[(0,400,"替代"),(500,1100,"修正"),(1200,1600,"甲乙"),(1800,2100,"新增")]
        with patch("fast_ocr.resolve", return_value=(detected,[],[])), \
             patch("fast_ocr.imported_names", return_value=(source,[],[])) as names:
            fixed,_,edits=reconcile([],source,2200,True,None)
            self.assertEqual(fixed,[source[0],detected[1],*source[2:]])
            self.assertEqual(edits,[[500,"原文","修正"]])
            names.assert_not_called()
            self.assertEqual(reconcile([],source,2200,True,None,imported=True)[0],source)
            names.assert_called_once()

    def test_surname_requires_full_name_family_and_timed_title(self):
        import sys
        from fast_ocr import imported_names
        pin=SimpleNamespace(lazy_pinyin=lambda s:list(s.replace("汪","王").replace("往","王").replace("晓","小")))
        rows=[[0,850,12,25,"老爷子来了",.95,[]],[1300,2000,12,25,"两大家族",.88,[]],
              [3000,3900,12,25,"这是王小明",.97,[]],[4200,5200,12,25,"王小明走了",.96,[]],
              [5500,6200,12,25,"王家来人",.94,[]]]
        cues=[(0,900,"往老爷子来了"),(1200,2100,"往李两大家族"),(3000,4000,"这是往晓明"),
              (4200,5200,"王小明走了"),(6500,7200,"往先生"),(7300,7600,"往前走")]
        with patch.dict(sys.modules,{"pypinyin":pin}),patch("fast_ocr.resolve",return_value=([],["王小明"],[])):
            corrected,_,changes=imported_names(rows,cues,8000)
            self.assertEqual([r[2] for r in corrected[:3]],["王老爷子来了","王李两大家族","这是王小明"])
            self.assertEqual(corrected[3:],cues[3:])
            self.assertEqual([r[0] for r in changes],[0,1200,3000])
            self.assertEqual(imported_names(rows[:-1],cues,8000)[0][:2],cues[:2])
            self.assertEqual(imported_names(rows,cues[:2],8000)[0],cues[:2])
            conflict=[(a,b,s.replace("往","汪")) for a,b,s in cues]
            self.assertEqual(imported_names(rows,conflict,8000)[0][:2],conflict[:2])

    def test_place_name_split_across_whisper_cues(self):
        from fast_ocr import resolve
        rows=[[400,2800,0,0,"光辉之城经历了漫长的黑暗时代",.96,[]],
              [3200,4500,0,0,"光辉之城成了据点",.96,[]],
              [4800,5900,0,0,"众人撤退了",.96,[]]]
        cues=[(0,960,"光辉之城"),(980,2800,"经历了漫长的黑暗时代"),
              (3200,4500,"光辉之城成了据点"),(4800,5900,"众人撤退了")]
        fixed,names,_=resolve(rows,cues,6000)
        self.assertIn("光辉之城",names)
        self.assertEqual("".join(c[2] for c in fixed[:2]),rows[0][4])
        cues[1]=(980,2800,rows[0][4])
        repeated,_,_=resolve(rows,cues,6000)
        self.assertEqual("".join(c[2] for c in repeated[:2]).count("光辉之城"),2)

    def test_timed_name_only_and_duplicate_screens(self):
        from fast_ocr import imported_names
        import sys
        cues=[(0,900,"王晓明回来了"),(1100,2000,"王晓明"),(3100,4900,"王晓明")]
        rows=[[0,950,0,0,"王小明回来了",.93,1],[6200,7200,0,0,"请王小明来",.97,1]]
        pinyin=SimpleNamespace(lazy_pinyin=lambda s:list(s.replace("晓","小")))
        with patch.dict(sys.modules,{"pypinyin":pinyin}),patch("fast_ocr.resolve",return_value=([],["王小明"],[])):
            self.assertEqual(imported_names(rows[:1]*2,cues,8000),(cues,[],[]))
            fixed,words,edits=imported_names(rows,cues,8000)
            self.assertEqual(fixed,[(0,900,"王小明回来了"),*cues[1:]])
            self.assertEqual(words,["王小明"])
            self.assertEqual(len(edits),1)
            self.assertEqual(cues[0][2],"王晓明回来了")
            self.assertFalse(imported_names(rows,[(0,900,"王晓明和王晓明")],8000)[2])

    def test_multiple_names_and_manual_priority(self):
        from fast_ocr import imported_names
        from fast_names import FilmNames
        import sys
        terms=FilmNames("王小明|王晓明 => Vương Tiểu Minh")
        self.assertTrue(terms.protected("王小明回来了"))
        self.assertTrue(terms.protected("王晓明"))
        pin=SimpleNamespace(lazy_pinyin=lambda s:list(s.replace("晓","小")))
        names=["王小明","李小军"]
        rows=[[0,950,0,0,"王小明和李小军",.93,[]],[3000,4200,0,0,"请王小明和李小军来",.97,[]]]
        cues=[(0,900,"王晓明和李晓军")]
        with patch.dict(sys.modules,{"pypinyin":pin}),patch("fast_ocr.resolve",return_value=([],names,[])):
            corrected,found,_=imported_names(rows,cues,8000)
            self.assertEqual(corrected,[(0,900,"王小明和李小军")])
            self.assertEqual(found,names)
            rows[1][:2]=[50,940]
            self.assertEqual(imported_names(rows,cues,8000)[0],cues)

    def test_complete_place_name_with_repeated_prefix(self):
        from fast_ocr import imported_names
        import sys
        pin=SimpleNamespace(lazy_pinyin=lambda s:list(s.replace("灰","辉")))
        observations=["光辉之城经历黑暗","光辉之城成了据点","今天又出发","在学院见面"]
        rows=[[i*2000,i*2000+1400,12,25,line,.97,[]] for i,line in enumerate(observations)]
        cues=[(a,b,line.replace("辉","灰")) for a,b,_,_,line,_,_ in rows]
        with patch.dict(sys.modules,{"pypinyin":pin}):
            result,words,changes=imported_names(rows,cues,8000)
        self.assertIn("光辉之城",words)
        self.assertNotIn("辉之城",words)
        self.assertEqual([r[2] for r in result],observations)
        self.assertEqual(len(changes),2)
