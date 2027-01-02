import base64,json,unittest
from PySide6.QtWidgets import QApplication,QWidget,QListWidget
from PySide6.QtGui import QIcon
from PySide6.QtCore import Qt,QEvent
from general_settings import Settings

class Tests(unittest.TestCase):
    def setUp(self):
        self.app=QApplication.instance() or QApplication([])
        self.shell=QWidget()
        self.addCleanup(self.app.sendPostedEvents,self.shell,QEvent.Type.DeferredDelete)
        self.addCleanup(self.shell.deleteLater)
        self.shell.icon=lambda *_:QIcon()
        self.sent=[]
        self.d=Settings(self.shell,dict(settings={"comic-font-size":"18","comic-ai-mode":"local"},
            providers=[dict(id=k,name=k,local=k in ("lmstudio","ollama"),web=k.endswith("-web"),secret=k,model=k+"-model",endpoint="",editable=k=="lmstudio",required=False,hasKey=False) for k in ("gemini-web","chatgpt-web","gemini","openai","claude","deepseek","lmstudio","ollama")],
            videoFolder="v",mangaFolder="m"),self.sent.append)
        self.d.resize(1180,860)
        self.d.show()
        self.app.processEvents()

    def test_dub_tabs(self):
        d=self.d
        d.nav.setCurrentRow(1)
        v=d.dubbing
        for b in [*v.primary,v.primary[1],*v.secondary]:
            b.click()
            self.app.processEvents()
            self.assertEqual(d.dub_area.horizontalScrollBar().maximum(),0)
            self.assertFalse(d.diff())
        self.assertEqual([d.fields["voiceover-"+key][2]() for key in ("web-batch-size","api-batch-size")],["20","50"])
        v.spins[0].setValue(120)
        v.spins[1].setValue(0)
        v.mode.setCurrentIndex(1)
        self.assertEqual(d.diff(),{"voiceover-speed":"120","voiceover-gap-ms":"0","voiceover-translation":"local"})
        d.reset()
        self.assertFalse(d.diff())

    def test_voice_panels(self):
        d=self.d
        d.nav.setCurrentRow(1)
        v=d.dubbing
        v.secondary[1].click()
        tiles=v.pickers[False][1]
        self.app.processEvents()
        self.assertEqual(tiles["google"].x(),tiles["capcut"].x())
        self.assertGreater(tiles["google"].y(),tiles["edge"].y())
        self.assertTrue(v.cap_box.isVisible())
        self.assertFalse(v.more.isVisible())
        tiles["edge"].click()
        self.assertTrue(v.more.isVisible())
        self.assertTrue(v.pending_tags[0].isVisible())
        self.assertFalse(v.cap_box.isVisible())
        self.assertEqual(v.pickers[False][-1].currentText(),"Hoài My · vi-VN")
        v.primary[0].click()
        self.assertFalse(v.pickers[True][2].isChecked())
        v.clone.click()
        self.assertTrue(v.pickers[True][2].isChecked())
        v.clone.click()
        self.assertEqual(v.data["engine"],"edge")
        d.reset()
        self.assertFalse(d.diff())

    def test_story_preferences(self):
        d=self.d
        d.nav.setCurrentRow(2)
        self.app.processEvents()
        local=d.comic_pickers["local"]
        online=d.comic_pickers["online"]
        self.assertTrue(local.isVisible())
        self.assertFalse(online.isVisible())
        self.assertFalse(local.model().item(local.findData("ollama")).isEnabled())
        self.assertIn("Chưa cấu hình",local.itemText(local.findData("ollama")))
        d.fields["comic-ai-mode"][3]("online")
        self.assertTrue(online.isVisible())
        self.assertTrue(online.model().item(online.findData("google")).isEnabled())
        self.assertFalse(online.model().item(online.findData("gemini")).isEnabled())
        online.setCurrentIndex(online.findData("google"))
        d.fields["comic-context-notes"][3]("x"*4001)
        d.submit()
        self.assertIn("4.000",d.msg.text())
        d.fields["comic-context-notes"][3]("Sun => Mặt Trời")
        d.fields["comic-detection-size"][3]("9999")
        d.fields["comic-inpainting-size"][3]("10")
        self.assertEqual(d.diff()["comic-detection-size"],"2560")
        self.assertEqual(d.diff()["comic-inpainting-size"],"512")
        self.assertEqual(d.diff()["comic-online-source"],"google")
        self.assertTrue(all(k.startswith("comic-") for k in d.diff()))
        d.reset()
        self.assertEqual(online.currentData(),"shared-ai")
        self.assertEqual(d.fields["comic-inpainting-size"][2](),"1024")
        self.assertEqual(d.fields["comic-detection-size"][2](),"1536")

    def test_story_save_reopen(self):
        d=self.d
        d.nav.setCurrentRow(2)
        for k,v in {"comic-local-source":"m2m100","comic-reading-order":"ltr",
                    "comic-font-size":"21","comic-detection-size":"1280",
                    "comic-inpainting-size":"768","comic-context-notes":"John => Minh"}.items():
            d.fields[k][3](v)
        d.submit()
        self.assertTrue(d.pending)
        values=json.loads(base64.b64decode(self.sent[-1].split()[1]))
        self.assertEqual(values,d.diff())
        d.finish()
        self.assertFalse(d.diff())
        state=dict(d.state,settings=d.values|values)
        reopened=Settings(self.shell,state,self.sent.append,2)
        for k,v in values.items():self.assertEqual(reopened.fields[k][2](),v)
        self.assertFalse(reopened.diff())
        from PySide6.QtWidgets import QPushButton
        next(b for b in reopened.findChildren(QPushButton) if b.text()=="Mở tài nguyên dịch truyện").click()
        self.assertEqual(self.sent[-1],"settings-comic-resources")
        reopened.deleteLater()

    def test_resource_dialog_keeps_draft(self):
        from resource_center import ResourceCenter
        from PySide6.QtWidgets import QPushButton,QCheckBox,QMessageBox
        from unittest.mock import patch
        d=self.d
        d.nav.setCurrentRow(2)
        d.fields["comic-context-notes"][3]("bản nháp")
        before=d.diff()
        next(b for b in d.findChildren(QPushButton) if b.text()=="Mở tài nguyên dịch truyện").click()
        self.assertTrue(d.isVisible())
        c=ResourceCenter(d,self.shell,self.sent.append,1)
        c.open()
        c.request("list")
        self.assertEqual(self.sent[-1],"resources list")
        c.update_catalog(dict(root="models",entries=[dict(id="1-0",maximum=1234,title="OCR",note="OCR",
            size=0,path="",source="",ready=False,managed=False,status="Chưa tải")]))
        self.app.processEvents()
        self.assertTrue(d.isVisible() and c.isVisible())
        self.assertEqual(c.parent(),d)
        self.assertFalse(c.batch.isEnabled())
        c.findChild(QCheckBox).click()
        self.assertTrue(c.batch.isEnabled())
        with patch.object(QMessageBox,"question",return_value=QMessageBox.Yes):c.batch.click()
        self.assertEqual(self.sent[-1],"resources install 1-0")
        c.reject()
        self.assertEqual(self.sent[-1],"resources cancel")
        c.update_catalog(dict(root="models",message="Đã dừng",entries=[]))
        c.reject()
        self.assertTrue(d.isVisible())
        self.assertEqual(d.diff(),before)
        self.assertEqual(d.nav.currentRow(),2)

    def test_profile_dialog(self):
        from review_settings import ReviewProfiles
        from PySide6.QtCore import QTimer
        d=self.d
        d.nav.setCurrentRow(3)
        r=d.review
        self.assertEqual([r.style.itemData(i) for i in range(r.style.count())],
                         ["chinese_movie_story","street_food_south_asia","visual_scenes"])
        self.assertEqual(r.tone.count(),1)
        self.assertEqual(r.tone.currentData(),"")
        self.assertEqual(r.tone.accessibleName(),"Phong cách viết review")
        def save():
            w=self.app.activeModalWidget()
            w.name.setText("Thử")
            w.notes.setPlainText("Lời dẫn")
            w.genre.setCurrentIndex(w.genre.findData("visual_scenes"))
            w.save.click()
        QTimer.singleShot(0,save)
        r.profiles(True)
        self.assertEqual(r.notes.toPlainText(),"Lời dẫn")
        self.assertEqual(r.style.currentData(),"visual_scenes")
        data=json.loads(d.diff()["review-context-profiles"])
        self.assertEqual(data["Thử"]["tone"],r.tone.currentData())
        a=ReviewProfiles(r,False)
        self.assertEqual(a.choices.currentRow(),0)
        a.create()
        self.assertFalse(a.delete.isEnabled())
        self.assertFalse(a.save.isEnabled())
        self.assertEqual(a.body(),"Lời dẫn")
        a.choices.setCurrentRow(0)
        a.remove()
        self.assertEqual(json.loads(a.serialized()),{})
        a.reject()
        self.assertEqual(json.loads(d.diff()["review-context-profiles"]),data)
        def use():
            w=self.app.activeModalWidget()
            w.choices.setCurrentRow(2)
            w.use.click()
        QTimer.singleShot(0,use)
        r.profiles(False)
        self.assertEqual(r.style.currentData(),"street_food_south_asia")
        self.assertEqual(json.loads(d.diff()["review-context-profiles"]),data)

    def test_mcp_sources(self):
        d=self.d
        d.nav.setCurrentRow(7)
        picker=d.mcp_source
        self.assertEqual(picker.count(),6)
        self.assertEqual(picker.currentIndex(),-1)
        self.assertTrue(all(not picker.model().item(i).isEnabled() for i in range(picker.count())))
        self.assertFalse(d.diff())
        d.mcp_power.click()
        d.mcp_auto.click()
        self.assertEqual(d.diff(),{"assistant-enabled":"1","assistant-auto":"0"})
        p=d.providers["lmstudio"]
        d.drafts[p["model"]]="Qwen"
        d.drafts["assistant-lmstudio-url"]="http://127.0.0.1:18763/v1"
        p["ready"]=True
        d.refresh_mcp()
        self.assertEqual(picker.currentData(),"lmstudio")
        self.assertEqual(d.mcp_model.text(),"Qwen")
        self.assertEqual(d.diff()["assistant-source"],"lmstudio")
        d.mcp_config.click()
        self.assertEqual(d.nav.currentRow(),0)
        self.assertTrue(d.mode_buttons[1].isChecked())

    def test_download_page(self):
        d=self.d
        d.nav.setCurrentRow(6)
        self.assertEqual(d.download_quality.count(),8)
        self.assertEqual(d.download_quality.itemText(3),"Full HD · 1080p")
        self.assertFalse(d.diff())
        d.download_quality.setCurrentIndex(3)
        d.download_cache.stepUp()
        d.download_folders["video-download"].setText("  D:/Downloads  ")
        d.download_folders["manga-download"].setText("D:/Comics")
        d.download_folders["video-export-folder"].setText("D:/Export")
        expected={"download-quality":"1080","catalog-cache-mb":"250",
                  "video-download":"D:/Downloads","manga-download":"D:/Comics","video-export-folder":"D:/Export"}
        self.assertEqual(d.diff(),expected)
        d.submit()
        self.assertEqual(json.loads(base64.b64decode(self.sent[-1].split()[1])),expected)
        d.finish()
        self.assertFalse(d.diff())
        d.download_cache.setValue(9999)
        self.assertEqual(d.download_cache.value(),4096)
        d.download_cache.setValue(0)
        self.assertEqual(d.download_cache.value(),1)
        d.reset()
        self.assertEqual(d.download_cache.value(),200)
        self.assertEqual(d.download_quality.currentData(),"best")
        self.assertEqual(d.download_folders["video-export-folder"].text(),"")

    def test_resource_preview(self):
        from resource_center import ResourceCenter
        from PySide6.QtWidgets import QPushButton,QCheckBox
        icons=[]
        self.shell.icon=lambda name:icons.append(name) or QIcon()
        d=self.d
        d.nav.setCurrentRow(6)
        d.download_cache.setValue(300)
        r=ResourceCenter(d,self.shell,self.sent.append)
        r.open()
        r.request("list")
        self.assertTrue(r.scroll.widget().findChildren(QPushButton))
        entries=[dict(id=str(i)+"-0",title=str(i),note="model",ready=False,
                      size=0,maximum=0,managed=False,path=".",source="",status="") for i in range(7)]
        r.update_catalog(dict(root=".",checking=True,entries=entries))
        self.assertTrue(r.scroll.isEnabled())
        self.assertFalse(r.batch.isEnabled())
        for icon in ("mic","film","audio","sidebar/comic-translation","review","open","download"):
            self.assertIn(icon,icons)
        entries[2].update(maximum=10)
        entries[3].update(ready=True)
        r.update_catalog(dict(root=".",entries=entries))
        r.scroll.widget().findChild(QCheckBox).click()
        self.assertTrue(r.batch.isEnabled())
        self.assertIn("Đã chọn 1",r.message.text())
        r.reject()
        self.assertTrue(d.isVisible())
        self.assertEqual(d.diff(),{"catalog-cache-mb":"300"})

    def test_subtitle_readiness(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        d=self.d
        with TemporaryDirectory() as root:
            d.state["whisperRoot"]=root
            d.nav.setCurrentRow(5)
            self.assertEqual(d.whisper.currentIndex(),-1)
            folder=Path(root)/"whisper-base"
            folder.mkdir()
            for f in ["tokenizer.json","config.json","model.bin"]:
                (folder/f).write_bytes(b"x")
            d.check_whisper()
            self.assertFalse(d.whisper.model().item(1).isEnabled())
            (folder/"vocabulary.txt").write_bytes(b"x")
            d.check_whisper()
            self.assertTrue(d.whisper.model().item(1).isEnabled())
            self.assertFalse(d.diff())
            d.whisper.setCurrentIndex(1)
            d.subtitle_language.setCurrentIndex(1)
            d.subtitle_mode.setCurrentIndex(1)
            d.width_slider.setValue(85)
            self.assertEqual(d.diff(),{"stt-model":"base","stt-language":"vi","subtitle-ai-mode":"local","stt-line-width":"80"})
            d.reset()
            self.assertFalse(d.diff())
            self.assertEqual(d.width_slider.value(),54)
            self.assertEqual(d.whisper.currentIndex(),-1)

    def test_review_presets_roundtrip(self):
        d=self.d
        d.nav.setCurrentRow(3)
        r=d.review
        for b in [*r.primary,r.primary[1],*r.secondary]:
            b.click()
            self.app.processEvents()
            self.assertEqual(d.review_area.horizontalScrollBar().maximum(),0)
        self.assertFalse(d.diff())
        self.assertEqual([v.value() for v in r.timing],[100,0,0,100])
        r.mode.setCurrentIndex(1)
        r.writer.setCurrentIndex(r.writer.findData("extract"))
        r.activate(False,"edge")
        r.timing[2].setValue(300)
        r.timing[0].setValue(111)
        r.timing[3].setValue(75)
        r.notes.setPlainText("Ngữ cảnh thử")
        d.submit()
        self.assertTrue(d.pending,d.msg.text())
        values=json.loads(base64.b64decode(self.sent[-1].split()[1]))
        self.assertTrue(all(k.startswith("review-") for k in values))
        self.assertEqual(values["review-voice-engine"],"edge")
        self.assertIn("Neural",values["review-voice-id"])
        self.assertEqual(values["review-rate"],"111")
        d.finish()
        reopened=Settings(self.shell,dict(d.state,settings=d.values|values),self.sent.append,3)
        self.assertFalse(reopened.diff())
        self.assertEqual(reopened.review.data["engine"],"edge")
        self.assertEqual(reopened.review.writer.currentData(),"extract")
        self.assertEqual(reopened.review.notes.toPlainText(),"Ngữ cảnh thử")
        self.assertEqual([v.value() for v in reopened.review.timing],[111,0,300,75])
        reopened.reset()
        self.assertEqual([v.value() for v in reopened.review.timing],[100,0,0,100])
        reopened.deleteLater()

    def test_shared_clone(self):
        from pathlib import Path
        from unittest.mock import patch
        from tempfile import TemporaryDirectory
        import wave, voice_profiles as lib
        with TemporaryDirectory() as tmp, patch.object(lib,"ROOT",Path(tmp).resolve()):
            ref=lib.ROOT/"sample"/"reference.wav"
            ref.parent.mkdir()
            def sample(seconds):
                with wave.open(str(ref),"wb") as w:
                    w.setparams((1,2,24000,0,"NONE",""))
                    w.writeframes(bytes(48000*seconds))
            sample(2)
            with self.assertRaises(ValueError):lib.write_profile(ref,"Test",ref)
            self.assertFalse(lib.profiles())
            sample(3)
            lib.write_profile(ref,"Test",ref)
            lib.write_profile(ref,"  Giọng   thử  ")
            self.assertEqual(lib.profiles()[0][:3],(ref,"Giọng thử",3.0))
            self.d.nav.setCurrentRow(1)
            v=self.d.dubbing
            v.primary[0].click()
            v.clone.click()
            v.load_profiles(str(ref))
            self.assertEqual(self.d.diff()["voiceover-reference"],str(ref))
            self.d.reset()
            self.assertFalse(self.d.diff())
            for page,key in [(3,"review-reference"),(4,"tts-clone-profile")]:
                self.d.nav.setCurrentRow(page)
                self.d.fields[key][3](str(ref))
                self.assertEqual(self.d.diff()[key],str(ref))
                self.d.reset()
                self.assertFalse(self.d.diff())

    def test_speech_settings(self):
        d=self.d
        d.nav.setCurrentRow(4)
        v=d.tts
        for tab in v.buttons:
            tab.click()
            self.app.processEvents()
            self.assertEqual(d.tts_area.horizontalScrollBar().maximum(),0)
            self.assertFalse(d.diff())
        v.select(1)
        self.assertEqual(v.panels[False][-1].count(),21)
        v.panels[False][-1].setCurrentIndex(3)
        v.choose(False)
        chosen=v.panels[False][-1].currentData()
        v.activate(False,"edge")
        self.assertTrue(v.more.isVisible())
        v.activate(False,"google")
        self.assertEqual(v.panels[False][-1].currentData(),"google:vi")
        v.activate(False,"capcut")
        self.assertEqual(v.panels[False][-1].currentData(),chosen)
        v.select(0)
        v.activate(True,"chatterbox")
        self.assertTrue(v.chatter.isEnabled())
        v.clone.click()
        self.assertTrue(v.validate())
        self.assertTrue(v.manage.isVisible())
        v.activate(True,"vieneu")
        self.assertFalse(v.clone.isChecked())
        v.speed.setValue(130)
        d.submit()
        self.assertTrue(d.pending,d.msg.text())
        saved=json.loads(base64.b64decode(self.sent[-1].split()[1]))
        self.assertEqual(saved["tts-speed"],"130")
        self.assertEqual(saved["tts-engine"],"local")
        self.assertEqual(saved["tts-voice-capcut-web"],chosen)
        self.assertTrue(all(k.startswith("tts-") for k in saved))
        reopened=Settings(self.shell,dict(d.state,settings=d.values|saved),self.sent.append,4)
        self.assertEqual(reopened.tts.tab,0)
        self.assertEqual(reopened.tts.speed.value(),130)
        reopened.reset()
        self.assertEqual(reopened.tts.speed.value(),100)
        self.assertFalse(reopened.tts.local())
        reopened.deleteLater()

    def test_speech_catalog(self):
        d=self.d
        d.nav.setCurrentRow(4)
        v=d.tts
        v.private.click()
        v.url.setText("http://127.0.0.1:8000")
        self.assertTrue(v.validate())
        v.catalog_loaded("capcut",v.url.text(),[dict(id="test-id",name="Test",language="vi")])
        self.assertFalse(v.validate())
        self.assertEqual(v.panels[False][-1].currentData(),"test-id")
        v.url.setText("http://127.0.0.1:8001")
        self.assertTrue(v.validate())
        v.private.click()
        self.assertEqual(v.panels[False][-1].count(),21)

    def test_custom_catalog(self):
        from http.server import BaseHTTPRequestHandler,HTTPServer
        from threading import Thread
        from PySide6.QtCore import QTimer,QEventLoop
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200 if self.path=="/v2/speakers" else 404)
                self.end_headers()
                self.wfile.write(b'[{"name":"Test A","id":"demo","language":"vi"}]')
            def log_message(self,*args):pass
        d=self.d
        d.nav.setCurrentRow(1)
        v=d.dubbing
        v.secondary[1].click()
        v.private.click()
        with HTTPServer(("127.0.0.1",0),Handler) as server:
            Thread(target=server.handle_request,daemon=True).start()
            v.url.setText("http://127.0.0.1:"+str(server.server_port))
            v.fetch.click()
            loop=QEventLoop()
            v.worker.finished.connect(loop.quit)
            deadline=QTimer(loop)
            deadline.setSingleShot(True)
            deadline.timeout.connect(loop.quit)
            deadline.start(12000)
            loop.exec()
            deadline.stop()
        self.assertEqual(v.pickers[False][-1].currentData(),"demo",d.msg.text())
        d.submit()
        payload=json.loads(base64.b64decode(self.sent[-1].split()[1]))
        self.assertEqual(payload["voiceover-capcut-catalog-url"],v.url.text())
        self.assertEqual(payload["voiceover-online-voice-capcut"],"demo")
        self.assertEqual(json.loads(payload["voiceover-online-records-capcut"])[0]["id"],"demo")
        d.finish()
        self.assertFalse(d.pending_badge.isVisible())

    def test_dub_voices(self):
        d=self.d
        d.nav.setCurrentRow(1)
        v=d.dubbing
        v.cast.click()
        self.assertEqual([w.currentData() for w in v.roles],["BV075_streaming","BV074_streaming"])
        v.save_roles()
        v.activate(True,"piper")
        self.assertEqual(v.data["local-voice"],"vi_VN-vais1000-medium")
        self.assertFalse(v.roles[0].isEnabled())
        v.activate(False,"edge")
        v.save_roles()
        d.submit()
        data=json.loads(base64.b64decode(self.sent[-1].split()[1]))
        self.assertEqual(set(json.loads(data["voiceover-cast-presets"])),{"capcut/vi","edge/vi"})
        self.assertEqual(data["voiceover-engine"],"edge")
        self.assertNotIn("voiceover-translation",data)
        d.finish()
        self.assertFalse(d.diff())

    def test_open_guest(self):
        from PySide6.QtWidgets import QPushButton
        from PySide6.QtCore import QTimer
        found=[]
        def inspect():
            dlg=self.app.activeModalWidget()
            if not dlg:return
            for b in dlg.findChildren(QPushButton):
                if b.text()=="Mở phiên khách" and b.isVisible():
                    found.append(b.text())
                    b.click()
            dlg.reject()
        QTimer.singleShot(80,inspect)
        self.d.profiles("chatgpt-web")
        self.assertEqual(found,["Mở phiên khách"])
        self.assertEqual(self.sent[-1],"settings-web chatgpt-web guest open")
        self.assertFalse(self.d.diff())

    def test_session_status(self):
        self.assertIn("settings-web gemini-web 1 check",self.sent)
        for state in ("ready","quota","guest","unknown"):
            self.d.session_status("gemini-web",1,state)
            self.assertFalse(self.d.diff())
        self.d.inspect_session("chatgpt-web","1",True)
        self.assertEqual(self.sent[-1],"settings-web chatgpt-web 1 login")

    def test_navigation(self):
        d=self.d
        for i in range(8):
            d.nav.setCurrentRow(i)
            self.app.processEvents()
            self.assertEqual(i,d.stack.currentIndex())
            self.assertEqual(0,d.stack.currentWidget().layout().itemAt(d.stack.currentWidget().layout().count()-1).widget().horizontalScrollBar().maximum())
        self.assertFalse(d.diff())
        self.assertEqual(d.status.text(),'Đã lưu thiết lập')

    def test_reset_save(self):
        d=self.d
        d.nav.setCurrentRow(2)
        d.reset()
        self.assertEqual(d.diff(),{"comic-font-size":"0","comic-ai-mode":"online"})
        self.assertTrue(d.save.isEnabled())
        d.submit()
        self.assertEqual(json.loads(base64.b64decode(self.sent[-1].split()[1])),d.diff())
        d.finish("Lỗi")
        self.assertTrue(d.diff())
        d.submit()
        d.finish()
        self.assertFalse(d.diff())
        self.assertEqual(d.status.text(),'Đã lưu thiết lập')

    def test_priority_arrows(self):
        order,_,cards=self.d.orders[False]
        up,down=cards["gemini-web"][3:5]
        self.assertFalse(up.isEnabled())
        self.assertTrue(down.accessibleName())
        down.click()
        self.assertEqual(self.d.diff(),{"ai-online-order":"chatgpt-web,gemini-web,google"})
        up.click()
        self.assertFalse(self.d.diff())

    def test_order(self):
        order,refresh,cards=self.d.orders[False]
        cards["gemini-web"][1].click()
        self.assertEqual(self.d.diff(),{"ai-online-order":"chatgpt-web,google"})
        for k in list(order):cards[k][1].click()
        self.assertEqual(self.d.diff(),{"ai-online-order":"off"})
        self.d.submit()
        self.assertTrue(self.sent)

    def test_api_gate(self):
        d=self.d
        calls=[]
        d.provider=calls.append
        for local,k in ((True,"lmstudio"),(False,"gemini")):
            order,refresh,cards=d.orders[local]
            old=list(order)
            cards[k][1].click()
            self.assertEqual(order,old)
            self.assertFalse(cards[k][1].isChecked())
        self.assertEqual(calls,["lmstudio","gemini"])

    def test_local_layout(self):
        d=self.d
        d.mode_buttons[1].click()
        self.app.processEvents()
        cards=d.orders[True][2]
        tab=d.tabs.currentWidget()
        self.assertLess(cards["m2m100"][0].mapTo(tab,cards["m2m100"][0].rect().topLeft()).y(),90)
        self.assertLessEqual(cards["ollama"][0].mapTo(tab,cards["ollama"][0].rect().bottomLeft()).y(),tab.height())
        self.assertFalse(d.diff())

if __name__=="__main__":unittest.main()
