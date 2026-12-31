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
        self.page.deleteLater()
        self.app.processEvents()
        self.tmp.cleanup()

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
                    self.assertEqual(t.mapTo(p,t.rect().topLeft()).y(),184 if i==1 else 225)
                    self.assertEqual(t.mapTo(p,t.rect().topLeft()).x(),24)

    def test_inspector_and_scrollbars_224(self):
        from auto_graph import NAMES,node
        from PySide6.QtWidgets import QScrollBar
        p=self.page
        p.resize(1090,615)
        p.edit(graph("Auto","video youtube"))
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

    def test_catalog(self):
        self.assertEqual(len(RECIPES),36)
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
        p.tick()
        second=self.wait()
        self.assertFalse(p.db["plans"][0]["enabled"])
        self.assertEqual(second["status"],"Hoàn tất",second["message"])
        self.assertFalse(p.db["skip"])
        self.assertNotEqual(h["files"],second["files"])
        # A scheduled rerun reuses valid files only when explicitly requested.
        from PySide6.QtWidgets import QCheckBox
        p.stack.widget(2).findChild(QCheckBox,"skip").setChecked(True)
        p.db["plans"][0]["enabled"]=True
        p.tick()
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
            secret=next(x for x in p.props.parentWidget().findChildren(QLineEdit)
                        if x.isVisible() and x.echoMode()==QLineEdit.Password)
            QTest.keyClicks(secret,"dummy224")
            if kind=='tiktok':
                rights=next(x for x in p.props.parentWidget().findChildren(QComboBox) if x.isVisible() and x.findData('SELF_ONLY')>=0)
                self.assertFalse(rights.isEnabled())
                self.assertEqual(rights.currentIndex(),-1)
            self.assertTrue(n["options"]["connection_pending"])
            self.assertNotIn("dummy224",json.dumps(p.g))
            with patch.object(p,"check",return_value=True),patch.object(p,"info") as info, \
                 patch("PySide6.QtWidgets.QMessageBox.question",side_effect=AssertionError):
                p.start(p.g)
                self.assertIn("chưa được lưu",info.call_args.args[0])
            p.inspect(n)
            self.app.processEvents()
            next(x for x in p.props.parentWidget().findChildren(QPushButton)
                 if x.isVisible() and x.text()=="Bỏ thay đổi kết nối").click()
            self.assertFalse(n["options"]["connection_pending"])

if __name__=="__main__":unittest.main()
