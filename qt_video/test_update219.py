import json, tempfile, unittest, sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch, MagicMock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"editor"))
from profile_store import Profile
from translation_engine import translate, AdaptiveBatch, CHAT
from timeline_review import write_review, ReviewOptions
from ai_api import Provider
from ai_agent import decode_reply


class Update219(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.profile=Profile(self.root,self.root)

    def test_upgrade(self):
        p=self.profile
        p.save({"voiceover-web-batch-size":"30","voiceover-api-batch-size":"70",
                "voiceover-web-browsers":"4","voiceover-web-tabs":"4","review-style":"international_anime"})
        p.migrate_translation()
        self.assertEqual([p.read("voiceover-"+k) for k in ("web-batch-size","api-batch-size","web-browsers","web-tabs")],["20","50","2","4"])
        self.assertEqual(p.read("review-style"),"chinese_movie_story")
        p.save({"voiceover-web-batch-size":"30"})
        p.migrate_translation()
        self.assertEqual(p.read("voiceover-web-batch-size"),"30")

    def test_custom(self):
        p=self.profile
        values={"voiceover-web-batch-size":"16","voiceover-web-browsers":"4","voiceover-web-tabs":"2","review-style":"visual_scenes"}
        p.save(values)
        p.migrate_translation()
        self.assertEqual({k:p.read(k) for k in values},values)

    def test_bounds(self):
        for maximum,floor in [(20,8),(50,10)]:
            state=AdaptiveBatch(maximum,maximum==20)
            state.record(False)
            self.assertEqual(state.limit,maximum)
            state.record(False)
            self.assertLess(state.limit,maximum)
            for _ in range(40):state.record(False)
            self.assertEqual(state.limit,floor)
            for _ in range(2):state.record(True)
            self.assertEqual(state.limit,floor)
            for _ in range(45):state.record(True)
            self.assertEqual(state.limit,maximum)

    def test_web(self):
        sizes=[]
        def send(p,k,prompts,r):
            groups=[json.loads(x.splitlines()[-1]) for x in prompts]
            sizes.append(len(groups[0]))
            self.assertLessEqual(len(groups),8)
            if len(sizes)<=2:return ["{}"]*len(groups)
            return [json.dumps(dict(translations=g)) for g in groups]
        rows=list(map(str,range(351)))
        with patch("translation_engine.reply",send):
            result=translate(self.profile,dict(routes=[dict(id=CHAT)],rows=rows,target="vi"),self.root)
        self.assertEqual(rows,result["lines"])
        self.assertEqual(sizes[:4],[20,20,15,20])

    def test_review(self):
        opts=ReviewOptions("subtitle","en","","","vi","vi","google",False,self.root,
                           review_mode="summary",writer_mode="online")
        def narrate(group,o,n):
            self.assertIn("film-review-fast-v3",o.context)
            self.assertIn("summary",o.context)
            return "**"+str(group[0][0])+"**"
        with patch("timeline_review.configured_narration",narrate):
            self.assertEqual(write_review([(i,str(i)) for i in range(640)],opts,800).split(),list(map(str,range(0,640,80))))

    def test_context_preserved(self):
        p=self.profile
        p.save({"review-context":"Ghi chú riêng","review-style":"international_anime"})
        p.migrate_translation()
        self.assertEqual(p.read("review-context"),"Ghi chú riêng")

    def test_speech_cache(self):
        import os
        import timeline_review as t
        with patch.dict(os.environ,{"LOCALAPPDATA":str(self.root)}),patch.dict(t._READING_RATES,clear=True):
            opt=ReviewOptions("subtitle","vi","","","vi","vi","google",False,self.root)
            t._save_global_pace(opt,.0023)
            t._READING_RATES.clear()
            self.assertEqual(t._global_pace(opt),.0023)
            self.assertEqual(t.clean_narration("## Chào 👩‍🏫 bạn 🌼!"),"Chào bạn!")
            self.assertEqual(t.normalize_review_mode("Review tóm tắt"),"summary")
            self.assertEqual(t.normalize_review_mode("other"),"detailed")

    def test_tools(self):
        from ai_agent import request_tools,_tool_result_is_pending
        self.assertNotIn("video-queue",request_tools("Edit Video"))
        self.assertIn("video-queue",request_tools("Edit Video",["download"]))
        self.assertIn("project-info",request_tools("Edit Video"))
        self.assertTrue(_tool_result_is_pending(dict(ai_jobs=[dict(status="running")])))
        self.assertFalse(_tool_result_is_pending(dict(status="done")))
        self.assertTrue(_tool_result_is_pending(dict(status="queued")))

    def test_claude(self):
        provider=SimpleNamespace(id="claude",model="m",key="dummy",url="https://example.invalid/messages")
        response=MagicMock()
        obj={"content":[dict(type="thinking",thinking="ignored"),dict(type="tool_use",name="sd_action",input={"action":"open-library","reply":"Đã nhận"})]}
        with patch("ai_api.request",return_value=response),patch("ai_api.decode",return_value=obj):
            self.assertEqual(decode_reply(Provider.call(provider,"Mở Kho",actions=["open-library"]))[1],"open-library")
        with patch("ai_api.request",side_effect=[ValueError("Anthropic signature"),response]) as req,patch("ai_api.decode",return_value={"content":[dict(type="text",text="OK")]}):
            self.assertEqual(Provider.call(provider,"test",actions=["open-library"]),"OK")
            self.assertEqual(req.call_count,2)


if __name__=="__main__":
    unittest.main()
