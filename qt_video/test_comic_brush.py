import sys,os,time,tempfile
from pathlib import Path
from PySide6.QtWidgets import QApplication, QMessageBox
from PySide6.QtCore import Qt
if __name__!="__main__":
 import unittest
 raise unittest.SkipTest("Run this Qt check directly")
root=Path(__file__).resolve().parents[1]/'bin/Release'
sys.path.insert(0,str(Path(__file__).resolve().parent))
from studio_workspace import Workspace
from video_page import VideoPage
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
 view("Dịch truyện")
 c=w.comic
 from PySide6.QtCore import QSettings
 from PySide6.QtGui import QImage
 c.cfg=QSettings(str(d/"check.ini"),QSettings.IniFormat)
 from PySide6.QtCore import QPointF
 from PySide6.QtGui import QColor
 from PySide6.QtTest import QTest
 assert c.new("brush",d)
 file=d/"paper.png"
 im=QImage(768,900,QImage.Format_RGB32)
 im.fill(Qt.white)
 im.save(str(file))
 c.add([file])
 pump(.25)
 c.fit()
 b=c.brush
 b.color=QColor("red")
 def stroke(mode,x,y):
  b.activate(mode)
  start=c.canvas.mapFromScene(QPointF(x,y))
  end=c.canvas.mapFromScene(QPointF(x+30,y))
  QTest.mousePress(c.canvas.viewport(),Qt.LeftButton,Qt.NoModifier,start)
  QTest.mouseMove(c.canvas.viewport(),end)
  QTest.mouseRelease(c.canvas.viewport(),Qt.LeftButton,Qt.NoModifier,end)
  pump(.06)
 stroke("paint",100,100)
 assert c.display_image.pixelColor(100,100)==QColor("red")
 assert c.source.pixelColor(100,100)==QColor("white")
 b.activate("clone")
 b.start(QPointF(100,100))
 b.start(QPointF(150,150))
 b.move(QPointF(175,150))
 b.finish()
 assert c.display_image.pixelColor(150,150)==QColor("red")
 stroke("erase",100,100)
 assert c.display_image.pixelColor(100,100)==QColor("white")
 c.undo(False)
 assert c.display_image.pixelColor(100,100)==QColor("red")
 c.undo(True)
 assert c.display_image.pixelColor(100,100)==QColor("white")
 QMessageBox.question=lambda *a:QMessageBox.Yes
 c.recover()
 assert c.display_image.pixelColor(100,100)==QColor("red")
 path=c.path
 c.back()
 assert c.open(path)
 c.write_export("page",d/"out.png")
 assert QImage(str(d/"out.png")).pixelColor(100,100)==QColor("red")
 c.toolbar.grab()
 assert c.project_menu.menu().actions()[3].text()=="Khôi phục bản tự lưu"
 assert c.timeline.rowCount()==3
 c.track_click(2,0)
 assert c.clean_preview
 c.track_click(0,0)
 assert not c.clean_preview
 print("PASS")
finally:
 c.path=None
 w.close()
