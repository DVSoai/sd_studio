"""SD Studio system dialogs. Online metadata never authorizes an install."""
import base64
import json
import os
import re
import subprocess

from PySide6.QtCore import Qt, QUrl, QEventLoop, QCoreApplication, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QDesktopServices, QIcon, QImageReader, QPixmap
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkRequest
from PySide6.QtWidgets import (
    QApplication, QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QScrollArea, QTabWidget, QTextBrowser, QVBoxLayout, QWidget,
    QInputDialog, QTableWidget, QHeaderView,
)
from worker_runtime import installed_launcher

STYLE = """
QDialog#systemPanel, QWidget#content {background:#0e131d;color:#f1f5f9}
QDialog#systemPanel QLabel {background:transparent;border:0;color:#f1f5f9;font-size:13px}
QDialog#systemPanel QLabel#muted {color:#94a3b8}
QDialog#systemPanel QLabel#title {font-size:22px;font-weight:700}
QDialog#systemPanel QLabel#overline {color:#818cf8;font-size:11px;font-weight:800;letter-spacing:1px}
QDialog#systemPanel QLabel#value {font-size:18px;font-weight:700}
QDialog#systemPanel QFrame#card {background:#141c2b;border:1px solid #26354d;border-radius:12px}
QDialog#systemPanel QFrame#hero {background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #202b47,stop:1 #141c2b);border:1px solid #36486b;border-radius:12px}
QDialog#systemPanel QPushButton {background:#233047;color:#f1f5f9;border:1px solid #3c5070;
  border-radius:8px;padding:0 13px;font-size:13px}
QDialog#systemPanel QPushButton#primary {background:#5353e8;border-color:#818cf8;font-weight:600}
QDialog#systemPanel QPushButton:hover {border-color:#818cf8;background:#2e3f5e}
QDialog#systemPanel QPushButton:disabled {color:#94a3b8;background:#192234;border-color:#26354d}
QDialog#systemPanel QScrollArea {background:transparent;border:0}
QDialog#systemPanel QTabWidget::pane {border:0;background:#0e131d}
QDialog#systemPanel QTabBar::tab {padding:10px 12px;color:#cbd5e1;background:#141c2b;border-bottom:2px solid #26354d}
QDialog#systemPanel QTabBar::tab:selected {color:#f1f5f9;background:#202b47;border-bottom-color:#818cf8}
QDialog#systemPanel QTextBrowser,QDialog#systemPanel QLineEdit,QDialog#systemPanel QTableWidget {
  color:#e2e8f0;background:#101724;border:1px solid #26354d;border-radius:8px;padding:8px;font-size:13px}
QDialog#systemPanel QHeaderView::section {background:#192234;color:#cbd5e1;border:0;padding:6px}
"""
DOCUMENTS = (("terms","Điều khoản sử dụng"), ("account","Dữ liệu & tài khoản"), ("support","Hỗ trợ sử dụng"))
LOCAL = {
    "announcement":"Chào mừng bạn đến với SD Studio. Bạn có thể đọc hướng dẫn ngay trên máy khi chưa có kết nối tới kênh hỗ trợ.",
    "safe_use":{"revision":"SD Studio · Tài liệu cục bộ","documents":{
        "terms":"Chưa có điều khoản trực tuyến được công bố cho bản SD Studio này.\n\nChỉ sử dụng nội dung bạn có quyền xử lý. Kiểm tra quyền chia sẻ trước khi đăng video.",
        "account":"Bản hiện tại sử dụng hồ sơ cục bộ trên máy. Bạn có thể xem đường dẫn dữ liệu trong Thiết lập chung và Trung tâm tài nguyên.\n\nHãy sao lưu dự án và tệp nguồn trước khi dọn dữ liệu. Không gửi khóa API, cookie hoặc thư mục hồ sơ trình duyệt khi yêu cầu hỗ trợ.",
        "support":"1. Mở Thiết lập chung để chọn nguồn AI, giọng đọc và thư mục lưu.\n\n2. Mở Tài nguyên để kiểm tra và tải các mô hình cần thiết.\n\n3. Chọn Kho để mở tệp đã tải hoặc đã xuất.\n\nNếu xảy ra lỗi, ghi lại phiên bản, thao tác vừa thực hiện và thông báo lỗi. Kiểm tra và ẩn dữ liệu riêng tư trước khi chia sẻ nhật ký."
    }},
}


def version(name):
    if not isinstance(name, str) or not re.fullmatch(r"[0-9]{1,9}(?:\.[0-9]{1,9}){1,3}",name):
        raise ValueError("Thiếu số phiên bản hợp lệ.")
    parts = tuple(map(int,name.split(".")))
    return parts + (0,)*(4-len(parts))


def current_version(root):
    # Display only. The installed launcher independently verifies its manifest.
    try:
        doc = json.loads((root/".release.signed").read_bytes()[64:])
        version(doc["version"])
        if doc["product"] == "SD Studio":
            return doc["version"]
    except (OSError, TypeError, ValueError, KeyError, RecursionError):
        pass
    return "1.0.0.0"


def safe_url(text, local=False):
    if not isinstance(text,str) or len(text)>2048:
        return None
    url = QUrl(text, QUrl.StrictMode)
    if not url.isValid() or not url.host() or "@" in url.authority() or url.hasFragment():
        return None
    if url.scheme()=="https" or (local and url.scheme()=="http" and url.host() in ("127.0.0.1","::1","localhost")):
        return url
    return None


class Feed(QNetworkAccessManager):
    """One bounded request at a time. Discard replies after dismiss or refresh."""
    reply = None

    def cancel(self):
        old, self.reply = self.reply, None
        if old:
            old.abort()
            old.deleteLater()

    def fetch(self, address, complete, *, support=False):
        self.cancel()
        url = safe_url(address, local=not support)
        if not url:
            complete({}, "Địa chỉ HTTPS không hợp lệ.")
            return
        limit = 393216 if support else 16384
        request = QNetworkRequest(url)
        if url.scheme()=="https":
            from studio_transport import verified_qt_configuration
            request.setSslConfiguration(verified_qt_configuration())
        request.setRawHeader(b"Accept",b"application/json")
        request.setAttribute(QNetworkRequest.RedirectPolicyAttribute, QNetworkRequest.ManualRedirectPolicy)
        timeout = 6000 if support else 15000
        request.setTransferTimeout(timeout)
        reply = self.reply = self.get(request)
        reply.setReadBufferSize(limit+1)
        timer = QTimer(reply, singleShot=True)
        timer.timeout.connect(reply.abort)
        timer.start(timeout)
        def done():
            if self.reply is not reply:
                return
            self.reply = None
            timer.stop()
            reply.deleteLater()
            try:
                status = reply.attribute(QNetworkRequest.HttpStatusCodeAttribute)
                if support and status in (204,404):
                    complete(LOCAL,"")
                    return
                if reply.error().value or status!=200:
                    from studio_transport import qt_diagnostic
                    complete({}, "Không tải được dữ liệu · "+qt_diagnostic(reply,status))
                    return
                raw = bytes(reply.readAll())
                if len(raw)>limit:
                    raise ValueError()
                obj = json.loads(raw.decode("utf-8-sig"))
                if not isinstance(obj,dict):
                    raise ValueError()
                if support and "success" in obj:
                    if obj["success"] is not True or not isinstance(obj.get("data"),dict):
                        raise ValueError()
                    obj = obj["data"]
                if not support:
                    version(obj.get("version"))
            except (TypeError, ValueError, RecursionError):
                complete({}, "Không tải được dữ liệu hợp lệ. Hãy kiểm tra địa chỉ và kết nối.")
                return
            complete(obj, "")
        reply.finished.connect(done)
        reply.readyRead.connect(lambda: reply.abort() if reply.bytesAvailable()>limit else None)


def check_feed(address, root):
    app = QCoreApplication.instance() or QCoreApplication([])
    loop = QEventLoop()
    result = []
    def checked(doc,error):
        result.append(3 if error else 0 if version(doc["version"])>version(current_version(root)) else 2)
        loop.quit()
    feed = Feed(app)
    feed.fetch(address,checked)
    if not result:
        loop.exec()
    return result[0]


def label(text, role="", wrap=False):
    widget = QLabel()
    widget.setTextFormat(Qt.PlainText)
    widget.setText(text)
    widget.setObjectName(role)
    widget.setWordWrap(wrap)
    return widget


def row():
    layout = QHBoxLayout()
    layout.setSpacing(10)
    return layout


def card(parent, kind="card", horizontal=False):
    frame = QFrame()
    frame.setObjectName(kind)
    parent.addWidget(frame)
    layout = QHBoxLayout(frame) if horizontal else QVBoxLayout(frame)
    layout.setContentsMargins(14,13,14,13)
    layout.setSpacing(8)
    return layout


def string(data,key,limit=1000):
    value = data.get(key)
    return value.strip()[:limit] if isinstance(value,str) else ""


class Panel(QDialog):
    def __init__(self, parent, root, title, size, pad=(20,18)):
        super().__init__(parent)
        self.host = parent.host if isinstance(parent,Panel) else parent
        self.root = root
        self.setObjectName("systemPanel")
        self.setWindowTitle(title+" · SD Studio")
        self.setWindowIcon(QIcon(str(root/"bin/Release/app-icon.ico")))
        self.setStyleSheet(STYLE)
        self.resize(*size)
        self.box = QVBoxLayout(self)
        x,y = pad
        self.box.setContentsMargins(x,y,x,y)
        self.box.setSpacing(13)
        self.feed = Feed(self)
        self.finished.connect(lambda *_:self.feed.cancel())

    def button(self, text, fn=None, icon="", primary=False, color="#cbd5e1"):
        b = QPushButton(text)
        b.setFixedHeight(36)
        b.setAutoDefault(False)
        if icon:
            b.setIcon(self.host.icon(icon,color))
        if primary:
            b.setObjectName("primary")
        if fn:
            b.clicked.connect(fn)
        else:
            b.setEnabled(False)
        return b

    def heading(self,layout,small,title):
        logo = QLabel()
        logo.setPixmap(self.windowIcon().pixmap(48,48))
        layout.addWidget(logo)
        col = QVBoxLayout()
        col.setSpacing(3)
        col.addWidget(label(small,"overline"))
        col.addWidget(label(title,"title"))
        layout.addLayout(col,1)

    def child(self,dialog):
        dialog.setAttribute(Qt.WA_DeleteOnClose)
        dialog.open()


class Documents(Panel):
    def __init__(self, parent, index):
        super().__init__(parent,parent.root,"Tài liệu hỗ trợ",(820,620),(18,14))
        self.box.addWidget(label("Tài liệu hỗ trợ","title"))
        self.box.addWidget(label(parent.revision,"muted",True))
        self.tabs = QTabWidget()
        self.box.addWidget(self.tabs,1)
        for key,name in DOCUMENTS:
            page = QTextBrowser()
            page.setPlainText(parent.documents[key])
            self.tabs.addTab(page,name)
        self.tabs.setCurrentIndex(index)
        bar = row()
        bar.addWidget(self.button("Sao chép",self.copy,"editor-duplicate"))
        bar.addStretch()
        bar.addWidget(self.button("Đóng",self.accept))
        self.box.addLayout(bar)

    def copy(self):
        QApplication.clipboard().setText(self.tabs.currentWidget().toPlainText())


def qr_image(data):
    from PySide6.QtCore import QBuffer, QIODevice
    try:
        raw = base64.b64decode(data.split(",")[-1],validate=True)
    except ValueError:
        return None
    if not raw.startswith(b"\x89PNG\r\n\x1a\n"):
        return None
    buf = QBuffer()
    buf.setData(raw)
    buf.open(QIODevice.ReadOnly)
    reader = QImageReader(buf,b"png")
    size = reader.size()
    if not size.isEmpty() and max(size.width(),size.height())<=1024:
        image = reader.read()
        if not image.isNull():
            return QPixmap.fromImage(image).scaled(136,136,Qt.KeepAspectRatio,Qt.SmoothTransformation)
    return None


class SupportDialog(Panel):
    def __init__(self, host, root):
        super().__init__(host,root,"Thông báo & hỗ trợ",(925,680),(23,18))
        self.setMinimumSize(660,480)
        top = row()
        self.heading(top,"SD STUDIO / KẾT NỐI & HỖ TRỢ","Thông báo & hỗ trợ")
        self.box.addLayout(top)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.box.addWidget(self.scroll,1)
        footer = row()
        self.notice = label("","muted",True)
        footer.addWidget(self.notice,1)
        self.retry = self.button("Tải lại",self.load,"refresh")
        footer.addWidget(self.retry)
        close = self.button("Đóng",self.accept,"check",True)
        close.setMinimumWidth(90)
        footer.addWidget(close)
        self.box.addLayout(footer)
        self.display(LOCAL)
        self.load()

    def load(self):
        self.retry.hide()
        url = os.getenv("SD_STUDIO_SUPPORT_URL")
        if url:
            self.notice.setText("Đang tải thông tin hỗ trợ…")
            self.feed.fetch(url,self.received,support=True)

    def received(self,doc,error):
        if not error and not any(doc.get(k) for k in ("announcement","safe_use","contacts","community")):
            error = "Chưa có dữ liệu hỗ trợ."
        self.retry.setVisible(bool(error))
        self.notice.setText(error)
        if not error:
            self.display(doc)

    def contact(self,box,entry,community=False):
        name = string(entry,"name",224)
        url = safe_url(string(entry,"url",2049))
        box.addWidget(label(name or ("Chưa có thông tin cộng đồng." if community else "Chưa có kênh liên hệ."),"",True))
        box.addWidget(label(string(entry,"description"),"muted",True))
        pix = qr_image(string(entry,"qr_png_base64",393216))
        if pix:
            qr = QLabel()
            qr.setPixmap(pix)
            box.addWidget(qr,0,Qt.AlignLeft)
        action = (lambda:QDesktopServices.openUrl(url)) if url else None
        box.addWidget(self.button("Mở cộng đồng" if community else "Mở liên kết",action,"link"),0,Qt.AlignLeft)
        box.addStretch()

    def display(self, doc):
        safe = doc.get("safe_use")
        safe = safe if isinstance(safe,dict) else {}
        docs = safe.get("documents")
        self.revision = string(safe,"revision",100)
        self.documents = {key:(string(docs,key,50000) if isinstance(docs,dict) else "") or
                          "Chưa có tài liệu được công bố." for key,_ in DOCUMENTS}
        view = QWidget()
        view.setObjectName("content")
        content = QVBoxLayout(view)
        content.setContentsMargins(0,2,6,2)
        content.setSpacing(14)
        content.addWidget(label(string(doc,"announcement",12000) or "Chưa có thông báo.","muted",True))
        safety = card(content)
        safety.addWidget(label("SỬ DỤNG AN TOÀN","overline"))
        safety.addWidget(label("Xem điều khoản, cách bảo vệ dữ liệu tài khoản và hướng dẫn sử dụng SD Studio. "
                               "Hãy sao lưu dự án trước khi dọn dữ liệu và giữ bí mật thông tin đăng nhập.","muted",True))
        bar = row()
        for i,(_,name) in enumerate(DOCUMENTS):
            bar.addWidget(self.button(name.replace(" & "," "),lambda _,idx=i:self.child(Documents(self,idx)),
                                      "shield" if not i else "",color="#34d399"))
        bar.addStretch()
        safety.addLayout(bar)
        columns = row()
        community = card(columns)
        community.addWidget(label("CỘNG ĐỒNG","overline"))
        entry = doc.get("community")
        self.contact(community,entry if isinstance(entry,dict) else {},True)
        direct = card(columns)
        direct.addWidget(label("LIÊN HỆ TRỰC TIẾP","overline"))
        contacts = doc.get("contacts")
        entries = [x for x in contacts[:12] if isinstance(x,dict)] if isinstance(contacts,list) else []
        for entry in entries or [{}]:
            self.contact(card(direct),entry)
        direct.addStretch()
        columns.setStretch(0,2)
        columns.setStretch(1,3)
        content.addLayout(columns)
        content.addStretch()
        self.scroll.setWidget(view)


class History(Panel):
    def __init__(self,parent):
        super().__init__(parent,parent.root,"Lịch sử phiên bản",(620,480))
        self.box.addWidget(label("Lịch sử phiên bản","title"))
        self.notes = QTextBrowser()
        self.notes.setPlainText("\n\n".join(parent.history))
        self.box.addWidget(self.notes,1)
        self.box.addWidget(self.button("Đóng",self.accept),0,Qt.AlignRight)


class UpdateDialog(Panel):
    def __init__(self,host,root):
        super().__init__(host,root,"Cập nhật",(610,355))
        self.heading(card(self.box,"hero",True),"SD Studio","Cập nhật ứng dụng")
        self.current = current_version(root)
        self.launcher = installed_launcher(root)
        self.address = os.getenv("SD_STUDIO_UPDATE_URL","")
        self.history = ["v"+self.current+" · Đang sử dụng"]
        cards = row()
        self.box.addLayout(cards)
        self.latest = label("—","value")
        for name,widget in (("Đang sử dụng",label("v"+self.current,"value")),("Bản mới nhất",self.latest)):
            block = card(cards)
            block.setSpacing(3)
            block.addWidget(label(name,"muted"))
            block.addWidget(widget)
        state = card(self.box,horizontal=True)
        self.badge = label("")
        self.message = label("","muted",True)
        state.addWidget(self.badge)
        state.addWidget(self.message,1)
        self.box.addStretch()
        footer = row()
        footer.addWidget(self.button("Lịch sử phiên bản",lambda:self.child(History(self))))
        footer.addStretch()
        self.refresh = self.button("Kiểm tra lại",self.check)
        footer.addWidget(self.refresh)
        footer.addWidget(self.button("Đóng",self.accept))
        self.install = self.button("Cập nhật ngay",self.run_launcher,primary=True)
        footer.addWidget(self.install)
        self.install.hide()
        self.box.addLayout(footer)
        self.status("Cục bộ","Chưa cấu hình kênh phát hành của SD Studio." if not self.launcher
                    else "Dùng trình cập nhật để kiểm tra bản phát hành đã ký.")
        if self.address:
            self.check()

    def status(self,badge,text,color="#94a3b8"):
        self.badge.setText(badge)
        self.badge.setStyleSheet(f"QLabel {{color:{color};border:1px solid {color};border-radius:8px;padding:5px 9px;font-weight:600}}")
        self.message.setText(text)

    def run_launcher(self):
        if not self.launcher:
            return
        try:
            subprocess.Popen([str(self.launcher),"--check"],cwd=self.launcher.parent,
                             env=dict(os.environ,PYINSTALLER_RESET_ENVIRONMENT="1"))
            self.status("Đã mở","Hãy tiếp tục trong trình cập nhật SD Studio.")
        except OSError:
            self.status("Lỗi","Không mở được trình cập nhật SD Studio.","#fb7185")

    def check(self):
        if not self.address:
            if self.launcher:
                self.run_launcher()
                return
            address,ok = QInputDialog.getText(self,"Kiểm tra phiên bản","Địa chỉ HTTPS của danh mục phát hành")
            if not ok:
                return
            self.address = address.strip()
        self.refresh.setEnabled(False)
        self.latest.setText("—")
        self.install.hide()
        self.status("Đang kiểm tra","Đang tải danh mục phiên bản…")
        self.feed.fetch(self.address,self.received)

    def received(self,doc,error):
        self.refresh.setEnabled(True)
        if error:
            self.address = os.getenv("SD_STUDIO_UPDATE_URL","")
            self.status("Lỗi",error,"#fb7185")
            return
        name = doc["version"]
        self.latest.setText("v"+name)
        self.history = ["v"+name+"\n"+(string(doc,"notes",12000) or "Chưa có ghi chú phát hành.")]
        if version(name)>version(self.current):
            self.status("Có bản mới","Cập nhật qua trình cài đặt đã ký của SD Studio.","#fbbf24")
            self.install.setVisible(bool(self.launcher))
        else:
            self.status("Mới nhất","Bạn đang dùng phiên bản mới nhất.","#34d399")


def coin_icon(gift):
    pix = QPixmap(88,88)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    dark,mid,light = ("#7350a6","#a78bda","#ede9fe") if gift else ("#925628","#f6bd64","#fff0b6")
    p.setPen(Qt.NoPen)
    for x,y,r,color in [(6,9,75,dark),(6,5,75,light),(10,9,67,mid),(15,14,57,light),(18,17,51,mid)]:
        p.setBrush(QColor(color))
        p.drawEllipse(x,y,r,r)
    font = QFont("Segoe UI")
    font.setBold(True)
    font.setPixelSize(26)
    p.setFont(font)
    p.setPen(QColor(light if gift else "#49344b"))
    p.drawText(10,7,67,67,Qt.AlignCenter,"SD")
    if gift:
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(dark))
        p.drawRoundedRect(60,60,24,22,4,4)
        p.setBrush(QColor(light))
        p.drawRect(70,60,3,22)
        p.drawRect(60,67,24,3)
    p.end()
    pix.setDevicePixelRatio(2)
    return pix


class AccountDialog(Panel):
    """Local identity only. Never infer credit, entitlement, or expiry from this PC."""
    def __init__(self,host,root):
        super().__init__(host,root,"Tài khoản",(660,650),(18,16))
        self.setMinimumWidth(510)
        self.box.setSpacing(12)
        identity = card(self.box,horizontal=True)
        identity.setContentsMargins(14,10,14,10)
        avatar = QLabel()
        avatar.setPixmap(host.icon("account","#a5b4fc").pixmap(44,44))
        identity.addWidget(avatar)
        col = QVBoxLayout()
        col.setSpacing(2)
        col.addWidget(label("Hồ sơ cục bộ","value"))
        col.addWidget(label("SD Studio · Chế độ cục bộ","muted"))
        identity.addLayout(col,1)
        identity.addWidget(self.button("Thiết lập chung",self.settings))
        wallets = row()
        self.box.addLayout(wallets)
        for gift in (False,True):
            color = "#c4b5fd" if gift else "#fbbf24"
            border = "#73699f" if gift else "#806b4b"
            wallet = card(wallets)
            frame = wallet.parentWidget()
            frame.setMinimumHeight(213)
            frame.setStyleSheet(f"QFrame#card {{border:1px solid {border}}}")
            top = row()
            title = label("Credit Gift" if gift else "Credit Flow")
            title.setStyleSheet(f"QLabel {{color:{color};font-size:16px;font-weight:700}}")
            top.addWidget(title,1)
            coin = QLabel()
            coin.setPixmap(coin_icon(gift))
            top.addWidget(coin)
            wallet.addLayout(top)
            balance = label("—")
            balance.setStyleSheet(f"QLabel {{color:{color};font-size:28px;font-weight:700}}")
            wallet.addWidget(balance)
            wallet.addWidget(label("Chưa kết nối dịch vụ đổi quà." if gift else "Chưa kết nối dịch vụ Credit của SD Studio.","muted",True))
            wallet.addStretch()
            if gift:
                redeem = row()
                field = QLineEdit()
                field.setPlaceholderText("Nhập giftcode")
                field.setEnabled(False)
                redeem.addWidget(field,1)
                redeem.addWidget(self.button("Nhận"))
                wallet.addLayout(redeem)
            else:
                wallet.addWidget(self.button("+ Nạp Credit"))
        self.tabs = QTabWidget()
        self.tabs.setUsesScrollButtons(True)
        self.box.addWidget(self.tabs,1)
        rights = QWidget()
        fields = QGridLayout(rights)
        fields.setContentsMargins(0,10,0,0)
        fields.setSpacing(10)
        for i,(name,value) in enumerate((("Tên đăng nhập","Cục bộ"),("Ứng dụng","SD Studio"),
                                         ("Quyền sử dụng đến","—"),("Thời hạn còn lại","—"))):
            box = QVBoxLayout()
            fields.addLayout(box,i//2,i%2)
            detail = card(box)
            detail.addWidget(label(name,"muted"))
            detail.addWidget(label(value,"value"))
        self.tabs.addTab(rights,"Quyền sử dụng")
        plans = label("Chưa có gói đang sử dụng.","muted")
        plans.setAlignment(Qt.AlignCenter)
        self.tabs.addTab(plans,"Gói đang có (0)")
        history = QWidget()
        ledger = QVBoxLayout(history)
        table = QTableWidget(0,4)
        table.setHorizontalHeaderLabels(["Thời gian","Giao dịch","Giá trị","Trạng thái"])
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        ledger.addWidget(table)
        pages = row()
        pages.addWidget(self.button("Trang trước"))
        pages.addWidget(label("Chưa có giao dịch.","muted"),1,Qt.AlignCenter)
        pages.addWidget(self.button("Trang sau"))
        ledger.addLayout(pages)
        self.tabs.addTab(history,"Lịch sử")
        guide = QTextBrowser()
        guide.setPlainText(LOCAL["safe_use"]["documents"]["account"])
        self.tabs.addTab(guide,"Hướng dẫn")
        footer = row()
        footer.addWidget(self.button("Đăng xuất"))
        footer.addStretch()
        footer.addWidget(self.button("Làm mới"))
        footer.addWidget(self.button("Đóng",self.accept,primary=True))
        self.box.addLayout(footer)

    def settings(self):
        self.accept()
        self.host.open_settings()
