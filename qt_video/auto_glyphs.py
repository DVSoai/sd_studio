"""Small, tintable line icons and draggable palette buttons for Auto."""
from functools import lru_cache
from PySide6.QtCore import QMimeData, Qt, QByteArray
from PySide6.QtGui import QDrag,QIcon,QPixmap,QPainter
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication,QPushButton
from auto_canvas import MIME

LINES={
    "plug-connected":"M3 21l4-4m10-10 4-4M4 12l8 8m-7-7-1 1q-1 1 1 3l2 2q2 2 3 1l1-1M12 4l8 8m-7-7 1-1q1-1 3 1l2 2q2 2 1 3l-1 1M8 14l3-3m-1 5 3-3",
    "upload":"M4 15v4q0 2 2 2h12q2 0 2-2v-4M12 16V3m-5 5 5-5 5 5",
    "grid":"M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
    "automation":"M2 3h6v6H2z M2 15h6v6H2z M16 9h6v6h-6z M8 6h1q3 0 3 3v6q0 3-3 3H8 M12 12h4",
    "settings-auto":"M3 5h9m4 0h5M3 12h4m4 0h10M3 19h11m4 0h3 M12 3h4v4h-4z M7 10h4v4H7z M14 17h4v4h-4z",
    "play":"M5 3l15 9-15 9z","pause":"M6 4h3v16H6z M15 4h3v16h-3z",
    "stop":"M4 4h16v16H4z","check":"M4 12l5 5L20 6","add":"M4 12h16 M12 4v16",
    "open":"M2 6q0-2 2-2h5l2 3h9q2 0 1 3H5l-2 9z M3 19h16l3-9",
    "library":"M3 4h4v16H3z M7 4h4v16H7z M13 5l4-1 4 15-4 1z M3 8h8 M3 16h8",
    "film":"M3 5q0-2 2-2h14q2 0 2 2v14q0 2-2 2H5q-2 0-2-2z M7 3v18 M17 3v18 M3 8h4m10 0h4 M3 16h4m10 0h4 M7 12h10",
    "voice":"M2 9h4l5-5v16l-5-5H2z M15 8q4 4 0 8 M18 5q7 7 0 14",
    "mic":"M9 5a3 3 0 0 1 6 0v7a3 3 0 0 1-6 0z M5 11a7 7 0 0 0 14 0 M12 18v4 M8 22h8",
    "export":"M3 14v6h18v-6 M12 3v12 M6 9l6-6 6 6",
    "delete":"M3 6h18 M9 6V3h6v3 M5 6l1 15h12l1-15 M10 10v7 M14 10v7",
    "cancel":"M5 5l14 14 M5 19L19 5",
    "calendar":"M3 5h18v16H3z M7 3v4 M17 3v4 M3 10h18",
    "undo":"M4 10h11a5 5 0 0 1 0 10h-4 M9 5l-5 5 5 5",
    "redo":"M20 10H9a5 5 0 0 0 0 10h4 M15 5l5 5-5 5",
    "rename":"M13 4H4v16h16V11 M10 11l9-9 3 3-9 9-4 1z",
    "save":"M4 3h13l4 4v14H3V3z M7 3v6h9V3 M7 21v-8h10v8",
    "pin":"M13 3l8 8-5 1-4 5-5-5 5-4z M9 15l-6 6",
}
TINT=dict(mic="#bb9be5",voice="#efbd78",film="#93baff",delete="#ef97aa",calendar="#ebbf79",
          save="#70d6bd",export="#68d9b9",automation="#b6a1ed",check="#72d9b1",library="#99b7f4")

@lru_cache(maxsize=80)
def painted(key,tint):
    svg=f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path fill="none" stroke="{tint}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" d="{LINES[key]}"/></svg>'
    img=QPixmap(48,48)
    img.fill(Qt.transparent)
    with QPainter(img) as p:QSvgRenderer(QByteArray(svg.encode())).render(p)
    return QIcon(img)

def glyph(host,key):
    if key in ("facebook","youtube","tiktok"):return host.icon(key)
    tint=TINT.get(key,"#9abefa")
    return painted(key,tint) if key in LINES else host.icon(key,tint)


class PaletteButton(QPushButton):
    def __init__(self,kind,text):
        super().__init__(text)
        self.kind=kind
        self.origin=None
        self.setCursor(Qt.OpenHandCursor)

    def mousePressEvent(self,event):
        if event.button()==Qt.LeftButton:self.origin=event.position()
        super().mousePressEvent(event)

    def mouseMoveEvent(self,event):
        if self.origin is not None and event.buttons()&Qt.LeftButton and (event.position()-self.origin).manhattanLength()>=QApplication.startDragDistance():
            self.origin=None
            self.setDown(False)
            drag=QDrag(self)
            data=QMimeData()
            data.setData(MIME,self.kind.encode())
            drag.setMimeData(data)
            drag.setPixmap(self.grab())
            drag.exec(Qt.CopyAction)
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self,event):
        self.origin=None
        super().mouseReleaseEvent(event)
