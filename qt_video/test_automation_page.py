"""Qt Auto regression suite. Set SD_AUTO_SAMPLE to a local video to run the queue test."""
import os
import sys
import time
import unittest
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from automation_page import AutomationPage, QApplication, Qt
from auto_graph import RECIPES, graph, ordered, next_time
from studio_workspace import Workspace

ROOT=Path(__file__).resolve().parents[1]

class Host:
    projects=SimpleNamespace(exe=ROOT/"bin/Release/SD Studio.exe")
    icon=Workspace.icon
    icons=ROOT/"assets/studio/desktop/assets/icons"

class AutoTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.page=AutomationPage(Host(),Path(self.tmp.name))
        self.page.setAttribute(Qt.WA_DontShowOnScreen)
        self.page.resize(1730,943)
        self.page.show()
        self.app.processEvents()

    def tearDown(self):
        self.page.shutdown()
        self.page.close()
        from PySide6.QtCore import QEvent
        self.page.deleteLater()
        self.app.sendPostedEvents(self.page,QEvent.Type.DeferredDelete)
        self.app.processEvents()
        self.tmp.cleanup()

    def test_voice_options_224(self):
        from PySide6.QtWidgets import QComboBox
        import voice_profiles
        from unittest.mock import patch
        from auto_worker import block_options
        import json
        p=self.page
        root=Path(self.tmp.name)/"SD Studio"/"TTS"/"create voice"
        sample=root/"test-01"/"reference.wav"
        sample.parent.mkdir(parents=True)
        sample.touch()
        sample.with_name("profile.json").write_text(json.dumps(dict(name="Test",created_at="2026",duration_seconds=5)))
        with patch.object(voice_profiles,"ROOT",root),patch.dict(os.environ,LOCALAPPDATA=self.tmp.name):
            for kind in ("dub","tts","review-ai"):
                g=graph("test","text tts" if kind=="tts" else "video "+kind)
                g["nodes"][2]["options"]["custom"]=True
                p.edit(g)
                n=p.g["nodes"][2]
                p.inspect(n)
                def combo(name):
                    return next(p.props.itemAt(i).widget() for i in range(p.props.count()) if isinstance(p.props.itemAt(i).widget(),QComboBox) and p.props.itemAt(i).widget().objectName()==name)
                source=combo("autoVoiceSource")
                voice=combo("autoVoiceProfile")
                source.setCurrentText("vieneu")
                voice.setCurrentIndex(voice.count()-1)
                self.assertEqual(n["options"]["clone_id"],"test-01")
                self.assertEqual(block_options(n)["_reference"],str(sample.resolve()))
                source.setCurrentText("capcut")
                self.assertNotIn("clone_id",n["options"])
                self.assertGreater(voice.count(),1)
                self.assertIn("BV074_streaming",[voice.itemData(i)[0] for i in range(1,voice.count())])
                voice.setCurrentIndex(1)
                self.assertEqual(n["options"]["Voice" if kind=="review-ai" else "voice"],voice.itemData(1)[0])
                voice.setEditText("test-manual")
                self.assertEqual(n["options"]["Voice" if kind=="review-ai" else "voice"],"test-manual")
                n["options"].update(Engine="vieneu",engine="vieneu",clone_id="removed-profile")
                with self.assertRaisesRegex(ValueError,"Thiếu hồ sơ"):block_options(n)
                n["options"].update(Engine="vieneu",engine="vieneu",clone_id="../bad")
                with self.assertRaises(ValueError):block_options(n)

    @unittest.skipUnless(os.getenv("SD_AUTO_SAMPLE"),"Requires local video")
    def test_auto_stops_unless_scheduled_225(self):
        p=self.page
        g=graph("test","video convert")
        g["nodes"][1]["value"]=str(Path(os.environ["SD_AUTO_SAMPLE"]).resolve())
        p.edit(g)
        p.run_current()
        self.assertEqual(self.wait()["status"],"Hoàn tất")
        self.assertFalse(p.enabled or p.guard.locked or p.stop.isVisible())
        self.assertEqual(p.stack.currentIndex(),4)
        p.db["plans"].append(dict(graph=g,enabled=True,next="2099",output="",options=dict(Mode="once")))
        p.schedule.setChecked(True)
        p.toggle()
        self.assertTrue(p.enabled and p.guard.locked and p.stop.isVisible())
        self.assertFalse(p.stack.widget(4).isEnabled())
        self.assertEqual(p.stack.currentIndex(),5)
        p.db["queue"].append(dict(graph=g,output=""))
        p.tick()
        self.assertTrue(p.active)
        self.assertEqual(self.wait()["status"],"Hoàn tất")
        self.assertEqual(len(p.db["history"]),2)
        p.tick()
        self.assertIsNone(p.active)
        p.stop.click()
        self.assertFalse(p.enabled or p.guard.locked)
        self.assertTrue(p.stack.widget(4).isEnabled())
        self.assertEqual(p.stack.currentIndex(),4)

    def test_activity_layout_224(self):
        from PySide6.QtWidgets import QScrollArea,QTableWidget,QSpinBox,QCheckBox
        p=self.page
        for width,height in [(1730,943),(1090,615),(875,600)]:
            p.resize(width,height)
            for i in (1,2,3):
                p.show_tab(i)
                for _ in range(5):self.app.processEvents()
                self.assertEqual(p.width(),width)
                tab=p.stack.widget(i)
                t=p.tables[i][1]
                self.assertEqual(len(tab.findChildren(QTableWidget)),1)
                self.assertEqual(t.horizontalHeader().height(),34)
                self.assertEqual(t.verticalHeader().defaultSectionSize(),44)
                if i==3:
                    self.assertFalse(p.resume_btn.isEnabled())
                    self.assertFalse(p.folder_btn.isEnabled())
                    continue
                if i==2:
                    self.assertTrue(p.empty_plans.isVisible())
                    self.assertFalse(t.isVisible())
                    self.assertEqual(p.schedule_stats[0].text(),"0")
                    continue
                strip=tab.findChild(QScrollArea,"queueOptions")
                self.assertEqual(strip.horizontalScrollBar().maximum(),0)
                self.assertEqual(strip.verticalScrollBar().maximum(),0)
                row=strip.widget().layout()
                self.assertEqual(row.count(),6)
                controls=[row.itemAt(j).widget() for j in range(row.count())]
                self.assertEqual(len(strip.findChildren(QCheckBox)),2)
                self.assertEqual(strip.findChild(QSpinBox).maximum(),5)
                for a,b in zip(controls,controls[1:]):
                    self.assertLess(a.geometry().right(),b.x())
                    self.assertLessEqual(abs(a.geometry().center().y()-b.geometry().center().y()),1)
                for w in controls:
                    self.assertTrue(strip.widget().rect().contains(w.geometry()),w.objectName())
                    self.assertGreaterEqual(w.width(),w.minimumSizeHint().width())
                if width==1730:
                    self.assertEqual(t.mapTo(p,t.rect().topLeft()).y(),184)
                    self.assertEqual(t.mapTo(p,t.rect().topLeft()).x(),24)

    def test_225_platforms_presets_and_apply(self):
        from auto225 import Connections
        from auto_content import resolve,POST,post_mode
        p=self.page
        p.edit(graph("Demo","video facebook"))
        p.show_tab(6)
        c=p.compose
        d=Connections(p)
        d.setAttribute(Qt.WA_DontShowOnScreen)
        d.show()
        try:
            for kind in ("youtube","tiktok","facebook"):
                d.tabs[kind].click()
                c.platform.setCurrentIndex(c.platform.findData(kind))
                self.app.processEvents()
                self.assertEqual(d.add.isVisible(),kind=="facebook")
                self.assertEqual(c.apply_button.isEnabled(),kind=="facebook")
                self.assertEqual(c.accounts.isEnabled(),kind=="facebook")
                self.assertFalse(d.tabs[kind].icon().isNull())
                self.assertEqual(d.tabs[kind].iconSize().width(),17)
                self.assertFalse(d.tabs[kind].icon().pixmap(17,17).isNull())
                if kind=="facebook":
                    self.assertTrue(all(tab.geometry().right()<d.add.geometry().left() for tab in d.tabs.values()))
                    self.assertLessEqual(d.add.geometry().right(),d.width()-24)
        finally:d.close()
        c.title.setText("Mẫu {filename}")
        self.assertTrue(c.save())
        self.assertFalse(p.db["posts"])
        self.assertNotEqual(POST["Title"],c.title.text())
        self.assertFalse(c.remove_button.isEnabled())
        o=p.g["nodes"][2]["options"]
        self.assertEqual(post_mode(o),"default")
        self.assertEqual(resolve(p.g,p.db)["nodes"][2]["options"]["Title"],"Mẫu {filename}")
        o.update(compose_post_id="manual",Title="Tự nhập")
        self.assertEqual(resolve(p.g,p.db)["nodes"][2]["options"]["Title"],"Tự nhập")
        o["compose_post_id"]="removed"
        with self.assertRaises(ValueError):resolve(p.g,p.db)
        c.new(False)
        c.name.setText("test")
        c.apply()
        c.apply()
        self.assertEqual(len(p.db["posts"]),1)
        self.assertEqual(p.g["nodes"][2]["options"]["compose_post_id"],c.key)

    def test_225_disk_space_preflight(self):
        from unittest.mock import patch
        g=graph("Chạy thử","text save")
        g["nodes"][1]["value"]="Nội dung thử"
        for free,ok,warning in [(511,False,"512 MB"),(512,True,"5 GB"),(5120,True,"Sơ đồ hợp lệ")]:
            with patch("shutil.disk_usage",return_value=SimpleNamespace(free=free*1024**2)):
                self.assertEqual(self.page.check(g),ok)
                self.assertIn(warning,self.page.status.text())

    def test_225_compose_platform_and_account(self):
        from auto_content import resolve
        p=self.page
        p.db["connections"]=[dict(id=k,name=k,kind="facebook",default=i==0,Target=str(101+i),credential="test"+k) for i,k in enumerate(("A","B"))]
        p.edit(graph("Chọn trang","video facebook"))
        p.show_tab(6)
        c=p.compose
        c.new(False)
        c.accounts.setCurrentIndex(c.accounts.findData("B"))
        c.apply()
        self.assertEqual(resolve(p.g,p.db)["nodes"][2]["options"]["Target"],"102")
        saved=p.db["connections"].pop()
        with self.assertRaises(ValueError):resolve(p.g,p.db)
        p.db["connections"].append(saved)
        c.accounts.setCurrentIndex(0)
        c.apply()
        self.assertEqual(resolve(p.g,p.db)["nodes"][2]["options"]["Target"],"101")
        c.platform.setCurrentIndex(c.platform.findData("tiktok"))
        self.assertTrue(c.save())
        with self.assertRaises(ValueError):resolve(p.g,p.db)

    def test_225_duplicate_group(self):
        p=self.page
        p.edit(graph("demo","video convert"))
        nodes=p.g["nodes"]
        for n in nodes[1:3]:p.canvas.blocks[n["id"]].setSelected(True)
        before=len(nodes)
        p.duplicate_blocks()
        self.assertEqual(len(p.g["nodes"]),before+2)
        a,b=p.g["nodes"][-2:]
        self.assertEqual(a["x"],nodes[1]["x"]+70)
        self.assertFalse(a["inputs"])
        self.assertIn(a["id"],b["inputs"].values())
        self.assertNotIn(nodes[1]["id"],b["inputs"].values())

    @unittest.skipUnless(os.getenv("SD_AUTO_SAMPLE"),"Requires local video")
    def test_225_wait_for_confirmation_on_resume(self):
        p=self.page
        g=graph("Test","video convert")
        g["nodes"][1]["value"]=str(Path(os.environ["SD_AUTO_SAMPLE"]).resolve())
        p.edit(g)
        p.run_current()
        first=self.wait()
        self.assertEqual(first["status"],"Hoàn tất",first.get("message"))
        m=p.run_modal
        self.assertEqual(m.bar.value(),100)
        self.assertTrue(m.table.rowCount())
        m.log_btn.click()
        self.assertTrue(m.log.isVisible())
        self.assertIn("Hoàn tất",m.log.toPlainText())
        m.close()
        p.show_tab(3)
        p.tables[3][1].selectRow(0)
        p.resume()
        self.assertEqual(p.stack.currentIndex(),4)
        self.assertIsNone(p.active)
        self.assertEqual(len(p.db["history"]),1)
        p.run_current()
        self.assertTrue(p.active,p.status.text())
        second=self.wait()
        self.assertEqual(second["output"],first["output"])
        self.assertEqual(second["status"],"Hoàn tất")
        self.assertTrue(any(e["status"]=="Đã xử lý" for e in second["events"].values()))

    def test_inspector_and_scrollbars_224(self):
        from auto_graph import NAMES,node
        from PySide6.QtWidgets import QScrollBar
        p=self.page
        p.resize(1090,615)
        p.edit(graph("Auto","video facebook"))
        p.g["nodes"][2]["options"]["compose_post_id"]="manual"
        for _ in range(4):self.app.processEvents()
        p.split.setSizes([200,900,245])
        for k in NAMES:
            p.inspect(node(k,1))
            for _ in range(4):self.app.processEvents()
            body=p.props.parentWidget()
            self.assertLessEqual(body.width(),body.parentWidget().width(),k)
            self.assertGreaterEqual(body.height(),body.minimumSizeHint().height(),k)
        p.inspect(p.g["nodes"][2])
        for _ in range(4):self.app.processEvents()
        bars=[b for b in p.stack.widget(4).findChildren(QScrollBar) if b.isVisible() and b.maximum()>b.minimum()]
        self.assertGreaterEqual(len(bars),4)
        for b in bars:
            b.setValue((b.maximum()+b.minimum())//2)
            self.app.processEvents()
            image=b.grab().toImage()
            if b.orientation()==Qt.Vertical:
                colors=[image.pixelColor(image.width()//2,i) for i in range(image.height())]
            else:
                colors=[image.pixelColor(i,image.height()//2) for i in range(image.width())]
            self.assertFalse(any(c.alpha()>0 and c.lightness()>220 for c in colors))
        p.resize(1730,943)
        for _ in range(4):self.app.processEvents()
        self.assertTrue(all(b.text() for b in p.tools[4:]))
        self.assertEqual(p.canvas.blocks[p.g["nodes"][0]["id"]].h,132)
        p.canvas.fit()
        self.assertLessEqual(p.canvas.transform().m11(),1)

    def test_activity_scroll_224(self):
        from PySide6.QtCore import QPoint, QPointF
        from PySide6.QtGui import QWheelEvent
        p=self.page
        p.resize(1090,615)
        g=graph("A–Z · Kho → Lồng tiếng → Kho","video dub render library-save")
        p.db["queue"]=[dict(graph=g) for _ in range(32)]
        p.db["plans"]=[dict(graph=g,options=dict(Mode="daily"),enabled=True,next="2030-01-01 09:00:00") for _ in range(26)]
        p.db["history"]=[dict(graph=g,output="",events={},date="31/12/2026 08:15",status="Hoàn tất",files=["clip.mp4"]) for _ in range(41)]
        for i in (1,2,3):
            p.show_tab(i)
            for _ in range(4):self.app.processEvents()
            table=p.tables[i][1]
            bar=table.verticalScrollBar()
            self.assertTrue(bar.isVisible())
            self.assertEqual(bar.width(),4)
            self.assertEqual(table.horizontalScrollBar().maximum(),0)
            table.selectRow(0)
            bar.setValue(0)
            view=table.viewport()
            at=view.rect().center()
            event=QWheelEvent(QPointF(at),QPointF(view.mapToGlobal(at)),QPoint(),QPoint(0,-120),
                              Qt.NoButton,Qt.NoModifier,Qt.NoScrollPhase,False)
            QApplication.sendEvent(view,event)
            self.app.processEvents()
            self.assertGreater(bar.value(),0)
            self.assertEqual(table.currentRow(),0)
            bar.setValue(bar.maximum())
            self.app.processEvents()
            self.assertTrue(view.rect().intersects(table.visualItemRect(table.item(table.rowCount()-1,0))))
            bar.setValue(0)
            self.app.processEvents()
            self.assertEqual(table.rowAt(1),0)

    def test_queue_buttons_sync_224(self):
        from PySide6.QtWidgets import QSpinBox,QCheckBox
        p=self.page
        p.show_tab(1)
        p.stack.widget(1).findChild(QSpinBox,"retry").setValue(4)
        p.stack.widget(1).findChild(QCheckBox,"skip").click()
        p.show_tab(2)
        self.assertEqual(p.stack.widget(2).findChild(QSpinBox,"retry").value(),4)
        self.assertEqual(p.stack.widget(2).findChild(QCheckBox,"skip").isChecked(),p.db["skip"])
        p.db["plans"].append(dict(graph=graph(),enabled=False,next="",options=dict(Mode="once")))
        p.refresh()
        self.assertFalse(p.switch_btn.isEnabled())
        p.tables[2][1].selectRow(0)
        self.assertTrue(p.switch_btn.isEnabled())

    def test_history_detail_window(self):
        from PySide6.QtWidgets import QDialog,QTableWidget
        from PySide6.QtCore import QTimer
        p=self.page
        event=dict(step="Đăng YouTube",file="clip.mp4",status="Hoàn tất",message="Chạy thử · Không đăng video")
        record=dict(graph=graph("Thử xuất"),date="31/12/2026",events={"sample":event},status="Hoàn tất",files=[],output=self.tmp.name)
        p.db["history"]=[record]
        p.show_tab(3)
        grid=p.tables[3][1]
        grid.selectRow(0)
        self.assertTrue(p.folder_btn.isEnabled())
        captured=[]
        def inspect_detail():
            dlg=self.app.activeModalWidget()
            if not isinstance(dlg,QDialog):return
            try:
                t=dlg.findChild(QTableWidget)
                captured.append(t.item(0,3).text())
            finally:dlg.reject()
        QTimer.singleShot(0,inspect_detail)
        grid.cellDoubleClicked.emit(0,0)
        self.assertEqual(captured,[event["message"]])
        self.assertEqual(p.chosen(3),record)

    def test_recipe_dataflow(self):
        from auto_graph import executable_graph
        from auto_worker import join, expand
        paths=[]
        for name in ("Tập 2","Tập 10"):
            base=Path(self.tmp.name)/name
            for ext in (".mp4",".srt"):base.with_suffix(ext).write_bytes(b"test")
            paths.append(str(base))
        for _,title,recipe in RECIPES:
            g=graph(title,recipe)
            for n in g["nodes"]:
                if n["kind"] in ("video","library","audio","srt","text","download-urls","project","current-project","episodes","folder"):
                    n["value"]={"episodes":"1234","folder":self.tmp.name}.get(n["kind"],paths[0]+".mp4")
            self.assertTrue(ordered(executable_graph(g)))
        g=graph("Đối chiếu","video srt edit")
        _,v,s,task,end=g["nodes"]
        self.assertEqual(v["inputs"],s["inputs"])
        self.assertEqual(task["inputs"],{"v":v["id"],"s":s["id"]})
        source={v["id"]:[dict(v=f+".mp4") for f in paths],s["id"]:[dict(s=f+".srt") for f in reversed(paths)]}
        matched=join(task,source)
        self.assertEqual([r["s"] for r in matched],[f+".srt" for f in paths])
        s["inputs"]={"f":v["id"]}
        task["inputs"]={"s":s["id"]}
        restored=executable_graph(g)
        self.assertEqual(restored["nodes"][3]["inputs"],{"v":v["id"],"s":s["id"]})
        self.assertEqual(s["inputs"],{"f":v["id"]})
        folder=graph("Xếp tập","folder convert")["nodes"][1]
        folder["value"]=self.tmp.name
        self.assertEqual([row["_src"] for row in expand(folder,[{}])],[p+".mp4" for p in paths])

    def test_trigger_isolation(self):
        from auto_graph import node,executable_graph,plan_time,mark_schedule
        from copy import deepcopy
        p=self.page
        g=graph("Nhiều nguồn","text save")
        g["nodes"][1]["value"]="Thủ công"
        clock=node("schedule",4)
        clock["options"].update(Mode="interval",unit="minutes",Minutes=5,start_at="2026-12-26T10:00:00")
        text=node("text",5)
        text.update(value="Hẹn giờ",inputs={"f":clock["id"]})
        save=node("save",6)
        save["inputs"]={"t":text["id"]}
        g["nodes"].extend([clock,text,save])
        p.edit(g)
        p.enqueue(2)
        self.assertEqual(len(p.db["plans"]),1,p.status.text())
        p.enqueue(2)
        self.assertEqual(len(p.db["plans"]),1)
        p.db["plans"].append(deepcopy(p.db["plans"][0]))
        self.assertFalse(p.db["schedule"])
        now=datetime(2026,12,26,10)
        p.queue_due(now)
        p.queue_due(now)
        self.assertEqual(len(p.db["queue"]),1)
        branch=p.db["queue"][0]["graph"]
        self.assertEqual([n["kind"] for n in branch["nodes"]],["schedule","text","save"])
        self.assertEqual(branch["nodes"][1]["value"],"Hẹn giờ")
        self.assertEqual([n["kind"] for n in executable_graph(g,[g["nodes"][0]["id"]])["nodes"]],["start","text","save","done"])
        p.queue_due(datetime(2026,12,26,10,5))
        self.assertEqual(len(p.db["queue"]),1)
        self.assertEqual(p.db["plans"][0]["next"],"2026-12-26 10:10:00")
        options=dict(Mode="dates",runs=["2026-12-26 09:00","2026-12-26 09:05","2026-12-29 10:00"])
        self.assertLess(plan_time(options,now),now)
        mark_schedule(options,now)
        self.assertEqual(len(options["completed_runs"]),2)
        self.assertEqual(plan_time(options,now),datetime(2026,12,29,10))

    def test_missing_start_and_damaged_dates_224(self):
        from datetime import datetime, timedelta
        from auto_graph import plan_time,mark_schedule
        now=datetime(2027,1,1,12)
        options=dict(Mode="interval",unit="minutes",Minutes=3)
        self.assertEqual(plan_time(options,now),now)
        mark_schedule(options,now)
        self.assertEqual(plan_time(options,now),now+timedelta(minutes=3))
        self.assertIsNone(plan_time(dict(options,enabled=False),now))
        dates=dict(Mode="dates",runs=["invalid","2027-01-01T11:00:00","2027-01-03T11:00:00"])
        self.assertLess(plan_time(dates,now),now)
        mark_schedule(dates,now)
        self.assertEqual(dates["completed_runs"],["2027-01-01T11:00:00"])
        self.assertEqual(plan_time(dates,now),datetime(2027,1,3,11))
        self.assertEqual(plan_time(dict(Mode="weekly",last_run_date="2027-01-01"),now),datetime(2027,1,2,9))

    def test_schedule_while_busy_224(self):
        from unittest.mock import patch
        p=self.page
        g=graph("Hẹn giờ","text save")
        start=g["nodes"][0]
        start.update(kind="schedule",options={"Mode":"dates","runs":["2024-01-01 09:00"]})
        g["nodes"][1]["value"]="Mốc đến hạn trong lúc bận"
        p.edit(g)
        p.db["schedule"]=True
        p.enabled=True
        p.active={"graph":g}
        try:
            with patch.object(p,"start") as launch:
                p.tick()
                p.tick()
                launch.assert_not_called()
                self.assertEqual(len(p.db["queue"]),1)
                p.active=None
                p.tick()
                p.tick()
                launch.assert_called_once()
                self.assertFalse(p.db["queue"])
        finally:
            p.active=None
            p.enabled=False
            p.sync_mode()

    def test_drop_and_snap(self):
        from PySide6.QtCore import QPointF
        p=self.page
        p.edit(graph("Cổng","video convert"))
        p.canvas.dropped.emit("schedule",QPointF(450,640))
        self.app.processEvents()
        self.assertEqual(p.selected["kind"],"schedule")
        self.assertEqual(len(p.g["nodes"]),5)
        self.assertEqual(p.selected["x"],300)
        src,dst=[p.canvas.blocks[n["id"]] for n in p.g["nodes"][1:3]]
        for scale in (.25,.75,1.4):
            p.canvas.resetTransform()
            p.canvas.scale(scale,scale)
            point=dst.pos()+dst.port(0,"v")
            self.assertEqual(p.canvas.nearest(src,"v",point+QPointF(31/scale,0)),(dst,"v"))
            self.assertNotEqual(p.canvas.nearest(src,"v",point+QPointF(36/scale,0)),(dst,"v"))

    def test_schedule_inspector(self):
        from PySide6.QtWidgets import QComboBox,QTableWidget,QPushButton
        p=self.page
        p.edit(graph("Lịch","text save"))
        p.add_node("schedule")
        p.split.setSizes([200,900,245])
        body=p.props.parentWidget()
        for i in (0,1,2,3):
            for _ in range(4):self.app.processEvents()
            combo=next(c for c in body.findChildren(QComboBox) if c.isVisible() and c.findData("dates")>=0)
            combo.setCurrentIndex(i)
            for _ in range(4):self.app.processEvents()
            self.assertLessEqual(body.width(),body.parentWidget().width(),i)
        def click(label):
            next(b for b in body.findChildren(QPushButton) if b.text()==label and b.isVisible()).click()
        click("Thêm mốc")
        click("Thêm mốc")
        table=next(t for t in body.findChildren(QTableWidget) if t.isVisible())
        self.assertEqual(table.rowCount(),1)
        table.selectRow(0)
        click("Xóa mốc đã chọn")
        self.assertEqual(table.rowCount(),0)

    def test_catalog(self):
        self.assertEqual(len(RECIPES),30)
        self.assertIn("video dub render library-save library-last facebook",[r for _,_,r in RECIPES])
        for _,title,recipe in RECIPES:
            g=graph(title,recipe)
            self.assertEqual(len(ordered(g,False)),len(g["nodes"]))
            self.page.edit(g)
            self.app.processEvents()
            for n in self.page.g["nodes"]:self.page.inspect(n)
        self.page.add_node("note")
        self.page.undo(-1)
        self.assertNotEqual(self.page.g["nodes"][-1]["kind"],"note")
        self.page.undo(1)
        self.assertEqual(self.page.g["nodes"][-1]["kind"],"note")

    def test_cycles(self):
        g=graph("cycle","video convert")
        g["nodes"][1]["inputs"]["f"]=g["nodes"][2]["id"]
        with self.assertRaises(ValueError):ordered(g,False)

    def test_times(self):
        now=datetime(2026,12,24,9)
        self.assertEqual(next_time(dict(Mode="interval",Minutes=2,unit="hours"),now).hour,11)
        self.assertEqual(next_time(dict(Mode="dates",runs=["2026-12-23 13:00","2026-12-26 14:00"]),now).day,26)
        self.assertEqual(next_time(dict(Mode="weekly",Days=2),now).day,28)
        self.assertEqual(next_time(dict(Mode="daily"),now).day,25)

    def wait(self):
        until=time.monotonic()+60
        while self.page.active and time.monotonic()<until:
            self.app.processEvents()
            time.sleep(.02)
        self.assertIsNone(self.page.active)
        return self.page.db["history"][0]

    @unittest.skipUnless(os.getenv("SD_AUTO_SAMPLE"),"Requires local video")
    def test_queue(self):
        p=self.page
        g=graph("test","video convert")
        g["nodes"][1]["value"]=str(Path(os.environ["SD_AUTO_SAMPLE"]).resolve())
        p.edit(g)
        p.enqueue(1)
        p.g["nodes"][1]["value"]=""
        p.toggle()
        p.toggle_pause()
        self.assertTrue(p.flag.exists())
        p.toggle_pause()
        h=self.wait()
        self.assertEqual(h["status"],"Hoàn tất",h["message"])
        video=Path(h["files"][0])
        self.assertGreater(video.stat().st_size,0)
        p.db["plans"].append(dict(graph=g,enabled=True,next="2000",output=h["output"],options=dict(Mode="once")))
        p.schedule.setChecked(False)
        p.tick()
        self.assertIsNone(p.active)
        self.assertTrue(p.db["plans"][0]["enabled"])
        p.schedule.setChecked(True)
        self.assertFalse(p.enabled)
        p.toggle()
        second=self.wait()
        self.assertFalse(p.db["plans"][0]["enabled"])
        self.assertEqual(second["status"],"Hoàn tất",second["message"])
        self.assertFalse(p.db["skip"])
        self.assertNotEqual(h["files"],second["files"])
        # A scheduled rerun reuses valid files only when explicitly requested.
        from PySide6.QtWidgets import QCheckBox
        p.stack.widget(2).findChild(QCheckBox,"skip").setChecked(True)
        p.db["plans"][0]["enabled"]=True
        p.toggle()
        reused=self.wait()
        self.assertEqual(reused["files"],second["files"])
        Path(reused["files"][0]).write_bytes(b"damaged")
        p.start(g,h["output"],resume=True)
        third=self.wait()
        self.assertEqual(third["status"],"Hoàn tất",third["message"])
        self.assertNotEqual(reused["files"],third["files"])
        broken=Path(self.tmp.name)/"broken.mp4"
        broken.write_bytes(b"invalid")
        g["nodes"][1]["value"]=str(broken)+"\n"+os.environ["SD_AUTO_SAMPLE"]
        p.start(g)
        bad=self.wait()
        self.assertEqual(bad["status"],"Lỗi")
        self.assertTrue(bad["files"])
        p.start(g)
        p.toggle_pause()
        until=time.monotonic()+1
        while time.monotonic()<until:self.app.processEvents()
        p.cancel()
        self.assertEqual(self.wait()["status"],"Đã dừng")

    def test_publication_share(self):
        from PySide6.QtWidgets import QFileDialog
        from unittest.mock import patch
        import json
        p=self.page
        path=Path(self.tmp.name)/"shared.json"
        for kind in ("facebook","youtube","tiktok","publish-api"):
            g=graph("AU03","video "+kind)
            n=g["nodes"][2]
            n["options"].update(Live=True,Title="Review {filename}",batch=True)
            private=("credential","connection_pending","creator","privacy_options","channel","token",
                     "access_token","refresh_token","page_access_token","client_secret")
            for key in private:n["options"][key]="private-test"
            p.edit(g)
            with patch.object(QFileDialog,"getSaveFileName",return_value=(str(path),"")):
                p.export_flow()
            raw=path.read_text("utf-8-sig")
            self.assertNotIn("private-test",raw)
            self.assertFalse(json.loads(raw)["nodes"][2]["options"]["Live"])
            self.assertTrue(p.g["nodes"][2]["options"]["Live"])
            path.write_text(json.dumps(g),"utf8")
            with patch.object(QFileDialog,"getOpenFileName",return_value=(str(path),"")):
                p.import_flow()
            opts=p.g["nodes"][2]["options"]
            self.assertFalse(opts["Live"])
            self.assertFalse(set(private).intersection(opts))
            self.assertEqual(opts["Title"],"Review {filename}")

    def test_social_connection_pending(self):
        from PySide6.QtWidgets import QLineEdit, QPushButton, QComboBox
        from PySide6.QtTest import QTest
        from unittest.mock import patch
        import json
        p=self.page
        for kind in ("tiktok","facebook"):
            g=graph("AU03","video "+kind)
            g["nodes"][2]["options"].update(credential="a"*32,Live=True,Target="1234")
            p.edit(g)
            n=p.g["nodes"][2]
            p.inspect(n)
            self.app.processEvents()
            self.assertFalse(any(x.isVisible() and x.echoMode()==QLineEdit.Password
                                 for x in p.props.parentWidget().findChildren(QLineEdit)))
            from PySide6.QtWidgets import QLabel
            panel=p.props.parentWidget()
            self.assertEqual(any(x.isVisible() and x.toolTip()=="Kết nối nền tảng"
                                 for x in panel.findChildren(QPushButton)),kind=="facebook")
            self.assertEqual(any(x.isVisible() and x.text()=="● Đang phát triển"
                                 for x in panel.findChildren(QLabel)),kind=="tiktok")
            n["options"]["connection_pending"]=True
            with patch.object(p,"check",return_value=True),patch.object(p,"info") as info, patch("PySide6.QtWidgets.QMessageBox.question",side_effect=AssertionError):
                p.start(p.g)
                self.assertIn("chưa được lưu",info.call_args.args[0])

if __name__=="__main__":unittest.main()
