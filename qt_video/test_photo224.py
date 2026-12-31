from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from PySide6.QtCore import QPoint,QRect,QSize,Qt
from PySide6.QtGui import QImage,QColor,QPainter
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QFileDialog,QMessageBox
from picture_editor import PictureEditor,SizeDialog,TOOLS,save_file
from picture_model import blank,cut_background,adjust,Document,Layer


class Photo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder=Path(self.tmp.name)
        self.image=blank(QSize(320,180),Qt.white)
        with QPainter(self.image) as p:p.fillRect(80,40,160,90,Qt.blue)
        d=self.d=PictureEditor(source=self.image)
        d.setAttribute(Qt.WA_DontShowOnScreen)
        d.show()
        self.app.processEvents()
        self.addCleanup(d.deleteLater)
        self.addCleanup(d.reject)

    def drag(self,key,x,y,w,h):
        d=self.d
        d.choose(key)
        self.app.processEvents()
        c=d.canvas
        a=c.origin().toPoint()+QPoint(x,y)
        b=a+QPoint(w,h)
        QTest.mousePress(c,Qt.LeftButton,Qt.NoModifier,a)
        QTest.mouseMove(c,b)
        QTest.mouseRelease(c,Qt.LeftButton,Qt.NoModifier,b)

    def test_brush_undo_lock(self):
        self.drag("brush",15,20,40,0)
        self.assertEqual(self.d.doc.result().pixelColor(29,20).name(),"#ef4444")
        self.d.history(False)
        self.assertEqual(self.d.doc.result(),self.image)
        self.d.history(True)
        self.drag("erase",15,20,40,0)
        self.assertEqual(self.d.doc.result().pixelColor(29,20).alpha(),0)
        self.d.toggle(0,"locked")
        before=self.d.doc.result()
        self.drag("brush",15,20,40,0)
        self.assertEqual(self.d.doc.result(),before)

    def test_selection_clone_crop(self):
        self.drag("select",20,10,60,20)
        self.d.duplicate()
        self.assertEqual(len(self.d.doc.layers),2)
        self.d.delete()
        self.d.canvas.anchor=QPoint(100,70)
        self.drag("clone",30,20,20,0)
        self.assertEqual(self.d.doc.result().pixelColor(40,20),QColor(Qt.blue))
        self.d.transform("crop",QRect(0,0,120,90))
        self.d.transform("rotate",90)
        self.assertEqual(self.d.doc.size,QSize(90,120))
        self.d.transform("flip",True)
        self.d.transform("resize",QSize(180,240))
        self.assertEqual(self.d.doc.result().size(),QSize(180,240))

    def test_export_and_shelf(self):
        d=self.d
        d.add_text("art_gold")
        d.text_prop("body","Hà Nội")
        d.text_prop("angle",25)
        d.set_layer("opacity",77)
        d.set_layer("blend",1)
        d.color_change(0,2)
        im=d.doc.result()
        with patch('picture_editor.QSettings') as settings, patch('media_picker.remember') as remember, \
             patch('picture_editor.QApplication') as app,patch.object(QMessageBox,'warning',side_effect=AssertionError):
            settings.return_value.value.return_value=str(self.folder)
            for ext in ("jpg","png","webp"):
                target=self.folder/("kết quả."+ext)
                with patch.object(QFileDialog,"getSaveFileName",return_value=(str(target),"")):
                    self.assertEqual(save_file(d,im,"test"),target)
                remember.assert_called_with(2,[target])
                self.assertEqual(QImage(str(target)).size(),im.size())
                app.clipboard.return_value.setImage.assert_called_with(im)

    def test_blending(self):
        doc=Document(self.image)
        doc.add(Layer("Top",blank(doc.size,Qt.red),opacity=60))
        for mode in range(4):
            cur=doc.copy()
            cur.layer.blend=mode
            before=cur.result()
            cur.merge()
            self.assertEqual(cur.result(),before)
        self.assertEqual(len(doc.layers),2)

    def test_background(self):
        with QPainter(self.image) as p:p.fillRect(110,60,12,12,Qt.white)
        for pt in (None,QPoint(2,2)):
            im=cut_background(self.image,pt)
            self.assertEqual(im.pixelColor(0,0).alpha(),0)
            self.assertEqual(im.pixelColor(115,65).alpha(),255)
            self.assertEqual(im.pixelColor(105,50).alpha(),255)
        for i in range(8):
            result=adjust(im,(i,4,-30,5,8))
            self.assertEqual(result.pixelColor(0,0).alpha(),0)

    def test_rail(self):
        for key,_,_ in TOOLS:
            self.d.rail[key].click()
            self.app.processEvents()
            self.assertEqual(self.d.tool,key)
            self.assertFalse(self.d.rail[key].icon().isNull())
        for size in (None,self.image.size()):
            dlg=SizeDialog(self.d,size)
            self.assertGreaterEqual(min(dlg.dims()),16)
            dlg.reject()

    def test_snapshot_edit_and_insert(self):
        from picture_editor import snapshot
        from PySide6.QtWidgets import QPushButton
        from PySide6.QtCore import QTimer
        result=[]
        path=self.folder/"frame.png"
        def apply():
            child=self.app.activeModalWidget()
            try:
                child.add_text("art_gold")
                child.text_prop("body","Ảnh chụp")
                child.save_btn.click()
            finally:
                if child.isVisible():child.reject()
        def edit():
            dlg=self.app.activeModalWidget()
            try:
                buttons={b.text():b for b in dlg.findChildren(QPushButton)}
                QTimer.singleShot(0,apply)
                buttons["Chỉnh sửa"].click()
                buttons["Lưu && Thêm vào timeline"].click()
            finally:
                if dlg.isVisible():dlg.reject()
        with patch("picture_editor.save_file",return_value=path) as save:
            QTimer.singleShot(0,edit)
            snapshot(self.d,self.image,"frame",result.append)
            self.assertEqual(result,[path])
            self.assertNotEqual(save.call_args.args[1],self.image)

    def test_gradient_and_wand(self):
        im=blank(QSize(160,80),QColor(150,150,150))
        # Narrow change in colour between neighbours should grow past the initial threshold.
        with QPainter(im) as p:
            for x in range(5,38):
                v=150+x-5
                p.fillRect(x,0,1,80,QColor(v,v,v))
            p.fillRect(38,0,6,80,Qt.red)
            p.fillRect(80,0,10,80,Qt.transparent)
        im.setPixelColor(2,2,QColor(0,0,0))
        contiguous=cut_background(im,QPoint(2,2),20,0,True)
        self.assertEqual(contiguous.pixelColor(3,3).alpha(),0)
        self.assertEqual(contiguous.pixelColor(31,20).alpha(),0)
        self.assertEqual(contiguous.pixelColor(40,30).alpha(),255)
        self.assertEqual(contiguous.pixelColor(65,35).alpha(),255)
        all_colors=cut_background(im,QPoint(2,2),20,0,False)
        self.assertEqual(all_colors.pixelColor(65,35).alpha(),0)
        self.assertEqual(all_colors.pixelColor(31,20).alpha(),255)

    def test_multi_background(self):
        im=blank(QSize(960,540),Qt.white)
        with QPainter(im) as p:
            p.fillRect(0,0,480,540,QColor("#dddcc1"))
            p.fillRect(250,150,420,240,Qt.blue)
        im.setPixelColor(510,280,QColor(0,0,255,105))
        result=cut_background(im,tolerance=10)
        self.assertEqual(result.size(),im.size())
        self.assertEqual(result.pixelColor(510,280).alpha(),105)
        for x in (65,785):self.assertEqual(result.pixelColor(x,200).alpha(),0)
        self.assertEqual(result.pixelColor(445,202).alpha(),255)
