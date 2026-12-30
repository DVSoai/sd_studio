import json
import os
import subprocess
import tempfile
import unittest
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from unittest.mock import patch

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication,QMessageBox
from PySide6.QtTest import QTest

from ai_agent import LABELS,shortcut,parse,Agent
from ai_api import probe,unprotect
from mcp_tools import Client,Inspector
from profile_store import Profile,protect

ROOT=Path(__file__).resolve().parents[1]


class Endpoint(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def reply(self,obj,stream=False,session=False):
        raw=json.dumps(obj).encode()
        if stream:
            raw=b'data: {"method":"ping"}\n\ndata: '+raw+b'\n\n'
        self.send_response(200)
        self.send_header("Content-Type","text/event-stream" if stream else "application/json")
        if session:
            self.send_header("Mcp-Session-Id","test-session")
        self.send_header("Content-Length",str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        assert self.path=="/v1/models"
        self.reply({"data":[{"id":"chat-test"},{"id":"embedding"},{"id":"chat-test"}]})

    def do_POST(self):
        obj=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path=="/v1/chat/completions":
            msgs=obj["messages"]
            if msgs[0]["role"]=="system":
                answer={"translations":[{"id":0,"text":"Xin chào"}]}
            else:
                answer={"reply":"Mở giọng đọc","action":"open-tts"}
            return self.reply(dict(choices=[dict(message=dict(content=json.dumps(answer)))]))
        m=obj["method"]
        if m=="initialize":
            return self.reply(dict(id=obj["id"],result={"protocolVersion":"2025-11-25"}),session=True)
        assert self.headers.get("Mcp-Session-Id")=="test-session"
        assert self.headers.get("MCP-Protocol-Version")=="2025-11-25"
        if m=="notifications/initialized":
            self.send_response(202)
            self.end_headers()
            return
        if m=="tools/list":
            result={"tools":[{"name":"echo","description":"Test"}]} if obj["params"] else {"tools":[],"nextCursor":"page2"}
        else:
            assert m=="tools/call" and obj["params"]["name"]=="echo"
            result=obj["params"]["arguments"]
        self.reply(dict(id=obj["id"],result=result),stream=True)


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])
        cls.server=ThreadingHTTPServer(("127.0.0.1",0),Endpoint)
        cls.url="http://127.0.0.1:"+str(cls.server.server_port)
        Thread(target=cls.server.serve_forever,daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.profile=Profile(ROOT,temp.name)
        self.profile.keys.update(("assistant-model-compatible","assistant-compatible-url"))
        self.profile.save({"assistant-model-compatible":"chat-test","assistant-compatible-url":self.url+"/v1",
                           "assistant-enabled":"1","assistant-auto":"0","ai-online-order":"compatible"})

    def wait(self,fn):
        for _ in range(300):
            if fn():
                return
            QTest.qWait(20)
        self.fail("timeout")

    def test_actions(self):
        for k,v in LABELS.items():
            self.assertEqual(shortcut("Mở "+v),k)
        self.assertEqual(shortcut("giúp tôi mở kho nhé"),"open-library")
        self.assertIsNone(parse('{"action":"unexpected"}')[1])
        print(len(LABELS),"labels")

    def test_probe(self):
        d=dict(id="compatible",key="",url=self.url+"/v1/chat/completions",mode="models",model="chat-test")
        self.assertEqual(probe(self.profile,d),["chat-test"])
        self.assertEqual(probe(self.profile,dict(d,mode="check")),[])
        self.assertEqual(unprotect(protect("temporary")),"temporary")
        with patch.dict(os.environ,{"RINACHI_AI_API_KEY":"fake"}),self.assertRaises(ValueError):
            probe(self.profile,dict(d,url=self.url+"/other"))

    def test_provider_formats(self):
        from ai_api import Provider
        from io import BytesIO
        for key,response in [
            ("gemini",{"candidates":[{"content":{"parts":[{"thought":True,"text":"ignore"},{"text":"ok"}]}}]}),
            ("claude",{"content":[{"type":"thinking","thinking":"ignore"},{"type":"text","text":"ok"}]}),
            ("openai",{"choices":[{"message":{"content":"ok"}}]})]:
            with patch("ai_api.request",return_value=BytesIO(json.dumps(response).encode())):
                provider=Provider(self.profile,key)
                provider.model="test"
                self.assertEqual(provider.call("hello"),"ok")

    def test_inspector(self):
        w=Inspector(None,self.profile)
        w.setAttribute(Qt.WA_DontShowOnScreen)
        w.show()
        w.url.setText(self.url)
        w.token.clear()
        w.save.click()
        self.assertEqual(self.profile.read("mcp-url"),self.url)
        w.connect_btn.click()
        self.wait(lambda:w.call_btn.isEnabled())
        self.assertEqual(w.tools.currentText(),"echo")
        w.params.setPlainText('{"text":"SD Studio"}')
        with patch.object(QMessageBox,"question",return_value=QMessageBox.Ok):
            w.call_btn.click()
        self.wait(lambda:w.call_btn.isEnabled())
        self.assertEqual(json.loads(w.output.toPlainText()),{"text":"SD Studio"})
        w.url.setText(self.url+"/changed")
        self.assertFalse(w.call_btn.isEnabled())
        w.close()

    def test_agent(self):
        from PySide6.QtWidgets import QWidget
        shell=QWidget()
        shell.profile=self.profile
        shell.view={"page":"STT"}
        events=[]
        shell.receive_state=events.append
        shell.apply_state=events.append
        shell.dispatch=events.append
        shell.write=events.append
        agent=Agent(shell)
        agent.ask("Chuyển giúp tôi tới nơi tạo giọng")
        self.wait(lambda:agent.pending)
        self.assertNotIn("TTS",events)
        agent.command("cancel")
        agent.command("accept")
        self.assertNotIn("TTS",events)
        agent.ask("Chuyển giúp tôi tới nơi tạo giọng")
        self.wait(lambda:agent.pending)
        agent.command("accept")
        self.assertIn("TTS",events)
        agent.command("auto")
        agent.ask("Chuyển giúp tôi tới nơi tạo giọng")
        self.wait(lambda:events.count("TTS")==2)
        history=list(agent.history)
        self.assertTrue(history)
        agent.command("close")
        agent.command("open")
        self.assertEqual(agent.history,history)
        agent.command("clear")
        self.assertFalse(agent.history)

    def test_continue(self):
        from PySide6.QtWidgets import QWidget
        shell=QWidget()
        shell.profile=self.profile
        shell.view={"page":"STT"}
        events=[]
        shell.receive_state=events.append
        shell.apply_state=events.append
        shell.dispatch=lambda label:shell.view.update(page=label)
        shell.write=events.append
        agent=Agent(shell)
        self.profile.save({"assistant-auto":"1"})
        with patch("ai_api.Provider.call",side_effect=["Tôi sẽ làm tiếp…",
                '{"reply":"Bước 1","action":"open-tts","more":true}',
                '{"reply":"Bước 2","action":"open-auto"}']) as api:
            agent.ask("Đi tới giọng nói, sau đó tới tự động")
            self.wait(lambda:not agent.waiting)
            self.assertEqual(api.call_count,3)
            self.assertIn('"switched": true',api.call_args.args[0])
            self.assertEqual(shell.view["page"],"Auto")
        with patch("ai_api.Provider.call",return_value="Tôi sẽ tiếp tục.") as api:
            agent.ask("Tiếp tục")
            self.wait(lambda:not agent.waiting)
            self.assertEqual(api.call_count,7)
        agent.command("close")

    @unittest.skipUnless(os.environ.get("SD_TEST_RELEASE"),"opt-in built Windows desktop")
    def test_release(self):
        result=subprocess.run([ROOT/"bin/Release/SD Studio.exe","--test-mcp",self.url],timeout=40)
        self.assertEqual(result.returncode,0)
        out=subprocess.run([ROOT/"bin/Release/SD Studio.exe","--ai-inference"],
            input=json.dumps(dict(provider="compatible",prompt="Kiểm tra tiếng Việt")).encode(),
            capture_output=True,env=dict(os.environ,LOCALAPPDATA=str(self.profile.ini.parent.parent),RINACHI_AI_API_KEY=""),timeout=40)
        self.assertEqual(out.returncode,0,out.stderr)
        self.assertEqual(json.loads(out.stdout)["action"],"open-tts")


if __name__=="__main__":
    unittest.main()
