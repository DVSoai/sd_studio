"""Reusable controls for the local video and episode player."""
from functools import lru_cache
from PySide6.QtCore import Qt, Signal, QSizeF, QTimer
from PySide6.QtGui import QIcon, QPainter, QPixmap, QColor
from PySide6.QtMultimediaWidgets import QGraphicsVideoItem
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QFrame, QGraphicsView, QGraphicsScene, QSlider,
                               QStyle, QStyleOptionSlider, QToolTip)


def clock(ms):
    return f"{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02}"


@lru_cache(maxsize=16)
def icon(name):
    shapes = {
        "play": '<path fill="currentColor" d="M7 5v14l11-7Z"/>',
        "pause": '<path fill="currentColor" d="M6 5h3v14H6ZM15 5h3v14h-3Z"/>',
        "previous": '<path d="M6 5v14"/><path fill="currentColor" d="M18 6 9 12l9 6Z"/>',
        "next": '<path d="M18 5v14"/><path fill="currentColor" d="M6 6l9 6-9 6Z"/>',
        "fullscreen": '<path d="M3 9V3h6m6 0h6v6m0 6v6h-6m-6 0H3v-6"/>',
        "restore": '<path d="M3 9h6V3m6 0v6h6m0 6h-6v6m-6 0v-6H3"/>',
        "close": '<path d="M5 5l14 14M5 19 19 5"/>'
    }
    speaker = '<path d="M3 9h4l5-4v14l-5-4H3Z"/>'
    shapes["mute"] = speaker + '<path d="M16 9l5 6m0-6-5 6"/>'
    shapes["low"] = speaker + '<path d="M15 8q4 4 0 8"/>'
    shapes["volume"] = shapes["low"] + '<path d="M18 5q7 7 0 14"/>'
    arc = '<path d="M4 12a8 8 0 1 0 8-8H9m3-2L9 4l3 3"/>'
    digits = '<path stroke-width="1.35" d="M8 11l1-1v5m4-5c-2 0-2 5 0 5s2-5 0-5Z"/>'
    shapes["back"] = arc + digits
    shapes["forward"] = '<g transform="translate(24 0) scale(-1 1)">'+arc+'</g>'+digits
    color = "#ffffff" if name in ("play","pause") else "#e5ecfa"
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" stroke="{color}" '
           'fill="none" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">'
           + shapes[name].replace("currentColor",color) + '</svg>')
    image = QPixmap(48,48)
    image.fill(Qt.transparent)
    with QPainter(image) as painter:
        QSvgRenderer(svg.encode()).render(painter)
    image.setDevicePixelRatio(2)
    return QIcon(image)


class SeekBar(QSlider):
    def __init__(self):
        super().__init__(Qt.Horizontal)
        self.scale = 1
        self.setMouseTracking(True)
        self.setAccessibleName("Thanh thời gian")

    def at(self, event):
        opts = QStyleOptionSlider()
        self.initStyleOption(opts)
        handle = self.style().subControlRect(QStyle.CC_Slider,opts,QStyle.SC_SliderHandle,self).width()
        return QStyle.sliderValueFromPosition(0,self.maximum(),round(event.position().x()-handle/2),
                                              max(1,self.width()-handle),opts.upsideDown)

    def mousePressEvent(self,event):
        if event.button()!=Qt.LeftButton:
            return super().mousePressEvent(event)
        self.setSliderDown(True)
        self.setSliderPosition(self.at(event))
        event.accept()

    def mouseMoveEvent(self,event):
        if self.isSliderDown():
            self.setSliderPosition(self.at(event))
        else:
            QToolTip.showText(event.globalPosition().toPoint(),clock(self.at(event)*self.scale),self)
        event.accept()

    def mouseReleaseEvent(self,event):
        if event.button()==Qt.LeftButton and self.isSliderDown():
            self.setSliderPosition(self.at(event))
            self.setSliderDown(False)
            event.accept()
        else:
            super().mouseReleaseEvent(event)


class Stage(QGraphicsView):
    toggle = Signal()
    fullscreen = Signal()
    activity = Signal()
    volume = Signal(int)

    def __init__(self):
        super().__init__()
        self.setScene(QGraphicsScene(self))
        self.setBackgroundBrush(QColor("#05070b"))
        self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.NoFocus)
        self.items_video = []
        self.ignore_release = False
        self.click = QTimer(self, singleShot=True, interval=210)
        self.click.timeout.connect(self.toggle)

    def add_video(self):
        item = QGraphicsVideoItem()
        item.setAspectRatioMode(Qt.KeepAspectRatio)
        item.setVisible(False)
        self.scene().addItem(item)
        self.items_video.append(item)
        self.fit()
        return item

    def fit(self):
        size = self.viewport().size()
        self.scene().setSceneRect(0,0,size.width(),size.height())
        for item in self.items_video:
            item.setSize(QSizeF(size))

    def resizeEvent(self,event):
        super().resizeEvent(event)
        self.fit()

    def mouseMoveEvent(self,event):
        self.activity.emit()

    def mouseReleaseEvent(self,event):
        self.activity.emit()
        if event.button()==Qt.LeftButton:
            if not self.ignore_release:
                self.click.start()
            self.ignore_release = False

    def mouseDoubleClickEvent(self,event):
        if event.button()==Qt.LeftButton:
            self.click.stop()
            self.ignore_release = True
            self.fullscreen.emit()

    def wheelEvent(self,event):
        if event.angleDelta().y():
            self.volume.emit(5 if event.angleDelta().y()>0 else -5)
        event.accept()


STYLE = """
QDialog#libraryPlayer,QGraphicsView {background:#05070b;border:0}
QFrame#header {background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 rgba(9,14,24,222),stop:1 rgba(9,14,24,0));border:0}
QFrame#panel {background:rgba(14,20,32,242);border:1px solid rgba(148,163,184,55);border-radius:16px}
QLabel {color:#eef2fa;background:transparent;border:0;padding:0}
QLabel#title {font-size:15px;font-weight:750;color:#f8fafc}
QLabel#chapter,QLabel#badge {font-size:11px;font-weight:700;border-radius:7px;padding:5px 11px}
QLabel#chapter {background:rgba(14,165,233,34);border:1px solid rgba(125,211,252,55);color:#7dd3fc}
QLabel#badge {background:rgba(99,102,241,48);border:1px solid rgba(165,180,252,75);color:#a5b4fc}
QLabel#time {font-size:12px;font-weight:600;color:#cbd5e1}
QLabel#hint {font-size:11px;color:#94a3b8}
QLabel#osd {font-size:14px;font-weight:700;border-radius:12px;background:rgba(10,16,30,216);padding:11px 20px}
QPushButton,QComboBox {background:transparent;color:white;border:1px solid transparent;padding:0;border-radius:10px}
QPushButton:hover,QComboBox:hover {background:#26324b;border-color:#596783}
QPushButton:pressed {background:#384665}
QPushButton#primary {background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #6366f1,stop:1 #4f46e5);border:1px solid #818cf8;border-radius:21px}
QPushButton#primary:hover {background:#777aff}
QPushButton#exit:hover {background:#9f3347}
QComboBox {font-size:12px;font-weight:750;padding-left:6px}
QComboBox::drop-down {border:0;width:0}
QComboBox QAbstractItemView {color:#eef2fa;background:#121b2b;selection-background-color:#3730a3}
QSlider {background:transparent;padding:0;border:none}
QSlider::groove:horizontal {height:5px;background:#364157;border-radius:2px}
QSlider::sub-page:horizontal {border-radius:2px;background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #6366f1,stop:1 #38bdf8)}
QSlider::handle:horizontal {background:#f8fafc;width:14px;border:2px solid #6366f1;margin:-5px 0;border-radius:7px}
QSlider#volume::sub-page:horizontal {background:#818cf8}
QSlider#volume::handle:horizontal {width:12px;margin:-4px 0;border-radius:6px}
"""
