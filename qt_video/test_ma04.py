"""MA04 offline regressions. No personal library or network access."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import time
import unittest
from unittest.mock import patch

from PySide6.QtCore import QSettings,Qt
from PySide6.QtGui import QImage,QIcon
from PySide6.QtWidgets import QApplication
import manga_library as lib
import manga_sources as source
from manga_runtime import Catalog
from manga_page import MangaPage


class Shell:
    def icon(self,*args):
        return QIcon()


class MA04(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.b=source.book(0,source.BASE[0]+"/series/1","Test")
        self.ch=dict(source=0,url=source.BASE[0]+"/chapters/1",title="Chương 1")
        image=QImage(360,780,QImage.Format_RGB32)
        image.fill(Qt.darkCyan)
        image.save(str(self.root/"sample.png"))
        self.raw=(self.root/"sample.png").read_bytes()

    def page(self):
        p=MangaPage(Shell(),lambda *_:None)
        p.settings=QSettings(str(self.root/"read.ini"),QSettings.IniFormat)
        p.configure_root(self.root/"A")
        p.setAttribute(Qt.WA_DontShowOnScreen)
        p.resize(1700,940)
        p.show()
        self.addCleanup(p.close)
        self.addCleanup(p.shutdown)
        self.pump()
        return p

    def pump(self):
        for _ in range(10):
            self.app.processEvents()
            time.sleep(.01)

    def create(self,root,number=1,total=16):
        ch=dict(self.ch,title=f"Chương {number}",url=source.BASE[0]+"/chapters/"+str(number))
        folder=lib.location(root,self.b,ch)
        folder.mkdir(parents=True)
        names=[f"{i}.png" for i in range(total)]
        for name in names:(folder/name).write_bytes(self.raw)
        lib.save(folder,dict(chapter=ch,book=self.b,files=names,total=total,status="Hoàn tất"))
        return folder

    def test_katana_lazy_cover(self):
        from bs4 import BeautifulSoup
        markup='<div id="hot_book"><div class="item"><img lazy-src="https://mangakatana.com/imgs/a.webp"/><div class="title"><a href="/manga/x.3">Title</a></div></div></div>'
        with patch.object(source,"html",return_value=BeautifulSoup(markup,"html.parser")):
            self.assertEqual(source.search(4)[0]["cover"],"https://mangakatana.com/imgs/a.webp")

    def test_catalog_ttl(self):
        c=Catalog()
        with patch.object(source,"search",return_value=[self.b]) as search, patch("manga_runtime.time.monotonic",return_value=0) as clock:
            args=[0,"Test",1,"en"]
            c.resolve("search",args)[0]["title"]="edit"
            self.assertEqual(c.resolve("search",args)[0]["title"],"Test")
            clock.return_value=181
            c.resolve("search",args)
            self.assertEqual(search.call_count,2)
        with patch.object(source,"chapters",return_value=[self.ch]) as ch:
            for _ in range(2):c.resolve("chapters",[self.b,"en"])
            c.resolve("chapters",[self.b,"en"],True)
            c.resolve("chapters",[self.b,"ja"])
            self.assertEqual(ch.call_count,3)

    def test_pool_order_cancel_resume(self):
        ids=set()
        sync=threading.Barrier(4,timeout=3)
        def fetch(ch,url):
            ids.add(threading.get_ident())
            if not cancel.is_set() and int(url[-1])<4:sync.wait()
            return self.raw
        cancel=threading.Event()
        links=["https://weebcentral.com/page/"+str(n) for n in range(7)]
        with patch.object(lib,"pages",return_value=links),patch.object(lib,"image_bytes",side_effect=fetch) as job:
            def notify(n,total):
                if n==1:cancel.set()
            folder=lib.download(self.root,self.b,self.ch,cancel,notify)
            self.assertEqual(len(ids),4)
            self.assertEqual(lib.record(folder)["status"],"Đã dừng")
            self.assertEqual(len(lib.files(folder,lib.record(folder))),1)
            job.side_effect=None
            job.return_value=self.raw
            job.reset_mock()
            cancel.clear()
            lib.download(self.root,self.b,self.ch,cancel,lambda *_:None)
            self.assertEqual(job.call_count,6)
            self.assertEqual(lib.record(folder)["files"],[f"{i:04}.png" for i in range(1,8)])
            self.assertFalse(list(folder.glob("*.part")))

    def test_roots_and_missing(self):
        p=self.page()
        old=self.create(p.root)
        p.configure_root(self.root/"B")
        new=self.create(p.root)
        (new/"4.png").unlink()
        self.assertEqual([f for f,d in lib.inventory(p.roots())],[old])
        self.assertIsNone(lib.owner(p.roots(),self.root))
        self.assertEqual(lib.roots(Path(self.root.anchor)),[])
        p.library()
        self.assertEqual(p.books.count(),1)
        p.library(self.b["url"])
        self.assertEqual(p.books.count(),1)
        p.books.setCurrentRow(0)
        self.assertFalse(p.library_actions["read"].isHidden())
        self.assertFalse(p.library_actions["resume"].isEnabled())

    def test_reader(self):
        p=self.page()
        first=self.create(p.root)
        second=self.create(p.root,2)
        p.library()
        p.read(first)
        self.pump()
        p.canvas.jump(6,.38)
        self.pump()
        self.assertEqual(p.index,6)
        self.assertLess(len(p.canvas.loaded),10)
        self.assertFalse(p.sheet.pixmap().isNull())
        p.reader.zoom(20)
        self.pump()
        self.assertAlmostEqual(p.canvas.anchor()[1],.38,places=2)
        p.reader.fit.setCurrentIndex(1)
        p.reader.toggle_thumbs()
        p.resize(1450,800)
        self.pump()
        self.assertEqual(p.index,6)
        self.assertAlmostEqual(p.canvas.anchor()[1],.38,places=2)
        p.reader.change(1)
        self.pump()
        self.assertEqual(p.reader.folder,second)
        p.reader.change(-1)
        self.pump()
        self.assertEqual(p.index,6)
        p.reader.exit()
        p.configure_root(self.root/"B")
        p.resume_read()
        self.pump()
        self.assertEqual(p.reader.folder,first)
        self.assertEqual(p.index,6)

    def test_source_chapter_pages(self):
        from bs4 import BeautifulSoup
        def doc(n):
            return BeautifulSoup(f'<div class="mod-ct-series"><a href="/episodes/{n}/"><span class="number">#00{n}</span></a></div><a class="next" href="?page=2">Next</a>',"html.parser")
        with patch.object(source,"html",side_effect=[doc(1),doc(2)]):
            rows=source.chapters(dict(source=2,url=source.BASE[2]+"/titles/ABC/"))
        self.assertEqual([c["title"] for c in rows],["Chương 1","Chương 2"])
        viewer=BeautifulSoup('<div id="viewer"><img alt="A" src="/1.jpg"><img alt="B" src="/2.jpg"></div>',"html.parser")
        with patch.object(source,"html",return_value=viewer):
            self.assertEqual(len(source.pages(dict(source=3,url=source.BASE[3]+"/manga/name/c1/"))),2)


if __name__=="__main__":
    unittest.main()
