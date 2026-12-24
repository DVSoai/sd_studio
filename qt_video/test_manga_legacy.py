"""Offline library compatibility checks. Only writes in a temporary directory."""
import json
from pathlib import Path
import tempfile
import unittest
import manga_library as library
import manga_sources as sources
from unittest.mock import patch
from bs4 import BeautifulSoup


class LegacyShelf(unittest.TestCase):
    def test_old_layouts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for folder in [root/"Series"/"Chapter 1", root/"Flat", root/"Mapped"]:
                folder.mkdir(parents=True)
                for page in ("10.png", "2.png", "1.png"):
                    (folder/page).touch()
            old = {"book":{"title":"Flat"},"chapter":{"title":"Chapter 3"},
                   "files":["2.png","1.png"],"total":3,"status":"Đã dừng"}
            (root/"Flat"/"chapter.json").write_text(json.dumps(old),encoding="utf-8-sig")
            mapped = {"page_files":{"10":"10.png","2":"2.png","1":"1.png"},"total":3}
            (root/"Mapped"/"chapter.json").write_text(json.dumps(mapped))
            (root/"Series"/"cover.jpg").touch()
            shelf = dict(library.shelf(root))
            self.assertEqual(len(shelf),3)
            for folder,data in shelf.items():
                expected = ["2.png","1.png"] if folder.name=="Flat" else ["1.png","2.png","10.png"]
                self.assertEqual([p.name for p in library.files(folder,data)],expected)
                self.assertEqual(data["total"],3)
            self.assertFalse((root/"Series"/"Chapter 1"/"chapter.json").exists())


class SourceSearch(unittest.TestCase):
    def test_katana_pages(self):
        def card(n):
            return f'<div class="item"><div class="title"><a href="/manga/x.{n}">Title {n}</a></div></div>'
        markup = ('<div id="book_list">'+card(0)+'</div><div id="hot_book">'+
                  ''.join(card(i) for i in range(45))+'</div>')
        with patch.object(sources,"html",return_value=BeautifulSoup(markup,"html.parser")) as fetch:
            self.assertEqual([r["title"] for r in sources.search(4,"test")],
                             [f"Title {i}" for i in range(40)])
            self.assertEqual(len(sources.search(4,"test",2)),1)
            self.assertIn("/page/2?",fetch.call_args.args[0])

    def test_full_title(self):
        markup = ('<ul class="manga_pic_list"><li><div class="title">'
                  '<a href="/manga/test/" title="Complete title">Complete...</a></div></li></ul>')
        with patch.object(sources,"html",return_value=BeautifulSoup(markup,"html.parser")):
            self.assertEqual(sources.search(3,"test")[0]["title"],"Complete title")


if __name__=="__main__":
    unittest.main()
