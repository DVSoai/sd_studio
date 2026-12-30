import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from dialogue_translation import split_text, unpack, fits
from profile_store import Profile
from speech_jobs import transcript
from subtitle_document import read_srt
from translation_engine import translate, AdaptiveBatch


class DialogueTests(unittest.TestCase):
    def setUp(self):
        d=TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root=Path(d.name)
        self.profile=Profile(self.root,self.root)
        self.job=dict(source="en",target="vi",routes=[dict(id="gemini-web")],
                      delivery="stt",dialogueSettings={"story-review":"0"},
                      rows=["First","Second","Third"])

    def run_job(self):
        return translate(self.profile,self.job,self.root)["lines"]

    def test_partial_and_resume(self):
        with patch("translation_engine.reply",side_effect=[["L001|Một\nL003|Ba"],ValueError("Mất kết nối")]) as send:
            with self.assertRaisesRegex(ValueError,"Đã giữ phần dịch"):self.run_job()
            self.assertEqual(send.call_args.args[2][0].splitlines()[-1],"L001|Second")
        with patch("translation_engine.reply",return_value=["L001|Hai"]) as send:
            self.assertEqual(self.run_job(),["Một","Hai","Ba"])
            self.assertEqual(send.call_count,1)
            self.assertEqual(send.call_args.args[2][0].splitlines()[-1],"L001|Second")
        self.assertFalse(list((self.profile.root/".recovery/dialogue").glob("*.json")))

    def test_wrong_settings_invalidate(self):
        with patch("translation_engine.reply",side_effect=[["L001|Một"],ValueError("Mất kết nối")]):
            with self.assertRaises(ValueError):self.run_job()
        self.job["dialogueSettings"]["glossary"]="First → Thứ nhất"
        with patch("translation_engine.reply",return_value=["L001|Thứ nhất\nL002|Hai\nL003|Ba"]) as send:
            self.assertEqual(self.run_job()[0],"Thứ nhất")
            self.assertIn("L001|First",send.call_args.args[2][0])

    def test_whole_story_and_audit(self):
        self.job["dialogueSettings"]={"story-review":"1","glossary":"Lan","dialogue-style":"formal"}
        with patch("translation_engine.reply",side_effect=[["Ghi nhớ Lan"],["L001|A\nL002|B\nL003|C"],
            ["Sửa cách xưng hô"],["L001|A\nL002|Lời thoại không rõ\nL003|D"],["L001|Hai"]]) as send:
            self.assertEqual(self.run_job(),["A","Hai","D"])
            questions=[entry.args[2][0] for entry in send.call_args_list]
            self.assertIn("Ghi nhớ Lan",questions[1])
            self.assertIn("formal",questions[1])
            self.assertIn("Sửa cách xưng hô",questions[3])
            self.assertIn('"drafts":{"1":"B"}',questions[-1])
            self.assertEqual(questions[-1].splitlines()[-1],"L001|Second")

    def test_echoed_pairs(self):
        with patch("translation_engine.reply",side_effect=[['L001|["First","Một"]\nL002|["Wrong","Sai"]\nL003|Ba'],["L001|Hai"]]) as send:
            self.assertEqual(self.run_job(),["Một","Hai","Ba"])
            self.assertEqual(send.call_args.args[2][0].splitlines()[-1],"L001|Second")
        self.job["rows"]=["The train arrives at nine."]
        with patch("translation_engine.reply",side_effect=[['L001|The train arrives at nine.'],["L001|Tàu đến lúc chín giờ."]]):
            self.assertEqual(self.run_job(),["Tàu đến lúc chín giờ."])

    def test_fragment_ids(self):
        self.assertEqual(unpack('L003|Ba\nL001|Một\nL001|Khác',3),{2:"Ba"})
        self.assertEqual(unpack('{"translations":["A","C"]}',3),{})
        self.assertEqual(unpack('{"translations":[{"id":2,"text":"B"}]}',3),{1:"B"})
        text="你好！"*2500
        self.assertEqual("".join(split_text(text)),text)
        self.job.update(rows=[text,"尾"],target="zh",delivery="subtitle")
        def answer(profile,key,prompts,release):
            self.assertTrue(fits(prompts[0]))
            parts=prompts[0].splitlines()[2:]
            self.assertLessEqual(sum(len(x)-5 for x in parts),3000)
            return ["\n".join(parts)]
        with patch("translation_engine.reply",answer):
            self.assertEqual(self.run_job(),[text,"尾"])

    def test_source_windows(self):
        self.job.update(rows=[str(n) for n in range(107)],apiSize=100,routes=[dict(id="m2m100")])
        with patch("translation_engine.local",side_effect=lambda route,rows,*args:rows) as send:
            self.assertEqual(self.run_job(),self.job["rows"])
            self.assertEqual([len(c.args[1]) for c in send.call_args_list],[50,50,7])

    def test_source_fallback_keeps_valid_lines(self):
        self.job["routes"].append(dict(id="google"))
        with patch("translation_engine.reply",side_effect=[["L001|Một\nL003|Ba"],ValueError("Mất kết nối")]), \
             patch("translation_engine.google",return_value=["Hai"]) as google:
            self.assertEqual(self.run_job(),["Một","Hai","Ba"])
            self.assertEqual(google.call_args.args[0],["Second"])

    def test_limits(self):
        a=AdaptiveBatch(50,False)
        a.record(False,50)
        self.assertEqual(a.limit,20)
        for _ in range(3):a.record(True,20)
        self.assertEqual(a.limit,35)
        self.job["dialogueSettings"]["glossary"]="x"*25000
        with patch("translation_engine.reply") as send:
            with self.assertRaisesRegex(ValueError,"rút ngắn"):self.run_job()
            send.assert_not_called()

    def test_transcript_resume(self):
        source=self.root/"clip.wav"
        source.write_bytes(b"test")
        target=self.root/"test.srt"
        req=dict(language="",target="vi",routes=[dict(id="m2m100")],source=str(source),model="base")
        calls=[]
        def recognize(source,path,lang,model,stream):
            calls.append(path)
            stream("language en 0.99")
            path.write_text("1\n00:00:01,230 --> 00:00:03,450\nHello","utf8")
        audio=SimpleNamespace(root=self.root,profile=self.profile,recognize=recognize,check=lambda:None,report=lambda msg:None)
        def fail(*args,**kwargs):raise RuntimeError("Offline")
        audio.run=fail
        with self.assertRaisesRegex(RuntimeError,"Offline"):transcript(audio,req,target,lambda **k:None,False)
        self.assertFalse(target.exists())
        def run(args,data,stream):
            self.assertEqual(json.loads(data)["routes"][0]["source"],"en")
            stream("progress test")
            stream(json.dumps(dict(lines=["Xin chào"],messages=[])))
        audio.run=run
        transcript(audio,req,target,lambda **k:None,False)
        self.assertEqual(len(calls),1)
        row,=read_srt(target.read_text("utf-8-sig"))
        self.assertEqual((row.start,row.end,row.text),(1230,3450,"Xin chào"))
        self.assertFalse(list((self.profile.root/".recovery/stt").glob("*.json")))
