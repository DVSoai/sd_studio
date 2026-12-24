"""Run directly with Python. Offline regression checks for the comic editor."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QImage, QColor
import comic_engine as eng


class ComicLayers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def test_story_order_and_font(self):
        regions=[dict(rect=[x,y,40,32],original=str(x),translated="") for x,y in [(10,2),(5,200),(90,4)]]
        self.assertEqual([r["original"] for r in eng.ordered(regions,"ltr")],["10","90","5"])
        with patch.object(eng,"preference",side_effect=lambda k,default="":{"comic-reading-order":"rtl","comic-font-size":"23"}.get(k,default)), patch.object(eng,"recognize",return_value=regions):
            result=eng.process(Path("test"),[],"en","vi",ocr_only=True,method="flat")
            self.assertEqual([r["original"] for r in result],["90","10","5"])
            self.assertTrue(all(r["size"]==23 for r in result))

    def test_outline_and_source_preserved(self):
        src=QImage(120,60,QImage.Format_RGB32)
        src.fill(QColor("white"))
        for y in range(60):
            src.setPixelColor(12,y,QColor("black"))
        src.setPixelColor(40,25,QColor("black"))
        r=dict(rect=[10,10,85,32],lines=[[10,10,85,32]],translated="Mẹ ơi!")
        clean=eng.render(src,[r],True)
        self.assertEqual(clean.pixelColor(12,25),QColor("black"))
        self.assertEqual(clean.pixelColor(40,25),QColor("white"))
        self.assertEqual(src.pixelColor(40,25),QColor("black"))
        self.assertEqual(eng.render(src,[dict(r,hidden=True)]),src)
        self.assertEqual(eng.render(src,[r],scale=2).size(),src.size()*2)

    def test_saved_background_independent_layers(self):
        with tempfile.TemporaryDirectory() as tmp:
            src=QImage(120,60,QImage.Format_RGB32)
            src.fill(QColor("black"))
            clean=src.copy()
            clean.fill(QColor("white"))
            name="clean-"+"a"*64+".png"
            clean.save(str(Path(tmp)/name))
            a=dict(rect=[0,0,30,30],background=name,translated="Xin")
            b=dict(rect=[50,0,30,30],background=name,translated="chào",hidden=True)
            out=eng.render(src,[a,b],True,assets=Path(tmp))
            self.assertEqual(out.pixelColor(10,10),QColor("white"))
            self.assertEqual(out.pixelColor(60,10),QColor("black"))

    def test_reference_and_effects(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"checked.rcomic"
            ref=dict(original="The sky is blue.",translated="Bầu trời xanh.")
            path.write_text(json.dumps(dict(format="sd-comic",pages=[dict(regions=[ref])])),"utf8")
            memory=eng.reviewed_phrases(path)
            source=dict(original="The sky is blue.",translated="")
            effect=dict(original="TAP",translated="",hidden=True,effect=True)
            with patch.object(eng,"translate",return_value=["CỘC"]) as online:
                result=eng.process(path,[source,effect],"en","vi",method="flat",memory=memory,effects=True)
                online.assert_called_once_with(["TAP"],"en","vi")
                self.assertEqual(result[0]["translated"],ref["translated"])
                self.assertEqual(result[1]["translated"],"CỘC")
                self.assertFalse(result[1]["hidden"])
            path.write_text(json.dumps(dict(format="sd-comic",pages=[dict(regions=[ref,dict(ref,translated="Trời xanh.")])])),"utf8")
            self.assertFalse(eng.reviewed_phrases(path))


if __name__=="__main__":
    unittest.main()

