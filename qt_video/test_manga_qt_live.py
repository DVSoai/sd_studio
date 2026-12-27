"""Exercise Release Qt widgets with real chapter data and a temporary library."""
import sys, tempfile, time, os
from pathlib import Path
os.environ["QT_QPA_PLATFORM"]="windows"
root=Path(__file__).resolve().parents[1]/"bin"
sys.path.insert(0,str(root/"Release/qt_video"))
from PySide6.QtWidgets import QApplication,QMessageBox,QWidget
from PySide6.QtCore import QSettings,Qt
from PySide6.QtTest import QTest
from studio_workspace import Workspace
from manga_page import MangaPage
import manga_library as lib
app=QApplication([])
tmp=Path(tempfile.mkdtemp(dir=root,prefix="manga-qt-"))
print(tmp)
class Shell:
    icons=root/"Release/action-icons"
    icon=Workspace.icon
m=MangaPage(Shell(),print)
m.settings=QSettings(str(tmp/"reader.ini"),QSettings.IniFormat)
m.resize(1730,943)
m.setAttribute(Qt.WA_DontShowOnScreen)
m.show()
m.root=tmp
def pump(t=.15):
    end=time.monotonic()+t
    while time.monotonic()<end:
        app.processEvents()
        time.sleep(.01)
def wait():
    end=time.monotonic()+180
    while m.busy and time.monotonic()<end:
        pump()
    assert not m.busy
    pump()
def fail(*args):
    print(args[1:])
    raise AssertionError()
QMessageBox.warning=fail
QMessageBox.question=lambda *args:QMessageBox.Yes
try:
    m.tabs.setCurrentIndex(2)
    wait()
    print("Home",m.grid.count(),m.grid.gridSize())
    assert m.grid.count()
    m.input.setText("DESIRES")
    m.input.returnPressed.emit()
    wait()
    book=next(x for x in m.rows if x["title"]=="DESIRES")
    pump(3)
    m.grab().save(str(tmp/"grid.png"))
    item=next(m.grid.item(i) for i in range(m.grid.count()) if m.grid.item(i).data(Qt.UserRole)==book)
    m.grid.scrollToItem(item)
    pump()
    QTest.mouseClick(m.grid.viewport(),Qt.LeftButton,pos=m.grid.visualItemRect(item).center())
    wait()
    assert m.tree.topLevelItemCount()>=3
    m.match.setText("Chương 1")
    m.select_all(True)
    assert len(m.checked)==1
    m.match.clear()
    m.grab().save(str(tmp/"detail.png"))
    m.download_selected()
    wait()
    print(m.info.text())
    m.library()
    assert m.books.count()==1
    pump()
    m.grab().save(str(tmp/"library.png"))
    m.open_entry(m.books.item(0))
    pump()
    assert m.series and m.books.count()==1
    m.books.setCurrentRow(0)
    assert "24/24" in m.chapter_info.text()
    m.grab().save(str(tmp/"chapters.png"))
    m.local_action("read")
    pump()
    assert len(m.pages)==24 and not m.sheet.pixmap().isNull()
    m.go(1)
    m.library()
    m.resume_read()
    assert m.index==1
    lib.export(m.pages[0].parent,tmp/"chapter.cbz")
    print("PASS manga Qt",len(m.pages))
finally:
    m.shutdown()

