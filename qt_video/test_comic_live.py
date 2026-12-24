"""Explicit opt-in live test for DESIRES. Sends recognized text to Google Translate."""
import sys,os,time,tempfile
from pathlib import Path
from PySide6.QtWidgets import QApplication, QMessageBox
from PySide6.QtCore import Qt
root=Path(__file__).resolve().parents[1]/'bin/Release'
sys.path.insert(0,str(Path(__file__).resolve().parent))
from studio_workspace import Workspace
from video_page import VideoPage
if __name__!="__main__":
    import unittest
    raise unittest.SkipTest("Run directly with the DESIRES folder")
app=QApplication([])
exe=root/'SD Studio.exe'
w=Workspace(VideoPage(exe),root/'action-icons',exe)
w.setAttribute(Qt.WA_DontShowOnScreen)
w.resize(1920,1032)
w.show()
d=Path(tempfile.mkdtemp(prefix="manga-frame-",dir=root.parent))
print(d)
def pump(t):
 end=time.monotonic()+t
 while time.monotonic()<end:
  app.processEvents()
  time.sleep(.02)
def view(page):
 w.receive_state(dict(page=page,mangaRoot=str(d),editor=False,assistant=False,maximized=True))
try:
 import comic_engine as eng,json,zipfile
 from PySide6.QtCore import QSettings
 from PySide6.QtGui import QImage
 src=Path(sys.argv[1])
 view("Dịch truyện")
 c=w.comic
 eng.ROOT=d
 c.cfg=QSettings(str(d/"test.ini"),QSettings.IniFormat)
 c.cfg.setValue("source","en")
 c.cfg.setValue("target","vi")
 assert c.new("test",d)
 c.add(sorted(src.glob("*.jpg")))
 assert c.pages.count()==24
 QMessageBox.question=lambda *args:QMessageBox.Yes
 c.run(True)
 start=time.monotonic()
 while c.busy and time.monotonic()-start<600:
  pump(.25)
  if c.log and getattr(c,"tested",None)!=c.log[-1]:print(c.log[-1],flush=True)
  c.tested=c.log[-1] if c.log else None
 assert not c.busy and c.log[-1].endswith(" · 0 lỗi")
 c.pages.setCurrentRow(1)
 assert c.regions() and any(r["translated"] for r in c.regions())
 original=c.regions()[0]["translated"]
 c.fields["translated"].setPlainText("KHU NGHỈ DƯỠNG THIÊN ĐƯỜNG")
 pump(.6)
 path=c.path
 c.back()
 assert c.open(path)
 assert c.pages.count()==24 and c.pages.currentRow()==1
 assert c.regions()[0]["translated"]=="KHU NGHỈ DƯỠNG THIÊN ĐƯỜNG"
 c.fields["translated"].setPlainText(original)
 pump(.6)
 assert c.save()
 from PySide6.QtTest import QTest
 assert c.timeline.columnCount()==24 and c.timeline.rowCount()==3
 assert all((c.assets/r["background"]).is_file() for r in c.regions() if not r.get("hidden"))
 def click(row,col,fraction=.5):
  box=c.timeline.visualItemRect(c.timeline.item(row,col))
  pos=box.center()
  pos.setX(box.left()+int(box.width()*fraction))
  QTest.mouseClick(c.timeline.viewport(),Qt.LeftButton,Qt.NoModifier,pos)
  pump(.1)
 click(2,1)
 assert c.clean_preview
 click(1,1,.3)
 assert c.dialogues.currentRow()>=0
 assert not c.clean_preview
 c.timeline_zoom(24)
 c.timeline_zoom(-24)
 c.toggle_timeline()
 c.toggle_timeline()
 pump(.3)
 c.write_export("cbz",path.with_suffix(".cbz"),scale=2)
 with zipfile.ZipFile(path.with_suffix(".cbz")) as z:
  assert len(z.namelist())==24 and all(not QImage.fromData(z.read(f)).isNull() for f in z.namelist())
 w.grab().save(str(d/"editor.png"))
 print("PASS",path)
finally:
 w.close()
