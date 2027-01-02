"""Auto connections, post library, hashtag sets and run monitor."""
from datetime import datetime
from pathlib import Path
from uuid import uuid4
from PySide6.QtCore import Qt, QUrl, QTimer, QSize
from PySide6.QtGui import QDesktopServices, QPixmap, QIcon
from PySide6.QtWidgets import (QApplication,QDialog,QFrame,QWidget,QScrollArea,QListWidget,
    QBoxLayout,QTableWidget,QTableWidgetItem,QHeaderView,QAbstractItemView,QCheckBox,QLineEdit,QPlainTextEdit,QComboBox,QMessageBox,QFileDialog,QLabel,QProgressBar,QSizePolicy)
from subtitle_page import box, row, card, badge
from auto_content import POST, TAGS, normalize_hashtags, merge_hashtags, compose_description
from auto_content import posts,hashtag_sets
from auto_glyphs import painted,glyph

CHIP="background:#1b304b;color:#9dc6ff;border:1px solid #284468;border-radius:7px;padding:3px 8px;font-size:11px"
DANGER="QPushButton{background:#341e2e;color:#ff9db2;border:1px solid #673449;border-radius:7px;padding:0 10px} QPushButton:disabled{background:#1b2330;color:#718199;border-color:#303a50}"
EMPTY="QFrame#card{background:#121a29;border:1px dashed #3a4b66;border-radius:12px}"
VIDEO_HINT="MP4, MOV, MKV, WebM · Chỉ dùng để xem trước; khi chạy quy trình Auto sẽ tự lấy video từ luồng"


def column(parent,stretch=1,gap=4):
    l=box(gap=gap)
    parent.addLayout(l,stretch)
    return l


GREEN="QPushButton{color:#92f5dc;background:#123635;border:1px solid #267f73;border-radius:7px;padding:0 10px} QPushButton:hover{background:#18514b}"
MUTED="color:#93a8c4"
PLATFORMS={"facebook":"Facebook Page","tiktok":"TikTok","youtube":"YouTube"}


def ask(w,title,text):
    return QMessageBox.question(w,title,text,QMessageBox.Yes|QMessageBox.No,QMessageBox.No)==QMessageBox.Yes


def wrap(l,text):
    label=badge(l,text)
    label.setWordWrap(True)
    label.setStyleSheet(MUTED)
    return label


def connect_button(page,l,callback,label=""):
    b=page.btn(l,label,callback)
    b.setIcon(painted("plug-connected","#66eac8"))
    b.setStyleSheet(GREEN)
    b.setFixedWidth(148 if label else 38)
    b.setToolTip("Kết nối nền tảng")
    return b


def entry(l,label,value=""):
    if label:badge(l,label)
    field=QLineEdit(value)
    field.setMinimumHeight(35)
    l.addWidget(field)
    return field


def scroll(l):
    area=QScrollArea(widgetResizable=True)
    area.setFrameShape(QFrame.NoFrame)
    area.setMinimumWidth(100)
    inner=QWidget()
    area.setWidget(inner)
    l.addWidget(area,1)
    return box(inner,gap=12)


def clear(l):
    while l.count():
        w=l.takeAt(0).widget()
        if w:
            w.hide()
            w.deleteLater()


def fill_connections(page,combo,kind,key):
    combo.blockSignals(True)
    combo.clear()
    accounts=[c for c in page.db["connections"] if c["kind"]==kind]
    default=next((c["name"] for c in accounts if c.get("default")),None)
    combo.addItem("Mặc định · "+default if default else "Chưa có "+PLATFORMS[kind]+" (bấm biểu tượng kết nối)","")
    for c in accounts:combo.addItem(c["name"],c["id"])
    if key and combo.findData(key)<0:combo.addItem("Kết nối đã bị xóa · chọn lại",key)
    combo.setCurrentIndex(max(0,combo.findData(key)))
    combo.blockSignals(False)


def connection_icon(host, kind):
    # Keep the platform brand icons separate from monochrome toolbar glyphs.
    assets = Path(host.icons).parent
    for folder in (assets/"platform-icons", assets.parent/"features/download/assets/platforms"):
        path = folder/(kind+".svg")
        if path.is_file():
            return QIcon(str(path))
    return glyph(host,kind)


class Connections(QDialog):
    def __init__(self,page,kind="facebook"):
        super().__init__(page,windowTitle="Kết nối nền tảng")
        self.page=page
        self.data=page.db["connections"]
        self.resize(790,560)
        self.setObjectName("connections")
        self.setStyleSheet("""
            QDialog#connections {background:#0d111c}
            QPushButton#platformTab {background:#141c2e;color:#9eb0ce;border:1px solid #24324d;
                border-radius:10px;padding:0 13px;font-size:13px;font-weight:600}
            QPushButton#platformTab:hover {background:#1b263f;color:#e8effc}
            QPushButton#platformTab:checked {background:#272b59;color:white;border-color:#7c5cff}
            QPushButton#connectPrimary {background:#6d4aff;color:white;border:1px solid #8a6fff;
                border-radius:10px;padding:0 14px;font-size:13px;font-weight:700}
            QPushButton#connectPrimary:hover {background:#7c5cff}
            QPushButton#connectClose {background:#182238;color:#d9e4f7;border:1px solid #2c3d5e;
                border-radius:9px;padding:0 12px;font-size:12px}
        """)
        l=box(self,gap=14)
        l.setContentsMargins(24,22,24,20)
        heading=column(l,0,4)
        badge(heading,"Kết nối nền tảng",18)
        wrap(heading,"Quản lý tập trung tài khoản Facebook Page, TikTok và YouTube. Khi đã kết nối và đặt mặc định, các khối Đăng trong mọi quy trình Auto sẽ tự động nhận thông tin.")
        self.tabs={}
        r=row(l)
        for k,name in PLATFORMS.items():
            b=page.btn(r,name+(" · Đang phát triển" if k!="facebook" else ""),lambda k=k:self.load(k))
            b.setCheckable(True)
            b.setObjectName("platformTab")
            b.setFixedHeight(38)
            b.setIconSize(QSize(17,17))
            b.setIcon(connection_icon(page.host,k))
            self.tabs[k]=b
        r.addStretch()
        self.add=page.btn(r,"",self.edit,primary=True)
        self.add.setObjectName("connectPrimary")
        self.add.setFixedHeight(38)
        self.listing=scroll(l)
        self.listing.setContentsMargins(0,2,0,2)
        self.listing.setSpacing(10)
        r=row(l)
        self.total=badge(r,"")
        self.total.setStyleSheet("color:#93a4c1;font-size:12px")
        r.addStretch()
        close=page.btn(r,"Xong",self.accept)
        close.setObjectName("connectClose")
        close.setFixedHeight(34)
        self.load(kind)

    def load(self,kind):
        self.kind=kind
        for k,b in self.tabs.items():b.setChecked(k==kind)
        clear(self.listing)
        count=sum(c["kind"]=="facebook" for c in self.data)
        self.tabs["facebook"].setText("Facebook Page"+(f" ({count})" if count else ""))
        self.add.setVisible(kind=="facebook")
        if kind!="facebook":
            panel=card(self.listing)
            panel.setContentsMargins(32,42,32,42)
            panel.setSpacing(12)
            panel.parentWidget().setStyleSheet(EMPTY)
            logo=badge(panel,"")
            logo.setPixmap(self.tabs[kind].icon().pixmap(38,38))
            logo.setAlignment(Qt.AlignCenter)
            status=badge(panel,"● Đang phát triển")
            status.setStyleSheet("color:#edc280;font-weight:600")
            status.setAlignment(Qt.AlignCenter)
            badge(panel,f"Kết nối {PLATFORMS[kind]} đang được phát triển",15).setAlignment(Qt.AlignCenter)
            wrap(panel,f"Tính năng kết nối và đăng bài tự động lên {PLATFORMS[kind]} đang được hoàn thiện. Hiện tại kết nối Facebook Page đã sẵn sàng sử dụng.").setAlignment(Qt.AlignCenter)
            self.total.setText(f"Hiện có {count} kết nối Facebook Page đã lưu trên máy này.")
            self.listing.addStretch()
            return
        self.total.setText(f"Tổng cộng {len(self.data)} kết nối nền tảng đã lưu trên máy này.")
        self.add.setText("+ Thêm "+PLATFORMS[kind])
        for c in self.data:
            if c["kind"]!=kind:continue
            r=card(self.listing,True)
            name=badge(r,c["name"],14)
            name.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
            r.setStretch(0,1)
            if c.get("default"):badge(r,"● Mặc định").setStyleSheet("color:#54dcb2")
            else:self.page.btn(r,"Đặt mặc định",lambda c=c:self.default(c))
            if kind!="youtube":self.page.btn(r,"Kiểm tra",lambda c=c:self.quick_verify(c),"check")
            self.page.btn(r,"Kết nối lại" if kind=="youtube" else "Sửa",lambda c=c:self.edit(c))
            self.page.btn(r,"Xóa",lambda c=c:self.remove(c),"delete")
        if not self.listing.count():
            panel=card(self.listing)
            panel.parentWidget().setStyleSheet("QFrame#card{background:#111827;border:1px dashed #2b3b5c;border-radius:14px}")
            panel.setContentsMargins(32,36,32,36)
            panel.setSpacing(12)
            badge(panel,"Chưa có kết nối "+PLATFORMS[kind]+" nào",14).setAlignment(Qt.AlignCenter)
            help_text=wrap(panel,"Thêm tài khoản một lần tại đây — mọi khối đăng trong Auto tự nhận thông tin, không cần nhập lại ở từng node.")
            help_text.setAlignment(Qt.AlignCenter)
            help_text.setMinimumHeight(38)
            panel.addSpacing(6)
            r=row(panel)
            r.addStretch()
            add=self.page.btn(r,self.add.text(),self.edit,primary=True)
            add.setObjectName("connectPrimary")
            add.setFixedHeight(38)
            r.addStretch()
        self.listing.addStretch()

    def quick_verify(self,c):
        from auto_dialogs import helper
        result=helper(self.page,dict(action="social",kind=self.kind,credential=c["credential"],
                     page=c.get("Target"),version=c.get("api_version","v27.0"),verify_only=True,verify=True))
        if not result:return
        if self.kind=="tiktok":
            c.update(creator=result["creator"],privacy_options=result["choices"])
            self.page.save_db()
        QMessageBox.information(self,"Kết nối thành công",result.get("name") or result.get("creator") or c["name"])

    def default(self,c):
        for item in self.data:
            if item["kind"]==self.kind:item["default"]=item is c
        self.page.save_db()
        self.load(self.kind)

    def remove(self,c):
        from auto_dialogs import helper
        if not ask(self,"Xóa kết nối","Xóa kết nối "+c["name"]+" trên máy này?"):return
        youtube=self.kind=="youtube"
        req=dict(action="remove",id=c["channel"]) if youtube else dict(action="social",kind=self.kind,credential=c["credential"],forget=True)
        if not (helper(self.page,req) or {}).get("removed"):return
        if youtube:self.page.db["channels"].pop(c["channel"],None)
        self.data.remove(c)
        rest=[item for item in self.data if item["kind"]==self.kind]
        if c.get("default") and rest:self.default(rest[0])
        else:
            self.page.save_db()
            self.load(self.kind)

    def edit(self,item=None):
        from auto_dialogs import helper
        k=self.kind
        old=item or {}
        d=QDialog(self,windowTitle=("Chỉnh sửa" if old else "Thêm")+" kết nối "+PLATFORMS[k])
        d.setMinimumSize(500,560 if k=="facebook" else 460)
        d.resize(540,590 if k=="facebook" else 490)
        l=box(d,gap=12)
        l.setContentsMargins(22,20,22,20)
        badge(l,d.windowTitle(),18)
        wrap(l,"Thông tin đăng nhập được lưu trong kho thông tin xác thực của máy và dùng chung cho các quy trình Auto.")
        name=entry(l,"Tên gợi nhớ (hiển thị trên node)",old.get("name",""))
        name.setPlaceholderText("Để trống sẽ tự lấy tên Trang / Kênh khi kiểm tra")
        if k=="youtube":client=entry(l,"OAuth Client ID (Desktop app)")
        if k=="facebook":
            target=entry(l,"Facebook Page ID (chuỗi số)",old.get("Target",""))
            target.setPlaceholderText("Ví dụ: 1593669463831951")
        badge(l,{"facebook":"Page Access Token","tiktok":"TikTok Access Token","youtube":"Client Secret"}[k])
        r=row(l)
        secret=entry(r,"")
        secret.setEchoMode(QLineEdit.Password)
        r.setStretch(0,1)
        if old and k!="youtube":secret.setPlaceholderText("Để trống để giữ mã đang dùng")
        elif k=="facebook":secret.setPlaceholderText("Dán Page Access Token có quyền đăng Reel lên Trang")
        if k!="youtube":
            reveal=self.page.btn(r,"Hiện",lambda:None)
            reveal.setCheckable(True)
            reveal.toggled.connect(lambda checked:secret.setEchoMode(QLineEdit.Normal if checked else QLineEdit.Password))
            reveal.toggled.connect(lambda checked:reveal.setText("Ẩn" if checked else "Hiện"))
        if k=="facebook":version=entry(l,"Phiên bản Graph API",old.get("api_version","v27.0"))
        if k=="tiktok":
            badge(l,"Quyền riêng tư mặc định")
            privacy=QComboBox()
            privacy.addItems(old.get("privacy_options") or ["SELF_ONLY"])
            privacy.setCurrentText(old.get("privacy","SELF_ONLY"))
            l.addWidget(privacy)
        default=QCheckBox("Đặt làm mặc định cho tất cả khối Đăng "+PLATFORMS[k])
        default.setChecked(bool(old.get("default") or not any(c["kind"]==k for c in self.data)))
        l.addWidget(default)
        msg=wrap(l,"")
        l.addStretch()
        def verify(check_only=False):
            if not secret.text().strip() and (not old or k=="youtube"):
                return msg.setText("Nhập thông tin đăng nhập trước khi kiểm tra.")
            if k=="youtube":
                if not client.text().strip():return msg.setText("Nhập Client ID.")
                req=dict(action="connect",client=client.text(),secret=secret.text())
            else:
                req=dict(action="social",kind=k,credential=old.get("credential",""),token=secret.text(),verify=True)
                if k=="facebook":
                    if not target.text().strip().isdecimal():return msg.setText("Facebook Page ID phải là chuỗi số hợp lệ.")
                    req.update(page=target.text().strip(),version=version.text().strip())
            req["verify_only"]=check_only
            result=helper(self.page,req)
            if not result:return msg.setText("Kết nối chưa thành công. Kiểm tra lại thông tin.")
            if check_only:
                label=result.get("name") or result.get("creator","")
                if not name.text().strip():name.setText(label)
                if k=="tiktok":
                    privacy.clear()
                    privacy.addItems(result["choices"])
                    privacy.setCurrentText("SELF_ONLY")
                msg.setText("Kết nối thành công · "+label)
                return
            if k=="youtube":
                key=result["id"]
                self.page.db["channels"][key]=result["name"]
                record=dict(channel=key,id=key)
            else:
                key=result["credential"]
                record=dict(credential=key,id=key)
                if k=="facebook":record.update(Target=req["page"],api_version=req["version"])
                else:record.update(creator=result["creator"],privacy_options=result["choices"],privacy=privacy.currentText())
            current=next((c for c in self.data if c["id"]==key and c["kind"]==k),None)
            record.update(kind=k,name=name.text().strip() or result.get("name") or result.get("creator") or PLATFORMS[k])
            if current:current.update(record)
            else:
                record["default"]=not any(c["kind"]==k for c in self.data)
                self.data.append(record)
            if default.isChecked():
                for c in self.data:
                    if c["kind"]==k:c["default"]=c["id"]==key
            if self.page.save_db():d.accept()
            else:msg.setText("Không lưu được kết nối.")
        r=row(l)
        if k!="youtube":self.page.btn(r,"Kiểm tra kết nối",lambda:verify(True),"check")
        r.addStretch()
        self.page.btn(r,"Hủy",d.reject)
        self.page.btn(r,"Lưu kết nối" if k!="youtube" else "Kết nối YouTube",verify,"save",True)
        d.exec()
        d.deleteLater()
        self.load(k)


class Hashtags(QWidget):
    def __init__(self,page):
        super().__init__()
        self.page=page
        self.data=page.db["hashtagSets"]
        l=box(self,gap=12)
        l.setContentsMargins(0,4,0,0)
        r=row(l)
        head=column(r)
        badge(head,"Kho Hashtag",15)
        wrap(head,"Tạo sẵn các bộ hashtag theo chủ đề để chèn nhanh 1 chạm vào Soạn bài và khối Đăng Facebook.")
        self.search=entry(r,"")
        self.search.setFixedWidth(147)
        self.search.setPlaceholderText("Tìm bộ hashtag…")
        self.search.textChanged.connect(self.reload)
        page.btn(r,"+ Tạo bộ Hashtag",self.edit,primary=True)
        self.listing=scroll(l)
        self.reload()

    def reload(self):
        clear(self.listing)
        for item in hashtag_sets(self.page.db):
            if self.search.text().casefold() not in (item["name"]+" "+item["tags"]).casefold():continue
            buttons=card(self.listing,True)
            buttons.parentWidget().setStyleSheet("QFrame#card{background:#172135;border:1px solid #516598;border-radius:12px}")
            buttons.setContentsMargins(16,12,16,12)
            left=column(buttons,gap=6)
            r=row(left)
            name=badge(r,item["name"],14)
            name.setToolTip(item["name"])
            name.setWordWrap(True)
            name.setMinimumWidth(min(320,name.fontMetrics().horizontalAdvance(item["name"])+4))
            badge(r,f'{len(item["tags"].split())} hashtag').setStyleSheet(CHIP)
            if item["id"]==self.page.db.get("default_tags",TAGS["id"]):
                badge(r,"● Mặc định").setStyleSheet(CHIP+";color:#65e3b6;background:#123531;border-color:#256857")
            else:self.page.btn(buttons,"Đặt mặc định",lambda item=item:self.make_default(item))
            r.addStretch()
            wrap(left,item["tags"]).setStyleSheet("color:#78bcff")
            self.page.btn(buttons,"Sao chép",lambda item=item:QApplication.clipboard().setText(item["tags"]))
            self.page.btn(buttons,"Sửa",lambda item=item:self.edit(item))
            if item["id"]!=TAGS["id"]:self.page.btn(buttons,"Xóa",lambda item=item:self.remove(item),"delete").setStyleSheet(DANGER)
        if not self.listing.count():wrap(self.listing,"Không tìm thấy bộ hashtag.")
        self.listing.addStretch()

    def make_default(self,item):
        self.page.db["default_tags"]=item["id"]
        self.page.save_db()
        self.reload()

    def remove(self,item):
        if ask(self,"Xóa bộ hashtag",item["name"]+"?"):
            self.data.remove(item)
            if self.page.db.get("default_tags")==item["id"]:self.page.db.pop("default_tags",None)
            self.page.save_db()
            self.reload()

    def edit(self,item=None,initial=""):
        d=QDialog(self.page,windowTitle="Chỉnh sửa bộ Hashtag" if item else "Tạo bộ Hashtag mới")
        d.setMinimumSize(480,380)
        d.resize(520,410)
        l=box(d,gap=11)
        l.setContentsMargins(22,20,22,20)
        badge(l,d.windowTitle(),17)
        msg=wrap(l,"Nhập các hashtag cách nhau bằng dấu cách, dấu phẩy hoặc xuống dòng. App tự thêm dấu # và loại trùng.")
        name=entry(l,"Tên bộ Hashtag",item["name"] if item else "")
        name.setPlaceholderText("Ví dụ: Review Phim Hay, Truyện Ngôn Tình…")
        r=row(l)
        badge(r,"Danh sách Hashtag")
        r.addStretch()
        counter=badge(r,"")
        tags=QPlainTextEdit(item["tags"] if item else initial)
        tags.setPlaceholderText("#reviewphim #phimhay #reels #xuhuong")
        def count():counter.setText(str(len(normalize_hashtags(tags.toPlainText()).split()))+" hashtag")
        tags.textChanged.connect(count)
        count()
        l.addWidget(tags,1)
        default=QCheckBox("Đặt làm bộ Hashtag mặc định")
        db=self.page.db
        default.setChecked(bool(item and item["id"]==db.get("default_tags",TAGS["id"])))
        l.addWidget(default)
        def save():
            values=normalize_hashtags(tags.toPlainText())
            if not values or not name.text().strip():return msg.setText("Nhập tên và ít nhất một hashtag.")
            target=dict(id=item["id"] if item else uuid4().hex,name=name.text().strip(),tags=values)
            if target["id"]==TAGS["id"]:db["builtinTags"]=target
            elif item:self.data[self.data.index(item)]=target
            else:self.data.insert(0,target)
            if default.isChecked():db["default_tags"]=target["id"]
            elif target["id"]==db.get("default_tags"):db.pop("default_tags")
            if self.page.save_db():d.accept()
            else:d.reject()
        r=row(l)
        r.addStretch()
        self.page.btn(r,"Hủy",d.reject)
        self.page.btn(r,"Lưu bộ Hashtag",save,"save",True)
        d.exec()
        d.deleteLater()
        self.reload()

class VideoDrop(QLabel):
    def __init__(self,owner):
        super().__init__("Kéo thả video xem trước (tùy chọn)")
        self.owner=owner
        self.setAcceptDrops(True)
        self.setWordWrap(True)
        self.setStyleSheet("font-size:13px;font-weight:600;color:#e4edf9")
        self.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)

    def dragEnterEvent(self,event):
        if event.mimeData().hasUrls() and event.mimeData().urls()[0].isLocalFile():event.acceptProposedAction()

    def dropEvent(self,event):
        self.owner.choose_video(event.mimeData().urls()[0].toLocalFile())
        event.acceptProposedAction()


class Compose(QWidget):
    def __init__(self,page):
        super().__init__()
        self.page=page
        self.data=page.db["posts"]
        layout=box(self,True,gap=12)
        layout.setContentsMargins(0,4,0,0)
        left=card(layout)
        self.left=left.parentWidget()
        r=row(left)
        badge(r,"Bài đã soạn",15)
        r.addStretch()
        self.count=badge(r,"")
        self.count.setStyleSheet(CHIP)
        page.btn(left,"+ Tạo bài mới",lambda:self.new(False),primary=True)
        self.items=QListWidget()
        self.items.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.items.setStyleSheet("QListWidget{background:#151c2b;color:#eef3fd;border:none;outline:0} QListWidget::item{padding:9px;border:1px solid transparent;border-radius:8px} QListWidget::item:selected{background:#293560;border-color:#625eed;color:white}")
        left.addWidget(self.items,1)
        r=row(left)
        self.duplicate=page.btn(r,"Nhân bản",lambda:self.new(True))
        self.remove_button=page.btn(r,"Xóa",self.remove)
        self.remove_button.setStyleSheet(DANGER)
        self.remove_button.setFixedWidth(52)
        center=scroll(layout)
        center.setContentsMargins(0,0,4,4)
        form=card(center)
        form.setContentsMargins(16,15,16,15)
        form.setSpacing(10)
        self.name=entry(form,"Tên bài soạn (hiển thị khi chọn trong node)")
        self.name.setPlaceholderText("Ví dụ: Mẫu Review Tập Mới, Bài Đăng Phim Ngắn…")
        r=card(form,True)
        r.setContentsMargins(14,12,14,12)
        r.parentWidget().setStyleSheet("QFrame#card{background:#1b2340;border:1px dashed #645fba;border-radius:9px}")
        badge(r,"").setPixmap(painted("upload","#60e2c2").pixmap(22,22))
        info=column(r,gap=2)
        self.drop=VideoDrop(self)
        info.addWidget(self.drop)
        self.meta=wrap(info,VIDEO_HINT)
        self.meta.setStyleSheet(MUTED+";font-size:11px")
        self.meta.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        r.parentWidget().setAcceptDrops(True)
        r.parentWidget().dragEnterEvent=self.drop.dragEnterEvent
        r.parentWidget().dropEvent=self.drop.dropEvent
        page.btn(r,"Chọn video…",self.browse_video,"open")
        r=row(form,10)
        platforms=column(r,4,5)
        badge(platforms,"Nền tảng")
        self.platform=QComboBox()
        self.platform.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        for key,label in PLATFORMS.items():
            self.platform.addItem(glyph(page.host,key),"Facebook Reels" if key=="facebook" else label+" (Đang phát triển)",key)
        platforms.addWidget(self.platform)
        channels=column(r,6,5)
        badge(channels,"Kênh đăng")
        cr=row(channels,6)
        self.accounts=QComboBox()
        for combo in (self.platform,self.accounts):
            combo.setMinimumContentsLength(5)
            combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            combo.setFixedHeight(36)
        cr.addWidget(self.accounts,1)
        connect_button(page,cr,self.connections)
        l=card(center)
        l.setContentsMargins(16,15,16,15)
        l.setSpacing(10)
        r=row(l)
        badge(r,"Tiêu đề (hỗ trợ {filename})")
        r.addStretch()
        self.title_count=badge(r,"")
        self.title=entry(l,"")
        self.title.setMaxLength(100)
        r=row(l)
        badge(r,"Mô tả")
        r.addStretch()
        self.desc_count=badge(r,"")
        self.desc=QPlainTextEdit()
        self.desc.setFixedHeight(160)
        self.desc.setPlaceholderText("Giới thiệu nội dung, lời nhắn cho người xem…")
        self.desc.setTabChangesFocus(True)
        l.addWidget(self.desc)
        badge(l,"Hashtag")
        r=row(l,6)
        self.tags=entry(r,"")
        self.tags.setPlaceholderText("#review #phimhay · Phân cách bằng dấu cách hoặc dấu phẩy")
        r.setStretch(0,1)
        self.sets=QComboBox()
        self.sets.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.sets.setMinimumWidth(140)
        self.sets.setFixedHeight(36)
        r.addWidget(self.sets)
        for text,fn,tip in (("+",self.store_tags,"Lưu chuỗi hashtag hiện tại thành bộ mới"),("#",lambda:page.show_tab(7),"Mở tab quản lý Kho Hashtag")):
            btn=page.btn(r,text,fn)
            btn.setFixedWidth(36)
            btn.setToolTip(tip)
        self.sets.activated.connect(self.insert_tags)
        badge(l,"Ảnh bìa · JPG / PNG (tùy chọn)")
        r=row(l)
        self.cover=entry(r,"")
        self.cover.setReadOnly(True)
        self.cover.setPlaceholderText("Không chọn sẽ dùng ảnh bìa tự động của nền tảng")
        page.btn(r,"Từ Kho…",self.pick_cover)
        page.btn(r,"Từ ổ đĩa…",self.disk_cover)
        page.btn(r,"Bỏ",self.cover.clear)
        self.banner=wrap(l,"")
        self.banner.hide()
        r=row(l)
        self.apply_button=page.btn(r,"Áp dụng vào node Đăng Facebook",self.apply,"check")
        self.apply_button.setStyleSheet(GREEN)
        self.action_row=r
        r.addStretch()
        page.btn(r,"Lưu bài soạn",self.save,"save",True)
        center.addStretch()
        right=card(layout)
        self.right=right.parentWidget()
        right.setContentsMargins(16,15,16,15)
        r=row(right)
        badge(r,"Xem trước",16)
        r.addStretch()
        self.platform_badge=badge(r,"Facebook Reels")
        self.platform_badge.setStyleSheet(CHIP)
        preview=scroll(right)
        self.image=QLabel(alignment=Qt.AlignCenter)
        self.image.setFixedHeight(175)
        self.image.setWordWrap(True)
        self.image.setTextFormat(Qt.PlainText)
        self.image.setStyleSheet("background:#090e18;color:#8498b9;border-radius:8px")
        preview.addWidget(self.image)
        self.heading=badge(preview,"",15)
        self.heading.setWordWrap(True)
        self.account=wrap(preview,"")
        self.body=wrap(preview,"")
        self.body.setStyleSheet("color:#dae2f2")
        self.blue=wrap(preview,"")
        self.blue.setStyleSheet("color:#64aeff")
        self.play=page.btn(preview,"Xem video",lambda:QDesktopServices.openUrl(QUrl.fromLocalFile(self.video)),"play")
        wrap(preview,"Bài soạn chỉ lưu nội dung. Khi bật chạy quy trình Auto, node Đăng Facebook sẽ tự lấy nội dung bài đã chọn để đăng.")
        preview.addStretch()
        self.items.currentRowChanged.connect(self.load)
        self.video=""
        for w in (self.title,self.tags,self.desc):w.textChanged.connect(self.preview)
        self.cover.textChanged.connect(self.picture)
        self.accounts.currentIndexChanged.connect(self.preview)
        self.platform.currentIndexChanged.connect(self.platform_changed)
        self.reload()

    def resizeEvent(self,e):
        self.left.setFixedWidth(260 if self.width()>=1250 else 205)
        self.right.setFixedWidth(340 if self.width()>=1250 else 242)
        self.action_row.setDirection(QBoxLayout.TopToBottom if self.width()<925 else QBoxLayout.LeftToRight)
        self.sets.setMinimumWidth(106 if self.width()<925 else 140)
        super().resizeEvent(e)

    def reload(self,index=0):
        self.items.blockSignals(True)
        self.items.clear()
        for item in posts(self.page.db):
            self.items.addItem(item["name"]+"\n"+str(len(item["hashtags"].split()))+" hashtag · "+item.get("date","Mặc định"))
        self.count.setText(str(self.items.count()))
        self.items.blockSignals(False)
        self.items.setCurrentRow(index)
        for i in range(self.items.count()):self.items.item(i).setToolTip(self.items.item(i).text())

    def load(self,index):
        if index<0:return
        item=posts(self.page.db)[index]
        self.duplicate.setEnabled(True)
        self.banner.hide()
        self.platform.setCurrentIndex(max(0,self.platform.findData(item.get("platform","facebook"))))
        self.platform_changed()
        self.remove_button.setEnabled(index>0)
        self.key=item["id"]
        self.name.setText(item["name"])
        self.title.setText(item["Title"])
        self.desc.setPlainText(item["Description"])
        self.tags.setText(item["hashtags"])
        self.cover.setText(item.get("thumbnail_path",""))
        self.choose_video(item.get("video",""))
        self.sync(item.get("connection_id",""))

    def sync(self,key=None):
        fill_connections(self.page,self.accounts,"facebook",self.accounts.currentData() if key is None else key)
        self.sets.clear()
        self.sets.addItem("Bộ đã lưu…","")
        for t in hashtag_sets(self.page.db):self.sets.addItem(t["name"],t["tags"])
        self.preview()

    def connections(self):
        self.page.connections()
        self.sync()

    def platform_changed(self):
        ready=self.platform.currentData()=="facebook"
        self.accounts.setEnabled(ready)
        self.apply_button.setEnabled(ready)
        self.platform_badge.setText("Facebook Reels" if ready else "Đang phát triển")
        self.platform.setToolTip(self.platform.currentText())
        if ready:self.banner.hide()
        else:self.notify("TikTok và YouTube đang được phát triển. Hiện tại hãy chọn Facebook Reels.")

    def notify(self,text):
        self.banner.setText(text)
        self.banner.setStyleSheet("background:#17303c;color:#9de4ef;border-radius:6px;padding:7px")
        self.banner.show()

    def browse_video(self):
        path=QFileDialog.getOpenFileName(self,"Chọn video","","Video (*.mp4 *.mov *.mkv *.webm)")[0]
        if path:self.choose_video(path)

    def insert_tags(self,index):
        self.tags.setText(merge_hashtags(self.tags.text(),self.sets.itemData(index)))
        self.sets.setCurrentIndex(0)

    def store_tags(self):
        self.page.hashtags.edit(initial=self.tags.text())
        self.sync()

    def pick_cover(self):
        from video_library import pick_media
        files=pick_media(self.page,self.page.exe.parent,2,single=True)
        if files:self.set_cover(files[0])

    def disk_cover(self):
        self.set_cover(QFileDialog.getOpenFileName(self,"Ảnh bìa","","Ảnh (*.jpg *.jpeg *.png)")[0])

    def set_cover(self,path):
        if not path:return
        from auto_cover import thumbnail
        try:thumbnail("facebook",path)
        except (OSError,ValueError) as exc:return self.page.info(exc)
        self.cover.setText(str(path))

    def choose_video(self,path):
        if path and Path(path).suffix.lower() not in (".mp4",".mov",".webm",".mkv"):return
        self.video=path
        self.drop.setText(Path(path).name if path else "Kéo thả video xem trước (tùy chọn)")
        self.drop.setToolTip(path)
        try:meta=f"{Path(path).stat().st_size/1048576:.1f} MB · {Path(path).parent}" if path else VIDEO_HINT
        except OSError:meta="Không tìm thấy video xem trước."
        self.meta.setText(meta)
        self.meta.setToolTip(meta)
        self.picture()
        self.preview()

    def picture(self):
        pic=QPixmap(self.cover.text()) if self.cover.text() else QPixmap()
        if pic.isNull():self.image.setText(Path(self.video).name or "Chưa chọn video / ảnh bìa")
        else:self.image.setPixmap(pic.scaled(290,160,Qt.KeepAspectRatio,Qt.SmoothTransformation))

    def preview(self):
        stem=Path(self.video).stem or "ten_video"
        desc=self.desc.toPlainText()
        self.desc_count.setText(f"{len(desc)} / 5.000")
        self.title_count.setText(f"{len(self.title.text())} / 100")
        self.heading.setText((self.title.text() or "{filename}").replace("{filename}",stem))
        self.accounts.setToolTip(self.accounts.currentText())
        cid=self.accounts.currentData()
        channel=next((c for c in self.page.db["connections"] if c["kind"]=="facebook" and
                     (c["id"]==cid if cid else c.get("default"))),None)
        self.account.setText(f'Trang Facebook: {channel["name"]} · ID {channel.get("Target","")}' if channel else "Chưa chọn kênh Facebook")
        self.body.setText(desc.strip().replace("{filename}",stem) or "Mô tả và hashtag sẽ được cập nhật trực tiếp khi bạn nhập.")
        self.blue.setText(normalize_hashtags(self.tags.text()))
        self.play.setEnabled(Path(self.video).suffix.lower() in (".mp4",".mov",".mkv",".webm") and Path(self.video).is_file())

    def values(self):
        return dict(id=self.key,name=self.name.text().strip(),platform=self.platform.currentData(),Title=self.title.text().strip() or "{filename}",Description=self.desc.toPlainText(),
                    hashtags=normalize_hashtags(self.tags.text()),thumbnail_path=self.cover.text(),video=self.video,
                    connection_id=self.accounts.currentData() or "",date=datetime.now().strftime("%d/%m %H:%M"))

    def new(self,copy):
        if copy:
            item=self.values()
            item.update(id=uuid4().hex,name=item["name"]+" (bản sao)")
            self.data.insert(0,item)
            self.page.save_db()
            self.reload(1)
        else:
            self.items.setCurrentRow(-1)
            self.key=""
            self.platform.setCurrentIndex(0)
            self.banner.hide()
            self.duplicate.setEnabled(False)
            self.name.setText(f"Bài đăng #{len(self.data)+1}")
            self.title.setText("{filename}")
            self.tags.clear()
            self.desc.clear()
            self.cover.clear()
            self.choose_video("")
            self.remove_button.setEnabled(False)
            self.sync("")
        self.name.selectAll()
        self.name.setFocus()

    def remove(self):
        i=self.items.currentRow()
        if i>0 and ask(self,"Xóa bài soạn","Xóa bài này khỏi danh sách?"):
            self.data.pop(i-1)
            self.page.save_db()
            self.reload()

    def save(self):
        item=self.values()
        if not item["name"]:item["name"]=item["Title"] if item["Title"]!="{filename}" else f"Bài đăng #{len(self.data)+1}"
        if len(compose_description(item["Description"],item["hashtags"]))>5000:
            self.notify("Giữ mô tả gồm hashtag trong 5.000 ký tự.")
            return False
        i=self.items.currentRow()
        previous=self.page.db.get("builtinPost")
        old=self.data[:]
        if i<0:
            item["id"]=uuid4().hex
            self.data.insert(0,item)
            i=1
        elif i==0:self.page.db["builtinPost"]=item
        else:self.data[i-1]=item
        if not self.page.save_db():
            self.data[:]=old
            if previous is None:self.page.db.pop("builtinPost",None)
            else:self.page.db["builtinPost"]=previous
            return False
        self.reload(i)
        self.notify(f'Đã lưu bài «{item["name"]}». Chọn bài này trong khối Đăng Facebook để chạy quy trình Auto.')
        return True

    def apply(self):
        p=self.page
        nodes=[n for n in (p.g or {}).get("nodes",[]) if n["kind"]=="facebook"]
        if p.enabled or p.active:return p.info("Dừng Auto trước khi áp dụng.")
        if self.platform.currentData()!="facebook":return self.platform_changed()
        if not self.save():return
        if not nodes:return self.notify("Đã lưu bài. Quy trình đang mở chưa có khối Đăng Facebook.")
        post=self.values()
        for n in nodes:
            opts=n["options"]
            for key in ("Target","credential","connection_pending"):opts.pop(key,None)
            opts.update(compose_post_id=self.key)
            for key in ("Title","Description","hashtags","thumbnail_path","connection_id"):
                opts[key]=post[key]
        p.commit()
        self.notify(f"Đã lưu và gắn bài vào {len(nodes)} khối Đăng Facebook.")


class RunModal(QDialog):
    def __init__(self,page):
        super().__init__(page,windowTitle="Chạy quy trình · SD Studio Auto")
        self.resize(860,650)
        self.page=page
        self.record=None
        self.running=False
        self.rows={}
        l=box(self,gap=12)
        l.setContentsMargins(20,18,20,18)
        header=card(l)
        header.setContentsMargins(18,14,18,14)
        header.setSpacing(10)
        r=row(header,10)
        badge(r,"").setPixmap(glyph(page.host,"automation").pixmap(28,28))
        labels=column(r,gap=2)
        self.title=badge(labels,"Quy trình tự động hóa",17)
        self.status=wrap(labels,"Đang chuẩn bị…")
        self.state=badge(r,"Đang chạy")
        r=row(header)
        self.elapsed=badge(r,"Thời gian: 00:00")
        self.files=badge(r,"0/0 tệp")
        self.done=badge(r,"✓ 0 hoàn tất")
        self.failed=badge(r,"✕ 0 lỗi")
        for w in (self.elapsed,self.files,self.done,self.failed):w.setStyleSheet(CHIP)
        self.done.setStyleSheet(CHIP+";color:#6ce1c4")
        self.failed.setStyleSheet(CHIP+";color:#fc889e")
        r.addStretch()
        self.percent=badge(r,"0%",18)
        self.bar=QProgressBar(textVisible=False)
        self.bar.setFixedHeight(10)
        header.addWidget(self.bar)
        r=row(header)
        self.step=badge(r,"Đang chuẩn bị…",14)
        r.addStretch()
        self.count=badge(r,"")
        self.step_bar=QProgressBar(textVisible=False)
        self.step_bar.setFixedHeight(6)
        header.addWidget(self.step_bar)
        self.detail=wrap(header,"")
        body=card(l)
        body.setContentsMargins(14,12,14,12)
        l.setStretch(1,1)
        r=row(body)
        self.progress_btn=page.btn(r,"Tiến độ từng tệp",lambda:self.switch(False))
        self.log_btn=page.btn(r,"Nhật ký chi tiết",lambda:self.switch(True))
        for b in (self.progress_btn,self.log_btn):
            b.setCheckable(True)
            b.setObjectName("autoTab")
        r.addStretch()
        self.copy_btn=page.btn(r,"Sao chép nhật ký",self.copy_log)
        self.table=QTableWidget(0,4)
        self.table.setHorizontalHeaderLabels(["Tệp / tập","Bước","Trạng thái","Chi tiết"])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setStyleSheet("QTableWidget{background:#101725;color:#e1eaff;gridline-color:#25334a;border:0}QHeaderView::section{background:#202c41;color:#b9cdea;border:none;padding:6px}")
        body.addWidget(self.table,1)
        self.log=QPlainTextEdit(readOnly=True)
        body.addWidget(self.log,1)
        r=row(l)
        self.folder=page.btn(r,"Mở thư mục kết quả",lambda:QDesktopServices.openUrl(QUrl.fromLocalFile(self.output)),"open")
        r.addStretch()
        self.pause=page.btn(r,"Tạm dừng sau bước",self.toggle,"pause")
        self.stop=page.btn(r,"Dừng Auto",page.cancel,"stop")
        self.stop.setStyleSheet(DANGER)
        self.again=page.btn(r,"Chạy lại",self.rerun,"play",True)
        self.close_btn=page.btn(r,"Thu nhỏ",self.hide)
        self.switch(False)

    def switch(self,log):
        self.progress_btn.setChecked(not log)
        self.log_btn.setChecked(log)
        self.copy_btn.setVisible(log)
        self.log.setVisible(log)
        self.table.setVisible(not log)
        if log:self.update_log()

    def update_log(self):
        self.log.setPlainText(self.page.monitor.log.toPlainText())
        self.log.verticalScrollBar().setValue(self.log.verticalScrollBar().maximum())

    def copy_log(self):
        QApplication.clipboard().setText(self.page.monitor.log.toPlainText())
        self.copy_btn.setText("Đã sao chép")
        QTimer.singleShot(1500,self,lambda:self.copy_btn.setText("Sao chép nhật ký"))

    def toggle(self):
        self.page.toggle_pause()
        self.sync()

    def rerun(self):
        if not self.page.active and not self.page.enabled:self.page.start(self.graph)

    def begin(self,record):
        self.record=record
        self.graph=record["graph"]
        self.output=str(record["output"])
        self.title.setText(self.graph["title"])
        self.rows.clear()
        self.table.setRowCount(0)
        self.running=True
        self.total=0
        self.stages=[n["id"] for n in self.graph["nodes"] if n["kind"]!="note"]
        self.progress={}
        self.step_id=""
        self.bar.setValue(0)
        self.switch(False)
        self.log.clear()
        self.sync()
        self.show()

    def receive(self,event):
        if "key" in event:
            key=event["key"]
            if key not in self.rows:
                self.rows[key]=self.table.rowCount()
                self.table.insertRow(self.rows[key])
            i=self.rows[key]
            self.step_id=key
            self.total=max(self.total,event.get("total",0),int(key.rsplit(":",1)[1])+1)
            self.progress[key]=event["status"]
            details=event.get("message") or ", ".join(event.get("outputs",[]))
            for j,value in enumerate((event["file"],event["step"],event["status"],details)):
                item=QTableWidgetItem(str(value))
                item.setToolTip(item.text())
                self.table.setItem(i,j,item)
            self.table.scrollToBottom()
        self.sync()

    def finish(self,result):
        self.record["status"]=result
        self.running=False
        self.sync()
        self.update_log()

    def sync(self):
        if not self.record:return
        page=self.page
        busy=self.running
        paused=busy and page.pause.text()=="Tiếp tục"
        stopping=busy and page.stopping
        status=self.record["status"]
        if stopping:status="Đang dừng…"
        elif paused:status="Tạm dừng"
        self.state.setText(("● " if busy else "✕ " if status=="Lỗi" else "✓ ")+status)
        self.state.setStyleSheet(CHIP+(";color:#ff9aad" if status=="Lỗi" else ";color:#65e6c3"))
        self.status.setText(page.current_item.text() if busy else self.output)
        self.detail.setText(page.monitor.status.text())
        self.detail.setVisible(bool(self.detail.text()))
        self.elapsed.setText("Thời gian: "+page.elapsed.text().split("·")[-1].strip())
        self.step.setText(page.monitor.title.text())
        self.count.setText(page.monitor.file.text())
        self.step_bar.setValue(page.monitor.bar.value())
        for w in (self.step,self.step_bar,self.count):w.setVisible(busy and bool(self.step_id))
        done=failed=0
        nodes=max(1,len(self.stages))
        processed=0
        for index in range(self.total):
            states=[self.progress.get(f"{node}:{index}") for node in self.stages]
            if "Lỗi" in states:
                failed+=1
                processed+=nodes
            else:
                finished=sum(s in ("Hoàn tất","Đã xử lý","Bỏ qua") for s in states)
                processed+=finished
                if finished==nodes:done+=1
        if status=="Hoàn tất":done=self.total-failed
        self.files.setText(f"{done+failed}/{self.total} tệp" if self.total else "Đang kiểm tra…")
        self.done.setText(f"✓ {done} hoàn tất")
        self.failed.setText(f"✕ {failed} lỗi")
        self.failed.setVisible(failed>0)
        current=self.step_bar.value()/100 if self.progress.get(self.step_id) in ("Đang chạy","Thử lại") else 0
        percent=min(99,int((processed+current)*100/(nodes*max(1,self.total))))
        if status=="Hoàn tất":percent=100
        self.bar.setValue(percent)
        self.percent.setText(f"{percent}%" if self.total or percent else "…")
        self.folder.setVisible(Path(self.output).is_dir())
        self.pause.setVisible(busy)
        self.pause.setEnabled(not stopping)
        self.stop.setVisible(busy)
        self.stop.setEnabled(busy and not stopping)
        self.again.setVisible(not busy and not page.enabled)
        self.stop.setText("Đang dừng…" if stopping else "Dừng Auto")
        self.pause.setText("Tiếp tục" if paused else "Tạm dừng sau bước")
        self.pause.setIcon(glyph(page.host,"play" if paused else "pause"))
        self.close_btn.setText("Thu nhỏ" if busy else "Đóng")
        if self.log_btn.isChecked():self.update_log()

    def closeEvent(self,event):
        event.ignore()
        self.hide()
