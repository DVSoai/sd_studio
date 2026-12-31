"""Desktop tests with isolated data and a loopback-only release feed."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QWidget, QPushButton
from desktop_metrics import Metrics, network_text
from system_dialogs import (AccountDialog, SupportDialog, Documents, UpdateDialog,
                            check_feed, safe_url, version, current_version, LOCAL)

ROOT = Path(__file__).resolve().parents[1]


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(302 if self.path=="/redirect" else 200)
        if self.path=="/redirect":
            self.send_header("Location","/new")
        self.end_headers()
        if self.path == '/clip':
            self.wfile.write(self.server.clip)
            return
        self.wfile.write({
            "/new":b'{"version":"1.0.0.2","notes":"Test"}',
            "/same":b'{"version":"1.0"}',
            "/invalid":b'{"version":"bad"}',
            "/large":b'{"version":"2.0"}'+b' '*16384,
        }.get(self.path,b"null"))

    def log_message(self,*args):
        pass


class Host(QWidget):
    def icon(self, name, tint=""):
        return QIcon(str(ROOT/"bin/Release/action-icons"/(name+".svg")))


class SystemTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.http = ThreadingHTTPServer(("127.0.0.1",0),Handler)
        cls.url = f"http://127.0.0.1:{cls.http.server_port}"
        threading.Thread(target=cls.http.serve_forever,daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown()
        cls.http.server_close()

    def setUp(self):
        self.host = Host()
        self.host.setAttribute(Qt.WA_DontShowOnScreen)
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(self.host.deleteLater)

    def test_manifest(self):
        self.assertEqual(version("1.0"),version("1.0.0.0"))
        self.assertLess(version("1.2"),version("1.10"))
        self.assertFalse(safe_url("https://a:b@example.org"))
        self.assertFalse(safe_url("file:///somewhere"))
        self.assertFalse(safe_url("http://example.org",True))
        self.assertFalse(safe_url(self.url))
        self.assertTrue(safe_url("https://example.org/docs"))
        (self.root/".release.signed").write_bytes(b"bad")
        self.assertEqual(current_version(self.root),"1.0.0.0")

    def test_loopback(self):
        for path,code in (("/new",0),("/same",2),("/invalid",3),("/redirect",3),("/large",3)):
            with self.subTest(path=path):
                self.assertEqual(check_feed(self.url+path,self.root),code)

    @unittest.skipUnless(os.getenv("SD_TEST_RELEASE"),"Requires the Windows release")
    def test_executable(self):
        exe = ROOT/"bin/Release/SD Studio.exe"
        self.assertFalse(exe.with_name("SDStudio.Services.exe").exists())
        for path,code in (("/new",0),("/same",2),("/redirect",3)):
            result = subprocess.run([exe,"--test-update",self.url+path],timeout=35)
            self.assertEqual(result.returncode,code)
        target = self.root/"test.mp4"
        ffmpeg = exe.parent/"HongguoBridge/ffmpeg.exe"
        subprocess.run([ffmpeg,"-v","error","-f","lavfi","-i","testsrc2=size=160x90:rate=12",
                        "-t","1","-c:v","libx264",self.root/"sample.mp4"],check=True,timeout=20)
        self.http.clip = (self.root/"sample.mp4").read_bytes()
        result = subprocess.run([exe,"--download",self.url+"/clip",target],timeout=35)
        self.assertEqual(result.returncode,0)
        self.assertEqual(target.read_bytes(),self.http.clip)
        subprocess.run([ffmpeg,"-v","error","-xerror","-i",target,"-f","null","-"],check=True,timeout=20)

    def test_catalog(self):
        from video_sources import prune_catalog
        path = self.root/"catalog-v1"
        path.mkdir()
        (self.root/"catalog-cache-mb.txt").write_text("1")
        (path/"too-big.json").write_bytes(b"x"*(1024**2+1))
        (path/"preserve.txt").write_text("test")
        prune_catalog(self.root)
        self.assertFalse((path/"too-big.json").exists())
        self.assertTrue((path/"preserve.txt").exists())

    def test_account(self):
        d = AccountDialog(self.host,ROOT)
        self.assertEqual(d.tabs.count(),4)
        buttons = {b.text():b for b in d.findChildren(QPushButton)}
        for name in ("+ Nạp Credit","Nhận","Đăng xuất"):
            self.assertFalse(buttons[name].isEnabled())

    @patch.dict(os.environ, SD_STUDIO_UPDATE_URL="")
    def test_update(self):
        d = UpdateDialog(self.host,self.root)
        self.assertTrue(d.install.isHidden())
        d.received({"version":"2.0","notes":"Test"},"")
        self.assertEqual(d.badge.text(),"Có bản mới")
        self.assertIn("Test",d.history[0])
        self.assertTrue(d.install.isHidden())
        d.received({"version":"1.0"},"")
        self.assertEqual(d.badge.text(),"Mới nhất")
        d.address = self.url+"/new"
        d.check()
        d.reject()
        self.assertIsNone(d.feed.reply)

    @patch.dict(os.environ, SD_STUDIO_SUPPORT_URL="")
    def test_support(self):
        d = SupportDialog(self.host,ROOT)
        for i,key in enumerate(("terms","account","support")):
            child = Documents(d,i)
            self.assertEqual(child.tabs.currentWidget().toPlainText(),LOCAL["safe_use"]["documents"][key])
        d.received({"announcement":"<b>test</b>","safe_use":{"documents":{"terms":"x"*51000}},
                    "contacts":[{"url":"file:///test"}]*14},"")
        self.assertEqual(len(d.documents["terms"]),50000)
        links = [b for b in d.findChildren(QPushButton) if b.text()=="Mở liên kết"]
        self.assertEqual(len(links),12)
        self.assertFalse(any(b.isEnabled() for b in links))
        d.received({},"offline")
        self.assertFalse(d.retry.isHidden())

    @unittest.skipUnless(os.getenv("QT_QPA_PLATFORM","windows")=="windows" and sys.platform=="win32",
                         "Requires the Windows font engine")
    @patch.dict(os.environ, SD_STUDIO_UPDATE_URL="", SD_STUDIO_SUPPORT_URL="")
    def test_minimum_geometry(self):
        from PySide6.QtCore import QPoint, QRect
        from PySide6.QtWidgets import QScrollArea
        for cls,width,height in [(AccountDialog,510,630),(SupportDialog,660,480),(UpdateDialog,610,355)]:
            d = cls(self.host,ROOT)
            d.setAttribute(Qt.WA_DontShowOnScreen)
            d.resize(width,height)
            d.show()
            for page in range(4 if cls is AccountDialog else 1):
                if cls is AccountDialog:
                    d.tabs.setCurrentIndex(page)
                self.app.processEvents()
                self.assertEqual(d.width(),width)
                for view in d.findChildren(QScrollArea):
                    self.assertEqual(view.horizontalScrollBar().maximum(),0)
                rects = []
                for btn in d.findChildren(QPushButton):
                    if btn.isVisible():
                        rect = QRect(btn.mapTo(d,QPoint()),btn.size())
                        self.assertTrue(0<=rect.left()<=rect.right()<width,btn.text())
                        self.assertFalse(any(rect.intersects(r) for r in rects),btn.text())
                        rects.append(rect)
            d.close()

    def test_rates(self):
        m = Metrics()
        self.assertEqual(m.rate({1:(0,100)},0),"—")
        self.assertEqual(m.rate({1:(2048,20),2:(999999,10000)},2),"↓1.0 ↑0.0 KB/s")
        self.assertEqual(network_text(1048576,0),"↓1.0 ↑0.0 MB/s")
        self.assertEqual(network_text(1073741824,0),"↓1.0 ↑0.0 GB/s")
        if sys.platform=="win32":
            self.assertIn("ram",m.sample())
