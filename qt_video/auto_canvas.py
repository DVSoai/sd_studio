from PySide6.QtCore import Qt, QPointF, QRectF, Signal
from PySide6.QtGui import QColor, QPen, QPainterPath, QPainter, QFont, QBrush
from PySide6.QtWidgets import QGraphicsView,QGraphicsScene,QGraphicsItem,QGraphicsPathItem
from auto_graph import PORTS, NAMES, IO

COLORS=dict(zip("fvsaptc",("#42c989","#549ff6","#efa841","#34c7bb","#b276e6","#919ebb","#46bf86")))

COLORS.update(e='#9bbdff',y='#42c989',n='#f68492')

class Block(QGraphicsItem):
    def __init__(self,view,n):
        super().__init__()
        self.view,self.n=view,n
        self.k=n["kind"]
        self.h=block_height(self.k)
        self.setPos(n["x"],n["y"])
        self.setFlags(QGraphicsItem.ItemIsMovable|QGraphicsItem.ItemIsSelectable|QGraphicsItem.ItemSendsGeometryChanges)
        self.setCursor(Qt.OpenHandCursor)

    def boundingRect(self):
        return QRectF(-9,-3,318,self.h+6)

    def port(self,side,p):
        return QPointF(300*side,78+max(0,IO[self.k][side].find(p))*28)

    def paint(self,p,option,widget=None):
        p.setPen(QPen(QColor("#8d96ff" if self.isSelected() else "#33405a"),2))
        p.setBrush(QColor("#151c2b"))
        p.drawRoundedRect(QRectF(0,0,300,self.h),11,11)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#253938" if self.k in ("start","schedule") else "#233047"))
        p.drawRoundedRect(QRectF(2,2,296,41),9,9)
        p.setPen(QColor("#f2f5ff"))
        def font(points):
            f=QFont("Segoe UI",points)
            f.setHintingPreference(QFont.PreferNoHinting)
            p.setFont(f)
        def line(rect,text,alignment=Qt.AlignLeft):
            p.drawText(rect,alignment|Qt.AlignVCenter,p.fontMetrics().elidedText(text,Qt.ElideRight,int(rect.width())))
        font(16)
        self.view.icon(self.k).paint(p,13,10,23,23)
        line(QRectF(44,8,244,28),NAMES[self.k])
        font(11)
        p.setPen(QColor("#b3bdcd"))
        subtitles={"start":"Chạy khi bấm nút","done":"Kết thúc quy trình","dub":"Dịch · tạo giọng · căn thời gian",
                   "stt":"Nhận dạng lời thoại","video":"Chọn một hoặc nhiều video","youtube":"YouTube Data API · OAuth",
                   "tiktok":"TikTok Direct Post","facebook":"Facebook Reels","render":"Xuất timeline SD Studio thành video",
                   "library-save":"Lưu video hoàn chỉnh · ghi nhận Kho","library-last":"Chỉ video của mục hiện tại · không chọn lại"}
        subtitles.update({"folder":"Lấy video trong thư mục","srt":"Tệp phụ đề hoặc văn bản","audio":"Chọn tệp âm thanh",
                          "project":"Chọn dự án Edit","schedule":"Chạy tự động theo lịch","translate":"Theo cấu hình chung · giữ mốc phụ đề",
                          "review-ai":"Viết lời dẫn · tạo giọng · dựng timeline","edit":"Video + phụ đề + âm thanh → dự án",
                          "convert":"MP4 · H.264 · AAC","save":"Lưu tệp nhận được","condition":"Rẽ nhánh theo điều kiện",
                          "tts":"Tạo giọng từ văn bản hoặc phụ đề","episodes":"Hồng quả / Huolong","download-episodes":"Giữ đúng bộ và số tập"})
        line(QRectF(16,46,268,19),subtitles.get(self.k,""))
        font(12)
        for side,ports in enumerate(IO[self.k]):
            for key in ports:
                pos=self.port(side,key)
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(COLORS[key]))
                p.drawEllipse(pos,6,6)
                p.setPen(QColor("#d0daec"))
                name="Tất cả" if side and key=="f" else PORTS[key]
                if self.k=="done" and key=="s":name="SRT đầu vào"
                if self.k=="render" and side and key=="v":name="Video đầu ra"
                line(QRectF(152 if side else 16,pos.y()-11,132,22),name,Qt.AlignRight if side else Qt.AlignLeft)
        font(9)
        value=str(self.n["value"]).replace("\n"," · ")
        detail=self.view.status.get(self.n["id"]) or value or ("Chưa chọn nguồn" if self.k in ("video","audio","folder","srt") else "")
        p.setPen(QColor("#e4868b" if detail=="Lỗi" else "#80bea9"))
        line(QRectF(16,self.h-23,268,17),detail)

    def itemChange(self,change,value):
        if change==QGraphicsItem.ItemPositionHasChanged and self.scene():self.view.lines()
        return super().itemChange(change,value)

def curve(a,b):
    path=QPainterPath(a)
    delta=min(140 if b.x()<a.x() else 240,max(44,abs(a.x()-b.x())*.48))
    path.cubicTo(a+QPointF(delta,0),b-QPointF(delta,0),b)
    return path

MIME="application/x-sd-auto-node"


def block_height(kind):
    return max(132,96+28*max(map(len,IO[kind])))


class Canvas(QGraphicsView):
    dropped=Signal(str,object)
    selected=Signal(object)
    changed=Signal()
    zoomed=Signal(str)
    message=Signal(str)
    def __init__(self,icon):
        super().__init__()
        self.icon=icon
        self.status={}
        self.setScene(QGraphicsScene(self))
        self.setRenderHint(QPainter.Antialiasing)
        self.setDragMode(QGraphicsView.ScrollHandDrag)
        self.setAcceptDrops(True)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setStyleSheet("QGraphicsView {border:0;background:#0d121c}")
        self.blocks={}
        self.wires=[]
        self.pending=None
        self.move=None

    def drawBackground(self,p,rect):
        p.fillRect(rect,QColor("#0d121c"))
        p.setPen(QPen(QColor("#25334a"),1.6))
        step=32 if self.transform().m11()>.3 else 96
        points=[QPointF(x,y) for x in range(int(rect.left()//step)*step,int(rect.right()),step)
                for y in range(int(rect.top()//step)*step,int(rect.bottom()),step)]
        if points:p.drawPoints(points)

    def load(self,nodes):
        self.pending=self.move=None
        self.scene().clear()
        self.blocks={}
        self.wires=[]
        for n in nodes:
            b=Block(self,n)
            self.scene().addItem(b)
            self.blocks[n["id"]]=b
        for b in self.blocks.values():
            for port,parent in b.n["inputs"].items():
                a=self.blocks[parent]
                key=port if port in IO[a.k][1] else next(iter(IO[a.k][1]),"f")
                if a.k=="condition":key=b.n.get("branches",{}).get(port,"y")
                wire=QGraphicsPathItem()
                wire.setZValue(-1)
                wire.setPen(QPen(QColor(COLORS[key]),2.3))
                self.scene().addItem(wire)
                self.wires.append((wire,a,key,b,port))
        self.lines()
        self.scene().setSceneRect(self.scene().itemsBoundingRect().adjusted(-2000,-2000,2000,2000))

    def lines(self):
        for wire,a,key,b,port in self.wires:
            wire.setPath(curve(a.pos()+a.port(1,key),b.pos()+b.port(0,port)))

    def fit(self):
        self.resetTransform()
        bounds=self.scene().itemsBoundingRect()
        if bounds.isEmpty():return
        view=self.viewport()
        factor=min(1.,max(1,view.width()-36)/bounds.width(),max(1,view.height()-36)/bounds.height())
        anchor=self.transformationAnchor()
        self.setTransformationAnchor(QGraphicsView.AnchorViewCenter)
        self.scale(factor,factor)
        self.centerOn(bounds.center())
        self.setTransformationAnchor(anchor)
        self.zoomed.emit(f"{factor:.0%}")

    def zoom(self,f):
        scale=self.transform().m11()
        ratio=max(.1,min(1.6,scale*f))/scale
        self.scale(ratio,ratio)
        self.zoomed.emit(f"{self.transform().m11():.0%}")

    def wheelEvent(self,e):
        if e.modifiers()&Qt.ControlModifier:
            self.zoom(1.12 if e.angleDelta().y()>0 else .89)
            e.accept()
        else:super().wheelEvent(e)

    def dragEnterEvent(self,e):
        if e.mimeData().hasFormat(MIME):e.acceptProposedAction()
        else:super().dragEnterEvent(e)

    def dragMoveEvent(self,e):
        if e.mimeData().hasFormat(MIME):e.acceptProposedAction()
        else:super().dragMoveEvent(e)

    def dropEvent(self,e):
        if not e.mimeData().hasFormat(MIME):return super().dropEvent(e)
        kind=bytes(e.mimeData().data(MIME)).decode("ascii","ignore")
        if kind not in IO or not self.isInteractive():return e.ignore()
        self.dropped.emit(kind,self.mapToScene(e.position().toPoint()))
        e.acceptProposedAction()

    def nearest(self,a,key,point):
        radius=34/max(.1,self.transform().m11())
        best=(None,None)
        for b in self.blocks.values():
            if b is a:continue
            for port in IO[b.k][0]:
                if not (port==key or port=="f" or key in ("y","n") and port=="c"):continue
                delta=b.pos()+b.port(0,port)-point
                distance=(delta.x()**2+delta.y()**2)**.5
                if distance<=radius:
                    best=(b,port)
                    radius=distance
        return best

    def hit(self,point,side):
        for b in self.blocks.values():
            for port in IO[b.k][side]:
                if (b.pos()+b.port(side,port)-point).manhattanLength()<18:return b,port
        return None,None

    def mousePressEvent(self,e):
        q=e.position().toPoint()
        obj=self.itemAt(q)
        pos=self.mapToScene(q)
        if e.button()==Qt.RightButton:
            for wire,a,key,b,port in self.wires:
                if obj==wire or (pos-b.pos()-b.port(0,port)).manhattanLength()<14:
                    del b.n["inputs"][port]
                    b.n.get("branches",{}).pop(port,None)
                    self.changed.emit()
                    return
        a,key=self.hit(pos,1)
        if a and e.button()==Qt.LeftButton:
            self.pending=(a,key,self.scene().addPath(QPainterPath(),QPen(QColor(COLORS[key]),3)))
            return
        self.move=obj if isinstance(obj,Block) else None
        self.selected.emit(self.move.n if self.move else None)
        super().mousePressEvent(e)

    def mouseMoveEvent(self,e):
        if self.pending:
            a,key,line=self.pending
            point=self.mapToScene(e.position().toPoint())
            b,port=self.nearest(a,key,point)
            if b:point=b.pos()+b.port(0,port)
            path=curve(a.pos()+a.port(1,key),point)
            if b:path.addEllipse(point,11,11)
            line.setPath(path)
        else:super().mouseMoveEvent(e)

    def mouseReleaseEvent(self,e):
        if self.pending:
            a,key,line=self.pending
            self.scene().removeItem(line)
            self.pending=None
            b,port=self.nearest(a,key,self.mapToScene(e.position().toPoint()))
            if b and a!=b and (port==key or port=="f" or (key in ("y","n") and port=="c")):
                if a.k=="condition":b.n.setdefault("branches",{})[port]=key
                else:b.n.get("branches",{}).pop(port,None)
                b.n["inputs"][port]=a.n["id"]
                self.changed.emit()
            else:self.message.emit("Nối các cổng cùng loại hoặc nối vào Đầu vào.")
            return
        super().mouseReleaseEvent(e)
        if self.move:
            b=self.move
            self.move=None
            xy=round(b.x()),round(b.y())
            if xy!=(b.n["x"],b.n["y"]):
                b.n.update(x=xy[0],y=xy[1])
                self.changed.emit()
