"""Regression tests with isolated SD preferences and disposable chapters."""
import json
import os
from pathlib import Path
import tempfile
from threading import Event
import unittest
from unittest.mock import patch
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

import comic_engine
import manga_library as lib
from profile_store import Profile


class Migration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        env=patch.dict(os.environ,LOCALAPPDATA=tmp.name)
        env.start()
        self.addCleanup(env.stop)
        self.profile=Profile(self.root)
        self.profile.root.mkdir()

    def pref(self,key,text):
        (self.profile.root/(key+".txt")).write_text(text,"utf8")

    def test_old_library(self):
        self.pref("manga-library",str(self.root))
        self.assertEqual(self.profile.manga_folder(),self.root)

    def test_translation(self):
        self.pref("comic-online-source","google")
        self.pref("comic-context-notes","Moon => Trăng")
        self.pref("ai-online-order","gemini-web,google")
        with patch("translation_engine.google",return_value=["Xin chào"]) as call:
            self.assertEqual(comic_engine.translate(["Hi Moon"],"en","vi"),["Xin chào Trăng"])
            call.assert_called_once_with(["Hi"],"vi",False)
        with self.assertRaises(ValueError):
            comic_engine.translate(["Hi"],"en","vi",mode="local")
        self.pref("comic-ai-mode","local")
        with patch("speech_jobs.routes",return_value=[dict(id="m2m100")]) as route, patch("translation_engine.local",return_value=["Chào"]):
            self.assertEqual(comic_engine.translate(["こんにちは"],"auto","vi"),["Chào"])
            self.assertEqual(route.call_args.args[-1],"ja")

    def test_resume_and_changed_links(self):
        folder=self.root/"chapter"
        folder.mkdir()
        image=QImage(30,30,QImage.Format_RGB32)
        image.fill(0xff00aa)
        first=folder/"01.png"
        self.assertTrue(image.save(str(first)))
        stamp=first.stat().st_mtime_ns
        links=["https://example.org/a","https://example.org/b"]
        data=dict(lib.direct_links(links),page_files={"1":"01.png"},total=2,status="Đã dừng")
        lib.save(folder,data)
        self.assertEqual(lib.saved_links(lib.record(folder)),links)
        def resume(custom):
            d=lib.record(folder)
            return lib.download(self.root,d["book"],d["chapter"],Event(),lambda *_:None,folder,custom)
        with patch("manga_library.direct_image",return_value=first.read_bytes()) as fetch:
            with self.assertRaises(ValueError):resume(links[::-1])
            fetch.assert_not_called()
            self.assertEqual(resume(None),folder)
            fetch.assert_called_once_with(links[1])
        self.assertEqual(stamp,first.stat().st_mtime_ns)
        self.assertEqual(len(lib.files(folder,lib.record(folder))),2)
        self.assertEqual(lib.record(folder)["status"],"Hoàn tất")


if __name__=="__main__":
    unittest.main()
