from PySide6.QtCore import Qt, QPoint, QRect, QPointF, QRectF,QSize
from PySide6.QtGui import QPainter,QColor,QPen,QBrush,QPolygonF,QRadialGradient,QPixmap
from PySide6.QtWidgets import QWidget
from picture_model import blank, pixelate, Layer
import math

class Canvas(QWidget):
    def __init__(self,owner):
        super().__init__()
        self.ui=owner
        self.setMouseTracking(True)
        self.setMinimumSize(120,100)
        self.setFocusPolicy(Qt.StrongFocus)
        self.square=QPixmap(24,24)
        self.square.fill(QColor("#313a4a"))
        with QPainter(self.square) as p:
            for n in (0,12):p.fillRect(n,n,12,12,QColor("#465064"))
        self.clear()

    def clear(self):
        self.selection=QRect()
        self.crop=QRect()
        self.anchor=None
        self.offset=QPointF()
        self.zoom=0.
        self.drag=None
        self.source=self.img=None
        self.refresh()

    def refresh(self):
        self.cache=None
        self.update()

    def origin(self):
        return QPointF((self.width()-self.ui.doc.size.width()*self.factor())/2,
                       (self.height()-self.ui.doc.size.height()*self.factor())/2)+self.offset

    def factor(self):
        size=self.ui.doc.size
        return self.zoom or min((self.width()-32)/size.width(),(self.height()-32)/size.height(),1.)

    def pos_doc(self,e):
        return ((e.position()-self.origin())/self.factor()).toPoint()

    def zoom_to(self,factor,center=None):
        if not self.ui.doc:return
        if factor:
            at=center or QPointF(self.rect().center())
            old=(at-self.origin())/self.factor()
            self.zoom=max(.025,min(16.,factor))
            self.offset+=at-self.origin()-old*self.factor()
        else:
            self.zoom=0.
            self.offset=QPointF()
        self.update()

    def wheelEvent(self,e):
        if self.ui.doc:self.zoom_to(self.factor()*(1.15 if e.angleDelta().y()>0 else 1/1.15),e.position())

    def grip_points(self,r):
        return [r.topLeft(),QPoint(r.center().x(),r.top()),r.topRight(),QPoint(r.right(),r.center().y()),
                r.bottomRight(),QPoint(r.center().x(),r.bottom()),r.bottomLeft(),QPoint(r.left(),r.center().y())]

    def paintEvent(self,e):
        ui=self.ui
        d=ui.doc
        if not d:return
        f=self.factor()
        ui.percent.setText(f"{round(f*100)}%")
        with QPainter(self) as p:
            p.translate(self.origin())
            p.scale(f,f)
            r=QRect(QPoint(),d.size)
            p.setClipRect(r)
            p.fillRect(r,QBrush(self.square))
            p.setRenderHint(QPainter.SmoothPixmapTransform,f<1.)
            if self.cache is None:self.cache=d.result()
            p.drawImage(0,0,self.cache)
            if self.drag=="shape":self.shape(p,False)
            p.setClipping(False)
            box=QRect()
            handles=[]
            if ui.tool=="crop":
                box=self.crop
                handles=self.grip_points(box)
                from PySide6.QtGui import QRegion
                p.setClipRegion(QRegion(r).subtracted(QRegion(box)))
                p.fillRect(r,QColor(0,0,0,140))
                p.setClipping(False)
            elif ui.tool=="select":box=self.selection
            elif ui.tool in ("move","text") and d.layer.visible and (d.layer.text or d.layer.bounds()!=r):
                box=d.layer.bounds()
                if d.layer.text:handles=self.grip_points(box)[::2]
            if not box.isEmpty():
                p.setPen(QPen(QColor("#66e0ff"),1.5/f,Qt.DashLine))
                p.drawRect(box)
                for a in handles:p.fillRect(QRectF(a.x()-4/f,a.y()-4/f,8/f,8/f),QColor("#66e0ff"))
            if ui.tool=="clone" and self.anchor is not None:
                p.setPen(QPen(Qt.white,1/f))
                p.drawEllipse(QPointF(self.anchor),6/f,6/f)

    def mouseDoubleClickEvent(self,e):
        if self.ui.doc and self.ui.doc.layer.text:
            self.ui.choose("text")
            self.ui.body.setFocus()
            self.ui.body.selectAll()

    def mousePressEvent(self,e):
        ui=self.ui
        d=ui.doc
        if not d:return
        self.setFocus()
        self.start=self.last=self.pos_doc(e)
        self.drag=None
        if e.button()==Qt.MiddleButton or e.modifiers()&Qt.ControlModifier:
            self.drag="pan"
            self.pan=e.position()-self.offset
            return
        if e.button()!=Qt.LeftButton:return
        t=ui.tool
        pt=self.start
        if t=="crop":
            self.prior=QRect(self.crop)
            self.handle=next((i for i,a in enumerate(self.grip_points(self.crop)) if (a-pt).manhattanLength()*self.factor()<11),-1)
            self.drag="crop"
            return
        if not QRect(QPoint(),d.size).contains(pt):return
        if t=="select":
            self.drag=t
            self.selection=QRect(pt,pt)
            self.update()
            return
        if t in ("move","text"):
            if d.layer.text and d.layer.visible and not d.layer.locked:
                if any((pt-a).manhattanLength()*self.factor()<12 for a in self.grip_points(d.layer.bounds())[::2]):
                    self.drag="size"
                    self.center=d.layer.bounds().center()
                    self.initial=d.layer.text["size"]
                    ui.push()
                    return
            for i in reversed(range(len(d.layers))):
                l=d.layers[i]
                loc=pt-QPoint(l.x,l.y)
                if l.visible and l.image.valid(loc) and (l.text or l.image.pixelColor(loc).alpha()>4):
                    d.index=i
                    ui.sync()
                    if not l.locked:self.drag="pending"
                    return
            return
        if d.layer.locked:return ui.note("Mở khóa layer trước khi sửa.")
        if t=="bg":
            ui.remove_bg(pt)
            return
        if t=="clone" and (e.modifiers()&Qt.AltModifier or self.ui.pick.isChecked() or self.anchor is None):
            self.anchor=pt
            self.ui.pick.setChecked(False)
            self.update()
            return
        if t not in ("brush","erase","clone","shape"):return
        ui.push()
        if d.layer.text:d.add(Layer("Nét vẽ",blank(d.size)))
        self.drag=t
        self.img=d.raster()
        self.source=self.img.copy() if t=="clone" else None
        if t!="shape":self.stroke(pt)
        self.refresh()

    def stroke(self,to):
        u=self.ui
        radius=u.brush_size/2
        delta=to-self.last
        steps=max(1,math.ceil(math.hypot(delta.x(),delta.y())/max(.8,radius*.35)))
        side=math.ceil(radius)*2+2
        stamp=blank(QRect(0,0,side,side).size())
        with QPainter(stamp) as pen:
            pen.setRenderHint(QPainter.Antialiasing)
            pen.setPen(Qt.NoPen)
            c=QColor(u.color)
            if u.soft:
                g=QRadialGradient(side/2,side/2,radius)
                g.setColorAt(.2,c)
                c.setAlpha(0)
                g.setColorAt(1,c)
                pen.setBrush(g)
            else:pen.setBrush(c)
            pen.drawEllipse(QPointF(side/2,side/2),radius,radius)
        with QPainter(self.img) as p:
            p.setOpacity(u.strength/100)
            if self.drag=="erase":p.setCompositionMode(QPainter.CompositionMode_DestinationOut)
            for j in range(1,steps+1):
                pt=self.last+delta*(j/steps)
                tile=stamp
                if self.drag=="clone":
                    tile=blank(stamp.size())
                    with QPainter(tile) as q:
                        q.drawImage(QPoint(side//2,side//2)-(self.anchor+pt-self.start),self.source)
                        q.setCompositionMode(QPainter.CompositionMode_DestinationIn)
                        q.drawImage(0,0,stamp)
                p.drawImage(pt-QPoint(side//2,side//2),tile)

    def shape(self,p,finish):
        u=self.ui
        r=QRect(self.start,self.last).normalized()
        p.setOpacity(u.strength/100)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(u.color),u.brush_size,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
        if u.shape==0:
            a=math.atan2(self.last.y()-self.start.y(),self.last.x()-self.start.x())
            p.drawLine(self.start,self.last)
            for angle in (a+.55,a-.55):
                p.drawLine(QPointF(self.last),QPointF(self.last)-QPointF(math.cos(angle),math.sin(angle))*max(18,u.brush_size*2.5))
        elif u.shape==1:p.drawRect(r)
        else:
            p.setPen(QPen(Qt.white,1/self.factor(),Qt.DashLine))
            p.drawRect(r)
        p.setOpacity(1)

    def mouseMoveEvent(self,e):
        u=self.ui
        if not u.doc:return
        pt=self.pos_doc(e)
        if not self.drag:
            u.note(f"X {pt.x()}   Y {pt.y()}  ·  {u.doc.layer.name}")
            return
        if self.drag=="pan":
            self.offset=e.position()-self.pan
            self.update()
            return
        d=u.doc
        bounds=QRect(QPoint(),d.size)
        if self.drag=="select":self.selection=QRect(self.start,pt).normalized().intersected(bounds)
        elif self.drag=="crop":
            r=QRect(self.prior)
            i=self.handle
            if i==-1:
                r.translate(pt-self.start)
                r.moveLeft(max(0,min(r.left(),d.size.width()-r.width())))
                r.moveTop(max(0,min(r.top(),d.size.height()-r.height())))
            else:
                if i in (0,6,7):r.setLeft(pt.x())
                if i in (2,3,4):r.setRight(pt.x())
                if i in (0,1,2):r.setTop(pt.y())
                if i in (4,5,6):r.setBottom(pt.y())
                r=r.normalized().intersected(bounds)
                if u.aspect:
                    size=QSize(int(u.aspect*10000),10000).scaled(r.size(),Qt.KeepAspectRatio)
                    pivot=r.bottomRight()
                    r.setSize(size)
                    if i in (0,6,7):r.moveRight(pivot.x())
                    if i in (0,1,2):r.moveBottom(pivot.y())
            if min(r.width(),r.height())>=4:self.crop=r
        elif self.drag in ("pending","move"):
            if pt==self.last:return
            if self.drag=="pending":
                u.push()
                self.drag="move"
            d.layer.x+=pt.x()-self.last.x()
            d.layer.y+=pt.y()-self.last.y()
            self.refresh()
        elif self.drag=="size":
            ratio=(pt-self.center).manhattanLength()/max(1,(self.start-self.center).manhattanLength())
            d.layer.text["size"]=min(260,max(12,round(self.initial*ratio)))
            d.layer.render_text()
            self.refresh()
        elif self.drag in ("brush","erase","clone"):
            self.stroke(pt)
            self.refresh()
        self.last=pt
        self.update()

    def mouseReleaseEvent(self,e):
        if self.drag=="shape":
            if self.ui.shape==2:pixelate(self.img,QRect(self.start,self.last).normalized())
            else:
                with QPainter(self.img) as p:self.shape(p,True)
        if self.drag not in (None,"pan","pending"):self.ui.sync()
        self.source=self.img=None
        self.drag=None
