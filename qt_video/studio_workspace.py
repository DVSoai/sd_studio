"""Qt workspace and video project browser for SD Studio."""
import base64
from gpu_monitor import GpuMonitor
import re
import shutil
import sys
from pathlib import Path
from PySide6.QtCore import Qt, QSize, QProcess, QTimer, QUrl, QRectF, QPoint
from PySide6.QtGui import (QIcon, QPixmap, QPainter, QPainterPath, QDesktopServices,
                           QLinearGradient, QColor, QImage)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QApplication, QWidget, QFrame, QHBoxLayout, QVBoxLayout,
    QLabel, QPushButton, QLineEdit, QScrollArea, QGridLayout, QFileDialog, QMenu,
    QMessageBox, QStackedWidget, QProgressBar, QSizePolicy)


STYLE = """
#desktop {background:#0e121b}
#desktop QLabel, #desktop QPushButton, #desktop QLineEdit {color:#edf2ff;font:12px 'Segoe UI'}
#desktop QLabel {background:transparent;border:none}
#desktop QPushButton {background:#212e43;border:1px solid #3b506e;border-radius:8px;padding:0 8px}
#desktop QPushButton:hover {background:#2e405d;border-color:#758cca}
#desktop QPushButton:pressed {background:#394778}
#desktop QPushButton:disabled {color:#78879f}
#desktop QPushButton:focus {border-color:#8892f5}
#desktop #title,#desktop #toolbar {background:#121927;border-bottom:1px solid #243046}
#desktop #title {background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #121927,stop:.7 #0f1521,stop:1 #131b29)}
#desktop #sidebar {background:#121927;border-right:1px solid #243046}
#desktop #nav {text-align:left;border:1px solid transparent;background:transparent;padding:0 8px}
#desktop #nav[folded="true"] {text-align:center;padding:0}
#desktop #nav:hover,#desktop #windowButton:hover {background:#202c40}
#desktop #nav:checked {background:#212749;border-color:#535b9e;font-weight:600}
#desktop #windowButton {border:none;background:transparent;padding:0}
#desktop #close {border:none;background:transparent;padding:0}
#desktop #close:hover {background:#753546}
#desktop #section {font-size:10px;font-weight:700;letter-spacing:1px;color:#728aaa}
#desktop #brand {font-size:13px;font-weight:700}
#desktop #projectTitle {font-size:28px;font-weight:700}
#desktop #recent,#desktop #projectName {font-size:16px;font-weight:700}
#desktop #muted {color:#9aafcd}
#desktop #counter {color:#b9c9e2;background:#1b2638;border:1px solid #29364c;border-radius:6px}
#desktop #create {font-weight:bold;background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #6768f1,stop:1 #4e45e6);border-color:#8589fe}
#desktop #create:hover {background:#756cff}
#desktop #view {background:#1b273a;border-color:#344866}
#desktop #view:checked {background:#2c3257;border-color:#8994ff}
#desktop #card {background:rgba(17,24,38,120);border:1px solid #243149;border-radius:12px}
#desktop #card:hover {background:#172238;border-color:#536899}
#desktop #card QPushButton {background:transparent;border-color:#354866}
#desktop #card QPushButton:hover {background:#2a3655;border-color:#8591d2}
#desktop QLineEdit {background:#0a101a;border:1px solid #25324a;border-radius:8px;padding:0 12px}
#desktop QLineEdit:focus {border-color:#8791ea}
#desktop QScrollArea,#desktop #scrollPane,#desktop #viewport {background:transparent;border:none}
#desktop QScrollBar:vertical {width:7px;background:transparent}
#desktop QScrollBar::handle:vertical {background:#394b65;border-radius:3px;min-height:30px}
#desktop QScrollBar::add-line:vertical,#desktop QScrollBar::sub-line:vertical {height:0}
#desktop QScrollBar::add-page:vertical,#desktop QScrollBar::sub-page:vertical {background:none}
#desktop QMenu {background:#182238;color:white;border:1px solid #405573;padding:5px}
#desktop QMenu::item {padding:7px 16px}
#desktop QMenu::item:selected {background:#314365}
"""


def box(parent=None, vertical=False, margins=(0,0,0,0), spacing=0):
    layout = (QVBoxLayout if vertical else QHBoxLayout)(parent)
    layout.setContentsMargins(*margins)
    layout.setSpacing(spacing)
    return layout


def label(text, role=""):
    obj = QLabel(text)
    obj.setTextFormat(Qt.PlainText)
    obj.setObjectName(role)
    return obj


def send(command):
    route = getattr(QApplication.instance(), "desktop_command", None)
    if route is None:
        print("ui " + command, flush=True)
    else:
        route(command)


class TitleBar(QFrame):
    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            send("maximize")

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.origin = event.globalPosition().toPoint()

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.LeftButton and hasattr(self, "origin"):
            pos = event.globalPosition().toPoint()
            if (pos - self.origin).manhattanLength() > 4:
                del self.origin
                send("drag")


class Elided(QLabel):
    def __init__(self, text, role="muted"):
        super().__init__()
        self.value = text
        self.setToolTip(text)
        self.setObjectName(role)
        self.setAccessibleName(text)
        self.setTextFormat(Qt.PlainText)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.setText(self.fontMetrics().elidedText(self.value, Qt.ElideMiddle, self.width()))


class Preview(QWidget):
    def __init__(self, open_project):
        super().__init__()
        self.open_project = open_project
        self.image = None
        self.setCursor(Qt.PointingHandCursor)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.rect().contains(event.pos()):
            self.open_project()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()), 11, 11)
        p.setClipPath(path)
        p.fillRect(self.rect(), QColor("#192b43"))
        if self.image and not self.image.isNull():
            size = self.image.size().scaled(self.size(), Qt.KeepAspectRatioByExpanding)
            p.drawPixmap((self.width()-size.width())//2, (self.height()-size.height())//2,
                         size.width(), size.height(), self.image)
        else:
            QApplication.windowIcon().paint(p, (self.width()-48)//2, (self.height()-48)//2, 48, 48)


class Projects(QWidget):
    def __init__(self, workspace, exe):
        super().__init__()
        self.shell = workspace
        self.exe = exe
        self.rows = []
        self.tiles = []
        self.grid_mode = True
        self.cache = {}
        self.pending = []
        self.running = {}
        self.stopping = False
        layout = box(self, True, (26,25,26,18))
        head = box(spacing=10)
        head.addWidget(label("Dự án","projectTitle"),1)
        btn = workspace.button
        head.addWidget(btn("Hướng dẫn","help",104,33,self.guide,"","#a7b9f0"))
        head.addWidget(btn("Khóa .rnc","settings/key",106,33,self.configure_key,"","#a7b9f0"))
        head.addWidget(btn("Mở từ tệp","open",97,33,self.browse,"","#ffdb92"))
        head.addWidget(btn("Tạo dự án","add",107,37,self.create,"create","#75e7fb"))
        layout.addLayout(head)
        layout.addSpacing(21)
        filters = box(spacing=10)
        filters.addWidget(label("Gần đây","recent"))
        self.count = label("0","counter")
        self.count.setAlignment(Qt.AlignCenter)
        self.count.setFixedSize(29,32)
        filters.addWidget(self.count)
        filters.addStretch()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Tìm dự án...")
        self.search.setFixedSize(240,32)
        self.search.textChanged.connect(self.reflow)
        filters.addWidget(self.search)
        refresh = btn("","refresh",41,28,lambda:send("refresh"),"view","#9cbfff")
        refresh.setToolTip("Làm mới dự án gần đây")
        refresh.setAccessibleName(refresh.toolTip())
        filters.addWidget(refresh)
        self.list_btn = btn("Danh sách","",79,28,lambda:self.mode(False),"view")
        self.grid_btn = btn("Lưới","",44,28,lambda:self.mode(True),"view")
        for b in (self.list_btn,self.grid_btn):
            b.setCheckable(True)
            filters.addWidget(b)
        self.grid_btn.setChecked(True)
        layout.addLayout(filters)
        layout.addSpacing(20)
        self.scroll = QScrollArea()
        self.scroll.viewport().setObjectName("viewport")
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        pane = QWidget()
        pane.setObjectName("scrollPane")
        self.cards = QGridLayout(pane)
        self.cards.setContentsMargins(0,0,4,0)
        self.cards.setSpacing(10)
        self.cards.setAlignment(Qt.AlignTop)
        self.empty = label("Đang nạp dự án…","muted")
        self.empty.setAlignment(Qt.AlignCenter)
        self.empty.setFixedHeight(155)
        self.cards.addWidget(self.empty,0,0)
        self.scroll.setWidget(pane)
        layout.addWidget(self.scroll,1)
        self.resize_timer = QTimer(self)
        self.resize_timer.setSingleShot(True)
        self.resize_timer.timeout.connect(self.reflow)
        QApplication.instance().aboutToQuit.connect(self.stop)

    def paintEvent(self,event):
        p = QPainter(self)
        gradient = QLinearGradient(0,0,self.width(),self.height())
        gradient.setColorAt(0,QColor("#171b32"))
        gradient.setColorAt(.55,QColor("#101620"))
        gradient.setColorAt(1,QColor("#0e141d"))
        p.fillRect(self.rect(),gradient)

    def resizeEvent(self,event):
        super().resizeEvent(event)
        self.resize_timer.start(35)

    def guide(self):
        QMessageBox.information(self,"Hướng dẫn · SD Studio",
            "Chọn Tạo dự án để chọn video nguồn và mở trình biên tập.\n\n"
            "Mở từ tệp nhận dự án SD Studio và bản JSON của Rinachi. SD Studio tự đọc .rnc "
            "mã hóa sau khi bạn lưu khóa ở mục Khóa .rnc. Để dùng khóa khác một lần, chọn bộ lọc "
            "Nhập bằng tệp khóa. Khóa chỉ dùng cho lần mở đó.\n\nBạn có thể tìm theo tên hoặc đường dẫn, "
            "nhấn ảnh xem trước để mở dự án hoặc dùng nút … để mở thư mục và sao chép đường dẫn.")

    def configure_key(self):
        from edit_project_key import configure
        configure(self)

    def browse(self):
        keyed = "Nhập bằng tệp khóa (*.rnc)"
        path,selected = QFileDialog.getOpenFileName(self,"Mở dự án","",
            "Dự án video (*.rncclone *.rnc *.rinachi *.json);;"+keyed)
        if path:
            self.file_command("open-key" if selected==keyed else "open",path)

    def create(self):
        path,_ = QFileDialog.getOpenFileName(self,"Tạo dự án","","Video (*.mp4 *.mkv *.mov *.avi *.webm *.rnv)")
        if path:
            self.file_command("new",path)

    def file_command(self, action, path):
        send(action+" "+base64.b64encode(path.encode("utf8")).decode("ascii"))

    def more(self,button,path):
        menu = QMenu(self)
        folder = menu.addAction("Mở thư mục dự án")
        copy = menu.addAction("Sao chép đường dẫn")
        selected = menu.exec(button.mapToGlobal(QPoint(0,button.height())))
        if selected == folder:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(path).parent)))
        elif selected == copy:
            QApplication.clipboard().setText(path)
        menu.deleteLater()

    def mode(self,grid):
        self.list_btn.setChecked(not grid)
        self.grid_btn.setChecked(grid)
        if self.grid_mode != grid:
            self.grid_mode = grid
            self.set_projects(self.rows)

    def set_projects(self,rows):
        self.rows = rows
        for _,card,_ in self.tiles:
            self.cards.removeWidget(card)
            card.hide()
            card.deleteLater()
        self.tiles.clear()
        self.pending.clear()
        self.count.setText(str(len(rows)))
        for row in rows:
            self.make_card(row)
        self.reflow()
        self.pump()

    def make_card(self,row):
        path = row["path"]
        launch = lambda:self.file_command("open",path)
        card = QFrame()
        card.setObjectName("card")
        card.setMinimumWidth(0)
        card.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed)
        grid = self.grid_mode
        outer = box(card,grid,(12,10,12,9),4 if grid else 14)
        preview = Preview(launch)
        if not grid:
            preview.setFixedSize(134,76)
        outer.addWidget(preview,1 if grid else 0)
        details = box(vertical=True,spacing=4)
        first = box(spacing=8)
        first.addWidget(Elided(row["name"],"projectName"),1)
        more = self.shell.button("…","",34,32,lambda:self.more(more,path))
        more.setAccessibleName("Thao tác dự án "+row["name"])
        first.addWidget(more)
        details.addLayout(first)
        details.addWidget(label(row["date"],"muted"))
        last = box(spacing=8)
        last.addWidget(Elided(str(Path(path).parent)),1)
        last.addWidget(self.shell.button("Mở dự án","open",94,33,launch,"","#ffda90"))
        details.addLayout(last)
        outer.addLayout(details,0 if grid else 1)
        self.tiles.append((row,card,preview))
        source = row.get("source")
        if source in self.cache:
            preview.image = self.cache[source]
        elif source and source not in self.pending and source not in self.running:
            self.pending.append(source)

    def reflow(self):
        if not hasattr(self,"cards"):return
        while self.cards.count():self.cards.takeAt(0)
        cols = min(3,max(1,(self.width()-45)//400)) if self.grid_mode else 1
        for c in range(3):
            self.cards.setColumnStretch(c,int(c<cols))
        width = (self.scroll.viewport().width()-4-(cols-1)*10)//cols
        height = min(351,max(260,round((width-24)*.45)+115)) if self.grid_mode else 110
        term = self.search.text().casefold().strip()
        count = 0
        for row,card,_ in self.tiles:
            if term and term not in (row["name"]+" "+row["path"]).casefold():
                card.hide()
                continue
            card.setFixedSize(width,height)
            self.cards.addWidget(card,count//cols,count%cols)
            card.show()
            count+=1
        self.empty.setText("Không tìm thấy dự án" if self.rows else "Chưa có dự án")
        self.empty.setVisible(count==0)
        if not count:self.cards.addWidget(self.empty,0,0,1,cols)

    def stop(self):
        self.stopping = True
        for worker in list(self.running.values()):
            worker.kill()
            worker.waitForFinished(500)

    def pump(self):
        while self.pending and len(self.running)<2 and not self.stopping:
            source = self.pending.pop(0)
            if not Path(source).is_file():continue
            worker = QProcess(self)
            self.running[source] = worker
            def finish(*args,w=worker,key=source):
                if self.running.get(key) is not w:return
                del self.running[key]
                if self.stopping:return
                picture = QPixmap()
                if picture.loadFromData(w.readAllStandardOutput()):
                    if len(self.cache)>=48:self.cache.pop(next(iter(self.cache)))
                    self.cache[key] = picture
                    for item,_,preview in self.tiles:
                        if item["source"] == key:
                            preview.image=picture
                            preview.update()
                w.deleteLater()
                self.pump()
            worker.finished.connect(finish)
            worker.errorOccurred.connect(finish)
            worker.start(str(self.exe.parent/"HongguoBridge"/"ffmpeg.exe"),
                         ["-nostdin","-loglevel","error","-i",source,"-frames:v","1","-vf",
                          "scale=900:540:force_original_aspect_ratio=decrease","-f","image2pipe","-vcodec","png","-"])


class Workspace(QWidget):
    def __init__(self,video,icons,exe):
        super().__init__()
        self.setObjectName("desktop")
        self.setAttribute(Qt.WA_StyledBackground)
        self.setStyleSheet(STYLE)
        self.video = video
        self.release=exe.parent
        self.icons = icons
        self.folded = self.editor = False
        self.nav = {}
        self.sections = []
        outer = box(self,True)
        self.header(outer)
        row = box()
        outer.addLayout(row,1)
        self.sidebar(row)
        self.gpu = GpuMonitor(self)
        self.gpu.usage.connect(self.update_gpu)
        QApplication.instance().aboutToQuit.connect(self.gpu.stop)
        self.gpu.start()
        self.stack = QStackedWidget()
        row.addWidget(self.stack,1)
        self.projects = Projects(self,exe)
        self.stack.addWidget(self.projects)
        self.stack.addWidget(video)
        from manga_page import MangaPage
        self.manga=MangaPage(self,send)
        self.stack.addWidget(self.manga)
        from comic_page import ComicPage
        self.comic=ComicPage(self,exe)
        self.stack.addWidget(self.comic)
        QApplication.instance().aboutToQuit.connect(self.comic.save)
        self.placeholder = QFrame()
        self.heading = label("","brand")
        self.heading.setFixedHeight(38)
        body = box(self.placeholder,True,(16,0,0,0))
        body.addWidget(self.heading)
        body.addStretch()
        self.stack.addWidget(self.placeholder)

    def icon(self,name,tint=""):
        path = self.icons/(name+".svg")
        data = path.read_text(encoding="utf8")
        # Sidebar files contain a decorative square behind the glyph. The
        # native outline layout draws the glyph alone, with its own gradients.
        if name == "tts":
            data = data.replace("<path d='M7 21h9' />", "")
        if name.startswith("sidebar/"):
            data = re.sub(r'<rect [^>]*(?:url\(#tile\)|fill="#236374")[^>]*/>', "", data, count=1)
        if tint and "<defs" not in data and not name.startswith("sidebar/outline/"):
            data = re.sub(r"""stroke=['"]#[0-9A-Fa-f]+['"]""",'stroke="'+tint+'"',data)
        pix = QPixmap(48,48)
        pix.fill(Qt.transparent)
        painter = QPainter(pix)
        QSvgRenderer(data.encode()).render(painter)
        painter.end()
        icon = QIcon(pix)
        icon.addPixmap(pix,QIcon.Disabled)
        return icon

    def button(self,text,icon,w,h,action,role="",tint=""):
        b = QPushButton(text)
        b.setObjectName(role)
        b.setFixedSize(w,h)
        b.setCursor(Qt.PointingHandCursor)
        if icon:
            b.setIcon(self.icon(icon,tint))
            b.setIconSize(QSize(20,20) if role=="nav" else QSize(16,16))
        b.clicked.connect(lambda checked=False:action())
        return b

    def header(self,outer):
        top = TitleBar()
        top.setObjectName("title")
        top.setFixedHeight(38)
        outer.addWidget(top)
        row = box(top,False,(14,0,12,0),8)
        logo = label("")
        logo.setPixmap(QApplication.windowIcon().pixmap(20,20))
        row.addWidget(logo)
        row.addWidget(label("SD Studio","brand"))
        row.addStretch()
        def edit_picture():
            from picture_editor import edit_image
            edit_image(self)
        paint = self.button("Sửa ảnh","image",97,29,edit_picture)
        paint.setToolTip("Sửa ảnh từ Kho hoặc ổ đĩa")
        row.addWidget(paint)
        self.ai = self.button("AI MCP","window/ai-mcp",94,29,lambda:send("AI MCP"))
        row.addWidget(self.ai)
        row.addWidget(self.button("Giao diện","window/appearance",100,29,lambda:send("Giao diện"),"view"))
        controls = box()
        row.addLayout(controls)
        for key,tip,color in [("minimize","Thu nhỏ","#ffc861"),("maximize","Phóng to / Khôi phục","#84e4d0"),("close","Đóng","#ff9da9")]:
            b = self.button("","window/"+key,33,34,lambda k=key:send(k),"close" if key=="close" else "windowButton",color)
            b.setToolTip(tip)
            b.setAccessibleName(tip)
            controls.addWidget(b)
            if key=="maximize":self.zoom=b
        tools = QFrame()
        tools.setObjectName("toolbar")
        self.editor_toolbar = tools
        self.editor_tools = []
        tools.setFixedHeight(51)
        outer.addWidget(tools)
        row = box(tools,False,(15,0,16,0),12)
        for text,icon,width,bg,border in [("Kho","sidebar/outline/folder-video",78,"#263e61","#6571c9"),
                                         ("Kho manga","sidebar/manga-library",120,"#133946","#159784")]:
            b = self.button(text,icon,width,39,lambda s=text:send(s),tint="#7fe4cf")
            b.setIconSize(QSize(22,22))
            b.setStyleSheet("QPushButton{font-weight:bold;border-radius:10px;background:"+bg+";border-color:"+border+"} QPushButton:hover{background:#345475}")
            self.editor_tools.append((b,width,39))
            row.addWidget(b)
        row.addStretch()
        for text,icon,width in [("Tài nguyên","toolbar-resources",113),("Thiết lập chung","toolbar-configuration",138)]:
            b = self.button(text,icon,width,36,self.open_settings if icon=="toolbar-configuration" else self.open_resources)
            b.setIconSize(QSize(22,22))
            self.editor_tools.append((b,width,36))
            row.addWidget(b)
        local = label("●  Chế độ cục bộ")
        local.setStyleSheet("color:#62dfd4")
        row.addWidget(local)

    def sidebar(self,row):
        self.side = QScrollArea()
        self.side.setFixedWidth(190)
        self.side.setWidgetResizable(True)
        self.side.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        row.addWidget(self.side)
        panel = QFrame()
        panel.setObjectName("sidebar")
        self.side.setWidget(panel)
        layout = box(panel,True,(9,20,9,12),2)
        line = box()
        self.sections.append(label("CHỨC NĂNG","section"))
        line.addWidget(self.sections[0])
        line.addStretch()
        self.toggle = self.button("","sidebar-collapse",32,32,self.fold)
        self.toggle.setIconSize(QSize(24,24))
        self.toggle.setStyleSheet("padding:0")
        self.toggle.setToolTip("Thu gọn / Mở rộng")
        line.addWidget(self.toggle)
        layout.addLayout(line)
        layout.addSpacing(2)
        def add(text,icon,color,nav=True):
            b = self.button(text,icon,170,40,lambda:self.select(text),"nav",color)
            b.setCheckable(nav)
            b.setToolTip(text)
            b.setAccessibleName(text)
            self.nav[text] = b
            b.setIconSize(QSize(22,22))
            b.setStyleSheet("padding-left:10px" if not self.folded else "padding:0")
            layout.addWidget(b)
        for entry in [
            ("Fast Edit","sidebar/outline/fast-edit","#ffc554"),("Edit Video","sidebar/outline/edit","#c8acff"),
            ("Dịch truyện","sidebar/outline/translation","#bfabff"),("Tải video","download-action","#85c5ff"),
            ("Tải manga","sidebar/outline/manga","#6cdbda"),("TTS","tts","#ffbd64"),
            ("STT","sidebar/outline/stt-ear","#83d6fc"),("Phụ đề","sidebar/outline/subs","#c8a9ff"),
            ("Auto","sidebar/outline/auto","#dab6ff"),("Giọng clone","sidebar/outline/voice-face","#eea3c6")]:
            add(*entry)
        captions = self.nav["Phụ đề"]
        captions.setContextMenuPolicy(Qt.CustomContextMenu)
        captions.customContextMenuRequested.connect(self.subtitle_menu)
        captions.setToolTip("Phụ đề · Nhấp phải để soạn lời thoại hoặc biên tập SRT đa ngôn ngữ")
        self.clones=None
        layout.addStretch()
        self.usage = QWidget()
        layout.addWidget(self.usage)
        meters = box(self.usage,True,spacing=2)
        meters.addWidget(label("MỨC SỬ DỤNG","section"))
        self.stats = {}
        for key,color in [("cpu","#fac372"),("gpu","#b5a5ea"),("ram","#64d2d9"),("net","")]:
            line = box(spacing=4)
            meters.addLayout(line)
            title = label(key.upper(),"muted")
            title.setFixedSize(30,17)
            title.setStyleSheet("font-size:10px")
            line.addWidget(title)
            bar = None
            if color:
                bar = QProgressBar()
                bar.setTextVisible(False)
                bar.setFixedSize(97,10)
                bar.setStyleSheet("QProgressBar{border:0;background:#30415f;border-radius:2px}QProgressBar::chunk{background:"+color+";border-radius:2px}")
                line.addWidget(bar)
            value = label("—")
            value.setAlignment(Qt.AlignRight|Qt.AlignVCenter)
            value.setStyleSheet("font-size:11px;color:"+(color or "#eef4ff"))
            line.addWidget(value,1)
            self.stats[key]=(bar,value)
        self.sections.append(label("HỆ THỐNG","section"))
        self.sections[-1].setFixedHeight(24)
        layout.addWidget(self.sections[-1])
        for entry in [("Cập nhật","refresh","#9cbaff"),("Hỗ trợ","sidebar/support","#8edace"),
                      ("Dọn rác","delete","#ffa5b0"),("Account","account","#bfcaeb")]:
            add(*entry,False)

    def resizeEvent(self,event):
        if getattr(self,"chat",None):self.chat.place_launcher()
        # Keep telemetry visible at the restored window size.
        height = max(26,min(40,(self.height()-316)//14))
        for button in self.nav.values():
            button.setFixedHeight(height)
        super().resizeEvent(event)

    def fold(self):
        self.folded = not self.folded
        self.side.setFixedWidth(64 if self.folded else 190)
        self.toggle.setIcon(self.icon("sidebar-expand" if self.folded else "sidebar-collapse"))
        self.usage.setVisible(not self.folded)
        for section in self.sections:section.setVisible(not self.folded)
        for text,b in self.nav.items():
            b.setText("" if self.folded else text)
            b.setFixedWidth(44 if self.folded else 170)
            b.setStyleSheet("padding:0" if self.folded else "padding-left:10px")
            b.setProperty("folded",self.folded)
            b.style().unpolish(b)
            b.style().polish(b)
        send("fold")

    def subtitle_menu(self,point):
        from manual_subtitles import TRANSCRIPT, MULTILINGUAL
        owner = self.nav["Phụ đề"]
        menu = QMenu(owner)
        menu.setAttribute(Qt.WA_DeleteOnClose)
        for name,icon in ((TRANSCRIPT,"transcript"),(MULTILINGUAL,"sidebar/outline/subs")):
            menu.addAction(self.icon(icon),name,lambda checked=False,n=name:self.select(n))
        menu.popup(owner.mapToGlobal(point))

    def select(self,name):
        send(name)

    def update_gpu(self, percent):
        bar, value = self.stats["gpu"]
        if percent is None:
            bar.reset()
            value.setText("—")
        else:
            bar.setValue(percent)
            value.setText(f"{percent}%")
        bar.setToolTip("GPU · Mức sử dụng cao nhất trong các bộ xử lý đồ họa")
        value.setToolTip(bar.toolTip())

    def open_resources(self,focus=-1):
        center=getattr(self,"resource_center",None)
        if center:
            center.raise_()
            center.activateWindow()
            return
        from resource_center import ResourceCenter
        center=self.resource_center=ResourceCenter(getattr(self,"prefs",None) or self,self,send,focus)
        self.resource_center.finished.connect(lambda *_:setattr(self,"resource_center",None))
        self.resource_center.finished.connect(center.deleteLater)
        if getattr(self,"resource_snapshot",None):
            center.update_catalog(self.resource_snapshot)
        center.open()
        center.request("list")

    def open_clone_settings(self):
        self.open_settings(4)
        if getattr(self,"prefs",None):
            self.prefs.tts.select(0)
        else:
            self.clone_settings_pending=True

    def open_settings(self,index=0):
        if getattr(self,"prefs",None):
            self.prefs.nav.setCurrentRow(index)
            self.prefs.raise_()
            self.prefs.activateWindow()
            return
        self.settings_index=int(index)
        send("settings-get")

    def video_command(self,action,query):
        v=self.video
        if action in ("status","cards","episodes"):
            def answer(value):
                if getattr(self,"chat",None):
                    self.chat.update_chat(dict(busy=False,message=value,log="Tải video"))
            if self.stack.currentWidget()!=v:
                answer("Hãy mở Tải video hoặc chọn nguồn trước.")
                return
            if action=="status":
                downloading=v.queue_dialog and v.queue_dialog.running
                answer(f"{v.source} · {v.page_label.text()}\nHàng đợi · {v.queue_button.count} / 5 bộ · "+
                       ("Đang xử lý" if downloading else "Đang tải danh mục" if v.catalog_pending else "Sẵn sàng"))
                return
            if v.catalog_pending:
                answer("Đang tải danh mục, hãy thử lại sau khi tải xong.")
                return
            cards=[v.grid.itemAt(i).widget() for i in range(v.grid.count())]
            items=[card.series for card in cards if hasattr(card,"series") and card.isVisible()]
            if not items:
                answer("Trang hiện tại chưa có video.")
            elif action=="cards":
                answer(v.source+" · "+v.page_label.text()+"\n"+"\n".join(
                    f"{i}. {str(item.get('title') or item.get('original') or 'Video')[:90]}" for i,item in enumerate(items,1)))
            elif v.source in ("Douyin","BiliBili","Xiaohongshu","Links"):
                answer("Nguồn này không có danh sách tập theo bộ.")
            elif not query.isdigit() or not 1<=int(query)<=len(items):
                answer(f"Chọn số từ 1 đến {len(items)} trên trang hiện tại.")
            else:
                answer("Đang lấy danh sách tập của phim số "+query+".")
                v.show_episodes(items[int(query)-1])
            return
        if action in v.sources:
            v.select_source(action)
            return
        if action=="search" and query:
            v.apply_search(query)
            return
        handlers={"queue":v.show_queue,"links":v.show_links,"log":v.show_log,
                  "favorites":v.show_favorites,"quality":v.show_download_settings,
                  "search":v.dy_search if v.source=="Douyin" else v.search_now}
        if action in handlers:
            handlers[action]()

    def receive_state(self,state):
        if "caption" in state and hasattr(self,"captions"):
            self.captions.receive(state["caption"])
            return
        if "recognition" in state and hasattr(self,"recognition"):
            self.recognition.receive(state["recognition"])
            return
        if "resourceState" in state and hasattr(self,"recognition") and "entries" in state["resourceState"]:
            self.recognition.request("models")
        if "speech" in state and hasattr(self,"speech"):
            self.speech.receive(state["speech"])
            return
        if "videoCommand" in state:
            self.video_command(state["videoCommand"],state.get("query",""))
            return
        if "chat" in state:
            data=state["chat"]
            if data.get("open") and not getattr(self,"chat",None):
                from assistant_chat import Chat
                self.chat=Chat(self,send)
            if getattr(self,"chat",None):self.chat.update_chat(data)
        if state.get("settingsAssistant") is False and getattr(self,"chat",None):self.chat.shutdown()
        if "openSettings" in state:self.open_settings(state["openSettings"])
        if "assistantAutomatic" in state and getattr(self,"prefs",None):
            d=self.prefs
            key="assistant-auto"
            if key not in d.diff():d.mcp_auto.setChecked(state["assistantAutomatic"])
            d.fields[key]=(*d.fields[key][:4],str(int(state["assistantAutomatic"])))
            d.changed()
        if state.get("explicitLogin") and state.get("sessionState")=="ready" and hasattr(self,"fast_edit"):
            self.fast_edit.session_ready(state["provider"])
        if "sessionState" in state and getattr(self,"prefs",None):
            self.prefs.session_status(state["provider"],state["slot"],state["sessionState"])
        if "probe" in state and getattr(getattr(self,"prefs",None),"probe",None):self.prefs.probe(state)
        if "settings" in state and not getattr(self,"prefs",None):
            from general_settings import Settings
            self.prefs=Settings(self,state,send,getattr(self,"settings_index",0))
            if getattr(self,"clone_settings_pending",False):
                self.clone_settings_pending=False
                if self.settings_index==4:self.prefs.tts.select(0)
            self.prefs.finished.connect(lambda *_:setattr(self,"prefs",None))
            review_owner = getattr(self, "review_settings_owner", None)
            if review_owner is not None:
                self.review_settings_owner = None
                self.prefs.finished.connect(review_owner.refresh_review_settings)
            owner=getattr(self,"comic_settings_owner",None)
            self.comic_settings_owner=None
            if owner is not None and owner.isVisible():
                self.prefs.setParent(owner,self.prefs.windowFlags())
                self.prefs.finished.connect(lambda *_:owner.configure())
            self.prefs.open()
            provider=getattr(self,"fast_login_provider",None)
            if provider:
                self.fast_login_provider=None
                from PySide6.QtCore import QTimer as ProfileTimer
                ProfileTimer.singleShot(0,lambda:self.prefs.profiles(provider) if self.prefs else None)
        if "openResources" in state:self.open_resources(state["openResources"])
        center=getattr(self,"resource_center",None)
        if "resourceState" in state:
            result=state["resourceState"]
            if "entries" in result and not result.get("checking"):
                self.resource_snapshot=dict(result,message="",spaceRetry=None)
            if center and (not result.get("checking") or not hasattr(center,"entries")):
                center.update_catalog(result)
        if center and "resourceProgress" in state:center.message.setText(state["resourceProgress"])
        if "settingsSaved" in state:
            if self.clones is not None:self.clones.reload()
            self.ai.setEnabled(state["settingsAssistant"])
            self.comic.root=Path(state["settingsManga"])
            self.manga.configure_root(self.comic.root)
        if "settingsSaved" in state and "settingsError" not in state and hasattr(self,"fast_edit"):
            self.fast_edit.preferences_changed()
        if "settingsSaved" in state or "settingsError" in state:
            if getattr(self,"prefs",None):self.prefs.finish(state.get("settingsError",""))
            elif "settingsError" in state:QMessageBox.warning(self,"SD Studio",state["settingsError"])
        if state.get("refreshManga") and not self.manga.busy:self.manga.library()
        if "projects" in state:self.projects.set_projects(state["projects"])
        if "error" in state:QMessageBox.warning(self,"SD Studio",state["error"])
        for key,(bar,value) in self.stats.items():
            if key in state and state[key] is not None:
                value.setText(str(state[key])+("%" if bar else ""))
                if bar:bar.setValue(state[key])
        if "page" not in state:return
        self.show_page(state)

    def show_page(self, state):
        page = state["page"]
        self.project_path=state.get("projectPath")
        if page=="Fast Edit" and not hasattr(self,"fast_edit"):
            from fast_edit import FastEdit
            self.fast_edit=FastEdit(self)
            self.stack.addWidget(self.fast_edit)
        if page=="Auto" and not hasattr(self,"automation"):
            from automation_page import AutomationPage
            self.automation=AutomationPage(self)
            self.stack.addWidget(self.automation)
            QApplication.instance().aboutToQuit.connect(self.automation.shutdown)
        self.editor = state["editor"]
        compact_editor = page == "Edit Video" and self.editor
        self.editor_toolbar.setFixedHeight(38 if compact_editor else 51)
        for button, width, height in self.editor_tools:
            button.setFixedSize(width-10 if compact_editor else width, 30 if compact_editor else height)
            button.setIconSize(QSize(17,17) if compact_editor else QSize(22,22))
        self.ai.setEnabled(state["assistant"])
        self.zoom.setIcon(self.icon("window/restore" if state["maximized"] else "window/maximize","#85e3cc"))
        if page=="Dịch truyện":
            self.comic.root=Path(state["mangaRoot"])
            if not self.comic.path:self.comic.catalog.refresh()
        if page in ("Tải manga","Kho manga"):
            self.stack.setCurrentWidget(self.manga)
            self.manga.activate(state["mangaRoot"],page=="Kho manga")
            page="Tải manga"
        for name,b in self.nav.items():b.setChecked(page==name)
        self.heading.setText(page)
        if page in ("Soạn lời thoại","Biên tập SRT đa ngôn ngữ"):
            from manual_subtitles import TRANSCRIPT, TranscriptPage, SubtitleWorkspace
            self.nav["Phụ đề"].setChecked(True)
            key = "transcript_page" if page==TRANSCRIPT else "manual_srt"
            if not hasattr(self,key):
                cls = TranscriptPage if page==TRANSCRIPT else SubtitleWorkspace
                widget = cls(self.profile.root/"Output")
                setattr(self,key,widget)
                self.stack.addWidget(widget)
            self.stack.setCurrentWidget(getattr(self,key))
            return
        if page=="Giọng clone":
            if self.clones is None:
                from voice_profiles import VoiceLibrary
                self.clones=VoiceLibrary(self,self.open_clone_settings,lambda:send("settings-resources"))
                self.stack.addWidget(self.clones)
            if self.stack.currentWidget()!=self.clones:
                self.clones.reload()
                if hasattr(self,"speech"):self.speech.return_from_profiles=True
        if page=="Phụ đề" and not hasattr(self,"captions"):
            from subtitle_page import SubtitlePage
            self.captions=SubtitlePage(self,send)
            self.stack.addWidget(self.captions)
        if page=="STT" and not hasattr(self,"recognition"):
            from stt_page import RecognitionPage
            self.recognition=RecognitionPage(self,send,type(self.video.queue_button))
            self.stack.addWidget(self.recognition)
        if page=="TTS" and not hasattr(self,"speech"):
            from tts_page import SpeechPage
            self.speech=SpeechPage(self,send,type(self.video.queue_button))
            self.stack.addWidget(self.speech)
        self.stack.setCurrentWidget(self.fast_edit if page=="Fast Edit" else self.automation if page=="Auto" else self.captions if page=="Phụ đề" else self.recognition if page=="STT" else self.speech if page=="TTS" else self.clones if page=="Giọng clone" else self.comic if page=="Dịch truyện" else self.video if page=="Tải video" else self.manga if page=="Tải manga" else
            self.projects if page=="Edit Video" and not self.editor else self.placeholder)

    def closeEvent(self,event):
        self.gpu.stop()
        self.manga.shutdown()
        self.projects.stop()
        if hasattr(self,"comic"):self.comic.catalog.stop()
        self.video.close()
        super().closeEvent(event)
