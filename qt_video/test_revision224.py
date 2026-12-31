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
