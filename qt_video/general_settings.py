"""Shared SD Studio preferences. Only changed keys are sent to the host."""
import base64
import json
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QShortcut
from PySide6.QtWidgets import (QDialog,QWidget,QFrame,QVBoxLayout,QHBoxLayout,QFormLayout,QLabel,
    QPushButton,QScrollArea,QStackedWidget,QComboBox,QLineEdit,QPlainTextEdit,QCheckBox,QSpinBox,
    QFileDialog,QMessageBox,QListWidget,QListWidgetItem,QAbstractItemView,QTabWidget,QInputDialog,QSizePolicy,QGroupBox)

def connection_icon(kind):
    from PySide6.QtGui import QColor,QIcon,QPainter,QPixmap,QPen
    from PySide6.QtCore import QRectF
    image=QPixmap(40,40)
    image.fill(Qt.transparent)
    p=QPainter(image)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(2,2)
    p.setPen(QPen(QColor("#b5c6e1"),1.5,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
    if kind=="paste":
        p.drawRoundedRect(QRectF(4,5,12,13),2,2)
        p.fillRect(7,4,6,3,QColor("#222f45"))
        p.drawRoundedRect(QRectF(7,2,6,5),1,1)
        p.drawLine(7,10,13,10)
        p.drawLine(7,14,12,14)
    else:
        from PySide6.QtGui import QPainterPath
        path=QPainterPath()
        path.moveTo(1,10)
        path.quadTo(10,-2,19,10)
        path.quadTo(10,22,1,10)
        p.drawPath(path)
        p.drawEllipse(QRectF(7.5,7.5,5,5))
        if kind=="hide":p.drawLine(3,2,17,18)
    p.end()
    return QIcon(image)


class ModelComboBox(QComboBox):
    def paintEvent(self,event):
        from PySide6.QtWidgets import QStylePainter,QStyleOptionComboBox,QStyle
        opt=QStyleOptionComboBox()
        self.initStyleOption(opt)
        painter=QStylePainter(self)
        painter.drawComplexControl(QStyle.CC_ComboBox,opt)
        if not self.isEditable():
            painter.drawControl(QStyle.CE_ComboBoxLabel,opt)
        else:
            from PySide6.QtGui import QColor,QPen
            painter.setRenderHint(QStylePainter.Antialiasing)
            painter.setPen(QPen(QColor("#b6c7e5"),1.4))
            x,y=self.width()-16,self.height()//2
            painter.drawLine(x-5,y-2,x,y+3)
            painter.drawLine(x,y+3,x+5,y-2)
        painter.end()

    def showPopup(self):
        screen=self.screen().availableGeometry()
        width=max(self.width(),self.view().sizeHintForColumn(0)+42)
        self.view().setMinimumWidth(min(screen.width(),width))
        super().showPopup()


PAGES=[
 ("Cấu hình AI","Nguồn AI dùng chung","settings/cpu"),
 ("Lồng tiếng","Dịch, giọng & nhịp đọc","settings/headphones"),
 ("Dịch truyện","Nguồn dịch & xử lý ảnh","settings/language"),
 ("Review phim","AI, giọng & nhịp lời dẫn","settings/movie"),
 ("Giọng đọc","TTS · Đọc văn bản","settings/volume"),
 ("Phụ đề","Nhận dạng & ngắt câu","settings/subtitles"),
 ("Tải xuống","Chất lượng & lưu trữ","settings/download"),
 ("AI MCP","Nguồn AI & thao tác","settings/plug-connected")]
STYLE="""
QDialog#prefs {background:#0e131d;color:#edf3ff}
QDialog#prefs QWidget {font:13px "Segoe UI";color:#edf3ff;background:transparent;border:0}
QDialog#prefs QFrame#panel, QDialog#prefs QListWidget {background:#141c2b;border:1px solid #27344a;border-radius:11px}
QDialog#prefs QLabel#title {font-size:21px;font-weight:700}
QDialog#prefs QLabel#section {font-size:14px;font-weight:600;color:#c7d9fc}
QDialog#prefs QLabel#hint {color:#94accd;font-size:12px}
QDialog#prefs QPushButton,QDialog#prefs QTabBar::tab {background:#222f45;border:1px solid #394e70;border-radius:8px;padding:6px 13px;min-height:19px}
QDialog#prefs QPushButton:hover,QDialog#prefs QTabBar::tab:selected {background:#2b3960;border-color:#828bff}
QDialog#prefs QPushButton#primary {background:#5752e6;border-color:#9097ff;font-weight:600}
QDialog#prefs QPushButton:disabled {color:#8190a8;background:#1b2435;border-color:#283348}
QDialog#prefs QLineEdit,QDialog#prefs QComboBox,QDialog#prefs QSpinBox,QDialog#prefs QPlainTextEdit {background:#0b101a;border:1px solid #30415d;padding:6px 9px;border-radius:7px;min-height:18px}
QDialog#prefs QAbstractItemView {background:#141c2b;selection-background-color:#293653}
QDialog#prefs QListWidget::item {border:1px solid transparent;padding:6px;border-radius:8px}
QDialog#prefs QListWidget::item:selected {background:#242d50;border-color:#5965ba}
QDialog#prefs QScrollBar:vertical {background:#121926;width:8px}
QDialog#prefs QScrollBar::handle:vertical {background:#3c4b67;border-radius:4px;min-height:30px}
QDialog#prefs QScrollBar::add-line:vertical,QDialog#prefs QScrollBar::sub-line:vertical {height:0}
QDialog#prefs QScrollBar::add-page:vertical,QDialog#prefs QScrollBar::sub-page:vertical {background:transparent;border:none}
"""
STYLE+="""
QDialog#prefs QDialog {background:#121721}
QDialog#prefs QCheckBox {spacing:8px}
QDialog#prefs #side {background:#0e121c;border-right:4px solid #202b3d}
QDialog#prefs #head {background:#121a28;border-bottom:1px solid #25334a}
QDialog#prefs #footer {background:#121a28;border-top:1px solid #25334a}
QDialog#prefs QLabel#heading {font-size:26px;font-weight:bold}
QDialog#prefs QLabel#title {font-size:22px}
QDialog#prefs QLabel#navname {font-size:13px;font-weight:600}
QDialog#prefs QLabel#navdesc {font-size:11px;color:#95a6bf}
QDialog#prefs QListWidget {background:transparent;border:0;outline:none}
QDialog#prefs QListWidget::item {padding:0;margin:3px 0;border-radius:12px}
QDialog#prefs QListWidget::item:hover {background:#172134}
QDialog#prefs QListWidget::item:selected {background:#202740;border:1px solid #626ce0}
QDialog#prefs QPushButton:checked {background:#212a4b;border-color:#686ad9}
QDialog#prefs QPushButton#primary,QDialog#prefs QPushButton#primary:disabled {background:qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #6265e9,stop:1 #5146df);color:white;border-color:#898dfa}
QDialog#prefs QGroupBox {background:#141c2a;border:1px solid #29364a;border-radius:12px;margin-top:7px}
QDialog#prefs QGroupBox::title {subcontrol-origin:margin;left:19px;padding:0 6px;color:#bcc8dd}
QDialog#prefs QFrame#online {background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #152033,stop:1 #1f2039);border:1px solid #394769;border-radius:12px}
QDialog#prefs QFrame#local {background:#132f2a;border:1px solid #337765;border-radius:12px}
QDialog#prefs QLabel#badge {font-size:11px;font-weight:600;border:1px solid #585cb3;border-radius:7px;background:#252b49;padding:4px 9px;color:#c1d4ff}
QDialog#prefs QLabel#tag {font-size:11px;border:1px solid #384862;border-radius:6px;background:#192334;padding:4px 8px;color:#b1c7e7}
QDialog#prefs QCheckBox::indicator {width:18px;height:18px;border:1px solid #50627c;border-radius:5px;background:#101522}
QDialog#prefs QCheckBox::indicator:checked {background:#496af1;border-color:#859eff}
QDialog#prefs QCheckBox::indicator:hover {border-color:#839dff}
"""
STYLE+="""
QDialog#prefs QLabel#subhead {font-size:19px;font-weight:700}
QDialog#prefs QLabel#body {font-size:12px;color:#dce4f4}
QDialog#prefs QLabel#smalltag {font-size:11px;color:#deebff;background:#161f30;border:1px solid #35466a;border-radius:5px;padding:2px 10px}
QDialog#prefs QLabel#message {background:#192132;border:1px solid #26334b;border-radius:10px;padding:5px 12px;font-size:12px}
QDialog#prefs #notice {background:#141925;border:1px solid #273449;border-radius:9px}
QDialog#prefs QFrame#guest {background:#171d29;border:1px dashed #354865;border-radius:10px}
QDialog#prefs QFrame#rule {background:#29344b}
QDialog#prefs QMenu {background:#162032;border:1px solid #354769;padding:6px}
QDialog#prefs QMenu::item {padding:7px 15px}
QDialog#prefs QMenu::item:selected {background:#2d4061}
QDialog#prefs QSlider::groove:horizontal {height:9px;background:#263348;border-radius:4px}
QDialog#prefs QSlider::sub-page:horizontal {background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #4068ed,stop:1 #825eef);border-radius:4px}
QDialog#prefs QSlider::handle:horizontal {background:#f3f8ff;border:2px solid #577bff;border-radius:9px;width:17px;margin:-5px 0}
QDialog#prefs QComboBox QLineEdit {border:0;padding:0}
QDialog#prefs QComboBox QAbstractItemView {background:#172032}
"""
def surface(key,height):
    widget=QFrame()
    widget.setObjectName(key)
    widget.setFixedHeight(height)
    return widget

def label(text,role=""):
    x=QLabel(text)
    x.setTextFormat(Qt.PlainText)
    x.setObjectName(role)
    if role=="hint" and len(text)>38:x.setWordWrap(True)
    return x

def row(*items):
    x=QWidget()
    l=QHBoxLayout(x)
    l.setContentsMargins(0,0,0,0)
    for i in items:
        if i is None:l.addStretch()
        else:l.addWidget(i)
    return x

def button(text,fn,primary=False):
    b=QPushButton(text)
    b.setAutoDefault(False)
    b.clicked.connect(lambda:fn())
    if primary:b.setObjectName("primary")
    return b

from PySide6.QtCore import QMimeData
from PySide6.QtGui import QDrag
from PySide6.QtWidgets import QGridLayout,QSlider,QMenu

class SourceCard(QFrame):
    def __init__(self,i,order,move,local):
        super().__init__()
        self.i,self.order,self.move_item=i,order,move
        self.anchor=None
        self.setAcceptDrops(not local)
    def mousePressEvent(self,e):
        if e.button()==Qt.LeftButton:self.anchor=e.position().toPoint()
    def mouseMoveEvent(self,e):
        if self.anchor is None or not e.buttons()&Qt.LeftButton or self.i not in self.order:return
        if (e.position().toPoint()-self.anchor).manhattanLength()<10:return
        self.anchor=None
        drag=QDrag(self)
        data=QMimeData()
        data.setData("application/x-sd-ai",self.i.encode())
        drag.setMimeData(data)
        drag.setPixmap(self.grab())
        drag.exec(Qt.MoveAction)
    def dragEnterEvent(self,e):
        if isinstance(e.source(),SourceCard) and e.source().order is self.order and self.i in self.order:e.acceptProposedAction()
    def dropEvent(self,e):
        i=e.source().i
        self.move_item(i,self.order.index(self.i)-self.order.index(i))
        e.acceptProposedAction()

class Settings(QDialog):
    def __init__(self,shell,state,send,index=0):
        super().__init__(shell)
        self.setObjectName("prefs")
        self.setWindowTitle("Thiết lập chung · SD Studio")
        self.setStyleSheet(STYLE+('QDialog#prefs QCheckBox::indicator:checked {image:url("'+(shell.icons/"settings/check.svg").as_posix()+'")} ' if hasattr(shell,"icons") else ""))
        self.setAttribute(Qt.WA_DeleteOnClose)
        size=self.screen().availableGeometry()
        self.resize(min(1180,size.width()-42),min(880,size.height()-72))
        self.shell,self.send,self.state=shell,send,state
        self.values=state["settings"]
        self.fields={}
        self.pending=False
        self.secrets={}
        self.providers={p["id"]:p for p in state["providers"]}
        self.online={i:p["name"] for i,p in self.providers.items() if not p["local"]}
        self.online["google"]="Google Dịch"
        self.local={"m2m100":"M2M100","lmstudio":"LM Studio","ollama":"Ollama"}
        outer=QVBoxLayout(self)
        outer.setContentsMargins(0,0,0,0)
        outer.setSpacing(0)
        self.status=label("")
        self.status.setFixedHeight(26)
        head=QFrame()
        head.setObjectName("head")
        head.setFixedHeight(95)
        title=QVBoxLayout(head)
        title.setContentsMargins(26,15,26,15)
        self.status.setAlignment(Qt.AlignCenter)
        title.addWidget(row(label("Thiết lập chung","heading"),None,self.status))
        title.addWidget(label("Điều chỉnh SD Studio theo cách bạn làm việc.","hint"))
        outer.addWidget(head)
        body=QHBoxLayout()
        body.setSpacing(0)
        outer.addLayout(body,1)
        side=QFrame()
        side.setFixedWidth(222)
        side.setObjectName("side")
        side_scroll=QScrollArea()
        side_scroll.setWidgetResizable(True)
        side_scroll.setWidget(side)
        side_scroll.setFixedWidth(222)
        side_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        side_scroll.setStyleSheet("QScrollBar:vertical{width:3px}")
        body.addWidget(side_scroll)
        left=QVBoxLayout(side)
        left.setContentsMargins(13,17,17,4)
        left.setSpacing(8)
        left.addWidget(label("DANH MỤC THIẾT LẬP","hint"))
        self.nav=QListWidget()
        self.nav.setMinimumHeight(562)
        self.nav.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.nav.setFocusPolicy(Qt.NoFocus)
        self.nav.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.nav.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        left.addWidget(self.nav,1)
        res=QFrame()
        res.setObjectName("panel")
        r=QVBoxLayout(res)
        r.setContentsMargins(11,10,11,9)
        r.addWidget(label("Tài nguyên cục bộ","section"))
        r.addWidget(label("Quản lý các model cục bộ\ntrong Trung tâm tài nguyên.","hint"))
        openres=button("Mở Tài nguyên",self.resources)
        openres.setIcon(shell.icon("download-action"))
        r.addWidget(openres)
        left.addWidget(res)
        self.stack=QStackedWidget()
        body.addWidget(self.stack,1)
        self.layouts=[]
        colors=["#9DBAE9","#7ED3C4","#A99AF2","#B19CE2","#DEB47F","#B7A0E7","#84B7F1","#B5A6E7"]
        for n,(name,note,icon) in enumerate(PAGES):
            item=QListWidgetItem()
            item.setData(Qt.AccessibleTextRole,name)
            item.setSizeHint(QSize(176,70))
            self.nav.addItem(item)
            entry=QWidget()
            entry.setAttribute(Qt.WA_TransparentForMouseEvents)
            line=QHBoxLayout(entry)
            line.setContentsMargins(10,8,1,8)
            line.setSpacing(10)
            logo=label("")
            logo.setPixmap(shell.icon(icon,colors[n]).pixmap(30,30))
            line.addWidget(logo)
            captions=QVBoxLayout()
            captions.setSpacing(3)
            captions.addWidget(label(name,"navname"))
            captions.addWidget(label(note,"navdesc"))
            line.addLayout(captions,1)
            self.nav.setItemWidget(item,entry)
            page=QWidget()
            panel=QVBoxLayout(page)
            panel.setContentsMargins(26,19,21,12)
            panel.setSpacing(12)
            reset=button("Về mặc định",self.reset)
            reset.setIcon(shell.icon("refresh"))
            reset.setIconSize(QSize(19,19))
            reset.setStyleSheet("min-height:22px")
            reset.setFixedSize(124,36)
            pagehead=QVBoxLayout()
            pagehead.setSpacing(5)
            pagehead.addWidget(label(name,"title"))
            if n==0:pagehead.addWidget(label("Nguồn AI dùng chung cho dịch, lồng tiếng, review phim và trợ lý MCP.","hint"))
            if n==7:pagehead.addWidget(label("Chọn nguồn AI của trợ lý và cách trợ lý thực hiện yêu cầu.","hint"))
            if n==6:pagehead.addWidget(label("Quản lý chất lượng video, bộ nhớ đệm và nơi lưu tệp.","hint"))
            if n==5:pagehead.addWidget(label("Chọn model nhận dạng và cách chia dòng phụ đề.","hint"))
            if n==4:pagehead.addWidget(label("Thiết lập model, giọng và tốc độ đọc cho TTS.","hint"))
            if n==3:pagehead.addWidget(label("Thiết lập nguồn viết, hồ sơ ngữ cảnh, giọng đọc và nhịp lời dẫn review.","hint"))
            if n==2:pagehead.addWidget(label("Chọn nguồn trực tuyến hoặc cục bộ, thứ tự đọc và chất lượng phục hồi nền.","hint"))
            if n==1:pagehead.addWidget(label("Chỉnh ngữ cảnh, quy tắc dịch, giọng lồng và nhịp đọc. Nguồn AI lấy từ Cấu hình AI.","hint"))
            buttons=QHBoxLayout()
            buttons.addLayout(pagehead,1)
            buttons.addWidget(reset,0,Qt.AlignTop)
            buttons.addWidget(label(f"{n+1:02} / 08","hint"),0,Qt.AlignTop)
            panel.addLayout(buttons)
            if n==4:
                panel.setSpacing(8)
                self.tts_nav=QVBoxLayout()
                panel.addLayout(self.tts_nav)
            if n==3:
                panel.setSpacing(8)
                self.review_nav=QVBoxLayout()
                self.review_nav.setSpacing(8)
                panel.addLayout(self.review_nav)
            if n==1:
                panel.setSpacing(8)
                self.dub_nav=QVBoxLayout()
                self.dub_nav.setSpacing(8)
                panel.addLayout(self.dub_nav)
            if n==0:
                self.tabs=QStackedWidget()
                self.mode_buttons=[]
                def select_mode(idx):
                    self.tabs.setCurrentIndex(idx)
                    self.size_sources(idx)
                    for pos,b in enumerate(self.mode_buttons):b.setChecked(pos==idx)
                    for pos in range(self.tabs.count()):
                        w=self.tabs.widget(pos)
                        w.setSizePolicy(QSizePolicy.Preferred,QSizePolicy.Preferred if idx==pos else QSizePolicy.Ignored)
                for pos,caption in enumerate(["Trực tuyến","Cục bộ"]):
                    btn=button(caption,lambda idx=pos:select_mode(idx))
                    btn.setCheckable(True)
                    btn.setStyleSheet("min-height:24px")
                    btn.setFixedSize(96 if not pos else 77,38)
                    self.mode_buttons.append(btn)
                self.mode_buttons[0].setChecked(True)
                panel.addWidget(row(*self.mode_buttons,None))
            area=QScrollArea()
            area.setWidgetResizable(True)
            frame=QWidget()
            area.setWidget(frame)
            l=QVBoxLayout(frame)
            l.setContentsMargins(0,6,9,6)
            l.setSpacing(12)
            if n==4:self.tts_area=area
            if n==3:self.review_area=area
            if n==1:self.dub_area=area
            if n==2:
                area.verticalScrollBar().setStyleSheet("QScrollBar:vertical{width:4px}")
                panel.setSpacing(15)
            panel.addWidget(area,1)
            self.layouts.append(l)
            self.stack.addWidget(page)
        self.msg=label("Thiết lập đã lưu.","hint")
        self.msg.setWordWrap(True)
        self.save=button("Lưu cài đặt",self.submit,True)
        self.save.setFixedSize(163,44)
        close=button("Đóng",self.reject)
        close.setFixedSize(71,44)
        self.pending_badge=label("Có thay đổi chưa lưu","smalltag")
        self.pending_badge.setFixedSize(129,44)
        self.pending_badge.setAlignment(Qt.AlignCenter)
        self.pending_badge.setStyleSheet("QLabel#smalltag{background:#2a2417;border-color:#805d18;color:#ffcd5c;border-radius:9px}")
        foot=row(self.msg,None,self.pending_badge,close,self.save)
        foot.layout().setStretch(0,1)
        foot.layout().setStretch(1,0)
        foot.setObjectName("footer")
        foot.layout().setContentsMargins(24,14,24,14)
        foot.layout().setSpacing(12)
        foot.setFixedHeight(73)
        outer.addWidget(foot)
        self.save.setIcon(shell.icon("save"))
        self.save.setIconSize(QSize(20,20))

        self.sessions={}
        self.session_views={}
        self.build()
        for l in self.layouts:l.addStretch()
        self.nav.currentRowChanged.connect(self.stack.setCurrentIndex)
        self.nav.currentRowChanged.connect(lambda i:side_scroll.ensureWidgetVisible(self.nav.itemWidget(self.nav.item(i)),0,4) if i>=0 else None)
        self.nav.currentRowChanged.connect(lambda i:self.dubbing.refresh() if i==1 else self.review.refresh() if i==3 else self.tts.refresh() if i==4 else None)
        self.nav.setCurrentRow(index)
        QShortcut("Ctrl+S",self,activated=self.submit)
        self.changed()
        for provider in self.web:
            for slot in self.profile_data(provider)["names"]:
                self.inspect_session(provider,slot)

    def inspect_session(self,provider,slot,login=False):
        self.session_status(provider,slot,"opening" if login else "checking")
        self.send(f"settings-web {provider} {slot} {'login' if login else 'check'}")

    def session_status(self,provider,slot,state):
        key=(provider,str(slot))
        if self.sessions.get(key)=="opening" and state=="checking":return
        self.sessions[key]=state
        if provider in self.session_views:self.session_views[provider]()
        self.orders[False][1]()

    def resources(self):
        self.send("settings-resources")

    def group(self,n,title):
        self.page=n
        panel=QFrame()
        panel.setObjectName("panel")
        self.form=QFormLayout(panel)
        self.form.setContentsMargins(17,14,17,16)
        self.form.setSpacing(10)
        self.form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        self.form.addRow(label(title,"section"))
        self.layouts[n].addWidget(panel)

    def bind(self,key,default,get,setval):
        setval(self.values.get(key) or default)
        self.fields[key]=(self.page,default,get,setval,get())

    def field(self,key,title,default="",kind=None):
        if isinstance(kind,dict):
            w=QComboBox()
            for k,v in kind.items():w.addItem(v,k)
            def put(v):
                if w.findData(v)<0:w.addItem(v,v)
                w.setCurrentIndex(w.findData(v))
            self.bind(key,default,w.currentData,put)
            w.currentIndexChanged.connect(self.changed)
        elif isinstance(kind,tuple):
            w=QSpinBox()
            lo,hi,step,unit=kind
            w.setRange(lo,hi)
            w.setSingleStep(step)
            w.setSuffix(unit)
            def put(v):
                try:w.setValue(int(v))
                except ValueError:w.setValue(int(default))
            self.bind(key,str(default),lambda:str(w.value()),put)
            w.valueChanged.connect(self.changed)
        elif kind=="flag":
            w=QCheckBox(title)
            self.bind(key,default,lambda:str(int(w.isChecked())),lambda v:w.setChecked(v=="1"))
            w.toggled.connect(self.changed)
            self.form.addRow(w)
            return w
        elif kind=="memo":
            w=QPlainTextEdit()
            w.setFixedHeight(106)
            self.bind(key,default,w.toPlainText,w.setPlainText)
            w.textChanged.connect(self.changed)
        else:
            w=QLineEdit()
            self.bind(key,default,lambda:w.text().strip(),w.setText)
            w.textChanged.connect(self.changed)
        w.setAccessibleName(title)
        if kind in ("folder","file"):
            def choose():
                path=QFileDialog.getExistingDirectory(self,title,w.text()) if kind=="folder" else QFileDialog.getOpenFileName(self,title,w.text())[0]
                if path:w.setText(path)
            self.form.addRow(title,row(w,button("Chọn…",choose)))
        else:self.form.addRow(title,w)
        return w


    def size_sources(self,idx):
        n=len(self.local if idx else self.online)
        h=(69 if idx else 119)+11+119*((n+1)//2)-10
        self.tabs.setFixedHeight(h)
        self.tabs.parentWidget().setFixedHeight(h+52)
        self.stack.widget(0).findChild(QScrollArea).verticalScrollBar().setValue(0)

    def ai_list(self,tabs,local):
        names=self.local if local else self.online
        key="ai-local-order" if local else "ai-online-order"
        default="m2m100" if local else "gemini-web,chatgpt-web,google"
        panel=QWidget()
        l=QVBoxLayout(panel)
        l.setContentsMargins(0,0,0,0)
        l.setSpacing(11)
        tabs.addWidget(panel)
        if local:panel.setSizePolicy(QSizePolicy.Preferred,QSizePolicy.Ignored)
        badge=label("","badge")
        if local:badge.setStyleSheet("QLabel#badge{background:#133932;color:#71e2c9;border-color:#177864}")
        title=label("Nguồn AI cục bộ trên máy" if local else "Thứ tự ưu tiên nguồn AI trực tuyến","section")
        header=QFrame()
        header.setObjectName("local" if local else "online")
        header.setFixedHeight(69 if local else 119)
        summary=QVBoxLayout(header)
        summary.setContentsMargins(14,8,14,8)
        summary.setSpacing(4)
        heading=row(title,None)
        if not local:
            manage=button("Quản lý hồ sơ web",lambda:self.profiles("gemini-web"),True)
            manage.setFixedSize(134,40)
            manage.setStyleSheet("padding:0;font-size:12px;min-height:38px")
            heading.layout().addWidget(manage)
            badge.setFixedHeight(24)
            summary.setContentsMargins(14,12,14,10)
        summary.addWidget(heading)
        summary.addWidget(row(badge,None)) if not local else None
        if local:summary.itemAt(0).widget().layout().insertWidget(1,badge)
        note="Chọn M2M100 để dịch ngoại tuyến, hoặc kết nối LM Studio / Ollama để chạy AI cục bộ." if local else "Kéo thẻ hoặc bấm ↑↓ (Alt+↑/↓) để xếp ưu tiên. Tích chọn để bật, bấm Nhập API hoặc Hồ sơ Web trên từng thẻ để cấu hình."
        summary.addWidget(label(note,"hint"))
        l.addWidget(header)
        grid=QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(10)
        for n in range(2):grid.setColumnStretch(n,1)
        l.addLayout(grid)
        l.setAlignment(Qt.AlignTop)
        order=[]
        cards={}
        def move(i,d):
            if local or i not in order:return
            pos=order.index(i)
            if 0<=pos+d<len(order):
                order.insert(pos+d,order.pop(pos))
                refresh()
                self.changed()
                cards[i][1].setFocus()
        def toggle(i,on):
            if on:
                if i not in ("google","m2m100") and not i.endswith("-web"):
                    refresh()
                    self.provider(i)
                    return
                if local:order.clear()
                if i not in order:order.append(i)
            elif local:order[:]=["m2m100"]
            elif i in order:order.remove(i)
            refresh()
            self.changed()
        def refresh():
            active=[names[i] for i in order]
            badge.setText(("Đang chọn "+active[0] if active else "") if local else
                (f"Bật {len(order)} · "+" → ".join(active[:2])+(f" +{len(order)-2}" if len(order)>2 else "") if active else "Chưa bật nguồn"))
            for n,i in enumerate(list(names) if local else order+[k for k in names if k not in order]):
                card,check,rank,up,down,desc=cards[i]
                enabled=i in order
                check.setChecked(enabled)
                fill,border=("#14322e","#359680") if enabled and local else ("#202543","#6267de") if enabled else ("#141c2b","#29364b")
                card.setStyleSheet(f"QDialog#prefs QFrame#sourceCard {{background:{fill}; border:1px solid {border};border-radius:11px}}")
                rank.setStyleSheet("QLabel#tag {background:#242f4e;border-color:#636acf}" if enabled and not local else "")
                rank.setText(("Đang dùng" if local else f"#{n+1:02}") if enabled else "Chưa bật")
                up.setEnabled(enabled and n>0)
                down.setEnabled(enabled and n+1<len(order))
                if i.endswith("-web"):
                    cfg=self.profile_data(i)
                    states=[self.sessions.get((i,k),"checking") for k in cfg["names"] if int(k) not in cfg.get("paused",[])]
                    cnt=states.count("ready")
                    info=f"{cnt} đã đăng nhập" if cnt else ("Đang kiểm tra" if "checking" in states else "Phiên khách")
                    count=self.fields["voiceover-web-browsers"][2]() if "voiceover-web-browsers" in self.fields else self.values.get("voiceover-web-browsers") or "2"
                    desc.setText(f"{info} · {count} trình duyệt ẩn")
                elif i=="google":desc.setText("Dịch nhanh miễn phí · không cần khóa")
                elif i=="m2m100":desc.setText("Dịch ngoại tuyến ngay trên máy")
                else:
                    model=self.drafts.get(self.providers[i]["model"],"")
                    desc.setText((model[:31]+"…" if len(model)>32 else model) or ("Máy chủ cục bộ · chưa kết nối" if local else "Chưa gắn khóa API"))
                desc.setToolTip(desc.text())
                grid.removeWidget(card)
                grid.addWidget(card,n//2,n%2)
        for i,name in names.items():
            card=SourceCard(i,order,move,local)
            card.setObjectName("sourceCard")
            card.setFixedHeight(109)
            col=QVBoxLayout(card)
            col.setContentsMargins(12,10,12,9)
            col.setSpacing(7)
            check=QCheckBox()
            check.setAccessibleName(name)
            check.clicked.connect(lambda on,k=i:toggle(k,on))
            desc=label("","hint")
            desc.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
            info=QWidget()
            vl=QVBoxLayout(info)
            vl.setContentsMargins(2,0,0,0)
            vl.setSpacing(3)
            vl.addWidget(label(name,"section"))
            vl.addWidget(desc)
            logo=self.mark(i)
            if local:check.setStyleSheet("QCheckBox::indicator:checked{background:#099875;border-color:#53d6bc}")
            top=row(check,logo,info,None)
            top.layout().setSpacing(8)
            top.layout().setAlignment(check,Qt.AlignTop)
            top.layout().setAlignment(logo,Qt.AlignTop)
            check.setFixedSize(24,22)
            col.addWidget(top)
            line=QFrame()
            line.setFixedHeight(1)
            line.setStyleSheet("background:#33405b")
            col.addWidget(line)
            rank=label("","tag")
            rank.setFixedHeight(26)
            kind="Cục bộ" if local else "Miễn phí" if i=="google" else "Web" if i.endswith("-web") else "API"
            tag=label(kind,"tag")
            tag.setFixedHeight(26)
            color,bg,border=("#66e4c2","#12332e","#287859") if local else ("#8cdeff","#102c3d","#275c70") if kind=="Web" else ("#dad5ff","#242343","#514bb1") if kind=="API" else ("#a7b5cc","#1b2635","#324460")
            tag.setStyleSheet(f"QLabel#tag{{background:{bg};color:{color};border-color:{border}}}")
            controls=[rank,tag,None]
            up,down=[button("",lambda k=i,step=d:move(k,step)) for d in (-1,1)]
            if not local:
                controls.extend([up,down])
                for arrow,arrow_icon,caption in [(up,"settings/chevron-up","Tăng ưu tiên"),(down,"chevron-down","Giảm ưu tiên")]:
                    arrow.setIcon(self.shell.icon(arrow_icon,"#acbdd7"))
                    arrow.setIconSize(QSize(13,13))
                    arrow.setFixedSize(24,24)
                    arrow.setAccessibleName(f"{caption} {name}")
                    arrow.setToolTip(caption)
                    arrow.setStyleSheet("QPushButton{padding:0;border-radius:6px;background:#192436} QPushButton:hover{background:#304064} QPushButton:disabled{background:#111825}")
                for seq,d in [("Alt+Up",-1),("Alt+Down",1)]:
                    sh=QShortcut(seq,card,activated=lambda k=i,step=d:move(k,step))
                    sh.setContext(Qt.WidgetWithChildrenShortcut)
            if i not in ("google","m2m100"):
                action=button("Hồ sơ Web" if i.endswith("-web") else "Nhập API",lambda k=i:self.provider(k))
                web=i.endswith("-web")
                action.setIcon(self.shell.icon("translate","#85e5fa") if web else self.shell.icon("settings/key"))
                action.setFixedSize(93 if web else 85,26)
                tone="background:#102b3c;border-color:#22657a;" if web else ""
                action.setStyleSheet("QPushButton{padding:0;border-radius:6px;font-size:11px;font-weight:600;"+tone+"} QPushButton:hover{background:#304064}")
                action.setIconSize(QSize(13,13))
                controls.append(action)
            bottom=row(*controls)
            bottom.layout().setSpacing(5)
            bottom.setFixedHeight(27)
            col.addWidget(bottom)
            cards[i]=(card,check,rank,up,down,desc)
        def put(v):
            order[:]=list(dict.fromkeys(i for i in v.split(",") if i in names))
            if local:order[:]=order[:1] or ["m2m100"]
            refresh()
        self.bind(key,default,lambda:",".join(order) or "off",put)
        self.orders[local]=(order,refresh,cards)

    def logo(self,i):
        from PySide6.QtGui import QIcon
        key={"gemini-web":"gemini","chatgpt-web":"openai","google":"google-translate","claude":"anthropic","compatible":"openai"}.get(i,i)
        if i=="compatible":return self.shell.icon("link")
        if hasattr(self.shell,"icons"):
            for path in (self.shell.icons/"ai-providers").glob(key+".*"):return QIcon(str(path))
        return self.shell.icon("translate" if i=="m2m100" else "window/ai-mcp")

    def provider(self,i):
        if i.endswith("-web"):return self.profiles(i)
        from uuid import uuid4
        p=self.providers[i]
        model,url,secret=p["model"],"assistant-"+i+"-url",p["secret"]
        d=QDialog(self)
        d.setWindowTitle("Kết nối AI · "+p["name"])
        d.setObjectName("apiConnection")
        d.setStyleSheet("""
          QDialog#apiConnection {background:#131720}
          QDialog#apiConnection QPushButton {padding:3px 8px;font-size:12px;font-weight:600}
          QDialog#apiConnection QPushButton#primary {font-size:13px}
          QDialog#apiConnection QLabel#navname {font-size:12px}
          QDialog#apiConnection QLineEdit:read-only {color:#9bb1d0}
          QDialog#apiConnection QComboBox::drop-down {width:32px;border-left:1px solid #2c384e;background:#1a2334}
          QDialog#apiConnection QComboBox::down-arrow {image:none}
          QDialog#apiConnection QComboBox QLineEdit {border:0;padding:0;background:transparent}
          QDialog#apiConnection QProgressBar {background:#252f43;border:0}
          QDialog#apiConnection QProgressBar::chunk {background:#7774f8}
        """)
        d.resize(620,566)
        layout=QVBoxLayout(d)
        layout.setContentsMargins(20,18,20,18)
        layout.setSpacing(14)
        banner=surface("local" if p["local"] else "online",78 if p["local"] else 92)
        top=QHBoxLayout(banner)
        top.setContentsMargins(16,10,16,10)
        top.setSpacing(14)
        top.addWidget(self.mark(i,48))
        heading=QVBoxLayout()
        kind=label("AI cục bộ" if p["local"] else "API trực tuyến","tag")
        kind.setFixedHeight(26)
        kind.setStyleSheet("QLabel#tag{font-weight:600;padding:1px 11px;border-color:#536699;color:white}")
        heading.setSpacing(3)
        heading.addWidget(row(label(p["name"],"subhead"),kind,None))
        hint=label("Kết nối tới máy chủ AI cục bộ đang chạy trên máy, sau đó chọn model để kích hoạt." if p["local"] else "Nhập khóa API và chọn model. SD Studio sẽ kiểm tra kết nối thành công trước khi bật nguồn.","body")
        hint.setWordWrap(True)
        heading.addWidget(hint)
        top.addLayout(heading,1)
        layout.addWidget(banner)
        box=surface("panel",301)
        fields=QVBoxLayout(box)
        fields.setContentsMargins(18,14,18,14)
        fields.setSpacing(5)
        def field(title,helptext,widget):
            badge=label(helptext,"smalltag")
            badge.setFixedHeight(19)
            badge.setStyleSheet("QLabel#smalltag{padding:0 10px;font-size:11px}")
            caption=row(label(title,"navname"),None,badge)
            caption.setFixedHeight(19)
            fields.addWidget(caption)
            fields.addWidget(widget)
            fields.addSpacing(5)
        original=self.drafts.get(url,p["endpoint"]) or p["endpoint"]
        addr=QLineEdit(original)
        if i=="compatible":addr.setPlaceholderText("https://api.example.com/v1 · hoặc URL đầy đủ /chat/completions")
        addr.setReadOnly(not p["editable"])
        addr.setCursorPosition(0)
        addr.setFixedHeight(38)
        field("URL dịch vụ","Có thể chỉnh sửa" if p["editable"] else "Mặc định của nhà cung cấp",addr)
        api=QLineEdit()
        api.setEchoMode(QLineEdit.Password)
        api.setFixedHeight(38)
        api.setPlaceholderText("Đã có khóa · Để trống để giữ nguyên" if p["hasKey"] or self.secrets.get(secret) else "Tùy chọn · Chỉ nhập nếu máy chủ yêu cầu" if not p["required"] else "Dán khóa API của nhà cung cấp (ví dụ: sk-...)")
        show=button("",lambda:api.setEchoMode(QLineEdit.Normal if show.isChecked() else QLineEdit.Password))
        show.setCheckable(True)
        show.setFixedSize(40,38)
        show.setIcon(connection_icon("eye"))
        show.toggled.connect(lambda visible:show.setIcon(connection_icon("hide" if visible else "eye")))
        show.setToolTip("Hiện hoặc ẩn khóa API")
        def paste_key():
            from PySide6.QtWidgets import QApplication
            value=QApplication.clipboard().text().strip()
            if not value:
                status("Bộ nhớ tạm đang trống.",True)
                return
            api.setText(value.splitlines()[0].strip())
            api.setFocus()
            status('Đã dán khóa API. Bấm "Tải danh sách model" hoặc "Kiểm tra và dùng nguồn".')
        paste=button("Dán",paste_key)
        paste.setFixedSize(71,38)
        paste.setIcon(connection_icon("paste"))
        field("Khóa API","Mã hóa và lưu cục bộ" if p["required"] else "Tùy chọn",row(api,show,paste))
        m=ModelComboBox()
        m.setEditable(True)
        m.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        m.setMinimumWidth(325)
        m.setFixedHeight(38)
        m.setCurrentText(self.drafts[model] or {"gemini":"gemini-3.8-flash","deepseek":"deepseek-flash"}.get(i,""))
        m.lineEdit().setPlaceholderText("Ví dụ: gpt-4o-mini, gemini-2.5-flash…")
        load=button("Tải danh sách model",lambda:probe("models"))
        load.setIcon(self.shell.icon("refresh"))
        load.setFixedSize(165,38)
        field("Model","Chọn từ danh sách hoặc nhập mã model",row(m,load))
        notice=row(self.glyph("shield"),label("Một yêu cầu dịch ngắn sẽ được gửi để xác nhận khóa API và model hoạt động ổn định.","body"),None)
        notice.setObjectName("notice")
        notice.layout().setContentsMargins(10,0,8,0)
        notice.setFixedHeight(36)
        fields.addWidget(notice)
        layout.addWidget(box)
        msg=label("Thông tin chỉ được áp dụng sau khi kiểm tra kết nối thành công.","message")
        msg.setMinimumHeight(38)
        msg.setWordWrap(True)
        msg.setTextFormat(Qt.PlainText)
        layout.addWidget(msg)
        def status(text,error=False):
            msg.setStyleSheet("QLabel#message{background:#321e27;border:1px solid #893e50;color:#ffbbc7}" if error else "")
            msg.setText(text)
        from PySide6.QtWidgets import QProgressBar
        progress=QProgressBar()
        progress.setRange(0,0)
        progress.setTextVisible(False)
        progress.setFixedHeight(3)
        progress.hide()
        line=surface("rule",1)
        layout.addWidget(line)
        layout.addWidget(progress)
        test=button("Kiểm tra và dùng nguồn",lambda:probe("check"),True)
        test.setIcon(self.shell.icon("check"))
        test.setFixedSize(213,42)
        cancel=button("Hủy",d.reject)
        cancel.setFixedSize(63,42)
        layout.addWidget(row(cancel,None,test))

        def probe(mode):
            fresh=api.text().strip()
            if not fresh and addr.text().strip()!=original and self.secrets.get(secret):
                status("Địa chỉ đã thay đổi. Nhập lại khóa cho máy chủ mới.",True)
                return
            data=dict(id=i,mode=mode,model=m.currentText().strip(),url=addr.text().strip(),key=fresh or self.secrets.get(secret,""),serial=uuid4().hex)
            if p["required"] and not data["key"] and not p["hasKey"]:
                status("Nhập khóa API của nhà cung cấp này.",True)
                return
            if mode=="check" and not data["model"]:
                status("Tải danh sách rồi chọn model, hoặc nhập mã model.",True)
                return
            def finish(result):
                if data["serial"]!=result["probe"]:return
                self.probe=None
                line.show()
                progress.hide()
                for w in (addr,api,m,load,test,paste,show):w.setEnabled(True)
                if "failed" in result:
                    status(result["failed"],True)
                    return
                if mode=="models":
                    m.clear()
                    for key in result["models"]:
                        m.addItem(key)
                        m.setItemData(m.count()-1,result.get("labels",{}).get(key,key),Qt.ToolTipRole)
                    m.setCurrentIndex(-1)
                    m.setEditText(data["model"] if data["model"] in result["models"] else "")
                    msg.setText(f"Đã lấy {m.count()} model. Chọn model rồi kiểm tra kết nối.")
                    return
                p["ready"]=True
                self.drafts[model]=data["model"]
                if p["editable"]:self.drafts[url]=data["url"]
                if data["key"]:self.secrets[secret]=data["key"]
                order,refresh,_=self.orders[p["local"]]
                if p["local"]:order.clear()
                if i not in order:order.append(i)
                refresh()
                self.changed()
                d.accept()
            self.probe=finish
            for w in (addr,api,m,load,test,paste,show):w.setEnabled(False)
            line.hide()
            progress.show()
            status("Đang tải danh sách model…" if mode=="models" else "Đang kiểm tra kết nối và dịch thử…")
            self.send("settings-probe "+base64.b64encode(json.dumps(data).encode()).decode())
        self.probe=None
        d.exec()
        if self.probe is not None:self.send("settings-cancel-probe")
        self.probe=None
        api.clear()
        d.deleteLater()


    def profile_data(self,i):
        try:data=json.loads(self.web.get(i) or "{}")
        except ValueError:data={}
        if not isinstance(data,dict):data={}
        data.setdefault("accounts",[])
        data.setdefault("lanes",[1,2,3,4])
        names=data.setdefault("names",{})
        for n in [1,*data["accounts"]]:
            if isinstance(n,int) and 1<=n<=99:names.setdefault(str(n),f"Tài khoản #{n}")
        return data

    def glyph(self,key,size=16):
        w=label("")
        w.setPixmap(self.shell.icon(key).pixmap(size,size))
        return w

    def mark(self,i,size=36):
        w=label("")
        w.setFixedSize(size,size)
        w.setAlignment(Qt.AlignCenter)
        w.setStyleSheet("background:#101623;border:1px solid #344761;border-radius:10px")
        logo=self.logo(i)
        pix=logo.pixmap(size-12,size-12)
        if i not in ("m2m100","compatible"):
            from PySide6.QtGui import QPainter,QPixmap,QColor
            tile=QPixmap(size-12,size-12)
            tile.fill(Qt.transparent)
            painter=QPainter(tile)
            painter.setRenderHint(QPainter.Antialiasing)
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor("#f6f8ff"))
            painter.drawRoundedRect(tile.rect(),5,5)
            painter.drawPixmap(tile.rect().adjusted(2,2,-2,-2),pix)
            painter.end()
            pix=tile
        w.setPixmap(pix)
        return w

    def flow_settings(self,d,limit):
        win=QDialog(d)
        win.setWindowTitle("Cài đặt luồng AI Web · SD Studio")
        win.resize(520,534)
        form=QVBoxLayout(win)
        form.setContentsMargins(22,18,22,18)
        form.setSpacing(12)
        heading=QVBoxLayout()
        heading.setSpacing(4)
        heading.addWidget(label("Cài đặt luồng trình duyệt AI Web","subhead"))
        detail=label("Dùng chung cho cả Lồng tiếng và Review (Edit Video & Fast Edit). Kéo thanh trượt hoặc nhập trực tiếp.","body")
        detail.setWordWrap(True)
        heading.addWidget(detail)
        form.addLayout(heading)
        info=surface("online",78)
        summary=QHBoxLayout(info)
        summary.setContentsMargins(16,9,16,9)
        title=label("","title")
        line=label("","body")
        speed=label("","tag")
        speed.setFixedHeight(25)
        a=QVBoxLayout()
        a.addWidget(title)
        a.addWidget(line)
        summary.addLayout(a,1)
        summary.addWidget(speed)
        form.addWidget(info)
        edits=[]
        counts=[]
        def changed():
            x,y=[w.value() for w in edits]
            title.setText(f"{x*y} luồng song song")
            line.setText(f"{x} trình duyệt ẩn × {y} tab mỗi trình duyệt")
            speed.setText("Tốc độ cao" if x*y>10 else "Cân bằng · Ổn định" if x*y>4 else "Nhẹ · Tiết kiệm RAM")
            counts[0].setText(f"{x} trình duyệt")
            counts[1].setText(f"{y} tab")
        for n,(text,note) in enumerate([("Trình duyệt ẩn song song","Số cửa sổ trình duyệt chạy cùng lúc. Danh sách trình duyệt trong Quản lý hồ sơ web sẽ tự động cập nhật theo số này."),("Tab trên mỗi trình duyệt","Số yêu cầu gửi song song trên từng trình duyệt ẩn. Giảm số này nếu muốn tiết kiệm RAM.")]):
            card=surface("panel",131)
            grid=QVBoxLayout(card)
            grid.setContentsMargins(15,12,15,12)
            counts.append(label("","smalltag"))
            grid.addWidget(row(label(text,"navname"),None,counts[-1]))
            tip=label(note,"body")
            tip.setWordWrap(True)
            grid.addWidget(tip)
            w=QSpinBox()
            w.setFixedSize(86,34)
            w.setAlignment(Qt.AlignCenter)
            slider=QSlider(Qt.Horizontal)
            for field in (w,slider):
                field.setRange(1,4)
                field.setValue(limit[n])
            slider.valueChanged.connect(w.setValue)
            w.valueChanged.connect(slider.setValue)
            w.valueChanged.connect(changed)
            edits.append(w)
            grid.addWidget(row(slider,w))
            form.addWidget(card)
        changed()
        form.addWidget(row(button("Mặc định 2 × 4",lambda:[x.setValue(v) for x,v in zip(edits,(2,4))]),None,button("Hủy",win.reject),button("Lưu cấu hình",win.accept,True)))
        if win.exec():
            limit[:]=[x.value() for x in edits]
            return True
        return False

    def web_icon(self,id):
        from PySide6.QtGui import QIcon,QPainter,QPixmap,QColor
        if id=="gemini-web":
            from PySide6.QtGui import QPainterPath,QLinearGradient
            pix=QPixmap(48,48)
            pix.fill(Qt.transparent)
            p=QPainter(pix)
            p.setRenderHint(QPainter.Antialiasing)
            g=QLinearGradient(0,0,48,48)
            g.setColorAt(0,QColor("#4a9fff"))
            g.setColorAt(1,QColor("#dd669d"))
            star=QPainterPath()
            star.moveTo(24,0)
            for a,b,c,e in ((24,20,48,24),(28,24,24,48),(24,28,0,24),(20,24,24,0)):
                star.quadTo(a,b,c,e)
            p.fillPath(star,g)
            p.end()
            return QIcon(pix)
        if id!="chatgpt-web":return self.logo(id)
        icon=QPixmap(48,48)
        icon.fill(Qt.transparent)
        p=QPainter(icon)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#0ba586"))
        p.drawRoundedRect(icon.rect(),11,11)
        shape=self.logo(id).pixmap(36,36).toImage()
        shape.invertPixels()
        p.drawImage(icon.rect().adjusted(6,6,-6,-6),shape)
        p.end()
        return QIcon(icon)

    def profiles(self,i):
        d=QDialog(self)
        d.setWindowTitle("Quản lý hồ sơ AI Web · SD Studio")
        d.resize(730,650)
        d.setMinimumWidth(700)
        d.setFixedHeight(min(650,self.screen().availableGeometry().height()-55))
        layout=QVBoxLayout(d)
        layout.setContentsMargins(20,17,20,16)
        layout.setSpacing(11)
        head=QVBoxLayout()
        head.setSpacing(3)
        head.addWidget(label("Quản lý hồ sơ AI Web","subhead"))
        intro=label("Đăng nhập nhiều tài khoản Gemini Web hoặc ChatGPT Web. Các trình duyệt tự xoay tài khoản, chỉ dùng phiên khách làm ưu tiên cuối.","body")
        intro.setWordWrap(True)
        head.addWidget(intro)
        layout.addLayout(head)
        switch=surface("panel",54)
        top=QHBoxLayout(switch)
        top.setContentsMargins(5,5,5,5)
        layout.addWidget(switch)
        stack=QStackedWidget()
        stack.setFixedHeight(max(220,d.maximumHeight()-214))
        layout.addWidget(stack,1)
        browsers,tabsper=[self.fields["voiceover-web-"+k] for k in ("browsers","tabs")]
        limit=[int(browsers[2]()),int(tabsper[2]())]
        buttons=[]
        refreshers=[]
        def select(n):
            stack.setCurrentIndex(n)
            for pos,b in enumerate(buttons):b.setChecked(pos==n)
        def page(id):
            data=self.profile_data(id)
            names=data["names"]
            paused=data.get("paused",[])
            green=id=="chatgpt-web"
            accent,fill,hot=("#0eb18d","#142825","#164637") if green else ("#6877ef","#1a2235","#29294a")
            frame=QWidget()
            n=stack.addWidget(frame)
            tab=button("",lambda:select(n))
            tab.setCheckable(True)
            tab.setIcon(self.web_icon(id))
            tab.setFixedHeight(42)
            tab.setStyleSheet(f"QPushButton{{font-weight:bold;color:#a9b9ce;background:transparent;border:1px solid transparent}} QPushButton:checked{{color:white;background:{hot};border-color:{accent}}}")
            top.addWidget(tab,1)
            buttons.append(tab)
            frame.setSizePolicy(QSizePolicy.Preferred,QSizePolicy.Ignored)
            layer=QVBoxLayout(frame)
            layer.setContentsMargins(0,0,0,0)
            layer.setSpacing(12)
            header=surface("local" if green else "online",86)
            h=QHBoxLayout(header)
            h.setContentsMargins(17,9,17,9)
            icon=label("")
            icon.setPixmap(self.web_icon(id).pixmap(26,26))
            h.addWidget(icon)
            a=QVBoxLayout()
            status=label("","smalltag")
            a.addWidget(row(label("Tài khoản "+self.online[id],"section"),status,None))
            who="ChatGPT" if green else "Google"
            intro=label(f"Tự xoay vòng tất cả tài khoản {who} đã đăng nhập khi chạy hoặc khi 1 tài khoản hết hạn mức. Phiên khách là ưu tiên cuối.","body")
            intro.setWordWrap(True)
            a.addWidget(intro)
            h.addLayout(a,1)
            new=button("+ Thêm tài khoản",lambda:create(),True)
            new.setFixedSize(129,36)
            new.setStyleSheet("QPushButton#primary{padding:2px 6px;font-size:12px;"+("background:#0b997c;border-color:#30c5a4" if green else "")+"}")
            h.addWidget(new)
            layer.addWidget(header)
            area=QScrollArea()
            area.setWidgetResizable(True)
            area.setMinimumHeight(90)
            layer.addWidget(area,1)
            inner=QWidget()
            area.setWidget(inner)
            col=QVBoxLayout(inner)
            col.setContentsMargins(0,3,6,3)
            col.setSpacing(9)
            title=label("","navname")
            col.addWidget(title)
            rows=QVBoxLayout()
            col.addLayout(rows)
            tags={}
            def refresh():
                states={k:self.sessions.get((id,k),"guest") for k in names}
                accounts=[k for k,v in states.items() if v=="ready" and int(k) not in paused]
                count=f"{len(accounts)}/{len(names)}"
                tab.setText(f" {self.online[id]} ({count} TK)")
                status.setText(f"● {len(accounts)} đã đăng nhập" if accounts else ("Đang kiểm tra" if "checking" in states.values() else "○ Chưa đăng nhập"))
                title.setText("Tài khoản đăng nhập · ưu tiên xoay vòng ("+count+")")
                captions={"ready":"● Đã đăng nhập","guest":"○ Chưa đăng nhập","checking":"Đang kiểm tra…","opening":"Đóng trình duyệt để kiểm tra","quota":"Tạm hết hạn mức"}
                for k,t in tags.items():
                    text=captions.get(states[k],"Không xác định · Kiểm tra lại")
                    t.setText(text+(" · Tạm ngưng" if int(k) in paused else ""))
                enabled=[j for j in data["lanes"] if j<=limit[0]]
                laneTitle.setText(f"Trình duyệt tự xoay ({len(enabled)}/{limit[0]})")
                for j,(box,check,tag) in enumerate(checks,1):
                    box.setVisible(j<=limit[0])
                    check.setChecked(j in data["lanes"])
                    tag.setText("○ Chỉ chạy phiên khách" if j not in enabled else
                                "● Tự xoay khi đăng nhập (hiện: Khách)" if not accounts else
                                "● Dùng tài khoản → Khách (cuối)" if len(accounts)==1 else
                                f"● Tự xoay {len(accounts)} tài khoản → Khách (cuối)")
                    box.setStyleSheet(f"QFrame#lane {{background:{fill};border:1px solid {accent if j in enabled else '#36445b'};border-left:3px solid {accent};border-radius:11px}}")
                if data!=self.profile_data(id):
                    self.web[id]=json.dumps(data,ensure_ascii=False)
                    self.orders[False][1]()
                    self.changed()
            self.session_views[id]=refresh
            def add(key):
                num=int(key)
                name=label(names[key],"section")
                name.setMinimumWidth(0)
                name.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
                name.setToolTip(names[key])
                tags[key]=label("","body")
                info=QVBoxLayout()
                info.addWidget(name)
                info.addWidget(tags[key])
                def login():self.inspect_session(id,key,True)
                def manage():
                    menu=QMenu(d)
                    open_action=menu.addAction("Mở trình duyệt kiểm tra phiên")
                    probe=menu.addAction("Kiểm tra lại phiên")
                    rename=menu.addAction("Đổi tên tài khoản…")
                    again=menu.addAction("Đăng nhập lại tài khoản khác")
                    logout=menu.addAction("Đăng xuất / Xóa phiên")
                    remove=menu.addAction("Xóa tài khoản này") if num!=1 else None
                    menu.addSeparator()
                    use=menu.addAction("Tiếp tục sử dụng" if num in paused else "Tạm ngưng hồ sơ")
                    choice=menu.exec(more.mapToGlobal(more.rect().bottomLeft()))
                    if choice==open_action:login()
                    elif choice==probe:self.inspect_session(id,key)
                    elif choice==rename:
                        value,ok=QInputDialog.getText(d,"Đổi tên tài khoản","Tên hồ sơ",text=names[key])
                        if ok and value.strip():
                            names[key]=value.strip()[:60]
                            name.setText(names[key])
                            name.setToolTip(names[key])
                    elif choice is not None and choice in (again,logout,remove):
                        if QMessageBox.question(d,choice.text(),f"Xóa phiên cục bộ của {names[key]} ngay bây giờ? Bạn sẽ phải đăng nhập lại.",QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:return
                        from web_sessions import clear_session
                        from profile_store import Profile
                        from pathlib import Path
                        try:clear_session(Profile(Path(__file__).resolve().parent.parent),id,num,choice==remove)
                        except (OSError,ValueError) as exc:
                            QMessageBox.warning(d,"Hồ sơ Web",str(exc))
                            return
                        self.sessions[id,key]="guest"
                        if choice==remove:
                            names.pop(key)
                            tags.pop(key)
                            if num in paused:paused.remove(num)
                            data["accounts"]=[v for v in data["accounts"] if v!=num]
                            rows.removeWidget(card)
                            card.hide()
                            card.deleteLater()
                        elif choice==again:login()
                    elif choice==use:
                        if num in paused:paused.remove(num)
                        else:paused.append(num)
                        data["paused"]=paused
                    refresh()
                more=button("Quản lý ▾",manage)
                start=button("Đăng nhập",login,True)
                if green:start.setStyleSheet("QPushButton#primary{background:#099979;border-color:#32b999}")
                card=surface("account",60)
                card.setStyleSheet(f"QFrame#account{{background:{fill};border:1px solid #344256;border-left:3px solid {accent};border-radius:11px}}")
                line=QHBoxLayout(card)
                line.setContentsMargins(13,7,13,7)
                badge=label("#"+key,"smalltag")
                badge.setFixedSize(36,21)
                badge.setAlignment(Qt.AlignCenter)
                line.addWidget(badge)
                line.addLayout(info,1)
                line.addWidget(start)
                line.addWidget(more)
                rows.addWidget(card)
            def create():
                k=next((v for v in range(2,100) if str(v) not in names),None)
                if k is None:return
                names[str(k)]=f"Tài khoản #{k}"
                add(str(k))
                refresh()
            for k in names:add(k)
            guest=surface("guest",54)
            guest.setStyleSheet("QFrame#guest{background:#161c28;border:1px dashed #324561;border-radius:11px}")
            guestrow=QHBoxLayout(guest)
            guestrow.setContentsMargins(13,5,10,5)
            a=QVBoxLayout()
            a.setSpacing(1)
            a.addWidget(label("Ưu tiên cuối · Phiên khách","navname"))
            a.addWidget(label("Chỉ tự kích hoạt khi toàn bộ tài khoản đăng nhập tạm hết hạn mức (giữ nguyên đăng nhập gốc).","hint"))
            guestrow.addLayout(a,1)
            if green:
                open_button=button("Mở phiên khách",lambda:self.send("settings-web chatgpt-web guest open"))
                open_button.setToolTip("Hoàn tất xác minh nếu được hỏi, rồi đóng cửa sổ và thử lại.")
                guestrow.addWidget(open_button)
            col.addWidget(guest)
            col.addSpacing(2)
            checks=[]
            laneTitle=label("","navname")
            def all_lanes(on):
                data["lanes"]=list(range(1,limit[0]+1)) if on else []
                refresh()
            col.addWidget(row(laneTitle,None,button("Chọn tất cả",lambda:all_lanes(True)),button("Bỏ chọn tất cả",lambda:all_lanes(False))))
            def toggle(j,on):
                data["lanes"]=sorted((set(data["lanes"]) - {j})|({j} if on else set()))
                refresh()
            for j in range(1,5):
                box=surface("lane",46)
                check=QCheckBox(f"Trình duyệt #{j}")
                check.setStyleSheet(f"QCheckBox{{font-weight:bold}} QCheckBox::indicator:checked{{background:{accent}}}")
                check.clicked.connect(lambda on,num=j:toggle(num,on))
                note=label("","smalltag")
                mark=label("")
                note.setFixedHeight(26)
                mark.setPixmap(self.web_icon(id).pixmap(16,16))
                r=QHBoxLayout(box)
                r.setContentsMargins(15,6,13,6)
                r.addWidget(check)
                r.addWidget(mark)
                r.addStretch()
                r.addWidget(note)
                col.addWidget(box)
                checks.append((box,check,note))
            col.addStretch()
            refreshers.append(refresh)
            refresh()
        page("gemini-web")
        page("chatgpt-web")
        select(int(i=="chatgpt-web"))
        def config():
            if self.flow_settings(d,limit):
                for field,v in zip((browsers,tabsper),limit):field[3](str(v))
                for fn in refreshers:fn()
                self.orders[False][1]()
                settings.setText(f"Cài đặt luồng ({limit[0]}×{limit[1]})")
        settings=button(f"Cài đặt luồng ({limit[0]}×{limit[1]})",config)
        settings.setIcon(self.shell.icon("toolbar-configuration"))
        settings.setFixedSize(163,40)
        close=button("Đóng",d.accept)
        close.setFixedSize(72,39)
        layout.addWidget(row(settings,None,close))

        d.exec()
        self.session_views.clear()
        d.deleteLater()


    def build(self):
        f=self.field
        shared={"shared-ai":"Theo thứ tự nguồn của Cấu hình AI"}
        modes={"online":"Trực tuyến","local":"Cục bộ"}
        self.page=0
        group=QGroupBox("NGUỒN AI DÙNG CHUNG")
        ai_layout=QVBoxLayout(group)
        ai_layout.setContentsMargins(19,26,19,18)
        tabs=self.tabs
        ai_layout.addWidget(tabs)
        self.layouts[0].addWidget(group)
        self.drafts={}
        for p in self.providers.values():
            if p["web"]:continue
            for k,default in [(p["model"],"")]+([("assistant-"+p["id"]+"-url",p["endpoint"])] if p["editable"] else []):
                self.bind(k,default,lambda key=k:self.drafts[key],lambda v,key=k:self.drafts.__setitem__(key,v))
        self.web={}
        self.orders={}
        for i in ("gemini-web","chatgpt-web"):
            self.bind("ai-"+i+"-profiles","",lambda k=i:self.web[k],lambda v,k=i:self.web.__setitem__(k,v))
        self.ai_list(tabs,False)
        self.ai_list(tabs,True)
        self.size_sources(0)

        from dubbing_settings import Dubbing
        self.dubbing=Dubbing(self)
        self.page=2
        area=self.layouts[2]
        area.setContentsMargins(0,0,12,12)
        area.setSpacing(18)
        def comic_box(title):
            group=QGroupBox(title)
            self.form=QFormLayout(group)
            self.form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
            self.form.setContentsMargins(18,28,18,18)
            self.form.setSpacing(10)
            self.form.setLabelAlignment(Qt.AlignLeft|Qt.AlignVCenter)
            area.addWidget(group)
        comic_box("NGUỒN DỊCH TRUYỆN")
        mode=f("comic-ai-mode","Chế độ chuyển ngữ","online",modes)
        mode.setAccessibleName("Chế độ dịch truyện")
        mode.setFixedHeight(36)
        self.form.labelForField(mode).setMinimumWidth(117)
        comic_form=self.form
        pickers={}
        for kind,providers in [("online",self.online),("local",self.local)]:
            choices=shared|providers
            combo=f("comic-"+kind+"-source","Nguồn ưu tiên","shared-ai",choices)
            combo.setAccessibleName("Nguồn dịch truyện")
            combo.setFixedHeight(36)
            pickers[kind]=combo
        self.comic_pickers=pickers
        def sync_comic(*_):
            for kind,combo in pickers.items():
                comic_form.setRowVisible(combo,mode.currentData()==kind)
                for i in range(1,combo.count()):
                    key=combo.itemData(i)
                    p=self.providers.get(key,{})
                    ready=key in ("m2m100","google") or p.get("web") or p.get("ready")
                    if p and not ready:
                        ready=self.drafts.get(p["model"]) and (not p["required"] or p["hasKey"] or self.secrets.get(p["secret"]))
                    item=combo.model().item(i)
                    item.setEnabled(bool(ready))
                    title=(self.local if kind=="local" else self.online).get(key,key)
                    item.setText(title+("" if ready else " · Chưa cấu hình"))
        mode.currentIndexChanged.connect(sync_comic)
        self.nav.currentRowChanged.connect(lambda n:sync_comic() if n==2 else None)
        sync_comic()
        note=label("Trực tuyến dùng nguồn Web/API trong Cấu hình AI. Cục bộ dùng M2M100 hoặc LM Studio/Ollama. Chỉ gửi văn bản OCR và ngữ cảnh cho nguồn dịch. Nhận dạng chữ và phục hồi nền xử lý trên máy.","hint")
        note.setMinimumHeight(37)
        self.form.addRow(note)
        comic_box("DỰNG TRANG VÀ CHẤT LƯỢNG")
        order=f("comic-reading-order","Thứ tự khung thoại","rtl",{"rtl":"Phải sang trái · Manga","ltr":"Trái sang phải · Truyện màu / Webtoon"})
        order.setFixedHeight(36)
        self.form.labelForField(order).setMinimumWidth(140)
        for key,title,default,lo,hi,step in [
            ("comic-detection-size","Kích thước nhận dạng",1536,512,2560,256),
            ("comic-inpainting-size","Kích thước phục hồi nền",1024,512,2048,256),
            ("comic-font-size","Cỡ chữ xuất ban đầu",0,0,100,1)]:
            number=f(key,title,default,(lo,hi,step,""))
            number.setFixedHeight(39)
            if not lo:number.setSpecialValueText("Tự vừa khung thoại")
        note=label("Bộ xử lý chạy CPU trong tiến trình riêng. Kiểm tra model trong Trung tâm tài nguyên trước khi dịch. Ảnh gốc, nền sạch và lớp chữ được giữ riêng trong dự án.","hint")
        note.setMinimumHeight(37)
        self.form.addRow(note)
        comic_box("NGỮ CẢNH VÀ THUẬT NGỮ")
        notes=QPlainTextEdit()
        notes.setAccessibleName("Ngữ cảnh và thuật ngữ")
        notes.setPlaceholderText("Tên nhân vật, cách xưng hô, thuật ngữ và bối cảnh cần giữ nhất quán…")
        notes.setFixedHeight(192)
        self.bind("comic-context-notes","",notes.toPlainText,notes.setPlainText)
        notes.textChanged.connect(self.changed)
        self.form.addRow(notes)
        def open_comic_resources():
            self.send("settings-comic-resources")
        resources=button("Mở tài nguyên dịch truyện",open_comic_resources)
        resources.setIcon(self.shell.icon("toolbar-resources"))
        resources.setIconSize(QSize(20,20))
        resources.setFixedHeight(36)
        area.addWidget(resources)
        from review_settings import Review
        self.review=Review(self)
        from tts_settings import SpeechSettings
        self.tts=SpeechSettings(self)
        self.subtitle_page(modes)
        self.download_page()
        self.mcp_page()

    def mcp_page(self):
        self.page=7
        area=self.layouts[7]
        area.setContentsMargins(0,5,9,6)
        area.setSpacing(20)
        def section(title):
            box=QGroupBox(title)
            form=QFormLayout(box)
            form.setContentsMargins(18,27,18,18)
            form.setSpacing(10)
            form.setHorizontalSpacing(16)
            form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
            form.setLabelAlignment(Qt.AlignLeft|Qt.AlignVCenter)
            area.addWidget(box)
            self.form=form
            return form
        f=section("NGUỒN AI CỦA TRỢ LÝ")
        power=self.mcp_power=QPushButton()
        power.setAccessibleName("Bật hoặc tắt AI MCP")
        power.setCheckable(True)
        power.setAutoDefault(False)
        power.setFixedSize(87,38)
        power.setStyleSheet("""QPushButton{background:#311721;color:#ffb9bd;border:1px solid #793047;border-radius:14px;font-weight:600;padding:0}
            QPushButton:checked{background:#112f2d;border-color:#158069;color:#6cdec1}
            QPushButton:hover{border-color:#8892ff}""")
        def paint(on):
            power.setText("Bật · ON" if on else "Tắt · OFF")
        power.toggled.connect(paint)
        self.bind("assistant-enabled","0",lambda:str(int(power.isChecked())),lambda v:power.setChecked(v=="1"))
        paint(power.isChecked())
        power.toggled.connect(self.changed)
        power_row=row(label("Trợ lý AI MCP"),None,power)
        power_row.setFixedHeight(38)
        f.addRow(power_row)
        note=label("AI MCP chỉ sử dụng nguồn AI dạng API đã cấu hình trong Cấu hình AI (không dùng nguồn Web).","hint")
        note.setWordWrap(True)
        note.setMinimumHeight(20)
        f.addRow(note)
        picker=self.mcp_source=QComboBox()
        picker.setAccessibleName("Nguồn AI (API)")
        picker.setStyleSheet("QComboBox{min-height:22px} QAbstractItemView::item{min-height:33px} QAbstractItemView::item:disabled{color:#67758b}")
        picker.setFixedHeight(36)
        picker.setMaxVisibleItems(12)
        f.addRow("Nguồn AI (API)",picker)
        self.mcp_model=label("")
        self.mcp_model.setTextFormat(Qt.PlainText)
        self.mcp_model.setWordWrap(True)
        self.mcp_model.setMinimumHeight(19)
        f.addRow("Model đang chọn",self.mcp_model)
        def configure():
            local=self.providers.get(picker.currentData(),{}).get("local",False)
            self.nav.setCurrentRow(0)
            self.mode_buttons[int(local)].click()
        self.mcp_config=button("Mở Cấu hình AI",configure)
        self.mcp_config.setIcon(self.shell.icon("automation"))
        self.mcp_config.setIconSize(QSize(20,20))
        self.mcp_config.setFixedSize(143,36)
        config_row=row(self.mcp_config,None)
        config_row.setFixedHeight(36)
        f.addRow(config_row)
        self.bind("assistant-source","",lambda:picker.currentData() or "",self.refresh_mcp)
        picker.currentIndexChanged.connect(self.mcp_selection)
        picker.currentIndexChanged.connect(self.changed)
        self.nav.currentRowChanged.connect(lambda i:self.refresh_mcp() if i==7 else None)
        f=section("CÁCH TRỢ LÝ LÀM VIỆC")
        self.mcp_auto=self.field("assistant-auto","Tự thực hiện yêu cầu","1","flag")
        self.mcp_auto.setStyleSheet("QCheckBox::indicator{width:13px;height:13px;border-radius:1px;border:1px solid #080e17;background:#0b1019} QCheckBox::indicator:checked{background:#324573}")
        note=label("Bật: trợ lý thực hiện yêu cầu khi đủ thông tin. Tắt: trợ lý hiện khung xác nhận trước các thao tác cần xác nhận. Nút Tự làm trong khung chat sử dụng cùng thiết lập này.","hint")
        note.setWordWrap(True)
        note.setMinimumHeight(36)
        f.addRow(note)

    def refresh_mcp(self,selected=None):
        from PySide6.QtCore import QSignalBlocker
        picker=self.mcp_source
        if selected is None:selected=picker.currentData()
        ready=[]
        with QSignalBlocker(picker):
            picker.clear()
            for k,p in self.providers.items():
                if p["web"]:continue
                model=self.drafts.get(p["model"],"").strip()
                endpoint=self.drafts.get("assistant-"+k+"-url",p["endpoint"])
                verified=model!=self.values.get(p["model"],"") or p.get("ready",False)
                enabled=bool(model and endpoint and verified and (not p["required"] or p["hasKey"] or self.secrets.get(p["secret"])))
                if enabled:ready.append(k)
                picker.addItem(p["name"]+("" if enabled else " · Chưa cấu hình"),k)
                picker.model().item(picker.count()-1).setEnabled(enabled)
            order=self.orders[False][0]+self.orders[True][0]+ready
            if selected not in ready:selected=next((k for k in order if k in ready),"")
            picker.setCurrentIndex(picker.findData(selected))
        self.mcp_selection()
        if "assistant-source" in self.fields:self.changed()

    def mcp_selection(self,*_):
        provider=self.providers.get(self.mcp_source.currentData())
        self.mcp_model.setText(self.drafts[provider["model"]] if provider else
            "Chưa có nguồn AI dạng API. Mở Cấu hình AI để gắn khóa API.")

    def download_page(self):
        self.page=6
        area=self.layouts[6]
        area.setContentsMargins(0,5,9,6)
        area.setSpacing(20)
        def section(title):
            group=QGroupBox(title)
            self.form=QFormLayout(group)
            self.form.setContentsMargins(18,27,18,18)
            self.form.setLabelAlignment(Qt.AlignLeft|Qt.AlignVCenter)
            self.form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
            self.form.setSpacing(10)
            self.form.setHorizontalSpacing(16)
            area.addWidget(group)
        def note(text):
            w=label(text,"hint")
            w.setWordWrap(True)
            w.setMinimumHeight(19)
            self.form.addRow(w)
        section("CHẤT LƯỢNG VIDEO")
        options={"best":"Cao nhất nền tảng cung cấp","2160":"4K · 2160p","1440":"2K · 1440p",
                 "1080":"Full HD · 1080p","720":"HD · 720p","540":"540p","480":"SD · 480p","360":"360p"}
        quality=self.field("download-quality","Chất lượng tải xuống","best",options)
        quality.setStyleSheet("min-height:22px")
        quality.setFixedHeight(36)
        self.download_quality=quality
        note("Áp dụng cho các lượt tải mới trên mọi nền tảng. Chọn Cao nhất để lấy chất lượng tốt nhất nguồn cung cấp. Các mức còn lại ưu tiên độ phân giải đã chọn, nếu nguồn không có, bộ tải sẽ chọn chất lượng có sẵn phù hợp. Video thấp hơn mức đã chọn vẫn tải bình thường và có cảnh báo. Không phóng to video.")
        section("BỘ NHỚ ĐỆM DANH MỤC")
        cache=self.field("catalog-cache-mb","Dung lượng tối đa trên ổ đĩa",200,(1,4096,50," MB"))
        cache.setStyleSheet("min-height:24px")
        cache.setFixedHeight(38)
        self.download_cache=cache
        note("Lưu ảnh bìa và trang đầu của danh mục để mở lại nhanh. Mặc định 200 MB.")
        section("THƯ MỤC LƯU TRỮ")
        self.download_folders={}
        for key,title,default in (("video-download","Video tải xuống",self.state["videoFolder"]),
                                  ("manga-download","Manga tải xuống",self.state["mangaFolder"]),
                                  ("video-export-folder","Video đã xuất","")):
            field=QLineEdit()
            field.setAccessibleName(title)
            field.setStyleSheet("min-height:22px")
            field.setFixedHeight(36)
            if not default:field.setPlaceholderText("Dùng thư mục dự án nếu để trống")
            self.bind(key,default,lambda w=field:w.text().strip(),field.setText)
            field.textChanged.connect(self.changed)
            self.download_folders[key]=field
            def choose(w=field):
                path=QFileDialog.getExistingDirectory(self,"Chọn thư mục",w.text())
                if path:w.setText(path)
            pick=button("Chọn thư mục",choose)
            pick.setIcon(self.shell.icon("open"))
            pick.setIconSize(QSize(20,20))
            pick.setFixedSize(134,36)
            line=row(field,pick)
            line.layout().setSpacing(6)
            self.form.addRow(title,line)

    def subtitle_page(self,modes):
        from PySide6.QtCore import QTimer
        self.page=5
        area=self.layouts[5]
        area.setSpacing(20)
        area.setContentsMargins(0,3,9,6)
        def section(title):
            group=QGroupBox(title)
            self.form=QFormLayout(group)
            self.form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
            self.form.setLabelAlignment(Qt.AlignLeft|Qt.AlignVCenter)
            self.form.setContentsMargins(18,27,18,18)
            self.form.setSpacing(10)
            area.addWidget(group)
        def combo(key,title,default,choices):
            w=self.field(key,title,default,choices)
            w.setStyleSheet("min-height:22px")
            w.setFixedHeight(36)
            self.form.labelForField(w).setMinimumWidth(98)
            return w
        section("NHẬN DẠNG LỜI NÓI")
        self.stt_badge=label("Đang áp dụng","smalltag")
        self.stt_badge.setAlignment(Qt.AlignCenter)
        self.stt_badge.setFixedSize(98,25)
        self.form.addRow(row(None,self.stt_badge))
        self.whisper_names={"small":"Whisper Small · đa ngôn ngữ","base":"Whisper Base · nhẹ hơn","medium":"Whisper Medium · lớn hơn"}
        self.whisper=QComboBox()
        self.whisper.setAccessibleName("Phương thức")
        self.whisper.setStyleSheet("min-height:22px")
        self.whisper.setFixedHeight(36)
        for key,title in self.whisper_names.items():self.whisper.addItem(title,key)
        self.form.addRow("Phương thức",self.whisper)
        self.whisper_ready={}
        def select(key):
            self.whisper_choice=key
            self.check_whisper(True)
        self.whisper_note=label("","hint")
        self.bind("stt-model","small",lambda:self.whisper_choice,select)
        def choose(idx):
            if idx>=0 and self.whisper_ready.get(self.whisper.itemData(idx)):
                self.whisper_choice=self.whisper.itemData(idx)
                self.changed()
        self.whisper.currentIndexChanged.connect(choose)
        self.subtitle_language=combo("stt-language","Ngôn ngữ video","",dict(zip(" vi en zh ja ko fr de es th id ru".split(" "),"Tự nhận dạng|Tiếng Việt|Tiếng Anh|Tiếng Trung|Tiếng Nhật|Tiếng Hàn|Tiếng Pháp|Tiếng Đức|Tiếng Tây Ban Nha|Tiếng Thái|Tiếng Indonesia|Tiếng Nga".split("|"))))
        self.whisper_note.setMinimumHeight(19)
        self.form.addRow(self.whisper_note)
        self.form.addRow(label("Dùng cho STT và bước tạo phụ đề gốc khi chưa có layer phụ đề. Base và Medium có thể tải ở Tài nguyên.","hint"))
        section("DỊCH PHỤ ĐỀ")
        self.subtitle_mode=combo("subtitle-ai-mode","Nguồn dịch phụ đề","online",modes)
        self.form.addRow(label("Lấy nguồn từ tab tương ứng trong Cấu hình AI.","hint"))
        section("NGẮT CÂU")
        self.width_slider=QSlider(Qt.Horizontal)
        self.width_slider.setRange(20,80)
        self.width_slider.setAccessibleName("Độ rộng tối đa một dòng")
        self.width_slider.setStyleSheet(self.tts.speed.styleSheet())
        self.bind("stt-line-width","54",lambda:str(self.width_slider.value()),lambda v:self.width_slider.setValue(int(v) if str(v).isdigit() else 54))
        value=label(str(self.width_slider.value()))
        value.setFixedWidth(44)
        self.width_slider.valueChanged.connect(lambda n:value.setText(str(n)))
        self.width_slider.valueChanged.connect(self.changed)
        title=label("Độ rộng tối đa một dòng")
        title.setFixedWidth(180)
        self.form.addRow(row(title,self.width_slider,value))
        self.whisper_timer=QTimer(self)
        self.whisper_timer.timeout.connect(lambda:self.check_whisper() if self.whisper.isVisible() else None)
        self.whisper_timer.start(1500)
        self.nav.currentRowChanged.connect(lambda i:self.check_whisper() if i==5 else None)

    def check_whisper(self,force=False):
        from pathlib import Path
        from PySide6.QtCore import QSignalBlocker
        root=self.state.get("whisperRoot") or self.values.get("models-directory")
        def installed(k):
            if not root:return False
            try:
                for name in ("model.bin","tokenizer.json","config.json","vocabulary.txt"):
                    with (Path(root)/("whisper-"+k)/name).open("rb") as f:
                        if not f.read(1):return False
                return True
            except OSError:return False
        ready={k:installed(k) for k in self.whisper_names}
        if not force and self.whisper_ready==ready:return
        self.whisper_ready=ready
        w=self.whisper
        with QSignalBlocker(w):
            for i,(k,title) in enumerate(self.whisper_names.items()):
                w.model().item(i).setEnabled(ready[k])
                w.setItemText(i,title+("" if ready[k] else " · Chưa cài"))
                w.setItemData(i,"Đã cài model." if ready[k] else "Mở Tài nguyên để cài model trước khi chọn.",Qt.ToolTipRole)
            w.setPlaceholderText("Chọn model đã cài" if any(ready.values()) else "Chưa có model · Mở Tài nguyên để cài")
            w.setCurrentIndex(w.findData(self.whisper_choice) if ready.get(self.whisper_choice) else -1)
        self.stt_badge.setVisible(w.currentIndex()>=0)
        self.whisper_note.setText("Chỉ chọn được model đã cài đầy đủ. Model chưa cài bị khóa, mở Tài nguyên để cài." if any(ready.values()) else "Chưa có model Whisper sẵn sàng. Mở Tài nguyên để cài model nhận dạng.")

    def reset(self):
        n=self.stack.currentIndex()
        if n==1:
            self.dubbing.cancel_load()
            self.dubbing.previous=None
        for key,(page,default,get,put,old) in self.fields.items():
            if page==n and key!="review-context-profiles":put(default)
        if n==0:
            self.secrets.clear()
            self.refresh_mcp()
            self.orders[True][1]()
        if n==3:
            self.review.previous=None
            self.review.cancel_load()
            self.review.refresh()
        if n==4:
            self.tts.fill_languages("vi")
            self.tts.cancel_load()
            self.tts.refresh()
        if n==1:self.dubbing.refresh()
        if n in (0,1):self.orders[False][1]()
        self.changed()

    def diff(self):
        return {k:get() for k,(_,_,get,_,old) in self.fields.items() if get()!=old}|self.secrets

    def changed(self,*args):
        changes=self.diff()
        dirty=bool(changes)
        self.pending_badge.setVisible(dirty)
        if hasattr(self,"dubbing"):
            for badge in self.dubbing.pending_tags:
                badge.setVisible(any(k.startswith("voiceover-") and self.fields[k][0]==1 for k in changes))
        if hasattr(self,"stt_badge"):
            pending="stt-model" in changes
            self.stt_badge.setText("Chưa lưu" if pending else "Đang áp dụng")
            self.stt_badge.setVisible(self.whisper.currentIndex()>=0)
            color,bg=("#ffd279","#312510") if pending else ("#50dfb6","#122d28")
            self.stt_badge.setStyleSheet(f"background:{bg};color:{color};border:1px solid {color};border-radius:8px;font-size:11px")
        if hasattr(self,"tts"):self.tts.badges(any(k.startswith("tts-") for k in changes))
        if hasattr(self,"review"):
            for badge in self.review.pending_tags:badge.setVisible(any(k.startswith("review-") for k in changes))
        self.status.setText("Có thay đổi chưa lưu" if dirty else "Đã lưu thiết lập")
        self.status.setStyleSheet("padding:3px 12px;font-size:11px;border:1px solid #287155;border-radius:9px;background:#152e30;color:"+("#ffcd83" if dirty else "#62dfd4"))
        self.save.setEnabled(not self.pending and not any(getattr(getattr(self,k,None),"worker",None) for k in ("dubbing","review","tts")))
        if dirty:self.status.setStyleSheet("padding:3px 12px;font-size:11px;border:1px solid #805d18;border-radius:9px;background:#2a2417;color:#ffcd5c")
        self.msg.setText("Lưu để áp dụng các thay đổi." if dirty else "Thiết lập đã lưu.")

    def submit(self):
        diff=self.diff()
        if self.pending or self.dubbing.worker or self.review.worker or self.tts.worker:return
        if any(k.startswith("tts-") for k in diff):
            error=self.tts.validate()
            if error:
                self.msg.setText(error)
                return
        if "stt-model" in diff and not self.whisper_ready.get(diff["stt-model"]):
            self.msg.setText("Chọn model Whisper đã cài trong Phụ đề.")
            return
        if any(k.startswith("review-") for k in diff):
            r=self.review
            if not r.writer.model().item(r.writer.currentIndex()).isEnabled():
                self.msg.setText("Chọn nguồn viết lời dẫn đã bật trong Cấu hình AI.")
                return
            if any(k.startswith(("review-online-","review-capcut-","review-voice-engine")) for k in diff) and r.data["engine"] in r.pickers[False][1]:
                voice=r.pickers[False][-1]
                if not voice.currentData():
                    self.msg.setText("Chọn giọng đọc review trước khi lưu.")
                    return
                diff["review-voice-id"]=str(voice.currentData())+"\t"+voice.currentText()
        for prefix,enabled,key,engine,allowed in [
            ("review-","review-reference-enabled","review-reference","review-voice-engine",("vieneu","chatterbox"))]:
            if not any(k.startswith(prefix) for k in diff) or self.fields[enabled][2]()!="1":continue
            from pathlib import Path
            value=self.fields[key][2]()
            if self.fields[engine][2]() not in allowed:
                self.msg.setText("Chọn nguồn Cục bộ cho Giọng đọc hoặc VieNeu / Chatterbox cho Review phim để dùng giọng clone.")
                return
            if (not value or not Path(value).is_file()) and (value!=self.values.get(key) or enabled in diff):
                self.msg.setText("Chọn hồ sơ giọng còn mẫu âm thanh trong thư viện.")
                return
        if any(k.startswith("voiceover-") for k in diff) and self.dubbing.clone.isChecked() and self.dubbing.data["engine"] in ("vieneu","chatterbox"):
            from pathlib import Path
            if not self.dubbing.ref.currentData() or not Path(self.dubbing.ref.currentData()).is_file():
                self.msg.setText("Chọn tệp giọng mẫu có sẵn để dùng giọng clone.")
                return
        if not diff:
            self.msg.setText("Thiết lập đã lưu.")
            return
        if not self.fields["ai-local-order"][2]():
            self.msg.setText("Chọn ít nhất một nguồn cho mỗi chế độ AI.")
            return
        if any(k.startswith("comic-") for k in diff):
            picker=self.comic_pickers[self.fields["comic-ai-mode"][2]()]
            if not picker.model().item(picker.currentIndex()).isEnabled():
                self.msg.setText("Nguồn dịch truyện chưa cấu hình. Kiểm tra Cấu hình AI hoặc chọn nguồn khác.")
                return
        if len(self.fields["comic-context-notes"][2]())>4000:
            self.msg.setText("Ghi chú dịch truyện tối đa 4.000 ký tự.")
            return
        for k in ("voiceover","tts","review"):
            i=diff.get(k+"-engine" if k!="review" else "review-voice-engine")
            if i in ("edge","capcut","google"):diff[k+("-online-provider" if k=="tts" else "-online-engine")]=i
            elif i in ("capcut-direct","capcut-web"):diff[k+"-online-engine"]="capcut"
            elif i and k!="tts":diff[k+"-local-engine"]=i
        self.pending=True
        self.setEnabled(False)
        self.send("settings-save "+base64.b64encode(json.dumps(diff).encode()).decode())

    def finish(self,error=""):
        self.pending=False
        self.setEnabled(True)
        if error:
            self.msg.setText(error)
            return
        for p in self.providers.values():
            if p["secret"] in self.secrets:p["hasKey"]=bool(self.secrets[p["secret"]])
        self.secrets.clear()
        for k,(page,default,get,put,old) in self.fields.items():
            self.fields[k]=(page,default,get,put,get())
        self.tts.refresh()
        self.changed()
        self.msg.setText("Đã lưu cài đặt.")

    def reject(self):
        if self.pending:return
        if self.diff() and QMessageBox.question(self,"Thiết lập chung","Bỏ các thay đổi chưa lưu?",QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:return
        super().reject()

