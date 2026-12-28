"""Qt media shelf. Scans and thumbnail decoding run outside the UI thread."""
import base64
import hashlib
from PySide6.QtCore import QTimer,QProcess,QSignalBlocker,QRectF
from PySide6.QtWidgets import QScrollArea,QMenu,QStyledItemDelegate,QStyle,QButtonGroup
from PySide6.QtGui import QPainter,QPainterPath,QColor,QLinearGradient
from video_worker import JOBS,DIRECT,BUSY,lease
from video_sources import platform,SERIES
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path
from uuid import uuid4
from PySide6.QtCore import Qt,QItemSelectionModel,QSize,QUrl,QRunnable,QThreadPool,QObject,Signal,QFile
from PySide6.QtGui import QIcon,QPixmap,QDesktopServices
from PySide6.QtWidgets import (QDialog,QFrame,QLabel,QComboBox,QPushButton,QListWidget,QListWidgetItem,
    QLineEdit,QVBoxLayout,QHBoxLayout,QFileDialog,QMessageBox,QAbstractItemView)
from video_worker import state_folder
from profile_store import atomic
from video_page import action_icon
from speech_engine import python_for

TYPES=["mp4 mkv mov avi webm ts flv m4v 3gp m2ts mpeg mpg rnv","wav mp3 m4a flac ogg aac opus wma","png jpg jpeg bmp webp gif","srt ass vtt"]
LABELS=["Video","Âm thanh","Ảnh","Phụ đề"]
EP=re.compile(r"(?i)^(.*?)\s*[-–·]?\s*(?:tập|tap|episode|ep|s\d+e)[ _.-]*(\d+)(?:\s+\[[\w-]+\])?$")
ROLE=Qt.UserRole


def pref(root,key):
    file=root/(key+".txt")
    return file.read_text("utf-8-sig").strip() if file.is_file() else ""


def home(root):
    path=Path(pref(root,"video-download"))
    return path if path.is_absolute() and path.is_dir() else root/"Output"


PLATFORMS=tuple(SERIES)+("Douyin","BiliBili","Xiaohongshu","YouTube","TikTok","Facebook","Mạn kịch","Video khác")

def job_rows(root,name):
    path=root/name
    if not path.is_file():return []
    rows=json.loads(path.read_text("utf-8-sig"))
    if not isinstance(rows,list) or any(not isinstance(r,dict) for r in rows):raise ValueError("Hàng đợi không hợp lệ")
    return rows

def merge_rows(root):
    path=root/"shelf-merged.json"
    if path.exists():
        data=json.loads(path.read_text("utf8"))
        if isinstance(data,list):return data
        raise ValueError("Lịch sử ghép không hợp lệ.")
    return [s.split("\t") for s in pref(root,"shelf-merged").splitlines() if s.strip()]

def save_merges(root,rows):
    atomic(root/"shelf-merged.json",json.dumps(rows,ensure_ascii=False).encode())

def prune(root,removed,jobs):
    for name,rows in jobs.items():
        kept=[r for r in rows if Path(r["Path"]) not in removed]
        if len(kept)!=len(rows):atomic(root/name,json.dumps(kept,ensure_ascii=False).encode())
    for key in ["video-history","shelf-merged"]+["shelf-references-"+str(i) for i in range(4)]:
        path=root/(key+".txt")
        if path.exists():
            lines=[s for s in pref(root,key).splitlines() if Path(s.split("\t")[0]) not in removed]
            atomic(path,("\n".join(lines)+"\n").encode())
    save_merges(root,[[r[0]]+[p for p in r[1:] if Path(p) not in removed] for r in merge_rows(root) if r and Path(r[0]) not in removed])

def scan(root,kind):
    default=home(root) if not kind else root/["","TTS","StoryTranslation","Subtitles"][kind]/"Output"
    export=Path(pref(root,"video-export-folder"))
    files={}
    catalog={}
    if not kind:
        for name in (JOBS,DIRECT):
            try:
                for r in job_rows(root,name):
                    if r.get("Path") and r.get("Url"):catalog[Path(r["Path"])]=platform(r["Url"])
            except (ValueError,OSError):pass
    labels={s.casefold():s for s in PLATFORMS}
    labels.update({"kylin":"Hongguo","manju":"Mạn kịch","hồng quả":"Hongguo","tv":"Phim truyền hình","mango":"MangoTV"})
    def add(p,section):
        if len(files)>=20000:return
        if p.suffix.lower()[1:] not in TYPES[kind].split() or p in files or re.search(r"\.(part|partial|temp|f\d+)\.",p.name):
            return
        try:
            if not p.is_file() or p.is_symlink():
                return
            stat=p.stat()
            if not stat.st_size:return
            if not kind and p.suffix.lower() in (".mp4",".rnv"):
                import sys
                if not getattr(sys,"frozen",False):
                    editor=str(Path(__file__).resolve().parents[1]/"editor")
                    if editor not in sys.path:sys.path.append(editor)
                import rnv
                if p.suffix.lower()==".rnv":rnv.load(p)
                else:
                    with p.open("rb") as stream:
                        if stream.read(8)[4:] not in (b"ftyp",b"moov",b"mdat",b"free",b"wide",b"styp",b"skip",b"uuid",b"moof"):return
                    rnv.check_video(p,stat.st_size)
        except (OSError,ValueError,RuntimeError):
            return
        match=EP.match(p.stem)
        series=p.parent/match[1].strip() if match else p
        source=catalog.get(p)
        if source not in PLATFORMS:
            source=next((labels[k.casefold()] for k in reversed(p.parent.parts) if k.casefold() in labels),"Video khác")
        if not kind and re.search(r" - Fast Edit(?: \(\d+\))?$",p.stem):section=2
        files[p]=dict(path=p,size=stat.st_size,time=stat.st_mtime_ns,done=section==2,source=source,
                      section=1 if p.suffix.lower()==".rnv" else section,series=series,ep=int(match[2]) if match else 0)
    for folder in dict.fromkeys([export,default,home(root),Path(pref(root,"media-library"))]):
        if not folder.is_absolute():
            continue
        for base,dirs,names in os.walk(folder):
            dirs[:]=[d for d in dirs if not d.startswith(".") and not getattr(os.path,"isjunction",lambda _:False)(Path(base)/d)]
            if len(files)>=20000:break
            for name in names:
                if len(files)>=20000:break
                add(Path(base)/name,2 if folder==export and folder!=default else 0)
    for name in pref(root,"shelf-references-"+str(kind)).splitlines():
        if Path(name).is_absolute():
            add(Path(name),0)
    if not kind:
        for file in pref(root,"video-history").splitlines():
            if Path(file).is_absolute():add(Path(file),0)
        for p in catalog:
            if p.is_absolute():add(p,0)
    try:history=merge_rows(root)
    except (ValueError,OSError):history=[]
    for line in history:
        if not isinstance(line,list) or not all(isinstance(v,str) for v in line):continue
        if not line:continue
        dest,*sources=map(Path,line)
        if not kind and dest.is_absolute():
            add(dest,1)
        if dest in files:
            files[dest]["section"]=1
            for p in sources:
                if p in files:
                    files[p]["done"]=True
    return list(files.values())


class Events(QObject):
    result=Signal(object,object)
    def __init__(self,parent):
        super().__init__(parent)
        self.result.connect(self.dispatch,Qt.QueuedConnection)

    def dispatch(self,callback,result):
        callback(*result)


class Task(QRunnable):
    def __init__(self,events,fn,callback):
        super().__init__()
        self.fn=fn
        self.events,self.callback=events,callback

    def run(self):
        try:
            value=self.fn()
        except Exception as e:
            self.events.result.emit(self.callback,(None,str(e)))
        else:
            self.events.result.emit(self.callback,(value,None))


from video_merge import shelf_icon

class MergeDialog(QDialog):
    def __init__(self,parent,files):
        super().__init__(parent)
        self.setWindowTitle("Ghép tập · SD Studio")
        self.resize(670,560)
        self.setStyleSheet("""
            QDialog { background:#0e131d; }
            QFrame#panel {background:#121a27;border:1px solid #253249;border-radius:12px}
            QLabel {color:#e4eafa;background:transparent}
            QPushButton {background:#1b2435;border:1px solid #33415a;border-radius:8px;padding:8px 13px;color:#edf2ff}
            QPushButton:hover {border-color:#858afa}
            QPushButton#mode {background:#151d2b;text-align:left;border-radius:12px}
            QPushButton#mode:checked {background:#1d2140;border:2px solid #8388f5}
            QPushButton#primary {background:#5652eb;font-weight:bold;border-color:#8886ff}
            QLineEdit,QListWidget {background:#0b1019;border:1px solid #24334a;border-radius:8px;color:#edf2ff}
            QListWidget::item {background:#0b1019;padding:8px;border-bottom:1px solid #222c3b}
            QListWidget::item:selected {background:#1e2346}
            QLabel#small {font-size:11px;color:#c4cfe2}
        """)
        layout=QVBoxLayout(self)
        layout.setContentsMargins(22,18,22,18)
        layout.setSpacing(12)
        def row():
            line=QHBoxLayout()
            layout.addLayout(line)
            return line
        def button(line,text,action):
            b=QPushButton(text)
            b.setAutoDefault(False)
            b.clicked.connect(action)
            line.addWidget(b)
            return b
        def panel(stretch=0):
            frame=QFrame(objectName="panel")
            layout.addWidget(frame,stretch)
            box=QVBoxLayout(frame)
            box.setContentsMargins(12,10,12,10)
            box.setSpacing(8)
            return box
        header=row()
        emblem=QLabel()
        emblem.setPixmap(shelf_icon("merge",22,"#a5b4fc").pixmap(22,22))
        emblem.setStyleSheet("border:1px solid #404565;border-radius:10px;padding:8px")
        header.addWidget(emblem)
        intro=QVBoxLayout()
        header.addLayout(intro,1)
        title=QHBoxLayout()
        intro.addLayout(title)
        title.addWidget(QLabel("<b style='font-size:18px'>Ghép tập video</b>"))
        count=QLabel(f"{len(files)} tập")
        count.setStyleSheet("border:1px solid #404565;border-radius:6px;padding:4px 10px")
        title.addWidget(count)
        title.addStretch()
        self.description=QLabel()
        self.description.setWordWrap(True)
        intro.addWidget(self.description)
        self.order=QListWidget()
        self.order.setDragDropMode(QAbstractItemView.InternalMove)
        self.order.setDefaultDropAction(Qt.MoveAction)
        play=shelf_icon("video",20)
        for p in files:
            item=QListWidgetItem(play,p.stem,self.order)
            item.setSizeHint(QSize(0,42))
            item.setData(ROLE,str(p))
            item.setToolTip(str(p))
        self.order.setCurrentRow(0)
        self.suffix=files[0].suffix.lower()
        self.destination=QLineEdit(str(files[0].with_name(f"{files[0].stem} - Ghép {len(files)} tập.rnv")))
        self.virtual=True
        modes=row()
        self.options=[]
        for i,(name,hint) in enumerate([
            ("Ghép ảo (.rnv)    ·    MẶC ĐỊNH","Tức thì · Không tạo MP4 trung gian · Phát trong SD Studio"),
            ("Tạo video riêng","Xuất 1 tệp độc lập để chia sẻ hoặc phát ngoài ứng dụng")]):
            b=button(modes,"",lambda _,idx=i:self.change_mode(idx))
            b.setObjectName("mode")
            b.setFixedHeight(74)
            labels=QVBoxLayout(b)
            labels.setContentsMargins(13,9,8,9)
            for label in (QLabel("<b>"+name+"</b>"),QLabel(hint,objectName="small")):
                label.setAttribute(Qt.WA_TransparentForMouseEvents)
                label.setWordWrap(True)
                labels.addWidget(label)
            b.setCheckable(True)
            self.options.append(b)
        orderbox=panel(1)
        tools=QHBoxLayout()
        orderbox.addLayout(tools)
        tools.addWidget(QLabel("<b>THỨ TỰ GHÉP (KÉO THẢ HOẶC DÙNG NÚT)</b>",objectName="small"),1)
        self.up=button(tools,"Lên",lambda:self.shift(-1))
        self.down=button(tools,"Xuống",lambda:self.shift(1))
        self.up.setIcon(shelf_icon("arrow_up"))
        self.down.setIcon(shelf_icon("arrow_down"))
        self.order.currentRowChanged.connect(self.update_moves)
        self.renumber()
        self.order.model().rowsMoved.connect(self.renumber)
        self.order.model().rowsMoved.connect(self.update_moves)
        self.update_moves()
        orderbox.addWidget(self.order,1)
        savebox=panel()
        self.caption=QLabel(objectName="small")
        savebox.addWidget(self.caption)
        output=QHBoxLayout()
        savebox.addLayout(output)
        self.destination.setFixedHeight(36)
        output.addWidget(self.destination,1)
        button(output,"Chọn nơi lưu…",self.pick).setIcon(shelf_icon("folder"))
        footer=row()
        footer.addStretch()
        button(footer,"Hủy",self.reject)
        self.start=button(footer,"Ghép",self.accept)
        self.start.setIcon(shelf_icon("merge"))
        self.start.setObjectName("primary")
        self.change_mode(0)

    def renumber(self,*_):
        if self.order.count() and hasattr(self,"start"):
            self.suffix=Path(self.order.item(0).data(ROLE)).suffix.lower()
            if not self.virtual:self.change_mode(1)
        for i in range(self.order.count()):
            item=self.order.item(i)
            stem=re.sub(r" \[[^\]]+\]$","",Path(item.data(ROLE)).stem)
            item.setText(f"{i+1:02}  ·  {stem}")

    def update_moves(self,*_):
        i=self.order.currentRow()
        self.up.setEnabled(i>0)
        self.down.setEnabled(0<=i<self.order.count()-1)

    def shift(self,delta):
        i=self.order.currentRow()
        if i>=0 and 0<=i+delta<self.order.count():
            self.order.insertItem(i+delta,self.order.takeItem(i))
            self.renumber()
            self.order.setCurrentRow(i+delta)
            self.update_moves()

    def change_mode(self,index):
        self.virtual=index==0
        for i,b in enumerate(self.options):
            b.setChecked(i==index)
        self.ext=".rnv" if self.virtual else self.suffix
        p=Path(self.destination.text().strip())
        if p.name:
            self.destination.setText(str(p.with_suffix(self.ext)))
        self.description.setText("Phát liền mạch trong SD Studio, không tạo MP4 trung gian." if self.virtual else
                                 "Tạo một tệp video giữ nguyên định dạng và chất lượng nguồn.")
        self.caption.setText("LƯU VIDEO GHÉP ẢO" if self.virtual else "LƯU VIDEO ĐÃ GHÉP")
        self.start.setText("Tạo tệp ghép ảo (.rnv)" if self.virtual else "Bắt đầu ghép video")

    def pick(self):
        path,_=QFileDialog.getSaveFileName(self,"Lưu video đã ghép",self.destination.text(),f"Video (*{self.ext})")
        if path:
            self.destination.setText(path)

    def accept(self):
        p=Path(self.destination.text().strip()).expanduser()
        if not p.is_absolute() or not p.name or not p.parent.is_dir():
            return QMessageBox.warning(self,"Nơi lưu","Hãy chọn tên tệp và thư mục lưu hợp lệ.")
        if not p.suffix:
            p=p.with_suffix(self.ext)
        if p.suffix.lower()!=self.ext or p.exists():
            return QMessageBox.warning(self,"Nơi lưu",f"Chọn tên tệp {self.ext} chưa tồn tại.")
        self.files=[Path(self.order.item(i).data(ROLE)) for i in range(self.order.count())]
        self.target=p
        super().accept()


class CoverDelegate(QStyledItemDelegate):
    def paint(self,p,opt,index):
        self.parent().load_cover(index)
        if self.parent().viewMode()!=QListWidget.IconMode:return super().paint(p,opt,index)
        rows=index.data(ROLE)
        if not rows:return
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        rect=QRectF(opt.rect.adjusted(4,3,-4,-28))
        path=QPainterPath()
        path.addRoundedRect(rect,11,11)
        p.setClipPath(path)
        p.fillRect(rect,QColor("#1a2638"))
        icon=index.data(Qt.DecorationRole)
        if icon:
            pm=icon.pixmap(QSize(530,310))
            if not pm.isNull():
                pm=pm.scaled(rect.size().toSize(),Qt.KeepAspectRatioByExpanding,Qt.SmoothTransformation)
                p.drawPixmap(int(rect.center().x()-pm.width()/2),int(rect.center().y()-pm.height()/2),pm)
        gradient=QLinearGradient(rect.bottomLeft(),rect.topLeft())
        gradient.setColorAt(0,QColor(0,0,0,200))
        gradient.setColorAt(.33,QColor(0,0,0,0))
        p.fillRect(rect,gradient)
        p.setClipping(False)
        selected=bool(opt.state & QStyle.State_Selected)
        p.setPen(QColor("#8582ff" if selected else "#334663"))
        p.drawPath(path)
        check=QRectF(rect.right()-29,rect.top()+9,20,20)
        p.setBrush(QColor("#837bff" if selected else "#172038"))
        p.drawRoundedRect(check,5,5)
        p.setPen(QColor("#ffffff"))
        if selected or index.data(Qt.UserRole+1):p.drawText(check,Qt.AlignCenter,"✓" if selected else "−")
        p.drawText(rect.adjusted(9,0,-8,-9),Qt.AlignLeft|Qt.AlignBottom,
                   f"{len(rows)} tập" if len(rows)>1 else "Đã xử lý" if rows[0]["done"] else rows[0]["source"])
        p.drawText(opt.rect.adjusted(5,opt.rect.height()-27,-5,0),Qt.AlignLeft|Qt.AlignVCenter,
                   opt.fontMetrics.elidedText(index.data(),Qt.ElideRight,int(rect.width()-5)))
        p.restore()


class Library(QDialog):
    def __init__(self,parent,release,kind=0,picker=False):
        super().__init__(parent)
        self.release,self.root=release,state_folder()
        self.picker=picker
        kinds=tuple(kind) if isinstance(kind,(tuple,list)) else (kind,)
        kind=kinds[0]
        self.mode=""
        self.root.mkdir(exist_ok=True,parents=True)
        self.setWindowTitle("Chọn từ Kho" if picker else "Kho · SD Studio")
        area=self.screen().availableGeometry()
        self.resize(min(1536,area.width()-24),min(974,area.height()-56))
        self.setStyleSheet("""QDialog{background:#0e131d;color:#eff4ff} QLabel{color:#d9e7fc;background:transparent}
          QPushButton,QLineEdit,QComboBox{background:#1e2b41;color:#e8f0ff;border:1px solid #344866;border-radius:8px;padding:8px}
          QPushButton:checked,QPushButton:hover,QPushButton#primary{background:#39447b;border-color:#8784ff}
          QPushButton:disabled{color:#71819b;background:#151e2e} QListWidget{background:#101723;color:#ebf3ff;border:1px solid #27354b;border-radius:10px}
          QListWidget::item{background:#172235;border-radius:8px;padding:6px} QListWidget::item:selected{background:#303e73}""")
        self.pool=QThreadPool(self)
        self.events=Events(self)
        self.pool.setMaxThreadCount(3)
        self.generation=0
        self.selection=set()
        self.players=[]
        self.poll=QTimer(self,interval=20000)
        self.poll.timeout.connect(self.background_scan)
        self.poll.start()
        self.finished.connect(self.poll.stop)
        self.loading=False
        self.rows=[]
        self.series=None
        self.grid=True
        self.busy=False
        root=QVBoxLayout(self)
        root.setContentsMargins(16,14,16,14)
        def row(layout,vertical=False):
            result=QVBoxLayout() if vertical else QHBoxLayout()
            layout.addLayout(result)
            return result
        def button(layout,text,fn,icon=""):
            b=QPushButton(text)
            if icon:
                b.setIcon(action_icon(icon))
            b.clicked.connect(lambda:fn())
            layout.addWidget(b)
            return b
        bar=row(root)
        bar.addWidget(QLabel("<h2>Kho</h2>"))
        self.summary=QLabel()
        bar.addWidget(self.summary)
        bar.addStretch()
        if not picker:
            button(bar,"Dự án từ tệp…",self.pick,"open")
            more=button(bar,"…",lambda:None)
            menu=QMenu(more)
            menu.addAction("Mở video ghép ảo…",self.open_virtual)
            menu.addAction("Thêm vào kho",self.add)
            more.setMenu(menu)
        button(bar,"Thư mục",lambda:self.open_path(home(self.root)),"open")
        button(bar,"",self.reload,"refresh").setToolTip("Làm mới")
        button(bar,"×",self.reject).setAccessibleName("Đóng Kho")
        nav=row(root)
        self.kind=QComboBox()
        self.media_tabs=QButtonGroup(self)
        for i,label in enumerate(LABELS):
            btn=button(nav,label,lambda i=i:self.kind.setCurrentIndex(i))
            btn.setCheckable(True)
            self.media_tabs.addButton(btn,i)
            btn.setVisible(not picker or i in kinds)
            btn.setChecked(kind==i)
        nav.addStretch()
        nav=row(root)
        self.kind.addItems(LABELS)
        self.kind.setCurrentIndex(kind)
        self.kind.hide()
        self.section=0
        self.tabs=[button(nav,t,lambda i=i:self.change("section",i)) for i,t in enumerate(("Tải về","Đã ghép","Đã xuất"))]
        self.search=QLineEdit(placeholderText="Tìm trong kho…")
        self.search.setClearButtonEnabled(True)
        self.search.setMinimumWidth(130)
        nav.addWidget(self.search,1)
        self.sort=QComboBox()
        self.sort.addItems(["Mới nhất","Cũ nhất","Tên A → Z","Dung lượng"])
        nav.addWidget(self.sort)
        button(nav,"Dạng lưới",lambda:self.change("grid",True))
        button(nav,"Dạng danh sách",lambda:self.change("grid",False))
        body=row(root)
        scroll=QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFixedWidth(198)
        scroll.setStyleSheet("QScrollArea{background:transparent;border:none}")
        pane=QFrame()
        pane.setStyleSheet("QFrame{background:transparent}")
        scroll.setWidget(pane)
        body.addWidget(scroll)
        side=QVBoxLayout(pane)
        side.setContentsMargins(0,0,0,0)
        side.addWidget(QLabel("BỘ SƯU TẬP"))
        self.filter=0
        self.filters=[button(side,t,lambda i=i:self.change("filter",i)) for i,t in enumerate(("Tất cả","Chưa xử lý","Đã xử lý","Video gốc"))]
        side.addWidget(QLabel("NỀN TẢNG"))
        self.source=""
        self.sources=[button(side,t,lambda s=t:self.change("source","" if s==self.source else s),"folder") for t in PLATFORMS]
        for btn in self.sources+self.filters:btn.setFixedWidth(178);btn.setFixedHeight(32)
        side.addStretch()
        center=row(body,True)
        self.back=button(center,"← Tất cả video",lambda:self.change("series",None))
        self.list=QListWidget()
        self.list.setSelectionMode(QAbstractItemView.MultiSelection)
        self.list.setResizeMode(QListWidget.Adjust)
        self.list.setSpacing(5)
        self.list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self.menu)
        self.requested=set()
        self.list.load_cover=self.load_cover
        self.list.setItemDelegate(CoverDelegate(self.list))
        center.addWidget(self.list,1)
        self.empty=button(center,"Khám phá video để tải",self.reset_or_discover)
        right=row(body,True)
        right.addWidget(QLabel("<b>Xem trước</b>"))
        self.image=QLabel()
        self.image.setFixedSize(300,200)
        self.image.setAlignment(Qt.AlignCenter)
        right.addWidget(self.image)
        self.info=QLabel()
        self.info.setFixedWidth(286)
        self.info.setTextFormat(Qt.PlainText)
        self.info.setWordWrap(True)
        right.addWidget(self.info)
        controls=row(right)
        button(controls,"Phát video",self.play,"play")
        button(controls,"Thư mục",self.folder,"open")
        self.expand=button(right,"Các tập trong bộ",self.enter)
        self.episodes=QListWidget()
        self.episodes.setFixedWidth(286)
        right.addWidget(self.episodes)
        foot=row(root)
        self.status=QLabel()
        foot.addWidget(self.status,1)
        self.cancel_mode=button(foot,"Bỏ chọn",lambda:self.set_mode(""))
        self.all_btn=button(foot,"Chọn tất cả",self.list.selectAll)
        self.range=QLineEdit(placeholderText="1-5")
        self.range.setMaximumWidth(74)
        foot.addWidget(self.range)
        self.interval=button(foot,"Chọn khoảng",self.select_range)
        self.mergebtn=button(foot,"Ghép tập",lambda:self.operation("merge"))
        self.mergebtn.setIcon(shelf_icon("merge"))
        if picker:
            self.mergebtn.hide()
            button(foot,"Chọn",self.accept,"add").setObjectName("primary")
        else:
            self.deletebtn=button(foot,"Xóa",lambda:self.operation("delete"),"delete")
            self.projectbtn=button(foot,"Tạo dự án",lambda:self.operation("project"),"add")
            self.projectbtn.setObjectName("primary")
        button(foot,"Đóng",self.reject)
        self.kind.currentIndexChanged.connect(self.reload)
        self.list.itemSelectionChanged.connect(self.track_selection)
        self.search.textChanged.connect(self.render)
        self.sort.currentIndexChanged.connect(self.render)
        self.list.itemSelectionChanged.connect(self.preview)
        self.list.currentItemChanged.connect(self.preview)
        self.list.itemDoubleClicked.connect(self.enter)
        self.episodes.itemDoubleClicked.connect(lambda item:self.open_path(item.data(ROLE)))
        self.reload()

    def reset_or_discover(self):
        if self.search.text() or self.source or self.filter or self.series:
            self.filter,self.source,self.series=0,"",None
            self.search.clear()
            self.render()
        elif self.picker:self.reject()
        else:self.discover()

    def background_scan(self):
        if self.busy or self.loading or not self.isVisible() or getattr(self,"polling",False):return
        kind=self.kind.currentIndex()
        self.polling=True
        def done(rows,error):
            self.polling=False
            if not error and not self.loading and not self.busy and self.isVisible() and kind==self.kind.currentIndex() and rows!=self.rows:
                self.rows=rows
                self.selection.intersection_update(x["path"] for x in rows)
                self.render()
        self.pool.start(Task(self.events,lambda:scan(self.root,kind),done),1)

    def track_selection(self):
        for i in range(self.list.count()):
            it=self.list.item(i)
            paths=[x["path"] for x in it.data(ROLE)]
            if it.isSelected():
                self.selection.update(paths)
                it.setData(Qt.UserRole+1,False)
            elif not it.data(Qt.UserRole+1):self.selection.difference_update(paths)

    def operation(self,mode):
        if self.busy:return
        needed=2 if mode=="merge" else 1
        if len(self.selection)<needed:
            if self.mode!=mode:self.set_mode(mode)
            return
        {"delete":self.remove,"merge":self.merge,"project":self.create}[mode]()

    def set_mode(self,mode):
        self.mode=mode
        self.range.clear()
        if mode!="project":self.clear_selection()
        self.preview()

    def clear_selection(self):
        self.selection.clear()
        self.list.clearSelection()
        self.preview()

    def menu(self,pos):
        item=self.list.itemAt(pos)
        if not item:return
        self.list.setCurrentItem(item,QItemSelectionModel.NoUpdate)
        if not item.isSelected():
            self.clear_selection()
            item.setSelected(True)
        menu=QMenu(self)
        for text,fn in [("Phát video",self.play),("Mở thư mục",self.folder),("Tạo dự án",self.create),
                        ("Ghép tập",self.merge),("Xóa…",self.remove)]:
            if self.picker and fn not in (self.play,self.folder):continue
            if fn==self.merge and len(self.chosen())<2:continue
            menu.addAction(text,lambda checked=False,f=fn:f())
        menu.exec(self.list.viewport().mapToGlobal(pos))
        menu.deleteLater()

    def change(self,key,value):
        if key in ("section","source","filter"):self.clear_selection()
        if key!="grid":
            self.series=None
        setattr(self,key,value)
        self.render()

    def reject(self):
        if not self.busy:
            self.generation+=1
            self.pool.clear()
            super().reject()

    def reload(self):
        self.mode=""
        self.clear_selection()
        self.filter,self.source=0,""
        self.media_tabs.button(self.kind.currentIndex()).setChecked(True)
        self.generation+=1
        gen=self.generation
        self.pool.clear()
        self.series=None
        self.rows=[]
        self.list.clear()
        kind=self.kind.currentIndex()
        self.loading=True
        self.polling=False
        self.summary.setText("Đang đọc kho…")
        def loaded(rows,error):
            if gen!=self.generation:
                return
            self.loading=False
            self.rows=rows or []
            target=getattr(self,"focus_export",None)
            if target:
                self.focus_export=None
                row=next((r for r in self.rows if r["path"]==target),None)
                if row:
                    self.section=row["section"]
                    self.filter=0
                    self.source=""
                    self.series=row["series"]
                    self.search.setText(target.name)
            self.render()
            if error:
                self.summary.setText(error[:85])
        self.pool.start(Task(self.events,lambda:scan(self.root,kind),loaded))

    def render(self):
        if self.loading or self.busy:
            return
        self.generation+=1
        gen=self.generation
        if not getattr(self,"polling",False):self.pool.clear()
        self.requested.clear()
        previous=self.current()
        blocked=QSignalBlocker(self.list)
        self.list.clear()
        self.list.setViewMode(QListWidget.IconMode if self.grid else QListWidget.ListMode)
        self.list.setMovement(QListWidget.Static)
        self.list.setIconSize(QSize(178,103) if self.grid else QSize(88,50))
        kind=self.kind.currentIndex()
        for i,b in enumerate(self.tabs):
            b.setVisible(not kind)
            b.setCheckable(True)
            b.setChecked(i==self.section)
        rows=[x for x in self.rows if kind or x["section"]==self.section]
        def match(x,i):
            return (True,not x["done"],x["done"],not x["section"])[i]
        for i,b in enumerate(self.filters):
            b.setCheckable(True)
            b.setChecked(i==self.filter)
            b.setText(b.text().split("  ")[0]+"  "+str(sum(match(x,i) for x in rows)))
        for b in self.sources:
            name=b.text().split("  ")[0]
            b.setCheckable(True)
            b.setVisible(not kind and (name in ("Hongguo","Huolong","Douyin","Video khác",self.source) or any(x["source"]==name for x in rows)))
            b.setChecked(name==self.source)
            b.setText(name+"  "+str(sum(x["source"]==name for x in rows)))
        query=self.search.text().strip().casefold()
        rows=[x for x in rows if match(x,self.filter) and (not self.source or x["source"]==self.source)
              and query in x["path"].name.casefold() and (not self.series or x["series"]==self.series)]
        index=self.sort.currentIndex()
        rows.sort(key=lambda x:x["ep"] if self.series else (-x["time"],x["time"],x["path"].name.lower(),-x["size"])[index])
        groups={}
        for x in rows:
            groups.setdefault(x["path"] if self.series or kind else x["series"],[]).append(x)
        self.summary.setText(f"{len(rows)} {LABELS[kind].lower()} · {sum(len(g)>1 for g in groups.values())} bộ · {sum(x['size'] for x in rows)/1048576:.1f} MB")
        self.empty.setText("Xóa bộ lọc" if query or self.source or self.filter or self.series else "Đóng" if self.picker else "Khám phá video để tải")
        self.empty.setVisible(not groups and not kind)
        current=0
        self.back.setVisible(bool(self.series))
        for key,g in groups.items():
            g.sort(key=lambda x:x["ep"])
            label=key.name+f" · {len(g)} tập" if len(g)>1 else key.stem
            item=QListWidgetItem(label)
            item.setToolTip(label)
            item.setData(ROLE,g)
            item.setSizeHint(QSize(184,286) if self.grid else QSize(355,70))
            self.list.addItem(item)
            if previous and any(x["path"]==previous[0]["path"] for x in g):current=self.list.count()-1
            count=sum(x["path"] in self.selection for x in g)
            if count==len(g):item.setSelected(True)
            elif count:item.setData(Qt.UserRole+1,True)
        if groups:
            self.list.setCurrentRow(current,QItemSelectionModel.NoUpdate)
        blocked.unblock()
        self.preview()

    def load_cover(self,index):
        row=index.row()
        if row in self.requested or self.kind.currentIndex() not in (0,2) or self.loading:return
        it=self.list.item(row)
        if not it or not it.data(ROLE):return
        self.requested.add(row)
        path=it.data(ROLE)[0]["path"]
        gen=self.generation
        def done(raw,error):
            if gen!=self.generation or not raw:return
            pm=QPixmap()
            if pm.loadFromData(raw):
                it.setIcon(QIcon(pm))
                if self.list.currentItem()==it:self.preview()
        self.pool.start(Task(self.events,lambda:self.poster(path),done))

    def poster(self,path):
        stat=path.stat()
        key=hashlib.sha256(f"{path}|{stat.st_mtime_ns}|{stat.st_size}".encode()).hexdigest()
        cache=self.root/"Cache"/"shelf-covers"/(key+".jpg")
        if cache.is_file() and 0<cache.stat().st_size<2000000:return cache.read_bytes()
        if path.suffix.lower()==".rnv":
            path=Path(json.loads(self.tool("rnv.py","expand",path))[0])
        data=subprocess.check_output([self.release/"HongguoBridge/ffmpeg.exe","-nostdin","-loglevel","error",
            "-threads","1","-i",path,"-frames:v","1","-vf","scale=560:320:force_original_aspect_ratio=decrease",
            "-f","image2pipe","-vcodec","mjpeg","pipe:1"],timeout=14,creationflags=subprocess.CREATE_NO_WINDOW)

        try:
            cache.parent.mkdir(parents=True,exist_ok=True)
            atomic(cache,data)
        except OSError:pass
        return data

    def current(self):
        item=self.list.currentItem()
        return item.data(ROLE) if item else []

    def chosen(self):
        visible=[x for i in range(self.list.count()) for x in self.list.item(i).data(ROLE) if x["path"] in self.selection]
        present={x["path"] for x in visible}
        return visible+[x for x in self.rows if x["path"] in self.selection and x["path"] not in present]

    def preview(self):
        g=self.current()
        self.image.clear()
        self.episodes.clear()
        self.info.setText("")
        self.expand.setVisible(len(g)>1)
        if g:
            self.image.setPixmap(self.list.currentItem().icon().pixmap(300,200))
            self.info.setText(self.list.currentItem().text()+f"\n{g[0]['source']} · {sum(x['size'] for x in g)/1048576:.1f} MB")
            for x in g if len(g)>1 else []:
                item=QListWidgetItem(f"Tập {x['ep']} · {x['size']/1048576:.1f} MB",self.episodes)
                item.setData(ROLE,x["path"])
        n=len(self.selection)
        many=self.picker or bool(self.mode)
        self.all_btn.setVisible(many)
        self.range.setVisible(many and not self.kind.currentIndex())
        self.interval.setVisible(many and not self.kind.currentIndex())
        self.cancel_mode.setText("Hủy" if self.mode else "Bỏ chọn")
        if not self.picker:
            for key,btn,label in (("merge",self.mergebtn,"Ghép tập"),("delete",self.deletebtn,"Xóa"),("project",self.projectbtn,"Tạo dự án")):
                btn.setVisible((not self.mode or self.mode==key) and (key!="merge" or self.kind.currentIndex()==0))
                btn.setText(f"{label} ({n})" if self.mode==key else label)
                btn.setEnabled(n>=(2 if key=="merge" else 1) if self.mode else bool(self.rows))
        hint={"merge":"Chọn ít nhất hai tập để ghép","delete":"Chọn tệp cần xóa","project":"Chọn tệp để tạo dự án"}
        self.status.setText(f"Đã chọn {n} tệp" if n else hint.get(self.mode,"Chưa chọn tệp"))

    def select_range(self):
        m=re.fullmatch(r"(\d+)\s*[-–]\s*(\d+)",self.range.text().strip())
        if not m or int(m[2])<int(m[1]):
            return self.status.setText("Nhập khoảng 1-5")
        self.clear_selection()
        if len(self.current())>1:self.enter()
        for i in range(self.list.count()):
            g=self.list.item(i).data(ROLE)
            self.selection.update(x["path"] for x in g if int(m[1])<=(x["ep"] or i+1)<=int(m[2]))
        self.render()

    def enter(self):
        if len(self.current())>1:
            self.change("series",self.current()[0]["series"])
        else:
            self.play()

    def discover(self):
        self.accept()
        self.parent().dispatch("Tải video")

    def open_path(self,path):
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
            self.status.setText("Không mở được tệp.")

    def open_virtual(self):
        path=QFileDialog.getOpenFileName(self,"Mở video ghép ảo",str(home(self.root)),"Video ghép ảo (*.rnv)")[0]
        if path:self.play(Path(path))

    def play(self,path=None):
        if path or self.current():
            p=path or self.current()[0]["path"]
            if p.suffix.lower()==".rnv":
                project=self.release.parents[1]
                proc=QProcess(self.parent())
                self.players.append(proc)
                def finished(*_):
                    if proc not in self.players:return
                    self.players.remove(proc)
                    if proc.exitCode() and self.isVisible():self.status.setText("Không thể phát video ghép ảo.")
                    proc.deleteLater()
                proc.finished.connect(finished)
                proc.errorOccurred.connect(finished)
                proc.start(str(python_for(project)),["-B","-X","utf8",str(project/"editor/rnv.py"),"play",str(p)])
            else:
                self.open_path(p)

    def folder(self):
        if self.current():
            self.open_path(self.current()[0]["path"].parent)

    def tool(self,name,*args,files=None):
        project=self.release.parents[1]
        proc=subprocess.run([python_for(project),"-B","-X","utf8",project/"editor"/name,*args],
            input=json.dumps(list(map(str,files))) if files else "",capture_output=True,encoding="utf8",
            creationflags=subprocess.CREATE_NO_WINDOW)
        if proc.returncode:
            raise ValueError(proc.stderr[-350:] or "Không xử lý được video.")
        return proc.stdout

    def work(self,fn):
        self.busy=True
        self.setEnabled(False)
        self.status.setText("Đang xử lý…")
        def done(project,error):
            self.busy=False
            self.setEnabled(True)
            if error:
                QMessageBox.warning(self,"Kho",error)
            elif isinstance(project,Path):
                self.accept()
                self.parent().dispatch("open "+base64.b64encode(str(project).encode()).decode())
            else:
                self.reload()
                if isinstance(project,str) and project.startswith("Đã tạo"):
                    self.notice=QMessageBox(QMessageBox.Information,"Ghép video",project,QMessageBox.Ok,self)
                    self.notice.setWindowModality(Qt.NonModal)
                    self.notice.show()
        self.pool.start(Task(self.events,fn,done),1)

    def pick(self):
        paths,_=QFileDialog.getOpenFileNames(self,"Dự án từ tệp…","","Video ("+" ".join("*."+x for x in TYPES[0].split())+")")
        if paths:
            self.create(list(map(Path,paths)))

    def create(self,paths=None):
        files=paths or [x["path"] for x in self.chosen() or self.current()]
        if not files:
            return
        if all(Path(f).suffix.lower() in {".mp4",".mov",".mkv",".avi",".webm",".m4v",".ts",".rnv"} for f in files):
            dlg=QDialog(self)
            dlg.setWindowTitle("Tạo dự án từ Kho")
            layout=QVBoxLayout(dlg)
            layout.addWidget(QLabel(f"Đã chọn {len(files)} video · Chọn trình biên tập"))
            for label,code in (("Fast Edit",2),("Edit Video",1),("Hủy",0)):
                b=QPushButton(label)
                b.clicked.connect(lambda checked=False,n=code:dlg.done(n))
                layout.addWidget(b)
            mode=dlg.exec()
            if not mode:return
            if mode==2:
                host=self.parent()
                if getattr(getattr(host,"fast_edit",None),"busy",False):
                    return QMessageBox.warning(self,"Fast Edit","Đang xử lý dự án khác.")
                self.accept()
                host.dispatch("Fast Edit")
                host.fast_edit.create_from_library([str(f) for f in files])
                return
        def project():
            dest=self.root/"Projects"/(uuid4().hex+".rncclone")
            dest.parent.mkdir(exist_ok=True)
            sources=[]
            for p in files:
                sources.extend(json.loads(self.tool("rnv.py","expand",p)) if p.suffix==".rnv" else [p])
            self.tool("shelf_project.py",dest,files=sources)
            return dest
        self.work(project)

    def add(self):
        kind=self.kind.currentIndex()
        paths,_=QFileDialog.getOpenFileNames(self,"Thêm vào kho","",LABELS[kind]+" ("+" ".join("*."+x for x in TYPES[kind].split())+")")
        if paths:
            key="shelf-references-"+str(kind)
            atomic(self.root/(key+".txt"),"\n".join(dict.fromkeys(paths+pref(self.root,key).splitlines())).encode())
            self.reload()

    def merge(self):
        files=[x["path"] for x in self.chosen()]
        if len(files)<2:
            return
        if any(p.suffix.lower()==".rnv" for p in files):
            return QMessageBox.warning(self,"Chọn tập gốc","Hãy chọn các tập video gốc để ghép.")
        dialog=MergeDialog(self,files)
        if not dialog.exec():
            dialog.deleteLater()
            return
        files,dest,virtual=dialog.files,dialog.target,dialog.virtual
        dialog.deleteLater()
        def remember():
            save_merges(self.root,merge_rows(self.root)+[list(map(str,[dest,*files]))])
        if not virtual:
            from video_merge import MergeProgress
            progress=MergeProgress(self,files,dest)
            self.busy=True
            def done():
                self.busy=False
                if progress.job.success:
                    try:
                        remember()
                    except OSError as exc:
                        progress.detail.setText(f"Đã ghép nhưng chưa lưu được lịch sử Kho. {exc}")
                    self.reload()
            progress.job.finished.connect(done,Qt.QueuedConnection)
            progress.open()
            progress.job.start()
            return
        def build():
            if dest.exists():
                raise ValueError("Tên tệp ghép đã tồn tại.")
            with tempfile.TemporaryDirectory(dir=dest.parent) as stage:
                out=Path(stage)/dest.name
                self.tool("rnv.py","create",out,files=files)
                out.rename(dest)
            try:remember()
            except (OSError,ValueError) as exc:return f"Đã tạo {dest.name} nhưng chưa lưu được lịch sử. {exc}"
            return f"Đã tạo video ghép ảo · {dest.name}"
        self.work(build)

    def remove(self):
        rows=self.chosen()
        if not rows:
            return
        if QMessageBox.question(self,"Xóa tệp",f"Chuyển {len(rows)} tệp vào Thùng rác?\n"+ "\n".join(x["path"].name for x in rows[:5]),
                                QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:
            return
        try:
            with lease(self.root,False):
                jobs={key:job_rows(self.root,key) for key in (JOBS,DIRECT)}
                active={Path(j["Path"]) for entries in jobs.values() for j in entries if j["Status"]==BUSY}
                fast=getattr(self.parent(),"fast_edit",None)
                if getattr(fast,"busy",False):active.update(Path(r["source"]) for r in fast.records)
                if active.intersection(x["path"] for x in rows):
                    raise ValueError("Tệp đang tải hoặc được xử lý.")
                removed=set()
                try:
                    for x in rows:
                        p=x["path"]
                        if not p.is_file() or p.stat().st_mtime_ns!=x["time"] or not QFile(str(p)).moveToTrash():
                            raise ValueError("Không thể chuyển vào Thùng rác\n"+str(p))
                        removed.add(p)
                finally:
                    if removed:prune(self.root,removed,jobs)
        except (ValueError,OSError,KeyError) as exc:QMessageBox.warning(self,"Kho",str(exc))
        self.reload()


def pick_media(parent,release,kind=0):
    dlg=Library(parent,release,kind,picker=True)
    try:
        if dlg.exec()==QDialog.Accepted:
            return [str(x["path"]) for x in dlg.chosen() or dlg.current()]
        return []
    finally:
        dlg.deleteLater()
