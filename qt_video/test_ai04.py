"""Regression coverage for AI04. No personal profile or remote API."""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QIcon
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget, QPlainTextEdit

from ai_agent import Agent
from assistant_chat import Chat
from mcp_gateway import public_data, scrub_text
from profile_store import Profile
from subtitle_document import Cue


class TestGateway(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        s=self.s=QWidget()
        self.addCleanup(s.deleteLater)
        s.icon=lambda key:QIcon()
        s.view=dict(page="TTS")
        s.profile=Profile(Path(__file__).resolve().parents[1],tmp.name)
        s.profile.keys.update(("assistant-model-compatible","assistant-compatible-url"))
        s.profile.save({"assistant-model-compatible":"test-model","assistant-compatible-url":"http://127.0.0.1:19765/v1",
                        "assistant-enabled":"1","assistant-auto":"1","ai-online-order":"compatible"})
        s.speech=SimpleNamespace(srt=False,editor=QPlainTextEdit(s))
        self.events=[]
        s.apply_state=self.events.append
        s.receive_state=lambda packet:self.events.append(packet["chat"])
        s.dispatch=lambda page:s.view.update(page=page)
        s.write=self.events.append
        self.agent=Agent(s)
        self.gateway=self.agent.gateway

    def test_visible_table_tabs_and_tree_224(self):
        from PySide6.QtWidgets import QTreeWidget,QTableWidget,QTreeWidgetItem,QTableWidgetItem,QTabWidget
        s=self.s
        s.setAttribute(Qt.WA_DontShowOnScreen)
        tabs=QTabWidget(s)
        tabs.addTab(QWidget(),"Đoạn phụ đề")
        tabs.addTab(QWidget(),"Kiểu chữ")
        table=QTableWidget(2,3,s)
        table.setItem(1,2,QTableWidgetItem("Private text"))
        tree=QTreeWidget(s)
        tree.setColumnCount(2)
        chapter=QTreeWidgetItem(tree,["Chap 1","Local"])
        chapter.setCheckState(0,Qt.Unchecked)
        s.captions=SimpleNamespace(table=table,tabs=tabs)
        s.manga=SimpleNamespace(tree=tree)
        s.view.update(page="Phụ đề")
        s.show()
        self.app.processEvents()
        self.assertNotIn("Private text",str(self.invoke("ui_inspect")))
        self.invoke("ui_set",id="subtitle_tabs",value="kiểu")
        self.assertEqual(tabs.currentIndex(),1)
        self.invoke("ui_set",id="cues",value=0)
        self.assertTrue(table.selectionModel().isRowSelected(0))
        self.assertEqual(self.invoke("ui_item",id="cues",row=1,column=2,action="select")["status"],"selected")
        self.assertEqual((table.currentRow(),table.currentColumn()),(1,2))
        s.view.update(page="Tải manga")
        self.invoke("ui_item",id="chapters",row=0,action="check")
        self.assertEqual(chapter.checkState(0),Qt.Checked)
        events=[]
        tree.itemDoubleClicked.connect(lambda item,col:events.append(col))
        self.invoke("ui_item",id="chapters",row=0,column=1,action="double_click")
        self.wait(lambda:events==[1])
        chapter.setHidden(True)
        with self.assertRaises(ValueError):
            self.gateway.control_action("ui_item",dict(id="chapters",row=0,action="check"))
        tree.setProperty("aiPrivate",True)
        self.assertNotIn("chapters",self.invoke("ui_inspect")["targets"])
        s.hide()

    def rpc(self,method,params=None):
        out=[]
        self.gateway.handle(dict(jsonrpc="2.0",id=4,method=method,params=params or {}),out.append)
        if method=="notifications/initialized":
            self.assertEqual(out,[])
            return
        self.wait(lambda:out)
        return out[0]

    def wait(self,pred):
        for _ in range(250):
            if pred():return
            QTest.qWait(10)
        self.fail("timeout "+str(self.events[-2:]))

    def invoke(self,name,**args):
        reply=self.rpc("tools/call",dict(name=name,arguments=args))
        self.assertNotIn("error",reply)
        result=reply["result"]
        self.assertFalse(result["isError"],result)
        return json.loads(result["content"][0]["text"])

    def test_visible_controls_224(self):
        from PySide6.QtWidgets import QComboBox
        s=self.s
        s.view.update(page="TTS")
        s.speech.language=box=QComboBox(s)
        box.addItems(["Lang "+str(i) for i in range(112)])
        s.setAttribute(Qt.WA_DontShowOnScreen)
        s.show()
        self.app.processEvents()
        self.assertEqual(len(self.invoke("ui_choices",id="language")["choices"]),100)
        last=self.invoke("ui_choices",id="language",offset=100)
        self.assertEqual(last["choices"][-1],dict(index=111,text="Lang 111"))
        self.invoke("ui_set",id="language",value="Lang 102")
        self.assertEqual(box.currentIndex(),102)
        self.invoke("ui_set",target="language",index=2)
        self.assertEqual(box.currentIndex(),1)
        self.invoke("ui_set",id="speech_text",value="Private example")
        self.assertEqual(s.speech.editor.toPlainText(),"Private example")
        self.assertNotIn("Private example",str(self.invoke("ui_inspect")))
        box.setProperty("aiPrivate", True)
        self.assertNotIn("language",self.invoke("ui_inspect")["targets"])

    def test_session_reopen(self):
        from PySide6.QtWidgets import QMessageBox
        c=self.s.chat=Chat(self.s,lambda cmd:self.agent.command(cmd[5:]))
        c.setAttribute(Qt.WA_DontShowOnScreen)
        self.s.receive_state=lambda packet:c.update_chat(packet["chat"])
        self.agent.command("open")
        self.agent.remember("Bạn","Lời thử")
        c.bubble("Lời thử",True)
        c.bubble("Cần thiết lập",setup=True)
        total=c.messages.count()
        c.journal.click()
        with patch.object(QMessageBox,"exec",return_value=QMessageBox.No):
            c.close()
            self.assertTrue(c.isVisible())
        with patch.object(QMessageBox,"exec",return_value=QMessageBox.Yes):
            c.close()
        self.assertFalse(c.isVisible())
        self.assertFalse(c.launcher.isVisible())
        self.agent.command("open")
        self.assertTrue(c.isVisible() and c.drawer.isVisible())
        self.assertEqual(c.messages.count(),total)
        self.assertTrue(self.agent.history)
        c.minimize()
        c.bubble("Đã xong")
        self.assertEqual(c.unread,1)
        c.launcher.click()
        self.assertEqual(c.unread,0)
        c.clear.click()
        self.assertEqual(c.messages.count(),0)
        self.assertFalse(self.agent.history)
        self.assertFalse(c.logs.toPlainText())
        c.hide()

    def test_job_translation(self):
        self.s.agent=self.agent
        self.agent.refresh()
        self.s.view["page"]="Phụ đề"
        changes=[]
        self.s.captions=SimpleNamespace(change=lambda rows,index:changes.append(rows))
        self.gateway.jobs["test"]=dict(status="completed",kind="transcribe",result=[Cue(100,600,"Hello"),Cue(700,1200,"Bye")])
        with patch("ai_api.translate_cues",return_value=["Chào","Tạm biệt"]):
            key=self.invoke("translate",job_id="test",target="vi")["job_id"]
            data=self.invoke("job_wait",job_id=key,seconds=1)
        self.assertEqual(data["status"],"completed")
        args=dict(job_id="test",translation_job_id=key,offset_ms=200,max_lines=1)
        self.invoke("subtitles_apply",**args)
        self.assertEqual(changes,[[Cue(300,800,"Chào"),Cue(900,1400,"Tạm biệt")]])
        self.gateway.jobs[key]["result"].pop()
        with self.assertRaises(ValueError):
            import mcp_advanced
            mcp_advanced.apply_job(self.gateway,args,lambda data:None)
        self.assertEqual(len(changes),1)
        self.gateway.jobs[key]["result"].append("X")
        self.gateway.jobs[key]["source"]="another"
        with self.assertRaises(ValueError):mcp_advanced.apply_job(self.gateway,args,None)
        self.assertEqual(len(changes),1)

    def test_cancel_owned_job(self):
        from threading import Event
        self.s.agent=self.agent
        self.agent.refresh()
        flag=Event()
        def translate(*args):
            flag.wait(2)
            return ["Muộn"]
        with patch("ai_api.translate_cues",side_effect=translate):
            key=self.invoke("translate",texts=["Late"],target="vi")["job_id"]
            self.invoke("job_cancel",job_id=key)
            flag.set()
            reply=self.invoke("job_wait",job_id=key,seconds=1)
            self.assertEqual(reply["status"],"cancelled")
            self.assertEqual(reply["total"],0)
            self.agent.command("clear")
            self.assertFalse(self.gateway.jobs)

    def test_advanced_styles(self):
        from timeline_project import TimelineProject,Clip
        from editor_host import adjust_clip
        p=TimelineProject("Test")
        t=p.add_track()
        clip=Clip("abc",t.id,"video.mp4","video",4000,has_audio=True)
        e=SimpleNamespace(project=p,snapshot=lambda:None,select_clip=lambda _id:None,changed=lambda:None)
        adjust_clip(e,clip,"crop_left",.15)
        adjust_clip(e,clip,"crop_top",.1)
        self.assertEqual(clip.crop_edges,(15,0,10,0))
        with self.assertRaises(ValueError):adjust_clip(e,clip,"crop_right",.86)
        adjust_clip(e,clip,"fade_out",1.2)
        self.assertEqual(clip.audio_tuning["fade_out"],1.2)
        adjust_clip(e,clip,"chroma_enabled",True)
        self.assertTrue(clip.chroma)
        t.locked=True
        with self.assertRaises(ValueError):adjust_clip(e,clip,"crop_left",0)

    def test_workflow_validation(self):
        from mcp_advanced import workflow
        w=SimpleNamespace(active=False,stack=SimpleNamespace(currentIndex=lambda:4))
        w.edit=lambda g:setattr(w,"g",g)
        w.commit=lambda:None
        graph=dict(nodes=[dict(id="a",type="start"),dict(id="b",type="text",config=dict(value="Hello"))],edges=[{"from":"a","to":"b"}])
        def load():return workflow(w,"workflow_load",dict(workflow_json=json.dumps(graph)))
        self.assertEqual(load()["nodes"],["start","text"])
        graph["nodes"][1]["config"]["token"]="NO"
        with self.assertRaises(ValueError):load()
        graph["nodes"][1]["config"]={}
        graph["edges"].append({"from":"b","to":"b","to_port":"t"})
        with self.assertRaises(ValueError):load()
        self.assertEqual(w.g["nodes"][1]["value"],"Hello")
        workflow(w,"workflow_edit_node",dict(node_id="b",delete=True))
        self.assertEqual(len(w.g["nodes"]),1)
        with self.assertRaises(ValueError):workflow(w,"workflow_edit_node",dict(node_id="a",delete=True))

    def test_invalid_advanced_arguments(self):
        for name,args in [("editor_style",dict(index=1,property="anything",value=0)),
                           ("job_wait",dict(job_id="x",seconds=121)),("translate",dict(texts=[],target="vi")),
                           ("fast_edit_configure",dict(config_json="{}",apply_all=1)),
                           ("transcribe",dict(item="audio-test",model="large",language="en")),
                           ("workflow_edit_node",dict(node_id="abc",delete=1))]:
            self.assertEqual(self.rpc("tools/call",dict(name=name,arguments=args))["error"]["code"],-32602)

    def test_fast_media_metadata(self):
        self.s.view["page"]="Fast Edit"
        self.s.fast_edit=SimpleNamespace(data=Path(self.s.profile.root),index=0,records=[dict(source="video/clip.mp4")],
            options=dict(mode="review"),all=SimpleNamespace(isChecked=lambda:True),busy=False)
        row=self.invoke("fast_edit_info")["videos"][0]
        self.assertEqual(row,dict(index=1,name="clip.mp4",checked=True))

    def test_long_cue_windows(self):
        self.s.view["page"]="Phụ đề"
        changes=[]
        self.s.captions=SimpleNamespace(change=lambda rows,index:changes.append(rows))
        phrase="Một câu rất dài cần được chia theo chiều rộng khung hình mà không để mất chữ hoặc chồng lấn thời gian. "
        self.gateway.jobs["long"]=dict(status="completed",kind="transcribe",result=[Cue(100,6000,phrase*2)])
        for limit in (1,2,3):
            self.invoke("subtitles_apply",job_id="long",offset_ms=300,max_lines=limit)
            cues=changes[-1]
            self.assertEqual((cues[0].start,cues[-1].end),(400,6300))
            self.assertTrue(all(a.end==b.start for a,b in zip(cues,cues[1:])))
            self.assertTrue(all(len(c.text.splitlines())<=limit for c in cues))
            self.assertEqual(" ".join(c.text for c in cues).split(),(phrase*2).split())
        self.assertGreater(len(changes[0]),len(changes[-1]))

    def test_fast_config_rejected_before_update(self):
        from mcp_advanced import fast
        f=SimpleNamespace(busy=False,delete_selection=None,path="test.sdfast",records=[],options={"start":2})
        for values in ({"width":721},{"speed":0},{"end":1},{"voice":"on"},{"output":"invalid"}):
            with self.assertRaises(ValueError):
                fast(f,"fast_edit_configure",dict(config_json=json.dumps(values),apply_all=True))
        self.assertEqual(f.options,{"start":2})

    def test_system_panels_and_public_snapshot(self):
        from mcp_gateway import SYSTEM_PANELS
        from PySide6.QtWidgets import QProgressBar
        bar=QProgressBar(self.s)
        bar.setValue(41)
        self.s.stats={"cpu":(bar,None)}
        self.s._system_dialogs={}
        self.s.dispatch=self.events.append
        for keyword,caption in SYSTEM_PANELS.items():
            self.invoke("navigate",page=keyword)
            self.assertEqual(self.events[-1],caption)
        self.s.open_settings=lambda i:self.events.append(i)
        self.invoke("ui_click",target="preferences")
        self.assertEqual(self.events[-1],0)
        self.gateway.jobs["x"]=dict(kind="translate",status="completed",result=["private sentence"],progress="1/1")
        state=self.invoke("app_state")
        self.assertEqual(state["page"],"TTS")
        self.assertEqual(state["ai_jobs"][0]["progress"],"1/1")
        self.assertNotIn("private sentence",str(state))
        self.assertEqual(state["usage"]["cpu"],41)
        self.assertEqual(state["actions"][-1]["name"],"ui_click")

    def test_protocol(self):
        self.assertEqual(self.rpc("initialize")["result"]["protocolVersion"],"2025-11-25")
        self.rpc("notifications/initialized")
        self.assertEqual(self.rpc("ping")["result"],{})
        self.assertEqual(self.rpc("x")["error"]["code"],-32601)
        ts=self.rpc("tools/list")["result"]["tools"]
        self.assertGreaterEqual(len(ts),53)
        ts[0]["inputSchema"]["required"].append("bad")
        self.assertFalse(self.rpc("tools/list")["result"]["tools"][0]["inputSchema"]["required"])
        for name,args in (("job_wait",dict(timeout_ms=True)),("app_state",dict(x=1)),
                          ("project_save",dict(path="x")),("navigate",dict(page="system")),("shell",{})):
            self.assertEqual(self.rpc("tools/call",dict(name=name,arguments=args))["error"]["code"],-32602)
        out=[]
        self.gateway.handle(None,out.append)
        self.assertEqual(out[0]["error"]["code"],-32600)

    def test_224_private_fields(self):
        safe = public_data({"runtime_path":"a-private","fields":[{"enginePath":"b-private","X-Argus":"c-private"}],
                            "untrusted":"https://example.invalid/?sign=d-private&normal=ok"})
        self.assertNotIn("-private",json.dumps(safe))
        self.assertIn("normal=ok",safe["untrusted"])

    def test_privacy(self):
        obj=dict(authorization="A789",nested=[dict(secret="B888",api_key="xyz")],
                 raw=json.dumps(dict(session_id="SID",developer_prompt="E222",inner={"key":"K123","sig":"S123","signature":"XYZ456"})))
        public=json.dumps(public_data(obj))
        for value in ("A789","B888","xyz","SID","E222","K123","S123","XYZ456"):self.assertNotIn(value,public)
        for text in ("Bearer demo123456","sk-demo123456","?api_key=demo123456&test=1",
                     "password=demo123456","https://user:demo123456@localhost"):
            self.assertNotIn("demo123456",scrub_text(text))
        with patch("ai_api.Provider.call",return_value="OK") as call:
            self.agent.ask("Kiểm tra api_key=demo123456")
            self.wait(lambda:not self.agent.waiting)
            self.assertNotIn("demo123456",call.call_args.args[0])
            self.assertNotIn("demo123456",str(self.agent.history))

    def test_wait(self):
        q=SimpleNamespace(busy=True)
        self.s.speech_jobs=SimpleNamespace(queues=dict(speech=q))
        QTimer.singleShot(60,lambda:setattr(q,"busy",False))
        r=self.rpc("tools/call",dict(name="job_wait",arguments={"timeout_ms":"1000"}))
        self.assertFalse(json.loads(r["result"]["content"][0]["text"])["busy"])
        q.busy=True
        received=[]
        self.gateway.handle(dict(jsonrpc="2.0",method="tools/call",params=dict(name="app_wait",arguments=dict(timeout_ms=80))),
                            received.append,lambda:not q.busy)
        q.busy=False
        QTest.qWait(120)
        self.assertEqual(received,[])

    def test_input_resume(self):
        with patch("ai_api.Provider.call",side_effect=[
                '{"action":"ask_user","reply":"Nội dung nào?"}',
                '{"action":"tts_prepare","arguments":{"text":"Xin chào"}}',
                '{"reply":"Đã chuẩn bị."}']) as api:
            self.agent.ask("Tạo bản nháp")
            self.wait(lambda:self.agent.question)
            self.agent.ask("Xin chào")
            self.wait(lambda:not self.agent.waiting)
            self.assertIn("Người dùng bổ sung",api.call_args.args[0])
            self.assertIn("prepared",api.call_args.args[0])
            self.assertEqual(self.s.speech.editor.toPlainText(),"Xin chào")
            self.assertFalse(self.agent.question)

    def test_confirmation(self):
        self.s.profile.save({"assistant-auto":"0"})
        with patch("ai_api.Provider.call",side_effect=[
                '{"action":"request_tools","arguments":{"names":["subtitles_info"],"groups":["language"]}}',
                '{"action":"tts_prepare","arguments":{"text":"Test"}}','OK']) as api:
            self.agent.ask("Chuẩn bị giúp")
            self.wait(lambda:self.agent.pending)
            self.assertEqual(self.s.speech.editor.toPlainText(),"")
            self.agent.command("accept")
            self.wait(lambda:not self.agent.waiting)
            self.assertEqual(self.s.speech.editor.toPlainText(),"Test")
            self.assertEqual(api.call_count,3)

    def test_receipt(self):
        self.s.view["page"]="Phụ đề"
        c=self.s.captions=SimpleNamespace(rows=[Cue(100,900,"A")],selected=0)
        changes=[]
        c.change=lambda rows,i:changes.extend(rows)
        action='{"action":"subtitles_apply","arguments":{"index":1,"text":"B"}}'
        for next_reply in (action,ValueError("Mất kết nối")):
            changes.clear()
            with patch("ai_api.Provider.call",side_effect=[action,next_reply]):
                self.agent.ask("Sửa phụ đề câu đầu")
                self.wait(lambda:not self.agent.waiting)
            self.assertEqual(changes,[Cue(100,900,"B")])
            self.assertIn("Các bước đã xác nhận",self.events[-1]["message"])

    def test_undo_clear(self):
        chat=self.s.chat=Chat(self.s,lambda cmd:self.agent.command(cmd[5:]))
        self.s.receive_state=lambda packet:chat.update_chat(packet["chat"])
        chat.setAttribute(Qt.WA_DontShowOnScreen)
        self.agent.command("open")
        with patch("ai_api.Provider.call",return_value='{"action":"ask_user","reply":"Tên nào?"}'):
            chat.prompt.setPlainText("Đặt tiêu đề")
            QTest.keyClick(chat.prompt,Qt.Key_Return)
            self.wait(lambda:self.agent.question)
            self.assertIn("vừa hỏi",chat.prompt.placeholderText())
            chat.clear.click()
            self.assertFalse(self.agent.question)
            self.assertEqual(chat.placeholder,chat.prompt.placeholderText())
        chat.journal.click()
        self.assertTrue(chat.drawer.isVisible() and chat.journal.isChecked())
        chat.hide_log()
        self.assertFalse(chat.drawer.isVisible() or chat.journal.isChecked())
        chat.hide()

    def test_pinned(self):
        from ai_agent import candidates
        self.assertEqual([p.id for p in candidates(self.s.profile)],["compatible"])
        with self.assertRaises(ValueError):
            self.s.profile.save({"assistant-source":"gemini-web"})
        # Previously saved source whose model/credentials are no longer usable.
        for key in ("gemini-web","ollama"):
            self.s.profile.saved["assistant-source"]=key
            self.assertFalse(list(candidates(self.s.profile)))

    def test_tool_api_native_and_fallback(self):
        import io
        from ai_api import Provider
        provider=Provider(self.s.profile,"compatible")
        provider.id="openai"
        calls=[]
        def native(url,headers,body,timeout):
            calls.append("tools" in body)
            fn=dict(name="sd_action",arguments=json.dumps(dict(action="app_state",arguments={})))
            payload=dict(choices=[dict(finish_reason="tool_calls",message=dict(tool_calls=[dict(function=fn)]))])
            return io.BytesIO(json.dumps(payload).encode())
        with patch("ai_api.request",side_effect=native):
            self.assertEqual(json.loads(provider.call("status",actions=["app_state"]))["action"],"app_state")
        def text(url,headers,body,timeout):
            calls.append("tools" in body)
            if "tools" in body:raise ValueError("API chưa hỗ trợ gọi công cụ.")
            return io.BytesIO(b'{"choices":[{"message":{"content":"ok"}}]}')
        with patch("ai_api.request",side_effect=text):
            for i in range(2):
                self.assertEqual(provider.call("status",actions=["app_state"]),"ok")
        self.assertEqual(calls,[True,True,False,False])

    def test_place_media_path(self):
        from editor_host import EditorHost
        from timeline_project import TimelineProject, Clip
        project=TimelineProject("MCP")
        track=project.add_track()
        project.media["video.mp4"]=["video",3000]
        def place(path):
            self.assertIsInstance(path,Path)
            project.clips.append(Clip("c1",track.id,str(path),"video",3000))
        host=SimpleNamespace(active=True,editor=SimpleNamespace(project=project,position=0,dirty=True,add_media=place))
        result=EditorHost.tool(host,"editor_place_media",{"index":1})
        self.assertEqual(result["total"],1)
        self.assertEqual(result["duration_ms"],3000)

    def test_translation(self):
        self.s.agent=self.agent
        self.agent.refresh()
        with patch("ai_api.Provider.call",return_value='{"translations":[{"id":0,"text":"Xin chào"}]}') as send:
            data=self.rpc("tools/call",dict(name="translate",arguments=dict(text="Hello",target="vi")))
            self.assertEqual(json.loads(data["result"]["content"][0]["text"])["translation"],"Xin chào")
            self.assertTrue(send.call_args.kwargs["translation"])

    def test_gateway_thread(self):
        from threading import Thread
        from PySide6.QtCore import QThread
        events=[]
        t=Thread(target=lambda:self.gateway.incoming.emit(
            dict(jsonrpc="2.0",method="tools/call",params=dict(name="job_status")),
            lambda r:events.append(QThread.currentThread()),lambda:False))
        t.start()
        t.join(2)
        self.wait(lambda:events)
        self.assertIs(events[0],self.app.thread())

    def test_cancel_and_scope(self):
        self.s.view["page"]="TTS"
        self.assertTrue(self.rpc("tools/call",dict(name="editor_info"))["result"]["isError"])
        self.assertTrue(self.rpc("tools/call",dict(name="ui_click",arguments=dict(target="delete")))["error"])
        with patch("ai_api.Provider.call",return_value='{"action":"editor_add_text","arguments":{"text":"x"}}'):
            self.agent.ask("Thử phạm vi")
            self.wait(lambda:not self.agent.waiting)
        self.assertIn("chưa được cấp",self.events[-1]["message"])
        serial=self.agent.serial
        self.agent.command("stop")
        self.agent.completed(serial,'{"action":"open-auto"}',"")
        self.assertEqual(self.s.view["page"],"TTS")

    def test_http_multi_turn(self):
        from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
        from threading import Thread
        log=[]
        class Server(BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def do_POST(self):
                body=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                log.append(body["messages"][-1]["content"])
                answer=[
                    dict(action="app_state"),
                    dict(action="ask_user",reply="Cần đọc câu nào?"),
                    dict(action="tts_prepare",arguments=dict(text="Một hai ba.")),
                    dict(reply="Bản nháp đã có.")][len(log)-1]
                data=json.dumps(dict(choices=[dict(message=dict(content=json.dumps(answer)))]))
                self.send_response(200)
                self.send_header("Content-Type","application/json")
                self.end_headers()
                self.wfile.write(data.encode())
        server=ThreadingHTTPServer(("127.0.0.1",0),Server)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        Thread(target=server.serve_forever,daemon=True).start()
        self.s.profile.save({"assistant-compatible-url":"http://127.0.0.1:%d/v1"%server.server_port})
        self.agent.ask("Soạn giọng đọc bằng TTS")
        self.wait(lambda:self.agent.question)
        self.agent.ask("Một hai ba.")
        self.wait(lambda:not self.agent.waiting)
        self.assertEqual(len(log),4)
        self.assertIn("prepared",log[-1])
        self.assertEqual(self.s.speech.editor.toPlainText(),"Một hai ba.")
        self.assertEqual(self.events[-1]["message"],"Bản nháp đã có.")
