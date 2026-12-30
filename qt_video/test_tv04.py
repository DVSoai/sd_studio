"""TV04 regression checks. No external accounts, network, or persistent user data."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock,patch
from PySide6.QtCore import Qt,QTimer
from PySide6.QtWidgets import QApplication,QListWidget,QPushButton,QLineEdit,QLabel
from video_page import VideoPage
from catalog_search import chinese_query,folded,chinese_hint
from platform_catalog import browse,filters
from mango_search import mango_cards


class Catalogue(unittest.TestCase):
    def test_query(self):
        translate=Mock(return_value=["中文"])
        self.assertEqual(chinese_query("  TÁI   SINH! ",translate),"重生")
        for v in ["以爱为营","https://www.mgtv.com/b/1/2.html","123456789012"]:
            self.assertEqual(chinese_query(v,translate),v)
            self.assertFalse(chinese_hint(v))
        translate.assert_not_called()
        self.assertEqual(chinese_query("Khác",translate),"中文")
        self.assertEqual(folded("Đô  thị"),"do thi")

    def test_mango_retry_once(self):
        from mango_search import search_page,SearchTimeout
        tab=Mock()
        with patch("mango_search.search_response",side_effect=[SearchTimeout(),{"contents":[]}]) as read:
            self.assertEqual(search_page(tab,"query",1),{"contents":[]})
            self.assertEqual(read.call_count,2)
            tab.call.assert_called_once_with("Page.reload",ignoreCache=True)
        for error,page,calls in ((SearchTimeout(),1,2),(ValueError("rejected"),1,1),(SearchTimeout(),2,1)):
            with patch("mango_search.search_response",side_effect=error) as read:
                with self.assertRaises(ValueError):
                    search_page(tab,"query",page)
                self.assertEqual(read.call_count,calls)

    def test_wetv_long_episode_list(self):
        import json
        from platform_catalog import wetv_episode_ids
        ids=["v%010d"%i for i in range(432)]
        data=",".join(ids)
        payload='a0:T%x,%s\n1:{"id":"abcdefghij","video_ids_country":"$a0"}'%(len(data),data)
        def html(text):
            return '<script>self.__next_f.push('+json.dumps([1,text],separators=(",",":"))+')</script>'
        body=html(payload[:2500])+html(payload[2500:])
        self.assertEqual(wetv_episode_ids(body,"abcdefghij"),ids)
        self.assertEqual(wetv_episode_ids(body,"another_key"),[])
        self.assertEqual(wetv_episode_ids(body.replace("T143f,","Tffff,"),"abcdefghij"),[])

    def test_single_video(self):
        from video_sources import Catalog
        from platform_catalog import iqiyi_search
        with TemporaryDirectory() as tmp,patch("platform_catalog.fetch",return_value={"code":0,"data":{
                "epg":[dict(chnId=1,name="Title",qipuIdStr="abc123")]}}):
            x=iqiyi_search("title",1)["series"][0]
            self.assertTrue(x["single_video"])
            episodes=Catalog(None,Path(tmp),False,100).episodes("iQIYI",x["id"],x["address"],x["title"])
            self.assertEqual([e["address"] for e in episodes],["https://www.iq.com/play/abc123?r_series=abc123"])

    def test_mango_search(self):
        row=dict(title=" <em>以爱</em>为营 ",sourceList=[
            dict(url="https://www.mgtv.com.example.org/b/1/2.html"),
            dict(url="//www.mgtv.com/b/3/4.html?ref=x",videoList=[1,2,3])])
        data=dict(contents=[dict(type=k,data=row) for k in ("video","serial","short","news")])
        cards=list(mango_cards(data))
        self.assertEqual(len(cards),1)
        self.assertEqual((cards[0]["title"],cards[0]["id"],cards[0]["episodes"]),("以爱为营","3",3))

    def test_we_labels_and_routes(self):
        with patch("platform_catalog.options",side_effect=lambda s,c: [] if c==3 else [(c*8,"Romance")]):
            self.assertEqual(filters("WeTV",0),{"Lãng mạn":{2:"16",1:"8"}})

    def test_page_boundaries(self):
        def batch(source,ch,tag,pos):
            return [dict(id=str(i)) for i in range(20*(pos-1),20*pos)],pos+1,61
        with patch("platform_catalog.filters",return_value={}),patch("platform_catalog.read_batch",side_effect=batch):
            a=browse("iQIYI",1,"",1)
            b=browse("iQIYI",1,"",2)
            self.assertEqual(a["total"],61)
            self.assertEqual([int(x["id"]) for x in a["series"]+b["series"]],list(range(32)))
            with self.assertRaises(ValueError):browse("iQIYI",1,"gone",1)

    def test_hongguo_lazy_images_and_tag_pages(self):
        from video_sources import hongguo
        def fake(url,params,timeout):
            n=params.get("page",1)
            html='<a href="/category/comic-drama/period">年代</a>'
            for j in range(24):
                key=n*100+j
                tag="反转" if j%2==0 else "冒险"
                html+=f'<a href="/detail?series_id={key:012d}"><img src="empty.png" alt=""/><p>全{key}集</p><p>title {key}</p><span>{tag}</span></a>'
            if n<4:html+=f'<a href="/category/comic-drama?page={n+1}">Next</a>'
            return Mock(content=html.encode())
        with TemporaryDirectory() as tmp,patch("video_sources.requests.get",side_effect=fake):
            a,b=[hongguo(None,Path(tmp),"",0,"tag:反转",n) for n in (1,2)]
            self.assertIn("tag:反转",[t["slug"] for t in a["topics"]])
            self.assertEqual(len(a["series"]),16)
            self.assertEqual(a["series"][0]["title"],"title 100")
            self.assertEqual(b["series"][0]["episodes"],208)
            self.assertEqual(len({x["id"] for x in a["series"]+b["series"]}),32)
            self.assertTrue(all("反转" in x["tags"] for x in b["series"]))

    def test_iqiyi_filter_before_page_cut(self):
        from platform_catalog import iqiyi_search
        def fetch(url,pn,ps,**kwargs):
            self.assertEqual(ps,30)
            items=[dict(qipuIdStr=str(111111+i),name=f"Film {i}",chnId=2 if i%10 else 8)
                   for i in range((pn-1)*ps,pn*ps)]
            return dict(code="0",data=dict(epg=items,docs=60))
        with patch("platform_catalog.fetch",side_effect=fetch):
            first,second=[iqiyi_search("name",i)["series"] for i in (1,2)]
            self.assertEqual((len(first),len(second)),(16,16))
            self.assertEqual(len({r["id"] for r in first+second}),32)
            self.assertEqual(first[0]["title"],"Film 1")

    def test_stop_repeated_cursor(self):
        with patch("platform_catalog.filters",return_value={}),patch("platform_catalog.read_batch",
                side_effect=lambda s,c,t,pos:([dict(id="a"),dict(id="a")],pos,0)) as loader:
            d=browse("WeTV",0,"",1)
            self.assertEqual(loader.call_count,1)
            self.assertEqual(len(d["series"]),1)
            self.assertFalse(d["hasNext"])


class CatalogUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])
        cls.app.setQuitOnLastWindowClosed(False)

    def setUp(self):
        tmp=TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        env=patch.dict(os.environ,SD_STUDIO_QT_VIDEO_TEST_STATE=tmp.name)
        env.start()
        self.addCleanup(env.stop)
        p=self.page=VideoPage(Path("bin/Release/SD Studio.exe").resolve())
        p.loaded_once=True
        p.request=Mock(return_value=None)
        p.setAttribute(Qt.WA_DontShowOnScreen)
        p.resize(1728,940)
        p.show()
        self.app.processEvents()
        self.addCleanup(p.deleteLater)
        self.addCleanup(p.close)

    def fill(self,source,count=16):
        p=self.page
        p.select_source(source,load=False)
        self.app.processEvents()
        p.loaded(dict(ok=True,series=[dict(id=str(i),title="Tên dài "*12,episodes=20,address="v",
                     source=source,badge=source) for i in range(count)],
                     topics=[dict(slug="",label="Tất cả chủ đề"),dict(slug="ct",label="Cổ trang")]))
        self.app.processEvents()

    def test_grid(self):
        p=self.page
        self.assertEqual(len(p.sources),11)
        for source,button in p.sources.items():
            with self.subTest(source=source):
                self.assertFalse(button.icon().isNull())
                if source=="Douyin":continue
                self.fill(source)
                self.assertLess(p.grid.itemAt(15).widget().geometry().bottom(),p.scroll.viewport().height())
                left=p.grid.itemAt(0).widget().x()
                if source in ("Huolong","Hongguo"):
                    self.assertEqual(p.grid.itemAt(0).widget().episode_count.text(),"20 tập")
                self.fill(source,5)
                self.assertEqual(p.grid.itemAt(0).widget().x(),left)

    def test_dialog_sources(self):
        p=self.page
        for source in p.sources:
            p.select_source(source,load=False)
            if source in ("Douyin","Xiaohongshu"):
                self.assertTrue(p.find_button.isHidden())
                continue
            self.assertFalse(p.find_button.isHidden())
            found=[]
            def inspect():
                dialog=self.app.activeModalWidget()
                found.extend(b.text() for b in dialog.findChildren(QPushButton))
                dialog.reject()
            QTimer.singleShot(0,inspect)
            p.search_now()
            self.assertIn("Đóng",found)
            self.assertEqual("Dịch sang tiếng Trung" in found,source not in ("Anime","Phim truyền hình"))

    def test_picker(self):
        p=self.page
        self.fill("WeTV")
        p.show_topics()
        self.app.processEvents()
        f=p.topic_popup.findChild(QLineEdit)
        options=p.topic_popup.findChild(QListWidget)
        self.assertEqual(options.visualItemRect(options.item(0)).height(),35)
        self.assertEqual(p.topic_popup.width(),300)
        f.setText("khong khop")
        self.assertEqual(options.count(),0)
        f.setText("co TRANG")
        self.assertEqual(options.count(),1)
        p.load=Mock()
        f.returnPressed.emit()
        self.assertEqual(p.topic,"ct")
        p.load.assert_called_once()

    def test_saved_query_and_reset(self):
        p=self.page
        self.fill("Huolong",5)
        p.query="term"
        p.select_source("WeTV",False)
        p.select_source("Huolong")
        self.assertEqual((p.query,len(p.series)),("term",5))
        p.select_source("MangoTV",False)
        p.category=1
        p.loaded(dict(ok=True,total=765,series=[dict(id="a",title="b",source="MangoTV",badge="MangoTV")]))
        self.assertIn("765 bộ",p.page_label.text())
        p.load=Mock()
        p.apply_search("rỗng")
        self.assertEqual(p.category,0)
        p.loaded(dict(ok=True,series=[]))
        self.assertTrue(p.empty_search)
        panel=p.grid.itemAt(0).widget()
        self.assertTrue(any("tiếng Trung" in label.text() for label in panel.findChildren(QLabel)))
        panel.findChild(QPushButton).click()
        self.assertEqual((p.query,p.topic,p.page),("","",1))


if __name__=="__main__":unittest.main()
