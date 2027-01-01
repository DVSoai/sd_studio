"""Local-only 225 protocol, credential isolation and Qt workflow tests."""
from datetime import datetime
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import gzip
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch
import zlib

import ai_api as api
from auto_content import setup,resolve,POST,TAGS,compose_description,merge_hashtags
from auto_graph import graph
from drama225 import hydrate,load,remember_404


class HTTP(unittest.TestCase):
    def test_http_transport(self):
        calls=[]
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def do_POST(self):
                payload=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                calls.append((self.path,payload,self.headers["Accept-Encoding"]))
                if self.path=="/foreign":
                    self.send_response(307)
                    self.send_header("Location",base.replace("127.0.0.1","localhost")+"/other")
                    self.end_headers()
                    return
                if self.path=="/v1/chat/completions":
                    self.send_response(307)
                    self.send_header("Location","/new")
                    self.end_headers()
                    return
                if payload.get("response_format"):
                    self.send_error(422)
                    return
                data=gzip.compress(b'data: {"choices":[{"delta":{"content":"one"}}]}\n\ndata: {"choices":[{"delta":{"content":" two"},"finish_reason":"other"}]}\n\ndata: [DONE]\n')
                self.send_response(200)
                self.send_header("Content-Encoding","gzip")
                self.send_header("Content-Length",str(len(data)))
                self.end_headers()
                self.wfile.write(data)
        server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
        base=f"http://127.0.0.1:{server.server_port}"
        Thread(target=server.serve_forever,daemon=True).start()
        try:
            for suffix in ("","/","/v1","/v1/","/v1/models","/v1/chat/completions/"):
                self.assertEqual(api.normalize_openai_endpoint(base+suffix),base+"/v1/chat/completions")
            class Profile:
                def read(self,k):
                    return {"assistant-compatible-url":base,"assistant-model-compatible":"local"}.get(k,"")
            p=api.Provider(Profile(),"compatible")
            p.key="fake"
            self.assertEqual(p.call("one two",translation=True),"one two")
            self.assertEqual([r[0] for r in calls],["/v1/chat/completions","/new"]*2)
            self.assertTrue(all(r[2]=="identity" for r in calls))
            with self.assertRaisesRegex(ValueError,"chuyển hướng"):api.request(base+"/foreign",{},{"a":1})
            self.assertEqual(len(calls),5)
        finally:
            server.shutdown()
            server.server_close()

    def test_compression_html_and_bounded_response(self):
        stream=BytesIO(zlib.compress(b'{"ok":true}'))
        stream.headers={"Content-Encoding":"deflate"}
        self.assertTrue(api.decode(stream)["ok"])
        with self.assertRaisesRegex(ValueError,"HTML"):api.decode(BytesIO(b"  <!doctype html>"))
        with self.assertRaisesRegex(ValueError,"giới hạn"):api.decode(BytesIO(gzip.compress(b"x"*(api.LIMIT+1))))

    def test_sse_indented_events_and_model(self):
        stream=BytesIO(b': keep-alive\n  data: {"model":"one","choices":[{"delta":{"content":"AB"}}]}\n'
                       b'\tdata: {"choices":[{"delta":{"content":"C"}}]}\n data: [DONE]\n')
        data=api.decode(stream)
        self.assertEqual(data["model"],"one")
        self.assertEqual(data["choices"],[dict(index=0,finish_reason="stop",message=dict(role="assistant",content="ABC"))])

    def test_sse_tools(self):
        text="\n".join("data: "+json.dumps(dict(choices=[dict(delta=dict(tool_calls=[dict(index=0,function=dict(name=n,arguments=a))]))])) for n,a in [("sd_","{"),("action","}")])
        tool=api.parse_sse_chat(text)["choices"][0]["message"]["tool_calls"][0]
        self.assertEqual(tool["function"],dict(name="sd_action",arguments="{}"))


class Auto225(unittest.TestCase):
    def test_normalize(self):
        self.assertEqual(merge_hashtags(" #X ; x, ##y","Y z"),"#X #y #z")
        self.assertEqual(compose_description("Truyện #A","a #b #B"),"Truyện #A\n\n#b")

    def test_connection(self):
        g=graph("Demo","video facebook")
        opts=g["nodes"][2]["options"]
        db=dict(channels={})
        setup(db)
        db["connections"].append(dict(id="a",default=True,kind="facebook",Target="101",credential="abc"))
        opts.update(compose_post_id=POST["id"],Live=True)
        fresh=resolve(g,db)["nodes"][2]["options"]
        self.assertEqual(fresh["Target"],"101")
        self.assertEqual(fresh["hashtags"],TAGS["tags"])
        self.assertNotIn("credential",opts)
        opts["connection_id"]="gone"
        with self.assertRaises(ValueError):resolve(g,db)

    def test_qt_compose_and_history(self):
        from test_automation_page import Host
        from automation_page import AutomationPage,QApplication,Qt
        app=QApplication.instance() or QApplication([])
        with TemporaryDirectory() as tmp:
            p=AutomationPage(Host(),Path(tmp))
            p.setAttribute(Qt.WA_DontShowOnScreen)
            try:
                p.resize(1730,943)
                p.show()
                app.processEvents()
                self.assertEqual([b.text() for b in p.tabs],["Quy trình","Soạn bài","Hashtag","Lịch chạy","Lịch sử"])
                from auto225 import Connections
                dialog=Connections(p)
                dialog.setAttribute(Qt.WA_DontShowOnScreen)
                dialog.show()
                for key,tab in dialog.tabs.items():
                    tab.click()
                    app.processEvents()
                    self.assertEqual(dialog.kind,key)
                    self.assertFalse(tab.icon().isNull(),key)
                dialog.close()
                p.edit(graph("Demo","video facebook"))
                p.tabs[1].click()
                app.processEvents()
                self.assertEqual(p.stack.currentIndex(),6)
                c=p.compose
                c.new(False)
                c.name.setText("Kiểm tra 225")
                c.insert_tags(1)
                c.apply()
                self.assertEqual(p.g["nodes"][2]["options"]["compose_post_id"],p.db["posts"][0]["id"])
                self.assertEqual(json.loads(p.path.read_text("utf8"))["posts"][0]["hashtags"],TAGS["tags"])
                p.tabs[4].click()
                path=Path(tmp)/"saved.mp4"
                path.write_bytes(b"retained")
                p.db["history"]=[dict(date="today",graph=p.g,status="ok",files=[str(path)]) for _ in range(2)]
                p.refresh()
                p.tables[3][1].selectRow(0)
                with patch("automation_page.ask",return_value=True):
                    p.delete_run.click()
                    self.assertEqual(len(p.db["history"]),1)
                    p.clear_runs.click()
                self.assertFalse(p.db["history"])
                self.assertTrue(path.exists())
            finally:
                p.shutdown()
                p.close()
                p.deleteLater()
                app.processEvents()


class Drama225(unittest.TestCase):
    def test_404_cover_and_expiry(self):
        with TemporaryDirectory() as tmp:
            def lookup(key):
                if key=="3":raise ValueError("DramaBox HTTP 404")
                if key=="4":raise ValueError("timeout")
                return dict(id=key,cover="http://example.com/poster")
            rows=hydrate(tmp,[dict(id=str(i)) for i in (1,2,3,4)],lookup)
            self.assertEqual([r["id"] for r in rows],["1","2","4"])
            self.assertEqual(rows[0]["cover"],"https://example.com/poster")
            self.assertNotIn("4",load(tmp))
            self.assertEqual(len(hydrate(tmp,[dict(id="1"),dict(id="3")],lambda _:self.fail())),1)
            with patch("drama225.time.time",return_value=datetime.now().timestamp()+1801):
                self.assertFalse(load(tmp))

