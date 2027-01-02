"""226 parity checks. All HTTP requests are confined to an ephemeral local fixture."""
import json
import os
import shutil
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QWidget, QMessageBox, QCheckBox
import ai_api
from ai_subtitle_proofread import ProofreadDialog
from proofread_api import providers, proofread, parse_reply, script_rows
from subtitle_dubbing import DubbingDialog
from redub_session import Session
from subtitle_tracks import write_cues, parse_srt
from test_redub222 import wav
from timeline_project import Clip, TimelineProject
from transfer_metrics import TransferSpeeds, progress_event, measure
from video_page import Episodes


class ProofTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.rows = [(0,1200,"Xin chào"),(1200,3200,"Hẹn gặp lại")]
        self.p = TimelineProject("TestDub222")
        self.text = self.p.add_track()
        self.text.name = "Phụ đề dịch"
        for a,b,t in self.rows:
            self.p.add_text(t,"Arial","#ffffff",b-a,self.text,a)
        audio = self.p.add_track()
        audio.name = "Lồng tiếng"
        wav(self.root/"voice.wav",b"\0\0"*96000)
        self.p.clips.append(Clip("audio",audio.id,str(self.root/"voice.wav"),"audio",4000,has_audio=True))
        host = self.host = QWidget()
        host.project = self.p
        host.audio_directory = lambda:self.root
        host.changed = host.snapshot = Mock()
        self.addCleanup(host.deleteLater)
        self.d = DubbingDialog(host,[self.text])
        self.addCleanup(self.d.scratch.cleanup)
        self.d.setAttribute(Qt.WA_DontShowOnScreen)
        self.d.show()
        self.app.processEvents()

    def test_missing_key(self):
        with patch("proofread_api.providers",return_value=[]), patch.object(QMessageBox,"information") as info:
            self.d.proof.click()
            self.assertIn("Cấu hình AI",info.call_args.args[-1])
        self.assertFalse(self.d.session.pending)

    def test_online_key_filter(self):
        vals = {"ai-online-order":"gemini-web,ollama,compatible,openai",
                "assistant-compatible-url":"http://localhost:9988/v1",
                "assistant-model-compatible":"demo","assistant-model-openai":"demo",
                "assistant-model-ollama":"llama","assistant-model-deepseek":"demo",
                "assistant-key-ollama":"demo","assistant-key-openai":"demo","assistant-key-compatible":"demo"}
        with patch.dict(os.environ,{v[1]:"" for v in ai_api.PROVIDERS.values() if v[1]}), \
             patch("ai_api.unprotect",side_effect=lambda x:x):
            found=providers(SimpleNamespace(read=lambda k:vals.get(k,"")))
        self.assertEqual([p.id for p in found],["compatible","openai"])

    def test_json_recovery(self):
        content = json.dumps(dict(reply="Xin chào",edits=[dict(id=0,text='Một } dấu "'),dict(id=1,text="cắt")]))
        r,edits,cut = parse_reply(content[:-5])
        self.assertEqual(r,"Xin chào")
        self.assertTrue(cut)
        self.assertEqual(edits,[dict(id=0,text='Một } dấu "')])
        self.assertEqual(parse_reply([dict(type="thinking",text="ignore"),
                                      dict(type="text",text=chr(96)*3+"json\n"+content+"\n"+chr(96)*3)])[0],r)
        with self.assertRaises(ValueError):
            parse_reply("broken")

    def test_followup_and_cancel_do_not_overwrite(self):
        p=SimpleNamespace(model="test",name="Test")
        dlg=ProofreadDialog(self.d,self.d.session,[p])
        dlg.proposed={1:("Hẹn gặp lại","Hẹn gặp lại nhé","Thân mật")}
        dlg.checked={1}
        entered, release, done = threading.Event(), threading.Event(), threading.Event()
        def pending(provider,rows,history,question,stop,progress):
            entered.set()
            release.wait(5)
            done.set()
            return "Xong",{0:("Xin chào bạn","Bổ sung")}
        with patch("ai_subtitle_proofread.proofread",side_effect=pending) as api:
            dlg.fill("Đổi xưng hô")
            dlg.send()
            self.assertTrue(entered.wait(5))
            self.assertEqual(api.call_args.args[1][1]["text"],"Hẹn gặp lại nhé")
            self.assertFalse(dlg.apply.isEnabled())
            self.assertFalse(dlg.prompt.isEnabled())
            dlg.send()
            self.assertTrue(dlg.prompt.isEnabled())
            release.set()
            self.assertTrue(done.wait(5))
            self.assertEqual(dlg.checked,{1})
            self.assertEqual(self.d.session.rows,self.rows)
            dlg.reject()

    def test_bound_and_ids(self):
        rows = [dict(id=i,text="cũ",t="00:00.00") for i in range(7)]
        def turn(*args):
            i = len(args[2])//2
            return "tra", [dict(id=i,text=str(i)),dict(id=True,text="x"),dict(id=-1,text="x"),
                           dict(id=99,text="x"),dict(id="6",text="x")],True
        with patch("proofread_api.ask",side_effect=turn) as api:
            reply, edits = proofread(None,rows,[],"sửa",lambda:False,Mock())
            self.assertEqual(api.call_count,3)
            self.assertEqual(edits.keys(),{0,1,2})
            self.assertIn("bị cắt",reply)

    def test_truncated_no_change_stops(self):
        rows = [dict(id=i, text="cũ") for i in range(3)]
        with patch("proofread_api.ask",return_value=("",[dict(id=0,text="cũ")],True)) as api:
            reply, edits = proofread(None,rows,[],"sửa",lambda:False,Mock())
        self.assertEqual(api.call_count,1)
        self.assertFalse(edits)
        self.assertIn("bị cắt",reply)

    def test_stop(self):
        with patch("proofread_api.ask") as api:
            self.assertIsNone(proofread(None,[],[],"stop",lambda:True,Mock()))
            api.assert_not_called()

    def test_http_chat_and_selection(self):
        requests = []
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args):
                pass
            def do_POST(self):
                data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                requests.append((self.path,data))
                if "response_format" in data:
                    self.send_error(422)
                    return
                first = len(requests)==2
                content = ('{"reply":"OK","edits":[{"id":0,"text":"Chào bạn","reason":"Lời chào"},{"id":1'
                           if first else '{"reply":"Xong","edits":[{"id":1,"text":"Hẹn gặp lại nhé!","reason":"Thân mật"}]}')
                body = json.dumps(dict(choices=[dict(finish_reason="length" if first else "stop",
                                                      message=dict(content=content))])).encode()
                self.send_response(200)
                self.send_header("Content-Length",str(len(body)))
                self.end_headers()
                self.wfile.write(body)
        server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
        self.addCleanup(server.server_close)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        self.addCleanup(server.shutdown)
        provider=SimpleNamespace(id="compatible",ready=True,web=False,local=False,key="demo",
                model="local-test",name="API tương thích OpenAI",url=f"http://127.0.0.1:{server.server_port}/v1")
        dlg=ProofreadDialog(self.d,self.d.session,[provider])
        dlg.setAttribute(Qt.WA_DontShowOnScreen)
        dlg.show()
        dlg.fill("Rà soát hai câu")
        dlg.send_btn.click()
        deadline=time.monotonic()+15
        while dlg.stop_event and time.monotonic()<deadline:
            self.app.processEvents()
            time.sleep(.01)
        self.assertEqual(dlg.checked,{0,1},dlg.status.text())
        self.assertEqual(len(requests),4)
        path,data=requests[0]
        self.assertEqual(path,"/v1/chat/completions")
        self.assertEqual(json.loads(data["messages"][0]["content"].split("SCRIPT (JSON):\n")[1]),
                         script_rows(self.d.session))
        self.assertIn("id > 0",requests[-1][1]["messages"][-1]["content"])
        dlg.scroll.findChildren(QCheckBox)[0].click()
        dlg.clear.click()
        self.assertFalse(dlg.apply.isEnabled())
        dlg.undo.click()
        self.assertEqual(dlg.checked,{1})
        dlg.apply.click()
        self.assertEqual(self.d.session.rows,self.rows)
        self.d.apply_proposals(dlg.chosen)
        self.assertEqual(self.d.session.rows, [self.rows[0],(1200,3200,"Hẹn gặp lại nhé!")])
        self.assertTrue(self.d.pulse.isActive())
        self.assertEqual(self.d.session.pending,{1})
        self.assertEqual(self.p.clips[1].text,"Hẹn gặp lại")
        self.d.commit()
        s = Session(self.host,self.text)
        self.assertEqual(s.reasons,{1:"Thân mật"})
        self.assertEqual(s.pending,{1})
        self.d.commit({1},self.root/"voice.wav")
        self.d.redubbed.click()
        self.assertEqual(self.d.filtered,[1])
        self.assertFalse(self.d.session.pending)
        self.assertFalse(self.d.session.reasons)
        s = Session(self.host,self.text)
        self.assertEqual(s.redubbed,{1})
        s.commit(restore=0)
        self.assertFalse(s.redubbed)
        self.assertEqual(s.rows,self.rows)

    def test_fast_edit_ai_save(self):
        for name in ("aligned.srt","spoken.srt"):
            write_cues(self.root/name,self.rows)
        item=dict(options=dict(mode="voiceover",translate=False),source="sample.mp4",
                  artifact=dict(key="sample",directory=str(self.root),done=["generated"]))
        self.host.record=lambda:item
        self.host.busy=False
        self.host.seek=Mock(value=lambda:0)
        self.host.index=0
        self.host.strip=Mock()
        self.host.mark=self.host.remember=self.host.persist=self.host.summary=self.host.label=Mock()
        dlg=DubbingDialog(self.host,[None])
        self.addCleanup(dlg.scratch.cleanup)
        dlg.apply_proposals({0:("Xin chào","Chào bạn","Sửa lời chào")})
        dlg.session.commit()
        dest=Path(item["artifact"]["directory"])
        self.assertNotEqual(dest,self.root)
        self.addCleanup(shutil.rmtree,dest)
        self.assertEqual(parse_srt(dest/"spoken.srt")[0],(0,1200,"Chào bạn"))
        self.assertEqual(parse_srt(self.root/"spoken.srt"),self.rows)
        self.assertEqual(Session(self.host).reasons,{0:"Sửa lời chào"})

    def test_real_picker_rules(self):
        eps=[dict(number=i,title=str(i),address=str(i)) for i in range(1,100)]
        for source in ("DramaBox","Hongguo"):
            series=dict(title="Thử",source=source)
            e=Episodes(series,eps,self.host)
            self.assertEqual(e.selected_numbers(),list(range(1,51)))
            e.range.setText("2–3, 51")
            e.range.returnPressed.emit()
            self.assertIn("chưa được tải",e.count.text())
            self.assertEqual(e.selected_numbers(),list(range(1,51)))
            e.more.click()
            self.assertEqual(e.selected_numbers(),list(range(1,100)))
            self.assertIn("+49 tập mới",e.count.text())
            e.range.returnPressed.emit()
            self.assertEqual(e.selected_numbers(),[2,3,51])
            e.table.cellClicked.emit(2,1)
            self.assertEqual(e.selected_numbers(),[2,51])
            e.reject()
            quick=Episodes(series,eps,self.host,True)
            quick.more.click()
            self.assertEqual(quick.selected_numbers(),[1,2,3,5])
            quick.reject()
            saved=Episodes(dict(series,numbers=[3,99]),eps,self.host)
            self.assertEqual(saved.selected_numbers(),[3,99])
            saved.check_all(False)
            saved.more.click()
            self.assertEqual(saved.selected_numbers(),[])
            saved.reject()
            extra=Episodes(dict(series,existing=["1"]),eps,self.host)
            extra.more.click()
            self.assertEqual(extra.selected_numbers(),[])
            extra.reject()

    def test_paged_episode_selection_and_animation(self):
        eps = [dict(number=n,title=f"Tập {n}",address=str(n)) for n in range(1,196)]
        e = Episodes(dict(title="Bộ thử", source="Hongguo",numbers=[1,99,195]),eps,self.host)
        self.addCleanup(e.deleteLater)
        e.setAttribute(Qt.WA_DontShowOnScreen)
        e.show()
        self.assertEqual(e.table.rowCount(),50)
        self.assertEqual(e.table.rowHeight(0),36)
        self.assertEqual(e.scroll_new.duration(),360)
        self.assertEqual(e.flash.duration(),1500)
        self.assertEqual(e.new_note.interval(),2600)
        for size in (100,150,195):
            e.more.click()
            self.assertEqual(e.table.rowCount(),size)
            self.assertEqual(e.selected_numbers(),[1,99,195])
        self.assertEqual(e.table.item(194,0).data(Qt.UserRole),195)
        e.reject()

    def test_more_episodes(self):
        e = Episodes(dict(title="Bộ thử",source="Hongguo"),
            [dict(number=i,title=str(i),address=str(i)) for i in range(1,108)],self.host)
        e.setAttribute(Qt.WA_DontShowOnScreen)
        e.show()
        e.check_all(True)
        e.more.click()
        self.assertEqual(e.flash_rows,list(range(50,100)))
        self.assertEqual(e.selected_numbers(),list(range(1,101)))
        e.more.click()
        self.assertEqual(e.flash_rows,list(range(100,107)))
        self.assertTrue(e.more.isVisible())
        self.assertIn("+7 tập mới",e.count.text())
        self.assertIsNone(e.table.item(51,0).data(Qt.BackgroundRole))
        with patch.object(QMessageBox,"information") as info:
            e.more.click()
            self.assertIn("107/107",info.call_args.args[-1])
        e.reject()


    def test_hongguo_web_episode_bounds(self):
        import video_sources as src
        sid="123456789"
        player=src.H+"/player/"+sid
        html="""<script>{"accessible_episode_cnt":2,"vid_list":["111","222","333"]}</script>
            <a href="/player/123456789">播放正片</a>
            <a href="/player/123456789">第1集</a>
            <a href="/player/123456789/222">第2集</a>
            <a href="/player/123456789/333">第3集</a>
            <a href="/player/123456789/v1_code">第4集</a>
            <a href="https://elsewhere.invalid/player/123456789/222">第2集</a>"""
        with patch.object(src.requests,"get") as http:
            http.return_value.content=html.encode()
            rows=src.hongguo_web_episodes(sid)
            self.assertEqual([(r["number"],r["address"]) for r in rows],[(1,player),(2,player+"/222")])
            with self.assertRaises(ValueError):
                src.hongguo_public_mp4("https://elsewhere.invalid/player/"+sid)
            self.assertEqual(http.call_count,1)
            http.return_value.content=b'<meta property="og:video" content="https://elsewhere.invalid/a.mp4">'
            with self.assertRaises(ValueError):
                src.hongguo_public_mp4(player)
            http.return_value.content=b'<video src="/sample.mp4?a=1&amp;b=2"></video>'
            self.assertEqual(src.hongguo_public_mp4(player),src.H+"/sample.mp4?a=1&b=2")

    def test_hongguo_web_separate_queue(self):
        import video_worker as worker
        sid="123456789"
        req=dict(source="Hongguo",id=sid,title="Test",address="https://hongguoduanju.com/detail?series_id="+sid)
        with patch.object(worker,"state_folder",return_value=self.root):
            def query(action,**kwargs):
                return worker.Worker(self.root,self.root/"reply").request(dict(action=action,**kwargs))
            def switch(value):
                query("download-settings-save",quality="best",parallel=3,scanLimit=100,
                      translateTitles=True,hongguoWeb=value)
            self.assertFalse(query("download-settings")["hongguoWeb"])
            query("queue-add",numbers=[3],**req)
            switch(True)
            self.assertFalse(query("queue")["series"])
            query("queue-add",numbers=[1],**req)
            with patch("video_sources.hongguo_web_episodes",return_value=[
                    dict(number=1,address="https://hongguoduanju.com/player/"+sid)]):
                self.assertEqual(len(query("episodes",**req)["episodes"]),1)
                self.assertFalse(list((self.root/"catalog-v1").glob("count-*.json")))
                query("queue-plan")
            jobs=query("queue")["jobs"]
            self.assertEqual(len(jobs),1)
            self.assertIn("Bản web",jobs[0]["path"])
            switch(False)
            self.assertFalse(query("queue")["jobs"])
            self.assertEqual(query("queue")["series"][0]["numbers"],[3])
            query("queue-clear")
            switch(True)
            self.assertEqual(query("queue")["jobs"],jobs)
            with self.assertRaises(ValueError):
                switch("0")

    def test_queue_pending_and_rounding(self):
        from video_page import QueueDialog
        queue=QueueDialog(self.host)
        self.addCleanup(queue.deleteLater)
        jobs=[dict(url=str(i),status="Đang chờ",groupKey="show",path=f"Tập {i}.mp4",
                   source="DramaBox") for i in range(3)]
        queue.set_items(dict(jobs=jobs))
        row=queue.progress_rows["2"]
        queue.update_progress(progress_event("2","start"))
        self.assertEqual(row.percent.text(),"—")
        self.assertEqual(row.bar.maximum(),0)
        self.assertIn("Tập 2 · Đang xử lý video",row.activity.text())
        for i in ("0","1"):
            queue.update_progress(progress_event(i,"Hoàn tất"))
        queue.update_progress(progress_event("2","99%"))
        self.assertEqual(row.percent.text(),"99%")
        self.assertIn("2 / 3",row.info.text())
        queue.update_progress(progress_event("2","Hoàn tất"))
        self.assertTrue(row.activity.isHidden())
        self.assertEqual(row.state.text(),"Hoàn tất")
        self.assertEqual(row.bar.value(),100)

    def test_queue_failed_card(self):
        from video_page import QueueDialog
        queue=QueueDialog(self.host)
        self.addCleanup(queue.deleteLater)
        queue.set_items(dict(jobs=[dict(url="1",path="Tập 1.mp4",source="Hongguo",groupKey="Hongguo:12345678",
                                       status="Lỗi",error="Thư mục lưu quá dài")]))
        row=queue.progress_rows["1"]
        self.assertEqual(row.state.text(),"Có tập lỗi")
        self.assertEqual(row.info.text(),"0 / 1 tập, video hoàn tất · 1 lỗi, có thể tải lại")
        self.assertEqual(row.percent.text(),"0%")
        self.assertEqual(row.rate.text(),"Tốc độ —")

    def test_queue_throttle_and_recent(self):
        from video_page import QueueDialog
        queue=QueueDialog(self.host)
        queue.set_items(dict(jobs=[dict(url="part",status="Đang tải",groupKey="show",
                                        path="test.mp4",source="DramaBox")]))
        row=queue.progress_rows["part"]
        with patch("time.monotonic") as clock:
            clock.return_value=2
            queue.update_progress(progress_event("part","drama 10 100 NA 8192 8"))
            self.assertEqual(row.bar.value(),10)
            self.assertIn("8.0 KB/s",row.rate.text())
            clock.return_value=2.01
            queue.update_progress(progress_event("part","drama 40 100 NA 8192 5"))
            self.assertEqual(queue.live_progress["part"][0],40)
            self.assertEqual(row.bar.value(),10)
            clock.return_value=2.26
            queue.flush_progress()
            self.assertEqual(row.bar.value(),40)
            clock.return_value=8.8
            queue.paint_progress(row)
            self.assertIn("8.0 KB/s",row.rate.text())
            clock.return_value=10.1
            queue.paint_progress(row)
            self.assertIn("—",row.rate.text())
            queue.update_progress(progress_event("part","Hoàn tất"))
            self.assertEqual(row.bar.value(),100)
        queue.deleteLater()


class TransferTests(TestCase):
    def test_claude_token_fallback(self):
        import io
        from proofread_api import ask
        provider=SimpleNamespace(id="claude",ready=True,web=False,local=False,
            url="https://example.invalid",model="test",key="demo")
        sizes=[]
        def answer(url,headers,body,timeout):
            sizes.append(body["max_tokens"])
            if len(sizes)==1:
                raise ValueError("HTTP 400 invalid max_tokens")
            response = io.BytesIO(json.dumps(dict(stop_reason="end_turn",content=[
                dict(type="text",text=json.dumps(dict(reply="OK",edits=[])))])).encode())
            response.headers={}
            return response
        with patch("ai_api.request",side_effect=answer):
            self.assertEqual(ask(provider,"system",[],"Sửa",lambda:False),("OK",[],False))
            self.assertEqual(sizes,[16384,8192])

    def test_rate_window(self):
        tracker=TransferSpeeds()
        with patch("transfer_metrics.time.monotonic") as clock:
            clock.return_value=0
            tracker.update("a","downloading",dict(downloaded_bytes=0))
            clock.return_value=1
            tracker.update("a","downloading",dict(downloaded_bytes=256))
            tracker.update("b","downloading",dict(speed=128))
            self.assertEqual(tracker.rate("a"),256)
            self.assertEqual(tracker.recent_rate(),384)
            clock.return_value=7
            self.assertEqual(tracker.rate("a"),0)
            self.assertEqual(tracker.recent_rate(),384)
            clock.return_value=9
            self.assertEqual(tracker.recent_rate(),0)
            tracker.clear()
            self.assertFalse(tracker.points)

    def test_dramabox(self):
        tracker=TransferSpeeds()
        event=progress_event("a","drama 300 NA 600 1536.5 4")
        self.assertEqual(event["eta"],4)
        self.assertEqual(event["total_bytes"],600)
        self.assertEqual(measure(event,tracker),("Đang tải",50,1536.5,300))
        self.assertEqual(measure(progress_event("a","drama 600 600 0 1 NA"),tracker)[1],98)
        self.assertEqual(measure(progress_event("a","Hoàn tất"),tracker)[2],0)
        self.assertEqual(measure(progress_event("b","45 40000 3000"),tracker)[2],3000)
        self.assertEqual(measure(progress_event("b","35% 2.50MiB/s"),tracker)[2],2621440)
