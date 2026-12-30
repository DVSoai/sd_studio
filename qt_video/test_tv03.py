"""Regression tests for TV03. No browser profiles, network or real cookies."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from huolong_region import RegionStore, RegionError, reference
from video_sources import run
from video_worker import Worker
from link_profiles import cookie_options,site_cookies

def card(index):
    cid=f"{index:015}"
    return dict(id=cid,address=f"https://v.qq.com/x/cover/{cid}/v0000000001.html")

class TV03(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        env=patch.dict(os.environ,SD_STUDIO_QT_VIDEO_TEST_STATE=tmp.name)
        env.start()
        self.addCleanup(env.stop)
        self.worker=Worker(self.root,self.root/"response")
        self.store=RegionStore(self.root)

    def test_known_denial(self):
        url=card(1)["address"]
        self.store.record(url,True)
        other=url.replace("v0000000001","v0000000002")
        self.store.guard(other)
        self.assertEqual(reference(url.replace("v.qq.com","v.qq.com.invalid")),("",""))
        with self.assertRaises(RegionError):
            self.worker.request(dict(action="queue-add",source="Huolong",title="A",**card(1)))
        with self.assertRaises(RegionError):
            self.worker.request(dict(action="links-add",text=url))
        mixed=self.worker.request(dict(action="links-validate",text=url+"\n"+other))
        self.assertEqual(mixed["links"],[other])
        self.assertEqual(mixed["regionExcluded"],1)
        self.assertFalse((self.root/"film-queue.json").exists())
        self.store.record(url,False)
        self.store.guard(url)

    @patch("huolong_region.probe")
    def test_pagination(self,probe):
        probe.side_effect=lambda pair:int(pair[0])%3==0
        catalog=Mock()
        catalog.query.side_effect=lambda r:dict(series=[card(i) for i in range((r["page"]-1)*16,r["page"]*16)],hasNext=r["page"]<3)
        a=self.store.page(catalog,dict(page=1))
        b=self.store.page(catalog,dict(page=2,regionCursor=a["regionCursor"]))
        self.assertEqual([int(x["id"]) for x in a["series"]+b["series"]],[i for i in range(48) if i%3])
        self.assertEqual(len(a["series"]),16)
        self.assertFalse(b["hasNext"])
        self.assertEqual(probe.call_count,48)

    @patch("huolong_region.probe",return_value=True)
    def test_bounded_scan(self,probe):
        catalog=Mock()
        catalog.query.side_effect=lambda r:dict(series=[card(r["page"])],hasNext=True)
        a=self.store.page(catalog,dict(page=1))
        self.assertEqual(catalog.query.call_count,4)
        self.assertEqual(a["series"],[])
        self.assertEqual(a["regionCursor"]["raw"],5)

    @patch("huolong_region.probe",return_value=None)
    def test_unknown_is_not_blocked(self,probe):
        result=self.store.filter_page({"series":[card(3)]})
        self.assertEqual(len(result["series"]),1)
        self.assertFalse(self.store.blocked(card(3)["id"]))
        self.assertIsNone(self.store.status(*reference(card(3)["address"])))

    @patch("video_sources.run_once")
    def test_guest_retry(self,attempt):
        cmd=["node.exe","xiaohongshu.cjs","browse"]
        attempt.side_effect=[ValueError("login has expired"),"ok"]
        self.assertEqual(run(cmd),"ok")
        self.assertEqual(attempt.call_count,2)
        for message,tries in [("login required",2),("captcha login required",1),("cancel login required",1),("timeout",1)]:
            attempt.reset_mock()
            attempt.side_effect=ValueError(message)
            with self.assertRaises(ValueError):run(cmd)
            self.assertEqual(attempt.call_count,tries)

    def sample(self):
        path=self.root/"sample.txt"
        path.write_text("# Netscape HTTP Cookie File\n#HttpOnly_.facebook.com\tTRUE\t/\tTRUE\t0\tdemo\ttest\n"
                        ".facebook.com.invalid\tTRUE\t/\tTRUE\t0\tother\tignored\n"
                        ".facebook.com\tTRUE\t/\tTRUE\t1\texpired\tignored\n","utf8")
        (self.root/"download-profiles.json").write_text(json.dumps({"Facebook":{"active":str(path),"files":[str(path)]}}))
        return path

    def test_cookies(self):
        self.sample()
        jar=site_cookies("https://www.facebook.com/search/videos/")
        self.assertEqual([(c.name,c.expires) for c in jar],[("demo",None)])
        self.assertFalse(cookie_options("https://www.tiktok.com/",self.root))

    def test_profile_ui(self):
        from PySide6.QtWidgets import QApplication,QPushButton,QListWidget,QComboBox,QLineEdit
        from PySide6.QtCore import QTimer,Qt
        from link_profiles import profile_dialog
        app=QApplication.instance() or QApplication([])
        path=self.sample()
        dlg=profile_dialog(None,"Facebook")
        dlg.setAttribute(Qt.WA_DontShowOnScreen)
        dlg.show()
        app.processEvents()
        def click(owner,label):
            next(b for b in owner.findChildren(QPushButton) if b.text()==label).click()
        listing=dlg.findChild(QListWidget)
        self.assertEqual(listing.currentItem().text(),"sample")
        def rename():
            editor=app.activeModalWidget()
            editor.findChildren(QLineEdit)[0].setText("Test TV03")
            click(editor,"Lưu")
        QTimer.singleShot(50,rename)
        click(dlg,"Sửa")
        self.assertEqual(listing.currentItem().text(),"Test TV03")
        click(dlg,"Dùng hồ sơ")
        self.assertTrue(dlg.result())
        dlg=profile_dialog(None,"Facebook")
        self.assertEqual(dlg.findChild(QListWidget).currentItem().text(),"Test TV03")
        click(dlg,"Xóa hồ sơ")
        click(dlg,"Không dùng cookie")
        self.assertTrue(path.exists())
        self.assertFalse(cookie_options("https://www.facebook.com/",self.root))
        self.assertNotIn("HttpOnly",(self.root/"download-profiles.json").read_text())

    def test_manju(self):
        from bs4 import BeautifulSoup
        from public_discovery import manju_info
        src="https://share.hainanyuyue.com/test"
        doc=BeautifulSoup('<script>window._ROUTER_DATA={"series_data":{"title":"Sample","used_chapter_id":32,"play_url":"//cdn.hainanyuyue.com/sample.mp4","video_meta":{"height":720}}}</script>',"html.parser")
        with patch("public_discovery.read_page",return_value=(doc,src)):
            info=manju_info(src)
        self.assertEqual((info["id"],info["title"],info["height"]),("32","Sample",720))

if __name__=="__main__":unittest.main()
