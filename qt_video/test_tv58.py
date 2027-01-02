"""TV05–TV08 catalogue regressions, no network or account required."""
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch,Mock
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from catalog_pages import apply_count, badge, confirmed_counts, count_hint, History, Window
from mango_search import mango_cards, search_response, search_page, SearchTimeout
from video_page import VideoPage
from video_sources import huolong


def read(window,n,fetch):
    stream=window.read(dict(page=n))
    response=None
    while True:
        try:request=stream.send(response)
        except StopIteration as end:return end.value
        response=fetch(request)


def batch(start,n=16,more=True):
    return dict(ok=True,series=[dict(id=str(i),title=str(i),source="MangoTV") for i in range(start,start+n)],hasNext=more)


class Catalogue(unittest.TestCase):
    def test_count(self):
        src=dict(url="/b/123/456.html",videoList=[dict(title=str(i)) for i in range(36)]
                 +[dict(title="番外")]+[dict(title="彩蛋"+str(i)) for i in range(27)])
        row=next(mango_cards(dict(contents=[dict(type="serial",data=dict(title="A",sourceList=[src]))])))
        row.update(source="MangoTV")
        self.assertEqual(badge(row),"MangoTV · 64 mục")
        self.assertIn("1 ngoại truyện",count_hint(row))
        self.assertIn("27 video bổ sung",count_hint(row))
        with tempfile.TemporaryDirectory() as d:
            confirmed_counts(Path(d),dict(action="episodes",**row),dict(episodes=[{}]*36))
            confirmed_counts(Path(d),dict(action="mango-page"),dict(series=[row]))
            self.assertEqual((badge(row),row["listedCount"]),("MangoTV · 36 tập",64))
            self.assertIn("36 tập chính",count_hint(row))
        row=dict(source="Hongguo",episodes=1000)
        apply_count(row,999)
        self.assertEqual(badge(row),"999/1000 tập")
        apply_count(row,1000)
        self.assertEqual(badge(row),"1000 tập")
        for name in ("WeTV","MangoTV","Huolong","Hongguo","Anime"):
            self.assertNotIn("0 tập",badge(dict(source=name,episodes=0,badge="0 tập")))

    def test_rank_and_overflow(self):
        w=Window()
        chunks=[batch(1),batch(13),batch(29),batch(45,4,False)]
        fetch=Mock(side_effect=chunks)
        ids=[]
        for i in (1,2,3):
            result=read(w,i,fetch)
            ids.extend(int(row["id"]) for row in result["series"])
        self.assertEqual(ids,list(range(1,49)))
        self.assertFalse(result["hasNext"])
        self.assertTrue(read(w,1,fetch)["memoryHit"])
        self.assertEqual(fetch.call_count,4)

    def test_back_and_context(self):
        hist=History()
        key=dict(action="hongguo-page",page=1,category=0,topic="a",query="a")
        w=hist.select(key,"")
        fetch=Mock(side_effect=lambda req:batch((req["page"]-1)*16))
        for n in list(range(1,11))+[5,2,1,10]:
            self.assertEqual(read(w,n,fetch)["series"][0]["id"],str((n-1)*16))
        self.assertEqual(fetch.call_count,10)
        for k,v in [("query","b"),("topic","b"),("category",1),("action","wetv-page")]:
            self.assertIsNot(hist.select(dict(key,**{k:v}),""),w)
        self.assertIs(hist.select(key,""),w)
        self.assertEqual(key["page"],10)

    def test_error_and_end(self):
        w=Window()
        fetch=Mock(side_effect=[batch(0),dict(ok=False,error="offline"),batch(0,16,False)])
        read(w,1,fetch)
        self.assertFalse(read(w,2,fetch)["ok"])
        self.assertEqual((w.current,w.raw),(1,2))
        final=read(w,2,fetch)
        self.assertEqual(final["displayPage"],1)
        self.assertFalse(final["hasNext"])

    def test_retry_partial(self):
        w=Window()
        fetch=Mock(side_effect=[batch(1,8),dict(ok=False,error="timeout"),batch(9,16,False)])
        first=read(w,1,fetch)
        self.assertEqual(first["partialError"],"timeout")
        self.assertEqual(len(first["series"]),8)
        self.assertTrue(first["hasNext"])
        self.assertEqual(len(read(w,2,fetch)["series"]),16)
        self.assertEqual([c.args[0]["page"] for c in fetch.call_args_list],[1,2,2])

    def test_short_huolong_pages(self):
        def response(*args,**kw):
            n=kw["pagenum"]
            return [dict(doc=dict(dataType=2,id=f"{i:015}")) for i in range(n*8,n*8+9)]
        def detail(ids):
            return {i:dict(title="开心锤锤"+i,video_ids=["vid"],category_map=[11882]) for i in ids}
        with tempfile.TemporaryDirectory() as d,patch("video_sources.post",side_effect=response) as post,patch("video_sources.covers",side_effect=detail):
            cards=[]
            for n in (1,2):
                cards.extend(huolong("开心锤锤","",n,Path(d))["series"])
            self.assertEqual([int(x["id"]) for x in cards],list(range(32)))
            self.assertEqual([c.kwargs["pagenum"] for c in post.call_args_list],[0,1,2,3])

    def test_empty_not_invalid(self):
        import json
        def answer(data):
            tab=Mock()
            tab.socket.recv.side_effect=[json.dumps(dict(method="Network.responseReceived",params=dict(
                response=dict(url="https://mobileso.bz.mgtv.com/pc/search/v2?q=test",status=200),requestId="x"))),
                json.dumps(dict(method="Network.loadingFinished",params=dict(requestId="x")))]
            tab.call.return_value=dict(body=json.dumps(dict(code=200,data=data)))
            return search_response(tab,"test",1)
        self.assertEqual(answer(dict(contents=[])),dict(contents=[]))
        with self.assertRaises(ValueError):answer(dict(contents=True))

    def test_mango_errors(self):
        tab=Mock()
        tab.socket.recv.return_value=""
        with self.assertRaisesRegex(ValueError,"đã đóng"):search_response(tab,"q",1)
        with tempfile.NamedTemporaryFile() as tmp,patch.dict(os.environ,SD_MANGO_CANCEL=tmp.name):
            with self.assertRaisesRegex(ValueError,"Đã dừng"):search_response(tab,"q",1)
        with patch("mango_search.search_response",side_effect=SearchTimeout) as slow:
            with self.assertRaises(SearchTimeout):search_page(tab,"q",1)
            self.assertEqual(slow.call_count,2)
        from web_sessions import launch
        with patch.dict(os.environ,{},clear=True),tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(ValueError,"Chrome"):launch(Path(d),"about:blank",True)


class CatalogUi(unittest.TestCase):
    def test_previous_after_switching_source(self):
        app=QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,SD_STUDIO_QT_VIDEO_TEST_STATE=d):
            p=VideoPage(Path("bin/Release/SD Studio.exe").resolve())
            p.loaded_once=True
            p.setAttribute(Qt.WA_DontShowOnScreen)
            p.request=Mock(return_value=None)
            p.select_source("MangoTV",False)
            p.show()
            app.processEvents()
            try:
                def finish():
                    req,callback=next(c.args[:2] for c in reversed(p.request.call_args_list) if c.args[0]["action"].endswith("-page"))
                    callback(batch((req["page"]-1)*16))
                    # The 400 ms minimum spinner delay is not a callback deadline on a busy Qt loop.
                    deadline = time.monotonic() + 3
                    while p.catalog_pending and time.monotonic() < deadline:
                        QTest.qWait(20)
                    self.assertFalse(p.catalog_pending)
                p.load()
                finish()
                p.change_page(1)
                finish()
                self.assertEqual(p.page,2)
                p.select_source("WeTV")
                finish()
                p.select_source("MangoTV")
                self.assertEqual(p.page,2)
                p.change_page(-1)
                self.assertEqual(p.page,1)
                self.assertEqual(p.series[0]["id"],"0")
            finally:
                p.close()
                p.deleteLater()
                app.processEvents()

    def test_keys_and_compact(self):
        app=QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,SD_STUDIO_QT_VIDEO_TEST_STATE=d):
            p=VideoPage(Path("bin/Release/SD Studio.exe").resolve())
            p.loaded_once=True
            p.setAttribute(Qt.WA_DontShowOnScreen)
            p.request=Mock()
            p.show_episodes=Mock()
            p.select_source("MangoTV",False)
            p.resize(721,390)
            p.show()
            app.processEvents()
            p.loaded(batch(1))
            app.processEvents()
            try:
                self.assertEqual(p.width(),721)
                self.assertEqual(p.grid.count(),16)
                self.assertTrue(all(not b.icon().isNull() for b in p.sources.values()))
                def card(i):return p.grid.itemAt(i).widget()
                card(0).setFocus()
                QTest.keyClick(card(0),Qt.Key_End)
                self.assertIs(p.focusWidget(),card(15))
                QTest.keyClick(card(15),Qt.Key_Home)
                QTest.keyClick(card(0),Qt.Key_Right)
                self.assertIs(p.focusWidget(),card(1))
                QTest.keyClick(card(1),Qt.Key_Return)
                p.show_episodes.assert_called_once_with(card(1).series)
                QTest.keyClick(card(1),Qt.Key_PageDown)
                self.assertTrue(p.catalog_pending)
                p.cancel_catalog_load()
                self.assertFalse(p.catalog_pending)
            finally:
                p.close()
                p.deleteLater()
                app.processEvents()


if __name__=="__main__":
    unittest.main()
