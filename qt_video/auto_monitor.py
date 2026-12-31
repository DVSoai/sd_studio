"""Auto activity, driven entirely by worker events."""
from PySide6.QtCore import Qt, QRectF, QPointF, QEvent, QObject
from PySide6.QtGui import QPainter, QPen, QColor, QShortcut
from PySide6.QtWidgets import (QApplication,QFrame,QHBoxLayout,QLabel,QPlainTextEdit,
    QProgressBar,QPushButton,QVBoxLayout,QWidget)

STAGES={"recognize":"Nhận diện","translate":"Dịch","synthesize":"Tạo giọng","mix":"Ghép âm","timeline":"Dựng timeline"}


class Graph(QWidget):
    def __init__(self):
        super().__init__()
        self.values={}
        self.setFixedHeight(140)

    def paintEvent(self,event):
        if not self.values:return
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        n=len(self.values)
        width=self.width()/n
        points=[QPointF((i+.5)*width,36+33*(i%2)) for i in range(n)]
        p.setPen(QPen(QColor("#71849f"),1.4,Qt.DashLine))
        for a,b in zip(points,points[1:]):
            p.drawLine(a,b)
        for i,(stage,value) in enumerate(self.values.items()):
            pt=points[i]
            color=QColor("#71dec9" if value==100 else "#c5a5fa" if value>=0 else "#71849f")
            p.setPen(QPen(QColor("#455b76"),3))
            p.setBrush(QColor("#182332"))
            p.drawEllipse(pt,26,26)
            if value>0:
                p.setPen(QPen(color,3))
                p.drawArc(QRectF(pt.x()-26,pt.y()-26,52,52),1440,-round(57.6*value))
            p.setPen(color)
            def line(y,text):
                p.drawText(QRectF(pt.x()-width/2,pt.y()+y,width,20),Qt.AlignCenter,text)
            line(-10,str(i+1) if value<0 else str(value)+"%")
            line(30,self.labels[stage])
            line(48,"Hoàn tất" if value==100 else "Chờ" if value<0 else "Đang chạy")
        p.end()


class Monitor(QFrame):
    def __init__(self):
        super().__init__()
        self.setObjectName("autoSpeechMonitor")
        self.setStyleSheet("""
QFrame#autoSpeechMonitor {background:#192535;border-radius:9px}
QFrame#autoSpeechMonitor QLabel {background:transparent;color:#cbd5e1}
QFrame#autoSpeechMonitor QProgressBar {background:#2c3c52;border:none}
QFrame#autoSpeechMonitor QProgressBar::chunk {background:#ae8eeb}
QFrame#autoSpeechMonitor QPlainTextEdit {background:#121d2b;border:1px solid #34465e;border-radius:8px;padding:6px}
""")
        l=QVBoxLayout(self)
        h=QHBoxLayout()
        self.title=QLabel("Tiến độ tệp / bước")
        self.file=QLabel()
        self.file.setTextFormat(Qt.PlainText)
        self.file.setMinimumWidth(0)
        self.status=QLabel("Chờ tác vụ")
        h.addWidget(self.title)
        h.addWidget(self.file,1)
        h.addWidget(self.status)
        l.addLayout(h)
        self.graph=Graph()
        self.graph.hide()
        l.addWidget(self.graph)
        self.bar=QProgressBar()
        self.bar.setFixedHeight(6)
        self.bar.setTextVisible(False)
        l.addWidget(self.bar)
        h=QHBoxLayout()
        h.addWidget(QLabel("Nhật ký hoạt động"),1)
        toggle=QPushButton("Thu gọn")
        self.log=QPlainTextEdit(readOnly=True)
        self.log.setMaximumBlockCount(500)
        self.log.setFixedHeight(83)
        def flip():
            self.log.setVisible(self.log.isHidden())
            toggle.setText("Mở rộng" if self.log.isHidden() else "Thu gọn")
        toggle.clicked.connect(flip)
        h.addWidget(toggle)
        l.addLayout(h)
        l.addWidget(self.log)
        self.key=""
        self.busy=False

    def start(self,graph):
        self.nodes={node["id"]:node for node in graph["nodes"]}
        self.log.clear()
        self.file.clear()
        self.title.setText("Tiến độ tệp / bước")
        self.graph.hide()
        self.status.setText("Đang chuẩn bị")
        self.key=""
        self.bar.setValue(0)
        self.show()

    def receive(self,event):
        status=event.get("status","")
        if event.get("kind"):
            self.key=event["key"]
            self.busy=True
            kind=event["kind"]
            self.file.setText(f'  Tệp {event["index"]}/{event["total"]} · {event["file"][:52]}')
            self.title.setText("Tiến độ tệp / bước · "+event["step"])
            self.graph.setVisible(kind in ("dub","review-ai"))
            self.graph.labels=dict(STAGES)
            if kind=="review-ai":
                self.graph.labels["translate"]="Viết lời dẫn"
            current=self.nodes[self.key.split(":")[0]]
            hidden=set()
            pending=list(current["inputs"].values())
            visited=set()
            while pending:
                i=pending.pop()
                if i in visited:continue
                visited.add(i)
                node=self.nodes[i]
                if node["kind"] in ("stt","srt"):hidden.add("recognize")
                if node["kind"].startswith("translate"):hidden.add("translate")
                pending.extend(node["inputs"].values())
            if kind=="dub" and not current["options"].get("translate",True):
                hidden.add("translate")
            self.graph.values={k:-1 for k in STAGES if k not in hidden} if kind in ("dub","review-ai") else {}
            self.graph.update()
            self.bar.setValue(0)
        if status:
            self.status.setText(status)
            self.log.appendPlainText(f'{event["step"]} · {event["file"]} · {status}')
            if status in ("Hoàn tất","Đã xử lý","Bỏ qua","Lỗi"):
                self.busy=False
                if status!="Lỗi":
                    self.bar.setValue(100)
                    for k in self.graph.values:self.graph.values[k]=100
                    self.graph.update()
        if event.get("message"):
            self.log.appendPlainText(event["message"][:600])
        stage=event.get("phase")
        if stage:
            value=max(0,min(100,int(event.get("percent",0))))
            if self.graph.isHidden():
                self.bar.setValue(max(self.bar.value(),value))
            elif stage in self.graph.values:
                for k in self.graph.values:
                    if k==stage:
                        self.graph.values[k]=max(self.graph.values[k],value)
                        break
                    self.graph.values[k]=100
                percent=sum(max(0,v) for v in self.graph.values.values())/len(self.graph.values)
                self.bar.setValue(max(self.bar.value(),min(99,round(percent))))
                self.graph.update()

    def finish(self,result):
        self.status.setText(result)
        self.log.appendPlainText(result)
        self.busy=False
        if result=="Hoàn tất":self.bar.setValue(100)


class RunGuard(QObject):
    """Keep Auto controls and window management available, restore prior button states."""
    def __init__(self,page):
        super().__init__(page)
        self.page=page
        self.locked=False
        self.disabled=[]

    def set_running(self,value):
        if value==self.locked:return
        self.locked=value
        page=self.page
        if value:
            for i in (0,4):
                w=page.stack.widget(i)
                if w.isEnabled():
                    self.disabled.append(w)
                    w.setEnabled(False)
            host=page.host
            if isinstance(host,QWidget):
                for b in host.findChildren(QPushButton):
                    if not page.isAncestorOf(b) and b.isVisible() and b.isEnabled() and b.text()!="Auto" and b.objectName() not in ("windowButton","close"):
                        self.disabled.append(b)
                        b.setEnabled(False)
            QApplication.instance().installEventFilter(self)
        else:
            QApplication.instance().removeEventFilter(self)
            for w in self.disabled:
                try:w.setEnabled(True)
                except RuntimeError:pass
            self.disabled.clear()

    def eventFilter(self,obj,event):
        if not self.locked or event.type() not in (QEvent.MouseButtonPress,QEvent.MouseButtonDblClick,
                QEvent.MouseButtonRelease,QEvent.KeyPress,QEvent.Shortcut,QEvent.ShortcutOverride,QEvent.Wheel,QEvent.Drop):
            return False
        w=obj.parent() if isinstance(obj,QShortcut) else obj
        if not isinstance(w,QWidget) or not isinstance(self.page.host,QWidget):return False
        if not self.page.host.isAncestorOf(w) or self.page.isAncestorOf(w):return False
        return w.window()==self.page.host and w.objectName() not in ("windowButton","close","title")
