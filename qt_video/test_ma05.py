"""Integration test for a local DESIRES copy. Run directly with qt_video and editor on PYTHONPATH."""
import os,sys,tempfile,zipfile,hashlib,time
from pathlib import Path
from unittest.mock import patch

def main():
    root=Path(__file__).resolve().parents[1]/"bin"
    src=root/"desires-221-full"/"DESIRES221.rcomic"
    original=hashlib.sha256(src.read_bytes()).digest()
    with tempfile.TemporaryDirectory(prefix="sd-ma05-",ignore_cleanup_errors=True) as tmp:
        d=Path(tmp)
        os.environ["LOCALAPPDATA"]=str(d)
        from PySide6.QtWidgets import QApplication,QMessageBox
        from PySide6.QtCore import Qt,QSettings,QPointF
        from PySide6.QtGui import QImage,QColor
        from PySide6.QtTest import QTest
        from studio_workspace import Workspace
        from video_page import VideoPage
        import comic_engine as eng
        eng.ROOT=d/"projects"
        app=QApplication([])
        exe=root/"Release"/"SD Studio.exe"
        w=Workspace(VideoPage(exe),exe.parent/"action-icons",exe)
        w.setAttribute(Qt.WA_DontShowOnScreen)
        w.resize(1920,1032)
        w.show()
        w.receive_state(dict(page="Dịch truyện",mangaRoot=str(d),editor=False,assistant=False,maximized=True))
        c=w.comic
        c.cfg=QSettings(str(d/"test.ini"),QSettings.IniFormat)
        def error(msg):raise AssertionError(str(msg))
        c.info=error
        def pump():
            for _ in range(10):
                app.processEvents()
                time.sleep(.015)
        def shot(name):
            if os.getenv("MA05_SHOTS"):
                assert c.grab().save(str(Path(os.environ["MA05_SHOTS"])/("ma05-"+name+".png")))
        try:
            assert c.open(src)
            dst=c.path
            assert dst!=src and d in dst.parents
            assert c.pages.count()==24 and sum(len(p["regions"]) for p in c.data["pages"])==117
            c.pages.setCurrentRow(1)
            c.toggle(True)
            pump()
            assert not c.pages.item(1).icon().isNull()
            assert c.pages.item(23).icon().isNull()
            assert c.align.currentData()=="center"
            assert c.font.currentText()=="Arial" and not c.bold.isChecked()
            shot("editor")
            print("import",c.pages.count(),c.dialogues.count(),c.zoom.value(),c.source.size(),flush=True)
            c.mode(1)
            pump()
            s=c.reading.strip
            assert s.anchor()[0]==1,s.anchor()
            shot("reader")
            c.reading.drawer.click()
            pump()
            assert c.reading.panel.isVisible()
            c.reading.slider.setValue(11)
            assert s.anchor()[0]==11
            s.jump(11,.25)
            c.reading.zoom(20)
            before=s.anchor()
            assert abs(before[1]-.25)<.01 and len(s.loaded)<9,before
            c.mode(0)
            assert c.pages.currentRow()==11
            c.mode(1)
            pump()
            assert abs(s.anchor()[1]-before[1])<.01 and s.anchor()[0]==11,s.anchor()
            c.reading.fit.setCurrentIndex(0)
            for i in range(24):
                s.jump(i)
                assert not s.labels[i].pixmap().isNull(),i
                assert len(s.loaded)<9
            assert s.anchor()[0]==23,s.anchor()
            c.mode(0)
            print("read 24/24 · anchor",before,flush=True)
            c.pages.setCurrentRow(1)
            c.pages.item(2).setSelected(True)
            assert c.selected_pages()==[1,2]
            c.pages.reorder(6)
            assert c.pages.currentRow()==4
            c.undo(False)
            c.pages.setCurrentRow(1)
            c.pages.item(2).setSelected(True)
            c.merge(False)
            assert c.pages.count()==25 and len(c.page()["panels"])==2
            c.outlines.setChecked(True)
            i=len(c.regions())
            assert i>0
            c.dialogues.setCurrentRow(i)
            pump()
            old=c.regions()[0]["rect"].copy()
            c.coords[0].setValue(12)
            assert c.regions()[0]["rect"][0]==old[0]+12
            c.copy_layer()
            c.paste_layer()
            assert len(c.page()["panels"])==3
            c.delete_layer()
            assert len(c.page()["panels"])==2
            c.undo(False)
            assert len(c.page()["panels"])==3
            c.undo(True)
            assert len(c.page()["panels"])==2
            c.dialogues.setCurrentRow(i)
            c.move(1)
            c.hide_text.click()
            assert c.page()["panels"][1]["hidden"]
            c.hide_text.click()
            pump()
            shot("panels")
            c.dialogues.setCurrentRow(0)
            rect=c.regions()[0]["rect"].copy()
            pt=c.canvas.mapFromScene(QPointF(rect[0]+rect[2]/2,rect[1]+rect[3]/2))
            QTest.mousePress(c.canvas.viewport(),Qt.LeftButton,Qt.NoModifier,pt)
            QTest.mouseRelease(c.canvas.viewport(),Qt.LeftButton,Qt.NoModifier,pt+QPointF(12,5).toPoint())
            assert c.regions()[0]["rect"]!=rect
            def resize_layer(i):
                c.dialogues.setCurrentRow(i)
                from PySide6.QtCore import QRectF,QPoint
                box=QRectF(*c.layers()[i]["rect"])
                pt=c.canvas.mapFromScene(c.canvas.handle(box).center())
                QTest.mousePress(c.canvas.viewport(),Qt.LeftButton,Qt.NoModifier,pt)
                assert c.canvas.drag and c.canvas.drag[2],(i,pt)
                QTest.mouseRelease(c.canvas.viewport(),Qt.LeftButton,Qt.NoModifier,pt+QPoint(-8,-8))
                assert c.layers()[i]["rect"][2]<box.width()
            resize_layer(0)
            resize_layer(len(c.regions())+1)
            c.dialogues.setCurrentRow(0)
            c.align.setCurrentIndex(0)
            c.rotation.setValue(5)
            assert c.regions()[0]["rotation"]==5 and c.regions()[0]["align"]=="left"
            c.copy_layer()
            count=len(c.regions())
            c.paste_layer()
            assert len(c.regions())==count+1
            c.delete_layer()
            assert len(c.regions())==count
            c.dialogues.setCurrentRow(0)
            c.fields["translated"].setPlainText("Thử biên tập DESIRES")
            assert c.save()
            c.back()
            assert c.open(dst)
            assert c.pages.count()==25 and c.regions()[0]["translated"]=="Thử biên tập DESIRES"
            print("panels + move + copy + hide + undo/redo + save/reopen OK",flush=True)
            c.remove_page()
            c.pages.setCurrentRow(1)
            b=c.brush
            b.activate("paint")
            b.shape.setCurrentIndex(2)
            b.color=QColor("red")
            b.start(QPointF(30,30))
            b.move(QPointF(90,30))
            b.finish()
            assert c.display_image.pixelColor(60,30).red()>230
            b.activate(None)
            import comic_brush
            from PySide6.QtCore import QSize
            expanded=comic_brush.layer(c.page(),c.assets,c.source.size()+QSize(80,40))
            assert expanded.pixelColor(60,30).alpha()>200
            assert expanded.pixelColor(expanded.width()-2,1).alpha()==0
            c.undo(False)
            assert c.save()
            assert "overlay" not in c.page()
            c.name.setText("Kiểm thử bản tự lưu")
            assert c.save()
            c.back()
            dst.write_bytes(b"broken")
            with patch.object(QMessageBox,"question",return_value=QMessageBox.No):
                assert not c.open(dst)
                assert dst.read_bytes()==b"broken"
            with patch.object(QMessageBox,"question",return_value=QMessageBox.Yes):
                assert c.open(dst)
            assert next(dst.parent.glob("*.damaged")).read_bytes()==b"broken"
            assert c.pages.count()==24 and "overlay" not in c.page()
            c.back()
            assert c.open(dst)
            out=d/"desires.cbz"
            c.write_export("cbz",out)
            with zipfile.ZipFile(out) as cbz:
                assert len(cbz.namelist())==24 and cbz.testzip() is None
                import json,numpy as np
                records=json.loads(src.read_text("utf-8-sig"))["pages"]
                delta=inside=outside=total=exact=0
                for key,record in zip(cbz.namelist(),records):
                    actual=QImage.fromData(cbz.read(key)).convertToFormat(QImage.Format_RGBA8888)
                    expected=QImage(str(src.parent/record["output"])).convertToFormat(QImage.Format_RGBA8888)
                    assert not actual.isNull() and actual.size()==expected.size(),key
                    shape=(actual.height(),actual.width(),4)
                    left=np.frombuffer(actual.constBits(),dtype=np.uint8).reshape(shape)
                    right=np.frombuffer(expected.constBits(),dtype=np.uint8).reshape(shape)
                    diff=np.abs(left[:,:,:3].astype(np.int16)-right[:,:,:3])
                    mask=np.zeros(shape[:2],dtype=bool)
                    for r in record["regions"]:
                        x,y,u,v=r["bounds"]
                        mask[max(0,y-2):v+2,max(0,x-2):u+2]=True
                    any_diff=diff.any(axis=2)
                    exact+=int(not any_diff.any())
                    outside+=int(any_diff[~mask].sum())
                    inside+=int(any_diff[mask].sum())
                    delta+=int(diff.sum())
                    total+=any_diff.size
                assert outside==0 and total>0
                print("RGB comparison against saved project outputs",exact,"identical pages",inside,"changed pixels within captions",outside,"outside",total,"total","MAE",round(delta/(3*total),4))
            assert hashlib.sha256(src.read_bytes()).digest()==original
            print("recovery + export CBZ 24/24 OK",out.stat().st_size,"source unchanged",flush=True)
            import shutil,manga_library as lib,manga_sources as sources
            from PySide6.QtWidgets import QDialog,QTreeWidget
            folders=[d/"library-A",d/"library-B"]
            book=sources.book(0,sources.BASE[0]+"/series/1","DESIRES")
            for i in range(3):
                chapter=dict(source=0,title=f"Chương {i+1}",url=sources.BASE[0]+"/chapters/"+str(i+1))
                folder=lib.location(folders[i%2],book,chapter)
                folder.mkdir(parents=True)
                pics=[]
                for j in range(2):
                    path=c.assets/c.data["pages"][2*i+j]["image"]
                    pics.append(path.name)
                    shutil.copyfile(path,folder/path.name)
                lib.save(folder,dict(book=book,chapter=chapter,files=pics,total=3 if i==2 else 2,status="Hoàn tất"))
            def pick(dialog):
                tree=dialog.findChild(QTreeWidget)
                assert tree.topLevelItemCount()==3
                rows=[tree.topLevelItem(j) for j in range(3)]
                assert sum(r.isDisabled() for r in rows)==1
                for r in rows:
                    if not r.isDisabled():r.setCheckState(0,Qt.Checked)
                return QDialog.Accepted
            assert c.new("Chương",d)
            c.root=folders[0]
            with patch.object(w.manga,"roots",return_value=folders),patch.object(QDialog,"exec",pick):
                c.library()
            assert c.pages.count()==4
            c.pages.setCurrentRow(0)
            c.pages.item(1).setSelected(True)
            c.merge(True)
            assert c.pages.count()==5 and c.page()["panels"][1]["rect"][1]>0
            print("two roots + 2 complete chapters + skipped incomplete + vertical merge OK")
        finally:
            c.path=None
            w.close()

if __name__=="__main__":main()
