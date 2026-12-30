import heapq
from PySide6.QtCore import Qt, QRectF, Signal
from PySide6.QtGui import QPainter, QPainterPath, QFont, QColor, QPen, QFontMetricsF
from PySide6.QtWidgets import QWidget, QAbstractScrollArea
from subtitle_document import MAX_MS, stamp


class Timeline(QAbstractScrollArea):
    seek = Signal(int)
    select = Signal(int)
    trim = Signal(int,int,int)

    def __init__(self):
        super().__init__()
        self.setAccessibleName("Timeline phụ đề")
        self.setMinimumHeight(105)
        self.viewport().setMouseTracking(True)
        self.scale = .08
        self.position = self.duration = 0
        self.selected = -1
        self.drag = self.ghost = None
        self.media = ''
        self.snap = True
        self.rows = []
        self.lanes = []
        self.count = 0

    def arrange(self, rows):
        self.rows = rows
        self.lanes = [0]*len(rows)
        busy, free = [], []
        self.count = 0
        for index in sorted(range(len(rows)),key=lambda i:rows[i].start):
            cue = rows[index]
            while busy and busy[0][0] <= cue.start:
                heapq.heappush(free,heapq.heappop(busy)[1])
            lane = heapq.heappop(free) if free else self.count
            self.count = max(self.count,lane+1)
            self.lanes[index] = lane
            heapq.heappush(busy,(cue.end,lane))
        self.bounds()

    def bounds(self):
        end = max(self.duration, max((r.end for r in self.rows),default=0))
        width = round(min(MAX_MS,max(30000,end+8000))*self.scale)
        height = self.count*34 + (36 if self.media else 0) + 30
        for bar,length,size in [(self.horizontalScrollBar(),width,self.viewport().width()),
                                (self.verticalScrollBar(),height,self.viewport().height())]:
            bar.setPageStep(size)
            bar.setRange(0,max(0,length-size))
        self.viewport().update()

    def resizeEvent(self,e):
        super().resizeEvent(e)
        self.bounds()

    def scrollContentsBy(self,*args):
        self.viewport().update()

    def zoom(self,value):
        delta = self.position*self.scale-self.horizontalScrollBar().value()
        self.scale = value/1000
        self.bounds()
        self.horizontalScrollBar().setValue(round(self.position*self.scale-delta))

    def box(self,i):
        c = self.rows[i]
        a,b = self.ghost if self.ghost and self.drag[0]==i else (c.start,c.end)
        y = 32+(36 if self.media else 0)+self.lanes[i]*34-self.verticalScrollBar().value()
        return QRectF(a*self.scale-self.horizontalScrollBar().value(),y,max(5,(b-a)*self.scale),30)

    def paintEvent(self,e):
        p = QPainter(self.viewport())
        w,h = self.viewport().width(),self.viewport().height()
        x = self.horizontalScrollBar().value()
        p.fillRect(0,0,w,h,QColor('#0e131e'))
        p.fillRect(0,0,w,30,QColor('#1d293e'))
        step = next(t for t in [100,200,500,1000,2000,5000,10000,30000] if t*self.scale>=72)
        for t in range(int(x/self.scale//step)*step,int((x+w)/self.scale)+1,step):
            px = round(t*self.scale-x)
            p.setPen(QColor('#34435a'))
            p.drawLine(px,21,px,h)
            p.setPen(QColor('#9aabc2'))
            p.drawText(px+5,19,stamp(t)[:8 if step>=1000 else 10])
        p.save()
        p.setClipRect(0,30,w,h-30)
        if self.media:
            y = 32-self.verticalScrollBar().value()
            p.setBrush(QColor('#254440'))
            p.setPen(QColor('#48716c'))
            p.drawRoundedRect(QRectF(-x,y+1,round(self.duration*self.scale),28),4,4)
            p.setPen(QColor('#bcf3ef'))
            p.drawText(7,y+20,self.media)
        for i,c in enumerate(self.rows):
            r = self.box(i)
            if not r.intersects(QRectF(0,30,w,h-30)):
                continue
            p.setBrush(QColor('#434990' if i==self.selected else '#254664'))
            p.setPen(QColor('#b1bcff' if i==self.selected else '#4e82ab'))
            p.drawRoundedRect(r,4,4)
            p.setPen(QColor('#eef4ff'))
            label = p.fontMetrics().elidedText(c.text or str(i+1),Qt.ElideRight,max(0,int(r.width()-12)))
            p.drawText(r.adjusted(6,0,-6,0),Qt.AlignVCenter|Qt.TextSingleLine,label)
        p.restore()
        p.setPen(QColor('#f5c379'))
        px = round(self.position*self.scale-x)
        p.drawLine(px,0,px,h)
        p.end()

    def hit(self,pos):
        if pos.y()>=30:
            for i in reversed(range(len(self.rows))):
                r = self.box(i)
                if r.contains(pos):
                    return i, ('left' if pos.x()-r.left()<6 else 'right' if r.right()-pos.x()<6 else 'move')
        return -1,'seek'

    def time(self,e):
        return min(MAX_MS,max(0,round((e.position().x()+self.horizontalScrollBar().value())/self.scale)))

    def mousePressEvent(self,e):
        if e.button()!=Qt.LeftButton:
            return
        i,mode = self.hit(e.position())
        self.drag = (i,mode,self.time(e))
        if i>=0:
            self.select.emit(i)
        self.seek.emit(self.time(e))

    def mouseMoveEvent(self,e):
        if not self.drag:
            mode = self.hit(e.position())[1]
            self.viewport().setCursor(Qt.SizeHorCursor if mode in ('left','right') else Qt.OpenHandCursor if mode=='move' else Qt.ArrowCursor)
            return
        i,mode,origin = self.drag
        t = self.time(e)
        if i<0:
            self.seek.emit(t)
            return
        cue = self.rows[i]
        a,b = cue.start, cue.end
        value = (b if mode=='right' else a)+t-origin
        if self.snap and not e.modifiers() & Qt.AltModifier:
            value = round(value/100)*100
        if mode=='move':
            start = max(0,min(MAX_MS-(b-a),value))
            self.ghost = start,start+b-a
        elif mode=='left':
            self.ghost = max(0,min(b-20,value)),b
        else:
            self.ghost = a,min(MAX_MS,max(a+20,value))
        self.viewport().update()

    def mouseReleaseEvent(self,e):
        if self.drag and self.ghost:
            self.trim.emit(self.drag[0],*self.ghost)
        self.drag = self.ghost = None
        self.viewport().update()


class Preview(QWidget):
    def __init__(self):
        super().__init__()
        self.audio_icon = None
        self.frame = None
        self.content = ''
        self.style_data = {}
        self.setMinimumHeight(80)
        self.setAccessibleName('Khung xem trước media tham chiếu và phụ đề')

    def video(self,frame):
        self.frame = frame.toImage() if frame.isValid() else None
        self.update()

    def paintEvent(self,event):
        p = QPainter(self)
        p.fillRect(self.rect(),QColor('#111723'))
        p.setRenderHints(QPainter.Antialiasing|QPainter.SmoothPixmapTransform)
        scale = min(self.width()/1920,self.height()/1080)
        if self.frame and not self.frame.isNull():
            size = self.frame.size().scaled(self.size(),Qt.KeepAspectRatio)
            p.drawImage(QRectF((self.width()-size.width())/2,(self.height()-size.height())/2,size.width(),size.height()),self.frame)
        elif self.audio_icon:
            p.drawPixmap((self.width()-self.audio_icon.width())//2,(self.height()-self.audio_icon.height())//2,self.audio_icon)
        elif not self.content:
            p.setPen(QColor('#93a4bc'))
            p.drawText(self.rect(),Qt.AlignCenter,"Xem trước phụ đề")
        if self.content:
            p.translate((self.width()-1920*scale)/2,(self.height()-1080*scale)/2)
            p.scale(scale,scale)
            s = self.style_data
            font = QFont(s['font'])
            font.setPixelSize(s['size'])
            font.setBold(s['bold'])
            metrics = QFontMetricsF(font)
            lines = []
            for raw in self.content.splitlines():
                line = ''
                for word in raw.split():
                    if line and metrics.horizontalAdvance(line+' '+word)>1812:
                        lines.append(line)
                        line = ''
                    line = (line+' '+word).strip()
                lines.append(line)
            height = len(lines)*metrics.height()
            row,col = divmod(s['alignment']-1,3)
            y = [1080-s['margin']-height,(1080-height)/2,s['margin']][row]+metrics.ascent()
            path = QPainterPath()
            for line in lines:
                width = metrics.horizontalAdvance(line)
                path.addText([54,(1920-width)/2,1866-width][col],y,font,line)
                y += metrics.height()
            if s['outline']:
                pen = QPen(QColor(s['stroke']),2*s['outline'])
                pen.setJoinStyle(Qt.RoundJoin)
                p.strokePath(path,pen)
            p.fillPath(path,QColor(s['fill']))
        p.end()
