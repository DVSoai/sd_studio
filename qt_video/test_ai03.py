"""Cloud adapter tests with isolated profiles and no live keys."""
import json
import os
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

from ai_api import PROVIDERS,Provider,probe,request,translated_rows,XAI_URL
from ai_catalog import fetch
from profile_store import Profile
from translation_engine import translate


def response(data):
    return BytesIO(json.dumps(data).encode())


class Adapters(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.profile=Profile(self.root,self.root)
        env=patch.dict(os.environ,{k:"" for _,k,_ in PROVIDERS.values() if k}|{"XAI_API_KEY":""})
        env.start()
        self.addCleanup(env.stop)

    def test_cloud_protocols(self):
        for key in ("claude","gemini","deepseek","openai","groq","mistral","openrouter","compatible","lmstudio","ollama"):
            with self.subTest(source=key):
                setup=dict(id=key,mode="check",model="chat-test",url=XAI_URL if key=="compatible" else PROVIDERS[key][2]+"/chat/completions",key="unit-test")
                text='{"translations":[{"id":0,"text":"Xin chào"}]}'
                if key=="claude":
                    raw=dict(stop_reason="end_turn",content=[dict(type="thinking",thinking="ignore"),dict(type="text",text=text)])
                else:raw=dict(choices=[dict(finish_reason="stop",message=dict(content=text))])
                with patch("ai_api.request",return_value=response(raw)) as send:
                    self.assertEqual(probe(self.profile,setup),[])
                    url,headers,body,timeout=send.call_args.args
                self.assertEqual(timeout,55)
                self.assertEqual(body["model"],"chat-test")
                self.assertEqual(json.loads(body["messages"][-1]["content"])["cues"][0]["id"],0)
                if key=="claude":
                    self.assertEqual(headers["x-api-key"],"unit-test")
                    self.assertEqual(body["max_tokens"],8192)
                    self.assertIn("system",body)
                    self.assertNotIn("Authorization",headers)
                else:
                    self.assertTrue(url.endswith("/chat/completions"))
                    self.assertEqual(headers["Authorization"],"Bearer unit-test")
                    self.assertEqual("response_format" in body,key not in ("lmstudio","ollama"))
                    if key=="deepseek":self.assertEqual(body["thinking"],{"type":"disabled"})
                    if key=="compatible":self.assertEqual(url,XAI_URL)
                    if key=="groq":self.assertIn("api.groq.com",url)

    def test_catalog(self):
        cases=[("claude",dict(has_more=True,last_id="a"),"after_id"),
               ("gemini",dict(nextPageToken="a"),"pageToken"),("openai",dict(has_more=True,last_id="a"),"after")]
        for source,extra,param in cases:
            pages=[response(dict(data=[dict(id="b",displayName="B"),dict(id="embed"),dict(id="old",is_deprecated=True),
                        dict(id="hidden",active=False),dict(id="silent",architecture={"output_modalities":["image"]})],**extra)),
                   response(dict(output=dict(items=[dict(model_id="a"),dict(id="b")])))]
            with patch("ai_api.request",side_effect=pages) as send:
                p=Provider(self.profile,source)
                p.key="test"
                info=p.catalog()
                self.assertEqual(list(info),["a","b"])
                self.assertEqual(info["b"],"B")
                self.assertEqual(send.call_args.kwargs["params"][param],"a")
                if source=="gemini":self.assertIn("x-goog-api-key",send.call_args.args[1])
        with patch("ai_api.request",return_value=response([dict(id="demo")])) as send:
            Provider(self.profile,"openrouter").catalog()
            self.assertTrue(send.call_args.args[0].endswith("/models/user"))

    def test_cancel_and_invalid_pages(self):
        for data in (dict(data=[]),dict(data=[],has_more=True),dict(data=[],nextPageToken="repeat"),{},None):
            with self.assertRaises(ValueError):fetch("claude","test",lambda *_:data)
        with self.assertRaisesRegex(ValueError,"dừng"):fetch("claude","test",lambda *_:self.fail(),lambda:True)

    def test_invalid_translation(self):
        self.assertEqual(translated_rows('{"translations":[{"id":1,"text":"b"},{"id":0,"text":"a"}]}',2),["a","b"])
        for v in ('{}','{"translations":[{"id":false,"text":"x"}]}','{"translations":[{"id":1,"text":"x"}]}',
                  '{"translations":[{"id":0,"text":""}]}','junk {"translations":[{"id":0,"text":"x"}]}'):
            with self.assertRaises(ValueError):translated_rows(v,1)
        with self.assertRaises(ValueError):translated_rows('{"translations":[{"id":0,"text":"x"},{"id":0,"text":"x"}]}',2)
        for key,raw in (("claude",dict(stop_reason="max_tokens",content=[dict(type="text",text="partial")])),
                        ("compatible",dict(choices=[dict(finish_reason="length",message=dict(content="partial"))]))):
            with patch("ai_api.request",return_value=response(raw)),self.assertRaises(ValueError):
                Provider(self.profile,key).call("hi",translation=True)

    def test_no_key_leak(self):
        secret="test-value-for-this-test"
        with patch.dict(os.environ,XAI_API_KEY=secret,RINACHI_AI_API_KEY=secret):
            self.assertFalse(Provider(self.profile,"compatible").key)
            self.profile.saved["assistant-compatible-url"]=XAI_URL
            self.assertEqual(Provider(self.profile,"compatible").key,secret)
            with patch("ai_api.request") as send,self.assertRaises(ValueError):
                probe(self.profile,dict(id="compatible",url="https://other.invalid/v1/chat/completions",key="",mode="models"))
            send.assert_not_called()
        for status in (401,403,402,429,503):
            err=HTTPError("https://example.invalid",status,"",{"Retry-After":"3"},BytesIO(secret.encode()))
            with patch("ai_api.build_opener") as b,self.assertRaises(ValueError) as failure:
                b.return_value.open.side_effect=err
                request("https://example.invalid",{})
            self.assertNotIn(secret,str(failure.exception))
            self.assertIn(str(status),str(failure.exception))

    def test_no_request_before_ready(self):
        with patch("ai_api.request") as send:
            for key in ("","x\ny"):
                with self.assertRaises(ValueError):probe(self.profile,dict(id="claude",mode="models",key=key))
            send.assert_not_called()

    def test_dialogue_json(self):
        self.profile.saved["assistant-model-claude"]="chat"
        job=dict(source="en",target="vi",routes=[dict(id="claude")],delivery="stt",dialogueSettings={"story-review":"0"},rows=["First","Second"])
        raw=dict(stop_reason="end_turn",content=[dict(type="text",text='{"translations":[{"id":2,"text":"Hai"},{"id":1,"text":"Một"}]}')])
        with patch.dict(os.environ,ANTHROPIC_API_KEY="dummy"),patch("ai_api.request",return_value=response(raw)) as send:
            self.assertEqual(translate(self.profile,job,self.root)["lines"],["Một","Hai"])
            self.assertEqual(send.call_args.args[2]["max_tokens"],8192)
