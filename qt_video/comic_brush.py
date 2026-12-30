"""Non-destructive retouching on a transparent page layer."""
from pathlib import Path
import uuid
from PySide6.QtCore import Qt,QPointF,QRectF,QSize
from PySide6.QtGui import QColor,QIcon,QImage,QPainter,QPainterPath,QPen,QPixmap,QAction,QKeySequence,QShortcut
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QWidget,QWidgetAction,QFormLayout,QMenu,QSpinBox,QComboBox,QColorDialog,QPushButton,QGraphicsView

# These tool glyphs are drawn by the reference app and absent from the SVG folder.
PATHS={
    "paint":"M8 14L18 3l3 3L11 17z M8 14c-6 1-2 5-6 6 5 1 9 1 9-3",
    "erase":"M3 14L14 3l7 7-10 11H8z M8 9l8 8",
    "clone":"M9 13V9a4 4 0 1 1 6 0v4l5 2v4H4v-4z M4 21h16",
    "sample":"M4 17l10-10 3 3L7 20H4z M12 5l7 7 M15 7l4-4 2 2-4 4"
}


def glyph(name,color="#f3cf7d"):
    svg=f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path fill="none" stroke="{color}" stroke-width="1.7" stroke-linejoin="round" stroke-linecap="round" d="{PATHS[name]}"/></svg>'
    pix=QPixmap(48,48)
    pix.fill(Qt.transparent)
    p=QPainter(pix)
    QSvgRenderer(svg.encode()).render(p)
    p.end()
    return QIcon(pix)


def layer(page,assets,size):
    name=page.get("overlay","")
    if name and Path(name).name==name:
        image=QImage(str(assets/name))
        if not image.isNull():
            # Retouch pixels are in page coordinates. Extend transparently as the paper grows.
            if image.size()!=size:
                canvas=QImage(size,QImage.Format_ARGB32_Premultiplied)
                canvas.fill(Qt.transparent)
                painter=QPainter(canvas)
                painter.drawImage(0,0,image)
                painter.end()
                return canvas
            return image.convertToFormat(QImage.Format_ARGB32_Premultiplied)
    image=QImage(size,QImage.Format_ARGB32_Premultiplied)
    image.fill(Qt.transparent)
    return image


class Brush:
    def __init__(self,editor):
        self.editor=editor
        self.mode=None
        self.live=None
        self.sample=None
        self.color=QColor("white")
        self.button=editor.button("","",lambda:None,45)
        self.button.setToolTip("Bút cọ · Mở menu công cụ")
        self.button.setIcon(glyph("paint","#c9c3dc"))
        self.button.setIconSize(QSize(17,17))
        menu=QMenu(self.button)
        menu.setStyleSheet("QMenu{background:#151d2c;color:#e7efff;border:1px solid #35405a;padding:4px} QMenu::item{padding:8px 24px} QMenu::item:selected{background:#283750} QLabel{color:#dbe5fd}")
        self.button.setMenu(menu)
        for name,key in [("Cọ","paint"),("Tẩy","erase"),("Sao chép màu","clone")]:
            menu.addAction(glyph(key),name,lambda checked=False,k=key:self.activate(k))
        form=QWidget()
        layout=QFormLayout(form)
        layout.setContentsMargins(9,10,9,10)
        self.shape=QComboBox()
        self.shape.addItems(["Nét tròn","Nét vuông","Nét mềm"])
        layout.addRow("Nét bút",self.shape)
        self.swatch=QPushButton("Màu")
        self.swatch.clicked.connect(self.choose)
        self.update_color()
        layout.addRow("Màu cọ",self.swatch)
        self.width=QSpinBox()
        self.alpha=QSpinBox()
        for field,label,value,limit,unit in [(self.width,"Kích thước",24,400," px"),(self.alpha,"Độ đậm",100,100,"%")]:
            field.setRange(1,limit)
            field.setSuffix(unit)
            field.setValue(value)
            layout.addRow(label,field)
        for w in [self.width,self.alpha,self.swatch,self.shape]:w.setFixedSize(115,34)
        editor_action=QWidgetAction(menu)
        editor_action.setDefaultWidget(form)
        menu.addAction(editor_action)
        menu.addAction(glyph("sample","#c9c3dc"),"Lấy mẫu mới · Bước 1",lambda:self.activate("clone"))
        menu.addAction("Thoát Bút cọ · Esc",lambda:self.activate(None))
        QShortcut(QKeySequence("Esc"),editor,activated=lambda:editor.mode(0) if editor.stack.currentWidget()==editor.reading else self.activate(None) if self.mode or editor.drawing else None,context=Qt.WidgetWithChildrenShortcut)

    def update_color(self):
        pix=QPixmap(18,18)
        pix.fill(self.color)
        self.swatch.setIcon(QIcon(pix))

    def choose(self):
        color=QColorDialog.getColor(self.color,self.editor,"Màu cọ")
        if color.isValid():
            self.color=color
            self.update_color()

    def activate(self,mode):
        e=self.editor
        if self.live is not None:
            self.live=None
            e.paint()
        self.mode=mode
        self.live=self.sample=None
        e.drawing=False
        e.canvas.setDragMode(QGraphicsView.NoDrag if mode else QGraphicsView.ScrollHandDrag)
        e.canvas.viewport().setCursor(Qt.CrossCursor if mode else Qt.OpenHandCursor)
        self.button.setIcon(glyph(mode or "paint","#f3cf7d" if mode else "#c9c3dc"))
        if mode:
            e.toggle(True)
            e.status.setText({"paint":"Cọ · Kéo để tô","erase":"Tẩy · Xóa nét cọ","clone":"Bước 1 · Nhấn để lấy mẫu"}[mode]+" · Esc để thoát")
        elif hasattr(e,"status"):e.status.setText("Đã thoát Bút cọ")

    def start(self,pt):
        e=self.editor
        if not e.canvas.sceneRect().contains(pt):return
        if self.mode=="clone" and self.sample is None:
            self.sample=pt
            e.status.setText("Bước 2 · Kéo ở vùng cần sao chép · Esc để thoát")
            return
        self.page=e.data["pages"][e.pages.currentRow()]
        self.base=layer(self.page,e.assets,e.source.size())
        self.live=self.base.copy()
        self.item=e.canvas.scene().addPixmap(QPixmap.fromImage(self.live))
        self.item.setZValue(10)
        self.last=pt
        self.offset=self.sample-pt if self.sample is not None else QPointF()
        self.source=e.display_image
        self.soft=self.shape.currentIndex()==2
        self.stroke=QPainterPath(pt)
        self.move(pt+QPointF(.01,0))

    def move(self,pt):
        if self.live is None:return
        if self.soft:
            from PySide6.QtGui import QRadialGradient
            from PySide6.QtCore import QLineF
            radius=self.width.value()/2
            diameter=self.width.value()+2
            segment=QLineF(self.last,pt)
            stamp=QImage(diameter,diameter,QImage.Format_ARGB32_Premultiplied)
            painter=QPainter(self.live)
            try:
                if self.mode=="erase":painter.setCompositionMode(QPainter.CompositionMode_DestinationOut)
                steps=max(1,round(segment.length()/max(1,radius*.3)))
                center=QPointF(diameter/2,diameter/2)
                for j in range(1,steps+1):
                    target=segment.pointAt(j/steps)-center
                    stamp.fill(Qt.transparent)
                    p=QPainter(stamp)
                    try:
                        if self.mode=="clone":p.drawImage(-target-self.offset,self.source)
                        else:p.fillRect(stamp.rect(),self.color)
                        p.setCompositionMode(QPainter.CompositionMode_DestinationIn)
                        mask=QRadialGradient(center,radius)
                        mask.setColorAt(0,QColor(0,0,0,round(255*self.alpha.value()/100)))
                        mask.setColorAt(1,Qt.transparent)
                        p.fillRect(stamp.rect(),mask)
                    finally:p.end()
                    painter.drawImage(target,stamp)
            finally:painter.end()
            self.last=pt
            self.item.setPixmap(QPixmap.fromImage(self.live))
            return
        self.stroke.lineTo(pt)
        self.live=self.base.copy()
        p=QPainter(self.live)
        try:
            p.setRenderHint(QPainter.Antialiasing)
            p.setOpacity(self.alpha.value()/100)
            if self.mode=="erase":p.setCompositionMode(QPainter.CompositionMode_DestinationOut)
            pen=QPen(self.color,self.width.value())
            pen.setCapStyle(Qt.SquareCap if self.shape.currentIndex() else Qt.RoundCap)
            pen.setJoinStyle(Qt.RoundJoin)
            if self.mode=="clone":
                from PySide6.QtGui import QPainterPathStroker
                p.setClipPath(QPainterPathStroker(pen).createStroke(self.stroke))
                p.drawImage(-self.offset,self.source)
            else:
                p.setPen(pen)
                p.drawPath(self.stroke)
        finally:p.end()
        self.item.setPixmap(QPixmap.fromImage(self.live))

    def finish(self):
        if self.live is None:return
        e=self.editor
        name="overlay-"+uuid.uuid4().hex+".png"
        if self.live.save(str(e.assets/name)):
            e.snapshot()
            self.page["overlay"]=name
            e.save()
        else:e.info("Không lưu được lớp cọ.")
        self.live=None
        e.paint()

