import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QFontInfo
from fast_style import caption, split_cues, review_cues, DEFAULT_CAPTION_FONT
from timeline_project import Clip
from timeline_render import text_font
from fast_ass import write_track
from fast_edit import FastEdit


class FastCaptions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def test_repaginate_review(self):
        rows=[(0,1000,"a b c d e f g h i j"),(1000,1100,"k"),(1250,2200,"Hai từ")]
        with TemporaryDirectory() as d:
            p=Path(d)/"Review-phim.srt"
            p.with_name(".review-script.json").write_text(json.dumps(dict(start=0,words="a b c d e f g h i j k\n\nHai từ")),"utf8")
            p.with_name(".review-timing.json").write_text("[[0,1100,0,0],[1250,2200,0,0]]","utf8")
            raw=review_cues(p,rows)
            self.assertEqual(len(raw),2)
            self.assertEqual(list(split_cues(raw,dict(columns=12))),[(0,605,"a b c d e f"),(605,1100,"g h i j k"),rows[-1]])
            # Keep user timing and word edits.
            modified=[(0,940,rows[0][2]),(940,1100,"k"),rows[2]]
            self.assertEqual(review_cues(p,modified),modified)
            modified=rows[:1]+[(1000,1100,"l"),rows[2]]
            self.assertEqual(review_cues(p,modified),modified)

    def test_keep_lines_and_long_words(self):
        self.assertEqual(list(split_cues([(0,4000,"long-word\nHello you")],dict(columns=5,lines=2))),
                         [(0,3333,"long-word\nHello"),(3333,4000,"you")])

    def test_ass_caption_and_existing_editor_size(self):
        clip=Clip("test","sub","","text",1580,text="Tiếng Việt",base=dict(font_size=33))
        self.assertEqual(text_font(clip,0,480).pixelSize(),12)
        caption(clip,{})
        f=text_font(clip,0,480)
        self.assertEqual(QFontInfo(f).family(),DEFAULT_CAPTION_FONT)
        self.assertEqual(f.pixelSize(),16)
        with TemporaryDirectory() as d:
            path=Path(d)/"cue.ass"
            self.assertTrue(write_track(path,[clip],480,200))
            event=path.read_text("utf8").splitlines()[-1]
            self.assertIn("0:00:01.58",event)
            self.assertTrue(event.endswith("}Tiếng Việt"))
            clip.text="{override}"
            self.assertFalse(write_track(path,[clip],480,200))

    def test_import_221(self):
        config=dict(subtitle_font=DEFAULT_CAPTION_FONT,subtitle_size=33,subtitle_border=2,subtitle_weight=600,
                    subtitle_lines=2,subtitle_columns=36,narration_volume=.85,
                    project_texts=[dict(text="Khoảnh khắc vàng",font_family="Georgia",text_style="gold",
                                        text_effects=dict(shadow_dy=3),font_size=33)])
        opts=FastEdit.import_rnc(None,dict(kind="rinachi-fast-edit",version=1,title="Preview",records=[],config=config))["options"]
        self.assertEqual((opts["weight"],opts["lines"],opts["columns"],opts["gain"]),(600,2,36,.85))
        title=opts["projectTexts"][0]
        self.assertEqual((title["font"],title["size"],title["shadow_dy"]),("Georgia",33,3))

