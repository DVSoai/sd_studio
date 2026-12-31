"""Kho selection dialog. Keep the full library's management actions out of import flows."""
import json
import subprocess
from pathlib import Path
from PySide6.QtCore import QRect,QEvent,Qt, QSize, QTimer, QSignalBlocker, QThreadPool, QObject, Signal, QRunnable
from PySide6.QtGui import QColor,QPainter,QPixmap, QImageReader
from PySide6.QtWidgets import (QDialog, QLabel, QPushButton, QToolButton, QLineEdit, QWidget,
    QTabWidget, QVBoxLayout, QHBoxLayout, QTreeWidget, QTreeWidgetItem, QFrame, QSplitter,
    QComboBox, QButtonGroup, QHeaderView, QFileDialog, QPlainTextEdit, QStyle,QStyledItemDelegate)
from video_library import Library, LABELS, TYPES, scan, state_folder, pref, atomic, action_icon
from video_merge import amount as format_size, clock

def amount(size):
    return f"{size} B" if size<1024 else format_size(size)
from picker_catalog import groups, category, match, CATEGORIES

STYLE="""
QDialog {background:#0e131d;color:#e2e8f0}
QLabel {background:transparent;color:#e2e8f0;font-size:13px;border:none}
QLabel#heading {font-size:22px;font-weight:700}
QLabel#title {font-size:15px;font-weight:700;color:#dde3ee}
QLabel#muted {color:#94a3b8}
QLabel#badge {color:#74d9b6;border:1px solid #438d76;border-radius:5px;padding:3px 6px}
QFrame#panel {background:#151d2c;border:1px solid #3a4658;border-radius:10px}
QFrame#footer,QFrame#browser {background:#121926;border:1px solid #222e42;border-radius:12px}
QPushButton {color:#e2e8f0;background:#202c40;border:1px solid #3a506e;border-radius:8px;padding:7px 13px;font-weight:600}
QPushButton:hover,QToolButton:hover {background:#2a3955;border-color:#818cf8}
QPushButton:disabled {color:#76849b;background:#182134;border-color:#29364d}
QPushButton#primary:enabled {background:#5959ed;color:white;border-color:#9295ff}
QPushButton#filter {padding:5px 9px;font-size:12px;border-radius:7px}
QPushButton#filter:checked {background:#2b3850;border-color:#99add9}
QToolButton {color:#e2e8f0;background:#161e2c;border:1px solid #2a384f;border-radius:14px;padding:12px;font-size:15px;font-weight:700}
QTabWidget::pane {border:0}
QTabBar::tab {min-height:18px;background:transparent;color:#94a3b8;border:1px solid transparent;border-radius:8px;margin-right:6px;padding:7px 17px;font-weight:700}
QTabBar::tab:hover {background:#1b2436}
QTabBar::tab:selected {background:#6366f1;color:white;border-color:#9093ef}
QLineEdit,QPlainTextEdit {background:#0b1019;color:#f1f5f9;border:1px solid #263449;border-radius:9px;padding:7px 12px;font-size:13px}
QLineEdit:focus {border-color:#818cf8}
QTreeWidget {border:none;background:transparent;outline:0;color:#e1e9f8;font-size:13px;alternate-background-color:#131b2a}
QTreeWidget::item {border-bottom:1px solid #303a49;min-height:36px;padding:2px}
QTreeWidget::item:hover {background:#25344b}
QTreeWidget::item:selected {background:#2b3850;border:1px solid #8499ca;border-radius:7px}
QHeaderView::section {background:#1e293d;color:#bbcce6;border:0;padding:8px;font-weight:600}
QScrollBar:vertical {background:transparent;width:7px}
QScrollBar::handle:vertical {background:#394a65;border-radius:3px;min-height:30px}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {background:transparent;border:none}
QSplitter::handle {background:transparent}
"""
ROLE=Qt.UserRole

def button(layout,text,fn,icon="",name=""):
    b=QPushButton(text)
    b.setAutoDefault(False)
    b.setMinimumHeight(34 if name=="filter" else 36)
    b.setObjectName(name)
    if icon:b.setIcon(action_icon(icon))
    b.setCursor(Qt.PointingHandCursor)
    b.clicked.connect(lambda:fn())
    layout.addWidget(b)
    return b

def line(layout):
    h=QHBoxLayout()
    h.setSpacing(8)
    layout.addLayout(h)
    return h

def label(layout,text="",name=""):
    w=QLabel(text)
    w.setTextFormat(Qt.PlainText)
    w.setObjectName(name)
    layout.addWidget(w)
    return w

def choose_source(parent,subtitle=False):
    d=QDialog(parent)
    d.setWindowTitle("Nhập phụ đề SRT" if subtitle else "Nhập phương tiện")
    d.setStyleSheet(STYLE)
    d.setFixedWidth(454)
    l=QVBoxLayout(d)
    l.setContentsMargins(20,18,20,16)
    l.setSpacing(12)
    label(l,d.windowTitle(),"heading")
    label(l,"Chọn tệp SRT từ ổ đĩa hoặc kho phụ đề." if subtitle else "Chọn nguồn video, âm thanh hoặc ảnh.","muted")
    h=line(l)
    for result,title,icon in [(2,"Từ ổ đĩa","open"),(3,"Từ kho","library")]:
        b=QToolButton()
        b.setText(title)
        b.setIcon(action_icon(icon))
        b.setIconSize(QSize(34,34))
        b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        b.setMinimumSize(198,92)
        b.clicked.connect(lambda checked=False,r=result:d.done(r))
        h.addWidget(b)
    h=line(l)
    h.addStretch()
    button(h,"Hủy",d.reject)
    result=d.exec()
    d.deleteLater()
    return {2:"disk",3:"library"}.get(result)

class _Result(QObject):
    done=Signal(object,object)

class _Read(QRunnable):
    def __init__(self,fn):
        super().__init__()
        self.fn=fn
        self.result=_Result()

    def run(self):
        try:value,error=self.fn(),""
        except Exception as exc:value,error=None,str(exc)
        self.result.done.emit(value,error)

class _Receiver(QObject):
    def __init__(self,owner,fn,done):
        super().__init__(owner)
        self.done=done
        work=_Read(fn)
        work.result.done.connect(self.receive,Qt.QueuedConnection)
        QThreadPool.globalInstance().start(work)

    def receive(self,value,error):
        self.done(value,error)
        self.deleteLater()

def series_options(layout,initial,changed):
    box=QComboBox()
    layout.addWidget(box)
    box.addItem("Tất cả bộ","")
    if initial:
        box.addItem(Path(initial).name,initial)
        box.setCurrentIndex(1)
    def loaded(rows,error):
        seen={"",initial}
        for g in groups(rows or [],"all",""):
            key=str(g["key"])
            if g["loose"] or key in seen:continue
            box.addItem(g["title"]+" · "+g["rows"][0]["source"],key)
            seen.add(key)
        box.setToolTip(error)
    _Receiver(box,lambda:scan(state_folder(),0),loaded)
    box.activated.connect(lambda:changed(box.currentData()))
    return box

def probe(release,row):
    path=row["path"]
    if path.suffix.lower()==".rnv":
        import rnv
        path=Path(rnv.expand(path)[0])
    tool=release/"HongguoBridge"
    extra=dict(timeout=5,creationflags=subprocess.CREATE_NO_WINDOW,stderr=subprocess.DEVNULL)
    seconds=row.get("duration")
    if not seconds:
        try:
            data=subprocess.check_output([tool/"ffprobe.exe","-v","error","-show_entries","format=duration","-of","json",path],**extra)
            seconds=float(json.loads(data)["format"]["duration"])
        except (OSError,ValueError,KeyError,subprocess.SubprocessError):pass
    return seconds

def remember(kind,paths):
    root=state_folder()
    key="shelf-references-"+str(kind)
    root.mkdir(parents=True,exist_ok=True)
    atomic(root/(key+".txt"),"\n".join(dict.fromkeys([*map(str,paths),*pref(root,key).splitlines()])).encode())


class VideoRows(QStyledItemDelegate):
    def __init__(self,tree,series=False):
        super().__init__(tree)
        self.series=series
        self.art={}
        self.fallback=action_icon("sidebar/outline/folder-video" if series else "film").pixmap(24,24)

    def sizeHint(self,opt,index):
        return QSize(230,88 if self.series else 68 if index.data(ROLE) else 32)

    def paint(self,p,opt,index):
        row=index.data(ROLE)
        rect=opt.rect
        p.save()
        try:
            p.setClipRect(rect)
            p.setRenderHint(QPainter.Antialiasing)
            selected=opt.state & QStyle.State_Selected
            if selected or opt.state & QStyle.State_MouseOver:
                p.setBrush(QColor("#202b49" if selected else "#1c273a"))
                p.setPen(QColor("#8499ca" if selected else "#384960"))
                p.drawRoundedRect(rect.adjusted(1,1,-1,-1),7,7)
            font=opt.font
            x,y=rect.x(),rect.y()
            def draw(text,left,top,size,bold=False,color="#e1e9f8"):
                font.setPixelSize(size)
                font.setBold(bold)
                p.setFont(font)
                p.setPen(QColor(color))
                p.drawText(x+left,y+top,p.fontMetrics().elidedText(text,Qt.ElideRight,max(0,rect.width()-left-6)))
            if not row:
                draw(index.data(),3,22,13,True)
                return
            if self.series:
                tile=QRect(x+12,y+8,44,68)
                title=row["title"]
                caption="Video lẻ" if row["loose"] else f'{len(row["originals"])} tập gốc'
                mark=f'{len(row["merged"])} video ghép' if row["merged"] else "Chưa ghép"
                path=row.get("cover")
            else:
                tile=QRect(x+34,y+11,56,46)
                title=row["path"].stem
                caption=row["path"].suffix[1:].upper()+" · "+amount(row["size"])
                path=None
                checked=index.data(Qt.CheckStateRole)==Qt.Checked.value
                p.setPen(QColor("#9aabc7"))
                p.setBrush(QColor("#6366f1" if checked else "#141e2c"))
                p.drawRoundedRect(QRect(x+5,y+26,14,14),3,3)
                if checked:
                    p.setPen(Qt.white)
                    p.drawLine(x+8,y+33,x+11,y+36)
                    p.drawLine(x+11,y+36,x+17,y+29)
            p.fillRect(tile,QColor("#242d3b"))
            if path and path not in self.art:
                reader=QImageReader(path)
                reader.setScaledSize(tile.size())
                if len(self.art)>256:self.art.clear()
                self.art[path]=QPixmap.fromImage(reader.read())
            pix=self.art.get(path)
            if pix and not pix.isNull():p.drawPixmap(tile,pix)
            else:p.drawPixmap(tile.center().x()-12,tile.center().y()-12,self.fallback)
            left=tile.right()-x+10
            draw(title,left,23 if self.series else 26,13,True)
            draw(caption,left,58 if self.series else 50,12,False,"#aebbd0")
            if self.series:
                color="#74d9b6" if row["merged"] else "#aebbd0"
                p.setPen(QColor(color))
                p.setBrush(Qt.NoBrush)
                p.drawRoundedRect(QRect(x+left,y+64,p.fontMetrics().horizontalAdvance(mark)+12,19),4,4)
                draw(mark,left+6,78,11,False,color)
            p.setPen(QColor("#303a49"))
            p.drawLine(rect.bottomLeft(),rect.bottomRight())
        finally:p.restore()

    def editorEvent(self,event,model,option,index):
        if not self.series and index.data(ROLE) and event.type() in (QEvent.MouseButtonPress,QEvent.MouseButtonRelease):
            if event.button()==Qt.LeftButton and 0<=event.position().x()-option.rect.x()<30:
                if event.type()==QEvent.MouseButtonRelease:
                    model.setData(index,Qt.Unchecked if index.data(Qt.CheckStateRole)==Qt.Checked.value else Qt.Checked,Qt.CheckStateRole)
                return True
            return False
        return super().editorEvent(event,model,option,index)

class MediaPicker(QDialog):
    def __init__(self,parent,release,kind=0,*,auto=False,selected=(),single=False):
        super().__init__(parent)
        self.root=state_folder()
        self.release=Path(release)
        self.kinds=tuple(kind) if isinstance(kind,(list,tuple)) else (kind,)
        self.auto=auto
        self.single=single or self.kinds==(2,)
        self.checked={Path(p):self.kinds[0] for p in selected}
        self.paths=[]
        self.records={}
        self.loading=set()
        self.errors={}
        self.mode="all"
        self.current=None
        self.group=None
        self.stamp=0
        self.search={}
        self.views={}
        self.subheads={}
        self.setStyleSheet(STYLE)
        self.setWindowModality(Qt.ApplicationModal)
        title={(3,):"Chọn phụ đề từ kho",(2,):"Chọn ảnh từ Kho"}.get(self.kinds,"Chọn phương tiện từ kho")
        if auto:title="Chọn nguồn từ Kho "+LABELS[self.kinds[0]].lower()
        self.setWindowTitle(title)
        area=self.screen().availableGeometry()
        self.resize(min(1280 if 0 in self.kinds or auto else 1000,area.width()-32),
                    min(780 if auto else 820 if 0 in self.kinds else 630,area.height()-48))
        master=QVBoxLayout(self)
        master.setContentsMargins(22,18,22,16)
        master.setSpacing(12)
        top=line(master)
        label(top,title,"heading")
        top.addStretch()
        self.refresh=button(top,"Làm mới",self.reload,"refresh")
        self.tabs=QTabWidget()
        self.tabs.tabBar().setDrawBase(False)
        self.tabs.tabBar().setIconSize(QSize(16,16))
        self.tabs.tabBar().setVisible(len(self.kinds)>1)
        master.addWidget(self.tabs,1)
        for k in self.kinds:
            page=QWidget()
            self.tabs.addTab(page,action_icon(("toolbar-video-library","audio","image","captions")[k]),"Kho "+LABELS[k].lower())
            layout=QVBoxLayout(page)
            layout.setContentsMargins(0,14 if len(self.kinds)>1 else 0,0,0)
            layout.setSpacing(10)
            h=line(layout)
            search=self.search[k]=QLineEdit()
            search.setClearButtonEnabled(True)
            search.setMinimumHeight(36)
            search.setPlaceholderText("Tìm bộ phim, video lẻ hoặc video đã ghép…" if k==0 else "Tìm trong Kho "+LABELS[k].lower()+"…")
            search.addAction(action_icon("search"),QLineEdit.LeadingPosition)
            search.textChanged.connect(self.render)
            h.addWidget(search,1)
            if k==0:
                self.filters=QButtonGroup(self)
                options=dict(all="Tất cả",loose="Video lẻ",merged="Có video ghép",unmerged="Chưa ghép")
                if auto:options={"all":"Tất cả",**{a:b for a,b in CATEGORIES.items() if a!="all"}}
                for key,text in options.items():
                    b=button(h,text,lambda x=key:self.filter(x),name="filter")
                    b.setCheckable(True)
                    self.filters.addButton(b)
                    b.setChecked(key=="all")
            splitter=QSplitter()
            splitter.setHandleWidth(10)
            layout.addWidget(splitter,1)
            def panel(width):
                w=QFrame()
                w.setObjectName("panel" if k==0 else "browser")
                w.setMinimumWidth(width)
                splitter.addWidget(w)
                box=QVBoxLayout(w)
                box.setContentsMargins(10,10,10,10)
                box.setSpacing(8)
                return box
            def tree(l):
                t=QTreeWidget()
                t.setRootIsDecorated(False)
                t.setHeaderHidden(True)
                t.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
                t.setTextElideMode(Qt.ElideMiddle)
                t.setIconSize(QSize(44,42))
                l.addWidget(t,1)
                return t
            if k==0:
                left=panel(210)
                self.series_title=label(left,"BỘ PHIM","title")
                self.series=tree(left)
                self.series.setItemDelegate(VideoRows(self.series,True))
                self.series.currentItemChanged.connect(self.show_group)
                mid=panel(255)
                self.title=label(mid,"Chọn bộ phim","title")
                self.summary=label(mid,"","muted")
                select=line(mid)
                select.addStretch()
                self.bulk=button(select,"Chọn tập gốc",self.toggle,"check")
                self.title.setMinimumWidth(0)
                self.title.setWordWrap(True)
                self.summary.setWordWrap(True)
            else:
                mid=panel(340)
            t=tree(mid)
            if not k:t.setItemDelegate(VideoRows(t))
            if k:
                t.setHeaderHidden(False)
                t.setHeaderLabels(["Tên tệp","Thư mục","Dung lượng"])
                t.header().setSectionResizeMode(0,QHeaderView.Stretch)
                t.header().setSectionResizeMode(1,QHeaderView.Stretch)
                t.header().setSectionResizeMode(2,QHeaderView.ResizeToContents)
                t.setAlternatingRowColors(True)
            t.itemChanged.connect(self.changed)
            t.currentItemChanged.connect(self.preview)
            t.itemDoubleClicked.connect(self.double)
            empty=label(mid,"","muted")
            empty.setAlignment(Qt.AlignCenter)
            empty.setWordWrap(True)
            preview=panel(225)
            label(preview,"Xem trước","muted")
            cover=label(preview)
            cover.setAlignment(Qt.AlignCenter)
            cover.setMinimumHeight(90)
            cover.setMinimumWidth(0)
            cover.setStyleSheet("background:#101520;border-radius:7px")
            name=label(preview,"","title")
            name.setWordWrap(True)
            self.subheads[k]=label(preview,"","muted")
            self.subheads[k].setWordWrap(True)
            badge=label(preview,"","badge")
            preview.setAlignment(badge,Qt.AlignLeft)
            details=label(preview,"","muted")
            details.setWordWrap(True)
            text=QPlainTextEdit()
            text.setReadOnly(True)
            preview.addWidget(text,1)
            text.hide()
            if k==3:preview.setStretch(6,5)
            else:
                preview.setStretch(1,5)
                for n in (0,2,3,4):preview.setStretch(n,1)
            play=button(preview,"Chỉnh sửa ảnh" if k==2 else "Phát xem trước",self.play,"editor-filters" if k==2 else "play")
            play.setVisible(k!=3)
            note=label(preview,"Giữ các tập gốc để phát video ghép ảo.","muted")
            note.setWordWrap(True)
            note.hide()
            splitter.setSizes([340,420,300] if not k else [650,320])
            self.views[k]=(t,empty,badge,cover,name,details,text,play,note)
        footer=QFrame()
        footer.setObjectName("footer")
        master.addWidget(footer)
        foot=QHBoxLayout(footer)
        self.status=label(foot)
        foot.addStretch()
        self.add=button(foot,"Thêm vào kho",self.add_files,"add")
        self.folder=button(foot,"Mở thư mục",self.open_folder,"open")
        button(foot,"Hủy",self.reject)
        self.confirm=button(foot,"Nhập vào dự án",self.accept,"import","primary")
        self.tabs.currentChanged.connect(self.switch)
        self.switch()

    @property
    def kind(self):
        return self.kinds[self.tabs.currentIndex()]

    def switch(self):
        self.add.setVisible(self.kind!=0)
        if self.kind not in self.records:self.reload()
        else:self.render()

    def reload(self):
        kind=self.kind
        if kind in self.loading:return
        self.loading.add(kind)
        self.errors.pop(kind,None)
        self.records[kind]=[]
        self.render()
        def loaded(rows,error):
            self.loading.discard(kind)
            if kind==3 and rows:rows=[r for r in rows if r['path'].suffix.lower()=='.srt']
            self.records[kind]=rows or []
            if error:self.errors[kind]=error
            else:
                live={r["path"] for r in rows}
                self.checked={p:k for p,k in self.checked.items() if k!=kind or p in live}
            if kind==self.kind:self.render()
            else:self.footer()
        root=self.root
        _Receiver(self,lambda:scan(root,kind),loaded)

    def filter(self,mode):
        self.mode=mode
        self.render()

    def render(self):
        k=self.kind
        query=self.search[k].text()
        rows=self.records.get(k,[])
        if k:
            self.show_files([r for r in sorted(rows,key=lambda r:-r["time"]) if match(r,query)])
        else:
            key=self.group["key"] if self.group else None
            with QSignalBlocker(self.series):
                self.series.clear()
                chosen=None
                for g in groups(rows,self.mode,query,self.auto):
                    g["cover"]=next((r["cover"] for r in g["rows"] if r.get("cover")),None)
                    item=QTreeWidgetItem(self.series)
                    item.setData(0,ROLE,g)
                    count="Video lẻ" if g["loose"] else f'{len(g["originals"])} tập gốc · {len(g["merged"])} video ghép'
                    item.setText(0,g["title"]+"\n"+count+"\n"+g["rows"][0]["source"])
                    item.setToolTip(0,g["title"])
                    item.setIcon(0,action_icon("film" if g["loose"] else "sidebar/outline/folder-video"))
                    item.setSizeHint(0,QSize(230,88))
                    if key==g["key"]:chosen=item
                self.series.setCurrentItem(chosen or self.series.topLevelItem(0))
            title=CATEGORIES[self.mode].upper() if self.auto else "VIDEO LẺ" if self.mode=="loose" else "BỘ PHIM / VIDEO"
            self.series_title.setText(f"{title} · {self.series.topLevelItemCount()}")
            self.show_group()

    def show_group(self):
        item=self.series.currentItem()
        g=self.group=item.data(0,ROLE) if item else None
        self.title.setText(g["title"] if g else "Chọn bộ phim")
        self.summary.setText("" if not g else "Video lẻ trong Kho" if g["loose"] else
                             f'{len(g["originals"])} tập gốc · {len(g["merged"])} video ghép')
        self.show_files(g["shown"] if g else [])

    def show_files(self,rows):
        k=self.kind
        tree,empty,*_=self.views[k]
        previous=self.current and self.current["path"]
        with QSignalBlocker(tree):
            tree.clear()
            chosen=first=None
            last=""
            for r in rows:
                p=r["path"]
                if not k:
                    tag=CATEGORIES[category(r)] if self.auto else "Video đã ghép" if r["section"]==1 else "Video lẻ" if self.group["loose"] else "Tập gốc"
                    if tag!=last:
                        count=sum(category(x)==category(r) if self.auto else (x["section"]==1)==(r["section"]==1) for x in rows)
                        head=QTreeWidgetItem(tree,[f"{tag.upper()} · {count}"])
                        head.setFlags(Qt.ItemIsEnabled)
                        head.setForeground(0,Qt.lightGray)
                        last=tag
                item=QTreeWidgetItem(tree,[p.name,p.parent.name,amount(r["size"])] if k else
                                     [p.stem+"\n"+p.suffix[1:].upper()+" · "+amount(r["size"])])
                item.setData(0,ROLE,r)
                item.setToolTip(0,str(p))
                item.setCheckState(0,Qt.Checked if p in self.checked else Qt.Unchecked)
                if not k:item.setSizeHint(0,QSize(230,68))
                if first is None:first=item
                if previous==p:chosen=item
            tree.setCurrentItem(chosen or first)
        empty.setVisible(not rows)
        tree.setVisible(bool(rows))
        empty.setText("Đang đọc kho…" if k in self.loading else "Không đọc được kho. Bấm Làm mới để thử lại." if k in self.errors
                      else "Không tìm thấy tệp phù hợp." if self.records.get(k) else "Kho này chưa có tệp.")
        self.preview()

    def targets(self):
        if not self.group:return []
        return self.group["shown" if self.auto else "originals"]

    def toggle(self):
        rows=self.targets()
        select=not all(r["path"] in self.checked for r in rows)
        for r in rows:
            if select:self.checked[r["path"]]=0
            else:self.checked.pop(r["path"],None)
        self.show_group()

    def changed(self,item):
        row=item.data(0,ROLE)
        if not row:return
        tree=self.views[self.kind][0]
        path=row["path"]
        if item.checkState(0)==Qt.Checked:
            if self.single:
                self.checked.clear()
                with QSignalBlocker(tree):
                    for i in range(tree.topLevelItemCount()):
                        other=tree.topLevelItem(i)
                        if other is not item and other.data(0,ROLE):other.setCheckState(0,Qt.Unchecked)
            self.checked[path]=self.kind
            tree.setCurrentItem(item)
        else:self.checked.pop(path,None)
        self.footer()

    def double(self,item):
        if item.data(0,ROLE):
            item.setCheckState(0,Qt.Checked)
            if self.single:self.accept()

    def footer(self):
        k=self.kind
        self.refresh.setEnabled(k not in self.loading)
        self.add.setEnabled(k not in self.loading)
        self.folder.setEnabled(bool(self.current))
        self.confirm.setEnabled(bool(self.checked or (self.current and k==2)) and not self.loading)
        self.confirm.setText("Sử dụng nguồn đã chọn" if self.auto else "Chọn ảnh này" if self.kinds==(2,) else "Nhập vào dự án")
        msg=f"Đã chọn {len(self.checked)} tệp"
        durations=[r.get("duration") for t,rows in self.records.items() for r in rows if self.checked.get(r["path"])==t]
        if durations and all(durations) and len(durations)==len(self.checked):msg+=" · "+clock(sum(durations))
        self.status.setText(msg)
        self.status.setToolTip(self.errors.get(k,""))
        if k==0:
            rows=self.targets()
            all_checked=rows and all(r["path"] in self.checked for r in rows)
            self.bulk.setEnabled(bool(rows) and not self.single)
            self.bulk.setVisible(not self.single)
            self.bulk.setText(("Bỏ chọn " if all_checked else "Chọn ")+("các tệp hiển thị" if self.auto else
                              "video lẻ" if self.group and self.group["loose"] else "tập gốc"))

    def preview(self):
        k=self.kind
        tree,_,badge,cover,name,details,text,play,note=self.views[k]
        item=tree.currentItem()
        r=self.current=item.data(0,ROLE) if item else None
        self.stamp+=1
        stamp=self.stamp
        self.footer()
        self.subheads[k].setText("")
        for w in (badge,cover,name,details,play):w.setVisible(bool(r))
        note.hide()
        text.hide()
        cover.clear()
        if not r:return
        p=r["path"]
        name.setText(p.stem)
        self.subheads[k].setText(self.group["title"] if not k else p.parent.name)
        name.setToolTip(str(p))
        virtual=p.suffix.lower()==".rnv"
        badge.setText(LABELS[k] if k else "Video ghép ảo" if virtual else "Video đã ghép" if r["section"]==1
                      else "Video lẻ" if self.group["loose"] else "Tập gốc")
        note.setVisible(virtual)
        play.setVisible(k!=3)
        cover.setVisible(k!=3)
        def describe(duration):
            summary=[]
            if k<2:summary.append("Thời lượng: "+duration)
            if r.get("source_count"):summary.append(f'Số tập: {r["source_count"]} tập')
            summary.extend(["Định dạng: "+p.suffix.lower(),"Dung lượng: "+amount(r["size"])])
            details.setText("\n".join(summary))
        describe("Đang đọc…")
        if k==3:
            text.show()
            try:
                with p.open("rb") as file:text.setPlainText(file.read(65536).decode("utf-8-sig","replace"))
            except OSError as exc:text.setPlainText(str(exc))
            return
        if k==2:
            reader=QImageReader(str(p))
            reader.setAutoTransform(True)
            reader.setScaledSize(reader.size().scaled(280,240,Qt.KeepAspectRatio))
            cover.setPixmap(QPixmap.fromImage(reader.read()))
            return
        if k==1:cover.setPixmap(action_icon("audio").pixmap(60,60))
        release=self.release
        def load():
            length=probe(release,r)
            data=None
            if not k:
                try:data=Library.poster(self,p)
                except (OSError,ValueError,subprocess.SubprocessError):pass
            return length,data
        def finished(result,error):
            if stamp!=self.stamp:return
            length,data=result or (None,None)
            if length:
                r["duration"]=length
                for row in self.records[k]:
                    if row["path"]==p:
                        row["duration"]=length
                        break
            describe(clock(length) if length else "Chưa có thông tin")
            if data:
                pix=QPixmap()
                pix.loadFromData(data)
                cover.setPixmap(pix.scaled(max(175,cover.width()-10),155,Qt.KeepAspectRatio,Qt.SmoothTransformation))
            self.footer()
        QTimer.singleShot(160,self,lambda:_Receiver(self,load,finished) if self.stamp==stamp else None)

    def tool(self,name,task,path):
        import rnv
        return json.dumps(list(map(str,rnv.expand(path))))
    open_path=Library.open_path

    def play(self):
        if not self.current:return
        p=self.current["path"]
        if self.kind==2:
            from picture_editor import edit_image
            if dest:=edit_image(self,p):
                self.reload()
                self.status.setText("Đã lưu "+dest.name)
        elif self.kind==0:
            from rnv_player import play_video
            play_video(self,p)
        else:self.open_path(p)

    def open_folder(self):
        if self.current:self.open_path(self.current["path"].parent)

    def add_files(self):
        k=self.kind
        exts=["srt"] if k==3 else TYPES[k].split()
        paths,_=QFileDialog.getOpenFileNames(self,"Thêm tệp vào kho","",LABELS[k]+" ("+" ".join("*."+x for x in exts)+")")
        if paths:
            try:remember(k,paths)
            except OSError as e:
                self.status.setText(str(e))
                return
            self.reload()

    def accept(self):
        if self.loading:return
        paths=list(self.checked)
        if not paths and self.kind==2 and self.current:paths=[self.current["path"]]
        if not paths:return
        if self.auto and len(paths)>10000:
            self.status.setText("Chọn tối đa 10.000 tệp.")
            return
        if any(not p.is_file() for p in paths):
            self.status.setText("Tệp đã di chuyển. Bấm Làm mới để kiểm tra lại.")
            return
        self.paths=list(map(str,paths))
        super().accept()

    def done(self,code):
        self.stamp+=1
        super().done(code)
