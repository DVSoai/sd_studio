"""Qt assistant, hosted by the workspace. The host owns keys and action approval."""
import base64
from time import monotonic
from mcp_gateway import public_data, scrub_text
from PySide6.QtCore import Qt, QSize, QTime, QTimer
from PySide6.QtGui import QIcon,QPixmap,QPainter,QPen
from PySide6.QtWidgets import (QDialog,QWidget,QFrame,QLabel,QPushButton,QPlainTextEdit,
    QVBoxLayout,QHBoxLayout,QScrollArea,QMessageBox,QProgressBar,QMenu,QToolButton)

STYLE="""
#chatRoot {background:#0e131e;border:1px solid #34405a;border-radius:18px}
#chatRoot QWidget {font:13px 'Segoe UI';color:#e4ebfc;background:transparent;border:none}
#chatRoot QFrame#hero {border:1px solid #303e58;border-radius:13px;background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #1f2541,stop:1 #112231)}
#chatRoot #badge {background:#303c87;border:1px solid #5569bd;border-radius:12px}
#chatRoot #brand {font-size:9px;letter-spacing:1px;font-weight:700;color:#94ccef}
#chatRoot #heading {font-weight:bold;font-size:16px}
#chatRoot #session {background:#151e2d;border:1px solid #293448;border-radius:10px}
#chatRoot #source {font-size:11px}
#chatRoot #status {background:#153336;color:#89e7d1;border-radius:8px;font-size:11px;padding:3px 11px}
#chatRoot QPushButton {background:#1c2536;border:1px solid #364157;border-radius:9px;padding:0 9px}
#chatRoot QPushButton:hover {background:#273354;border-color:#8498ff}
#chatRoot QPushButton:disabled {color:#77869d;border-color:#253145;background:#161d2c}
#chatRoot QPushButton#primary,#chatRoot QPushButton:checked {background:qlineargradient(x1:0,y1:0,x2:1,y2:0.7,stop:0 #564bdd,stop:1 #087dc3);border-color:#778af9;font-weight:600}
#chatRoot QPushButton#configure {background:#1d3551;border-color:#50c5e4;font-weight:600}
#chatRoot QPushButton#send {background:qlineargradient(x1:0,y1:0,x2:1,y2:0.7,stop:0 #6153ee,stop:1 #159dea);font-weight:700;border-color:#7292fa}
#chatRoot QPushButton#send:disabled {background:#263655;color:#96a4bc}
#chatRoot QPushButton#journal:checked {background:#423b81;border-color:#8e90ef}
#chatRoot #drawer #status {background:#172837;color:#8dcde2;border:1px solid #2e4b60;padding:3px 13px}
#chatRoot #drawer #heading {font-size:14px}
#chatRoot #messages {background:#0b1019;border-radius:13px}
#chatRoot #composer {background:#161e2d;border:1px solid #414f69;border-radius:16px}

#chatRoot #hint {color:#9dabc3;font-size:11px}
#chatRoot #aiBubble {background:#192233;border:1px solid #30394c;border-radius:16px}
#chatRoot #userBubble {background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #5044e6,stop:1 #2462e9);border:1px solid #7085ff;border-radius:16px}
#chatRoot #author {font-size:10px;font-weight:bold;color:#bfd1ff}
#chatRoot #avatar {font: bold 10px 'Segoe UI';color:#7be4dc;background:#173244;border:1px solid #29435a;border-radius:8px}
#chatRoot #drawer {background:#151c2b;border:1px solid #43516a;border-radius:12px}
#chatRoot #logs {background:#101622;border:1px solid #303e55;border-radius:12px;padding:10px}
#chatRoot QScrollBar:vertical {width:5px;background:transparent}
#chatRoot QScrollBar::handle:vertical {background:#394c68;border-radius:2px;min-height:22px}
#chatRoot QScrollBar::sub-line:vertical,#chatRoot QScrollBar::add-line:vertical {height:0}
#chatRoot QScrollBar::sub-page:vertical,#chatRoot QScrollBar::add-page:vertical {background:transparent;border:none}
#chatRoot QProgressBar {background:#263149;border-radius:3px}
#chatRoot QProgressBar::chunk {background:#659bf7}
"""

def box(parent,name="",horizontal=False,pad=0,gap=8):
    w=QFrame()
    w.setObjectName(name)
    layout=(QHBoxLayout if horizontal else QVBoxLayout)(w)
    layout.setContentsMargins(pad,pad,pad,pad)
    layout.setSpacing(gap)
    if parent is not None:parent.addWidget(w)
    else:layout.owner=w
    return layout

def text(layout,value,name=""):
    w=QLabel()
    w.setTextFormat(Qt.PlainText)
    w.setText(value)
    w.setObjectName(name)
    layout.addWidget(w)
    return w

class Prompt(QPlainTextEdit):
    def keyPressEvent(self,e):
        if e.key() in (Qt.Key_Return,Qt.Key_Enter) and not e.modifiers()&Qt.ShiftModifier:
            if not e.isAutoRepeat():self.submit()
            return
        super().keyPressEvent(e)

class Chat(QDialog):
    def __init__(self,shell,send):
        super().__init__(shell,Qt.Dialog|Qt.FramelessWindowHint)
        self.shell=shell
        self.send=send
        self.busy=False
        self.setWindowTitle("AI MCP · Trợ lý SD Studio")
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.resize(550,min(800,max(500,self.screen().availableGeometry().height()-20)))
        outside=QVBoxLayout(self)
        outside.setContentsMargins(0,0,0,0)
        root=box(outside,"chatRoot",pad=12,gap=9)
        self.setStyleSheet(STYLE)
        hero=box(root,"hero",True,11,10)
        hero.parentWidget().setFixedHeight(64)
        logo=text(hero,"","badge")
        logo.setFixedSize(40,40)
        logo.setAlignment(Qt.AlignCenter)
        logo.setPixmap(shell.icon("window/ai-mcp").pixmap(25,25))
        title=box(hero,gap=1)
        text(title,"SD STUDIO  ·  AI MCP API","brand")
        text(title,"Trợ lý SD Studio","heading")
        hero.addStretch()
        self.btn(hero,"−",30,30,self.minimize).setToolTip("Ẩn chat")
        self.btn(hero,"×",30,30,self.close).setToolTip("Đóng và dừng trợ lý")
        band=box(root,"session",True)
        band.setContentsMargins(38,0,10,0)
        band.parentWidget().setFixedHeight(38)
        self.source=text(band,"","source")
        band.addStretch()
        self.status=text(band,"","status")
        self.status.setFixedHeight(22)
        band.parentWidget().mousePressEvent=lambda e:self.configure()
        band.parentWidget().setToolTip("Mở thiết lập AI MCP")
        tabs=box(root,horizontal=True)
        tabs.setContentsMargins(0,3,12,0)
        self.btn(tabs,"Trợ lý",71,34,self.hide_log,primary=True)
        tabs.addStretch()
        self.journal=self.btn(tabs,"Nhật ký",92,34,self.toggle_log,"window/ai-log")
        self.journal.setObjectName("journal")
        self.journal.setCheckable(True)
        self.scroll=QScrollArea()
        self.scroll.setObjectName("messages")
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.messages=box(None,pad=6,gap=16)
        self.messages.setContentsMargins(6,14,6,6)
        self.messages.setAlignment(Qt.AlignTop)
        self.scroll.setWidget(self.messages.owner)
        del self.messages.owner
        root.addWidget(self.scroll,1)
        self.follow_end=True
        bar=self.scroll.verticalScrollBar()
        bar.rangeChanged.connect(lambda _,end:bar.setValue(end) if self.follow_end else None)
        bar.valueChanged.connect(lambda pos:setattr(self,"follow_end",pos>=bar.maximum()-2))
        feedback=box(root,"session",pad=9)
        self.feedback=feedback.parentWidget()
        self.activity=text(feedback,"SD Studio đang xử lý…")
        self.bar=QProgressBar()
        self.bar.setRange(0,0)
        self.bar.setFixedHeight(6)
        feedback.addWidget(self.bar)
        self.details=text(feedback,"")
        self.details.setWordWrap(True)
        actions=box(feedback,horizontal=True)
        self.actions=actions.parentWidget()
        self.btn(actions,"Hủy thao tác",130,33,lambda:send("chat cancel"),"stop")
        actions.addStretch()
        self.btn(actions,"Đồng ý thực hiện",165,33,lambda:send("chat accept"),"check",True)
        self.feedback.hide()
        self.tick=QTimer(self,interval=500)
        self.tick.timeout.connect(self.update_elapsed)
        self.stage=""
        composer=box(root,"composer",pad=10,gap=5)
        composer.parentWidget().setFixedHeight(172 if self.height()>=660 else 125)
        self.prompt=Prompt()
        self.prompt.submit=self.submit
        self.prompt.setPlaceholderText("Bạn muốn SD Studio làm gì?\nNhập yêu cầu hoặc dán đường dẫn video...")
        self.placeholder=self.prompt.placeholderText()
        self.prompt.setStyleSheet("padding:4px")
        composer.addWidget(self.prompt,1)
        buttons=box(composer,horizontal=True,gap=6)
        self.clear=self.btn(buttons,"Clear",80,37,lambda:send("chat clear"),"clear")
        self.clear.setToolTip("Dọn sạch toàn bộ lịch sử trò chuyện")
        self.auto=self.btn(buttons,"Tự làm",100,37,lambda:send("chat auto"),"automation")
        self.auto.setCheckable(True)
        buttons.addStretch()
        self.stop=self.btn(buttons,"Dừng",82,37,lambda:send("chat stop"),"stop")
        self.stop.setEnabled(False)
        self.submit_button=self.btn(buttons,"Gửi",84,37,self.submit,primary=True)
        pix=QPixmap(36,36)
        pix.fill(Qt.transparent)
        painter=QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(QPen(Qt.white,2.6))
        for a,b in [((3,15),(32,3)),((32,3),(21,32)),((21,32),(15,21)),((15,21),(3,15)),((15,21),(32,3))]:
            painter.drawLine(*a,*b)
        painter.end()
        self.submit_button.setObjectName("send")
        self.submit_button.setIcon(QIcon(pix))
        self.submit_button.setIconSize(QSize(19,19))
        self.clear.setIconSize(QSize(20,20))
        self.stop.setIconSize(QSize(19,19))
        text(composer,"Enter để gửi · Shift + Enter để xuống dòng","hint")
        drawer=box(None,"drawer",pad=15,gap=10)
        self.drawer=drawer.owner
        del drawer.owner
        self.drawer.setParent(root.parentWidget())
        header=box(drawer,horizontal=True)
        text(header,"Nhật ký hoạt động","heading")
        header.addStretch()
        self.btn(header,"×",40,32,self.hide_log)
        self.summary=text(drawer,"Sẵn sàng","status")
        self.summary.setFixedHeight(33)
        self.logs=QPlainTextEdit()
        self.logs.setObjectName("logs")
        self.logs.setMaximumBlockCount(300)
        self.logs.setReadOnly(True)
        self.logs.setPlaceholderText("Các cập nhật hoạt động sẽ xuất hiện tại đây.")
        drawer.addWidget(self.logs)
        text(drawer,"Có thể xem nhật ký khi AI đang chạy.","hint")
        self.drawer.hide()
        self.launcher=QToolButton(shell)
        self.launcher.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        self.launcher.setIcon(shell.icon("window/ai-mcp"))
        self.launcher.setText("AI")
        self.launcher.setIconSize(QSize(25,25))
        self.launcher.setFixedSize(62,62)
        self.launcher.setStyleSheet("QToolButton{color:#edf2fa;background:#30385d;border:2px solid #8f9dd5;"
                                    "border-radius:29px;padding:4px;font-size:10px;font-weight:800}"
                                    "QToolButton:hover{background:#474675;border-color:#b5a6ed}")
        self.badge=QLabel(self.launcher)
        self.badge.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.badge.setAlignment(Qt.AlignCenter)
        self.badge.setStyleSheet("color:white;background:#e74d68;border:2px solid #161a22;border-radius:10px;font:800 10px 'Segoe UI'")
        self.unread=0
        self.update_launcher()
        self.launcher.clicked.connect(self.reveal)
        self.launcher.hide()
        self.bubble("Xin chào! Mình là trợ lý AI MCP của SD Studio (chạy bằng nguồn AI dạng API trong Cấu hình AI). Bạn cần làm gì?")

    def update_launcher(self):
        width=22 if self.unread<10 else 29
        self.badge.setGeometry(62-width,0,width,20)
        self.badge.setText(str(self.unread) if self.unread<100 else "99+")
        self.badge.setVisible(bool(self.unread))
        self.launcher.setToolTip(f"Trợ lý AI · {self.unread} tin chưa đọc" if self.unread else
                                 "Mở lại cuộc trò chuyện với trợ lý AI")

    def btn(self,layout,title,w,h,fn,icon="",primary=False):
        b=QPushButton(title)
        b.setAutoDefault(False)
        b.setFixedSize(w,h)
        if primary:b.setObjectName("primary")
        if icon:b.setIcon(self.shell.icon(icon))
        b.setCursor(Qt.PointingHandCursor)
        b.clicked.connect(lambda checked=False:fn())
        layout.addWidget(b)
        return b

    def bubble(self,value,user=False,setup=False):
        self.follow_end=user or self.follow_end
        if not user and not self.launcher.isHidden():
            self.unread+=1
            self.update_launcher()
        line=box(self.messages,horizontal=True)
        if user:line.addStretch()
        card=box(line,"userBubble" if user else "aiBubble",pad=13)
        width=min(490,max(210 if user else 285,self.fontMetrics().horizontalAdvance(value)+100))
        card.parentWidget().setFixedWidth(width)
        head=box(card,horizontal=True)
        a=text(head,"B" if user else "AI","avatar")
        a.setFixedSize(24,24)
        a.setAlignment(Qt.AlignCenter)
        text(head,"Bạn" if user else "SD Studio AI","author")
        head.addStretch()
        text(head,QTime.currentTime().toString("HH:mm"),"hint")
        body=text(card,value)
        body.setWordWrap(True)
        body.setTextInteractionFlags(Qt.TextSelectableByMouse)
        if setup:
            button=self.btn(card,"Thiết lập AI",107,35,self.configure)
            button.setObjectName("configure")
        if not user:line.addStretch()
        if self.messages.count()>100:self.messages.takeAt(0).widget().deleteLater()
        bar=self.scroll.verticalScrollBar()
        QTimer.singleShot(0,bar,lambda:bar.setValue(bar.maximum()) if self.follow_end else None)

    def configure(self):
        self.shell.open_settings(0 if not self.source.toolTip() else 7)

    def toggle_log(self):
        self.drawer.setGeometry(137,182,400,self.height()-194)
        self.drawer.setVisible(self.drawer.isHidden())
        self.journal.setChecked(not self.drawer.isHidden())
        self.drawer.raise_()

    def hide_log(self):
        self.drawer.hide()
        self.journal.setChecked(False)

    def reveal(self):
        if not self.isVisible():
            r=self.shell.screen().availableGeometry()
            anchor=self.shell.mapToGlobal(self.shell.rect().bottomRight())
            self.move(max(r.left(),min(anchor.x()-self.width()-16,r.right()-self.width()-8)),
                      max(r.top(),min(anchor.y()-self.height()-16,r.bottom()-self.height()-8)))
        self.unread=0
        self.update_launcher()
        self.follow_end=True
        bar=self.scroll.verticalScrollBar()
        bar.setValue(bar.maximum())
        self.launcher.hide()
        if hasattr(self.shell,"host_window"):
            self.winId()
            self.windowHandle().setTransientParent(self.shell.host_window)
        self.show()
        self.raise_()
        self.activateWindow()
        self.prompt.setFocus()

    def minimize(self):
        self.hide()
        self.place_launcher()
        self.launcher.show()
        self.launcher.raise_()

    def place_launcher(self):
        self.launcher.move(self.shell.width()-82,self.shell.height()-82)

    def contextMenuEvent(self,e):
        menu=QMenu(self)
        menu.addAction("Thiết lập AI MCP",self.configure)
        menu.addAction("Công cụ MCP",lambda:self.send("chat tools"))
        menu.exec(e.globalPos())

    def mousePressEvent(self,e):
        if e.button()==Qt.LeftButton and e.position().y()<78:
            self.windowHandle().startSystemMove()

    def submit(self):
        value=self.prompt.toPlainText().strip()
        if self.busy or not value:return
        if len(value)>16000:
            self.bubble("Yêu cầu tối đa 16.000 ký tự mỗi lượt.")
            return
        self.prompt.clear()
        self.bubble(public_data(value),True)
        self.set_busy(True)
        self.send("chat ask "+base64.b64encode(value.encode()).decode())

    def set_busy(self,busy,confirm=""):
        if busy and not self.busy:
            self.started=monotonic()
            self.stage="SD Studio đang xử lý yêu cầu…"
            self.tick.start()
        if not busy:
            self.tick.stop()
            self.summary.setText("Sẵn sàng")
        self.busy=busy
        for b in (self.clear,self.submit_button,self.auto):b.setEnabled(not busy)
        self.stop.setEnabled(busy)
        self.feedback.setVisible(busy)
        self.actions.setVisible(bool(confirm))
        self.details.setVisible(bool(confirm))
        self.details.setText(confirm+"\nChỉ thực hiện các bước bên trên. Bước phát sinh sẽ hỏi lại.")
        self.bar.setVisible(not confirm)
        if busy:self.update_elapsed()

    def update_elapsed(self):
        elapsed=int(monotonic()-self.started)
        stage="Đang chờ bạn xác nhận…" if not self.actions.isHidden() else self.stage
        value=f"{stage} · {elapsed//60:02d}:{elapsed%60:02d}"
        self.activity.setText(self.fontMetrics().elidedText(value,Qt.ElideRight,475))
        self.summary.setText(self.fontMetrics().elidedText(value,Qt.ElideRight,325))

    def update_chat(self,s):
        if "input_task" in s:
            self.prompt.setPlaceholderText("Nhập thông tin trợ lý vừa hỏi để tiếp tục…" if s["input_task"] else self.placeholder)
            if s["input_task"]:self.prompt.setFocus()
        if "model" in s:
            self.source.setText(self.fontMetrics().elidedText(s["model"] or "AI MCP chỉ hỗ trợ nguồn API",Qt.ElideRight,335))
            self.source.setToolTip(s["model"])
            self.status.setText("Đã cấu hình" if s["model"] else "Cần gắn khóa API")
            self.auto.setVisible(bool(s["model"]))
            self.auto.setChecked(s["automatic"])
        if s.get("open"):self.reveal()
        if s.get("clear"):
            while self.messages.count():self.messages.takeAt(0).widget().deleteLater()
            self.logs.clear()
            self.summary.setText("Đã xóa lịch sử trò chuyện")
            self.unread=0
            self.update_launcher()
        if "busy" in s:self.set_busy(s["busy"],s.get("confirm",""))
        if s.get("message"):self.bubble(s["message"],setup=s.get("setup",False))
        if s.get("log"):
            self.stage=scrub_text(s["log"])
            if self.busy:self.update_elapsed()
            self.logs.appendPlainText(QTime.currentTime().toString("HH:mm:ss")+"  "+self.stage)

    def reject(self):
        self.minimize()

    def shutdown(self):
        self.hide()
        self.launcher.hide()
        self.set_busy(False)
        self.prompt.setPlaceholderText(self.placeholder)
        self.unread=0
        self.update_launcher()

    def closeEvent(self,e):
        e.ignore()
        confirm=QMessageBox(QMessageBox.Question,"Đóng trợ lý AI",
            "Bạn có muốn đóng và dừng chức năng AI MCP không?\nCác tác vụ do AI khởi tạo sẽ được yêu cầu dừng.",
            QMessageBox.Yes|QMessageBox.No,self)
        confirm.setDefaultButton(QMessageBox.No)
        confirm.setStyleSheet("QMessageBox{background:#101622} QMessageBox QLabel{color:#e4ebfc} QMessageBox QPushButton{background:#222f45;color:white;border:1px solid #42526e;border-radius:7px;padding:7px 14px}")
        if confirm.exec()==QMessageBox.Yes:
            self.send("chat close")
            self.shutdown()
        confirm.deleteLater()
