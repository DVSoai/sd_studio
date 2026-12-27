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
        self.assertEqual(h["files"],second["files"])
        video.write_bytes(b"damaged")
        p.start(g,h["output"],resume=True)
        third=self.wait()
        self.assertNotEqual(h["files"],third["files"])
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

if __name__=="__main__":unittest.main()
