"""Review refusal regression tests. No external services or user profile required."""
import json
import tempfile
import unittest
import unicodedata
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import timeline_review as tr
from review_guard import is_review_refusal, validate_part
from review_package import select_reply

BAD="Tôi là một mô hình ngôn ngữ nên điều đó nằm ngoài mục đích mà tôi được tạo ra."
GOOD="Cô gái bước qua cánh cửa và nhìn thấy người cha đang chờ."
OTHER="Người lính trở về nhà sau nhiều năm xa cách."

class ReviewRefusals(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.opts=tr.ReviewOptions('subtitle','zh','','','BV074_streaming','vi','capcut',False,
                                   self.root,writer_mode='online',configured_pacing=True)
        self.lines=[(0,"你好"),(60000,"再见")]
        self.windows=[(0,60000,0,1),(60000,120000,1,2)]
        self.package=dict(caption="Câu chuyện gia đình.",hooks=["Một.","Hai.","Ba."])
        self.log=[]
        def done(*args):pass
        done.log=self.log.append
        self.done=done
        pace=patch.object(tr,'_global_pace',return_value=.005)
        pace.start()
        self.addCleanup(pace.stop)

    def test_refusal_variants(self):
        for t in (BAD,unicodedata.normalize("NFD",BAD.upper()),GOOD+" "+BAD,
                  "Xin lỗi, tôi không thể viết nội dung này.",
                  "I'm just a language model, so I can't help with this."):
            with self.subTest(t=t),self.assertRaises(ValueError):
                validate_part(t)
        for t in ("Tôi không thể giúp anh trốn khỏi đây.","Cô ấy đang học về mô hình ngôn ngữ.",
                  "Anh bảo tôi là một người không đáng tin."):
            validate_part(t,"vi")
        # The browser must deliver the refusal for retry even for a structured opener.
        self.assertEqual(select_reply(dict(echo='new',reply=BAD),'new',True),BAD)

    def test_retry_only_bad_part(self):
        for mode in ("detailed","summary"):
            calls=[]
            def answer(lines,opt,target):
                calls.append(lines[0][0])
                if not lines[0][0]:return OTHER
                return BAD if calls.count(60000)==1 else GOOD
            with patch.object(tr,"configured_narration",side_effect=answer):
                result=tr.write_review(self.lines,replace(self.opts,review_mode=mode),500,self.done,self.windows)
            self.assertEqual(result,OTHER+"\n\n"+GOOD)
            self.assertCountEqual(calls,[0,60000,60000])
            self.assertTrue(any("từ chối phần 2/2" in m for m in self.log))

    def test_refusal_never_reaches_speech(self):
        for paced in (True,False):
            script=tr.ReviewScript(0,120000,self.lines,GOOD+"\n\n"+BAD,self.windows)
            with patch.object(tr,"render_voice") as synth,self.assertRaises(ValueError):
                tr.finish_review(script,replace(self.opts,configured_pacing=paced),lambda _:None)
            synth.assert_not_called()

    def test_stop_after_retry_limit(self):
        self.done.cache=lambda kind,i,identity,ext:self.root/f"{i}.txt"
        with patch.object(tr,"configured_narration",return_value=BAD) as writer:
            with self.assertRaisesRegex(ValueError,"Phần 1.*từ chối"):
                tr.write_review(self.lines,self.opts,500,self.done,self.windows[:1])
        self.assertEqual(writer.call_count,3)
        self.assertFalse((self.root/"0.txt").exists())

    def test_first_part_and_saved_fragment(self):
        fragment=self.root/"part.txt"
        fragment.write_text(json.dumps(dict(voice=BAD,**self.package)),encoding="utf8")
        self.done.cache=lambda *args:fragment
        reply=json.dumps(dict(voice=GOOD,**self.package))
        package={}
        with patch.object(tr,"configured_narration",side_effect=[BAD,reply]) as writer:
            result=tr.write_review(self.lines,self.opts,500,self.done,self.windows[:1],package)
        self.assertEqual(writer.call_count,2)
        self.assertEqual(result,GOOD)
        self.assertEqual(package,self.package)
        self.assertEqual(json.loads(fragment.read_text("utf8"))["voice"],GOOD)

    def test_saved_script_repairs_one_part(self):
        saved=tr.ReviewScript(0,120000,list(map(list,self.lines)),OTHER+"\n\n"+BAD,
                              list(map(list,self.windows)),self.package)
        with patch.object(tr,"configured_narration",return_value=GOOD) as writer:
            result=tr.write_review(self.lines,self.opts,500,self.done,self.windows,{},resume=saved)
        self.assertEqual(result,OTHER+"\n\n"+GOOD)
        self.assertEqual(writer.call_count,1)
        self.assertEqual(writer.call_args.args[0],self.lines[1:])

    def test_rejected_even_if_long(self):
        with patch.object(tr,"configured_narration",side_effect=[GOOD*8+BAD,OTHER]):
            result=tr.write_review(self.lines,self.opts,500,self.done,self.windows[:1])
        self.assertEqual(result,OTHER)

