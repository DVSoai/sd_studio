"""SD Studio manga discovery, chapter selection and offline reading."""
from pathlib import Path
import sys
from PySide6.QtGui import QIcon, QFontMetrics
import threading
from concurrent.futures import ThreadPoolExecutor
from PySide6.QtCore import Qt, QSize, QRect, Signal, QUrl, QSettings, QTimer
from PySide6.QtGui import QImageReader, QColor, QPixmap, QLinearGradient, QFont, QDesktopServices
from PySide6.QtWidgets import (QDialog, QWidget, QFrame, QHBoxLayout, QVBoxLayout, QTabBar, QComboBox,
    QLineEdit, QMenu, QWidgetAction, QPushButton, QLabel, QListWidget, QListWidgetItem,
    QStyledItemDelegate, QStackedWidget, QSplitter, QTreeWidget, QTreeWidgetItem, QHeaderView,
    QInputDialog, QMessageBox, QScrollArea, QFileDialog, QProgressBar, QAbstractItemView, QTextBrowser)
import manga_sources as source
import manga_library as lib
from manga_runtime import Runtime
from manga_reader import Reader

STYLE="""
#manga {background:#0e121b;color:#eef3ff}
#manga QLabel, #manga QPushButton, #manga QLineEdit {font:13px 'Segoe UI';color:#ecf2ff}
#manga QLabel#muted {color:#9aaac4;font-size:12px}
#manga QLabel#title {font:bold 16px 'Segoe UI'}
#manga QLabel#book {font:bold 22px 'Segoe UI'}
#manga QFrame#bar {background:#121925;border-bottom:1px solid #263248}
#manga QFrame#panel {background:#141c2b;border:1px solid #283449;border-radius:12px}
#manga QPushButton {background:#222e43;border:1px solid #3e5068;border-radius:8px;padding:0 10px}
#manga QPushButton:checked,#manga QPushButton#primary,QTabBar::tab:selected {background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #6667ed,stop:1 #5044e3);color:white;border-color:#8c90fb;font-weight:bold}
#manga QPushButton:hover {border-color:#9ca9fc;background:#34446b}
#manga QPushButton:disabled {color:#8997af;background:#192334}
#manga QLineEdit,QComboBox {background:#0c111a;color:#eef2fc;border:1px solid #2c3850;border-radius:8px;padding:5px 9px}
QComboBox QAbstractItemView {background:#182234;color:white;selection-background-color:#374575}
QTabBar::tab {background:#222e43;color:#dce6fa;border:1px solid #425371;border-radius:7px;margin:0 2px;padding:5px 12px}
QTabBar::tab:selected {background:#5755eb;border-color:#8b92ff;color:white}
QSplitter::handle {background:#232e41}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {background:transparent}
QListWidget,QScrollArea,QTextBrowser {border:0;background:transparent;color:#aab9ce}
QTreeWidget {background:#111924;alternate-background-color:#141c2a;color:#e5efff;border:1px solid #29374e;border-radius:8px;outline:none}
QTreeWidget::item {height:40px;padding:0 7px}
QTreeWidget::item:selected {background:#303e62}
QHeaderView::section {background:#161f30;border:0;border-bottom:1px solid #34405b;color:#a9bad4;font-weight:bold;padding:9px}
QScrollBar:vertical {width:6px;background:transparent}
QScrollBar::handle:vertical {background:#31405c;border-radius:3px;min-height:30px}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0}
QProgressBar {background:#293752;border:0;border-radius:4px}
QProgressBar::chunk {background:#69d0df;border-radius:4px}
"""


def layout(parent=None,v=False,margin=0,gap=8):
    row=(QVBoxLayout if v else QHBoxLayout)(parent)
    row.setContentsMargins(*(margin if isinstance(margin,tuple) else [margin]*4))
    row.setSpacing(gap)
    return row


def label(value="",role=""):
    x=QLabel(value)
    x.setTextFormat(Qt.PlainText)
    x.setObjectName(role)
    return x


def entry(placeholder):
    e=QLineEdit()
    e.setFixedHeight(34)
    e.setPlaceholderText(placeholder)
    e.setClearButtonEnabled(True)
    return e


class Covers(QStyledItemDelegate):
    def __init__(self,view,page,small):
        super().__init__(view)
        self.page=page
        self.small=small

    def sizeHint(self,opt,index):
        return self.parent().gridSize()

    def paint(self,p,opt,index):
        b=index.data(Qt.UserRole)
        p.save()
        r=opt.rect.adjusted(2,1,-3,-2)
        h=r.height() if self.small else r.height()-68
        rect=QRect(r.x(),r.y(),r.width(),h)
        p.setClipRect(r)
        p.fillRect(rect,QColor("#1b2638"))
        img=self.page.images.get(b["cover"])
        if img:
            pm=img.scaled(rect.size(),Qt.KeepAspectRatioByExpanding,Qt.SmoothTransformation)
            p.drawPixmap(rect,pm,QRect((pm.width()-r.width())//2,(pm.height()-h)//2,r.width(),h))
        grad=QLinearGradient(0,rect.bottom()-h*.52,0,rect.bottom())
        grad.setColorAt(0,QColor(0,0,0,0))
        grad.setColorAt(1,QColor(0,0,0,220))
        p.fillRect(rect,grad)
        font=QFont("Segoe UI")
        font.setPixelSize(12)
        p.setFont(font)
        p.setPen(QColor("#d0d9ed"))
        pad=6 if self.small else 0
        def line(y,value):
            p.drawText(QRect(r.x()+pad,y,r.width()-2*pad,20),Qt.AlignVCenter,
                       p.fontMetrics().elidedText(value,Qt.ElideRight,r.width()-2*pad))
        if not self.small:
            pad=6
            line(rect.bottom()-24,b["status"])
            pad=0
        line(r.bottom()-23,b["latest"])
        font.setBold(True)
        font.setPixelSize(12 if self.small else 13)
        p.setFont(font)
        p.setPen(Qt.white)
        fm=p.fontMetrics()
        title=b["title"]
        first=fm.elidedText(title,Qt.ElideRight,r.width()-2*pad)
        y=r.bottom()-64
        if first!=title:
            first=first.rstrip("…")
            if " " in first:
                first=first.rsplit(" ",1)[0]
            line(y+17,title[len(first):].strip())
        line(y,first)
        if opt.state & opt.state.State_MouseOver:
            p.setPen(QColor("#878afa"))
            p.drawRect(rect.adjusted(0,0,-1,-1))
        p.restore()


class Grid(QListWidget):
    def __init__(self,page,small=False):
        super().__init__()
        self.small=small
        self.setViewMode(QListWidget.IconMode)
        self.setMovement(QListWidget.Static)
        self.setResizeMode(QListWidget.Adjust)
        self.setWrapping(not small)
        self.setMouseTracking(True)
        self.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        if small:
            self.setFixedHeight(204)
        self.setCursor(Qt.PointingHandCursor)
        self.setItemDelegate(Covers(self,page,small))
        self.itemClicked.connect(lambda item:page.detail(item.data(Qt.UserRole)))

    def resizeEvent(self,event):
        super().resizeEvent(event)
        self.fit()

    def fit(self):
        w=self.viewport().width()
        columns=max(1,w//185)
        count=self.count()
        if columns>1 and count>columns and count%columns and count%(columns-1)==0 and w//(columns-1)<=230:
            columns-=1
        width=max(112,w//columns)
        size=QSize(153,204) if self.small else QSize(width,min(320,int(width*1.38))+71)
        if size!=self.gridSize():
            self.setGridSize(size)

    def fill(self,rows):
        self.clear()
        for b in rows:
            item=QListWidgetItem()
            item.setData(Qt.UserRole,b)
            item.setToolTip(b["title"])
            self.addItem(item)
        self.fit()
        self.scrollToTop()
        self.horizontalScrollBar().setValue(0)


class ShelfGrid(QListWidget):
    """Rinachi 223 uses distinct column widths for the book and chapter grids."""
    def resizeEvent(self,event):
        super().resizeEvent(event)
        self.reflow()

    def reflow(self):
        chapters=bool(self.property("chapters"))
        width=max(160 if chapters else 180,self.viewport().width()-2)
        cell=width//max(1,width//(240 if chapters else 228))
        if chapters:
            font=QFont("Segoe UI",10)
            font.setBold(True)
            metrics=QFontMetrics(font)
            h=max([82]+[metrics.boundingRect(QRect(0,0,cell-37,100000),Qt.TextWordWrap,
                    self.item(i).data(Qt.UserRole+2) or "").height()+32
                    for i in range(self.count()) if not self.item(i).isHidden()])
        else:
            h=min(int((cell-22)*1.28)+160,max(310,self.viewport().height()-4))
        if self.gridSize()==QSize(cell,h) and (not self.count() or self.item(0).sizeHint()==QSize(cell-9,h-9)):
            return
        self.setGridSize(QSize(cell,h))
        for i in range(self.count()):
            item=self.item(i)
            item.setSizeHint(QSize(cell-9,h-9))
            card=self.itemWidget(item)
            if not chapters and card:
                cover=card.findChild(QLabel,"shelfCover")
                if cover:cover.setFixedSize(max(90,cell-27),max(128,h-167))
        self.refresh_covers()

    def refresh_covers(self):
        if self.property("chapters"):return
        area=self.viewport().rect().adjusted(0,-200,0,200)
        for i in range(self.count()):
            item=self.item(i)
            if item.isHidden():continue
            card=self.itemWidget(item)
            if not card:continue
            cover=card.findChild(QLabel,"shelfCover")
            if not cover:continue
            if not area.intersects(self.visualItemRect(item)):
                cover.clear()
                cover.setProperty("decoded",None)
                continue
            path=item.data(Qt.UserRole+2)
            if not path or cover.property("decoded")==cover.size():continue
            reader=QImageReader(path)
            reader.setAutoTransform(True)
            if reader.size().isValid():
                reader.setScaledSize(reader.size().scaled(cover.size(),Qt.KeepAspectRatioByExpanding))
            pix=QPixmap.fromImage(reader.read())
            if not pix.isNull():
                w,h=cover.width(),cover.height()
                cover.setPixmap(pix.copy((pix.width()-w)//2,(pix.height()-h)//2,w,h))
            else:cover.setText("Chưa có ảnh bìa")
            cover.setProperty("decoded",cover.size())


class MangaPage(QWidget):
    done=Signal(object,object,object)
    progress=Signal(str,int,int)
    def __init__(self,host,send):
        super().__init__()
        self.host,self.send=host,send
        self.setObjectName("manga")
        self.setStyleSheet(STYLE)
        self.runtime=Runtime()
        self.pool=ThreadPoolExecutor(3)
        self.covers=ThreadPoolExecutor(2)
        self.stop=threading.Event()
        self.done.connect(self.finish)
        self.progress.connect(self.update_progress)
        self.settings=QSettings("SD Studio","Manga")
        self.images={}
        self.pending=set()
        self.wanted=set()
        self.loading=None
        self.busy=False
        self.downloading=False
        self.started=False
        self.rows=[]
        self.current=None
        self.page=1
        self.query=""
        self.root=None
        self.lang_tip="Bộ nguồn này hiện lấy truyện tiếng Anh."
        outer=layout(self,True,0,4)
        bar=QFrame()
        bar.setObjectName("bar")
        bar.setFixedHeight(54)
        outer.addWidget(bar)
        top=layout(bar,False,(18,0,18,0),6)
        top.addWidget(label("Tải manga","title"))
        self.tabs=QTabBar()
        self.tabs.setDrawBase(False)
        self.tabs.setExpanding(False)
        self.tabs.setAccessibleName("Nguồn truyện manga")
        self.tabs.setUsesScrollButtons(True)
        for i,name in enumerate(source.NAMES):
            self.tabs.addTab("Nguồn "+str(i+1))
            self.tabs.setTabToolTip(i,name)
        top.addWidget(self.tabs)
        top.addSpacing(64)
        self.lang=QComboBox()
        self.lang.addItems(["Tiếng Anh","Tiếng Nhật","Tiếng Hàn","Tiếng Trung"])
        self.lang.setFixedSize(110,32)
        self.lang.setAccessibleName("Ngôn ngữ truyện")
        self.lang.setEnabled(False)
        self.lang.setToolTip(self.lang_tip)
        top.addWidget(self.lang)
        top.addStretch()
        self.find=self.btn("Tìm truyện","search")
        self.find.setFixedWidth(122)
        assets=Path(getattr(sys,"_MEIPASS",Path(__file__).resolve().parents[1]/"assets/studio/desktop/features/manga_download/assets"))/"navigation"
        self.find.setIcon(QIcon(str(assets/"search.svg")))
        self.find.setIconSize(QSize(20,20))
        self.find.setAccessibleName("Tìm truyện / dán đường dẫn")
        top.addWidget(self.find)
        menu=QMenu(self.find)
        menu.setStyleSheet("QMenu{background:#141c2b;border:1px solid #435170;border-radius:8px}")
        action=QWidgetAction(menu)
        form=QWidget()
        line=layout(form,False,10)
        self.input=entry("Tìm truyện theo tên hoặc dán đường dẫn truyện…")
        self.input.setMinimumWidth(200)
        self.input.setMaximumWidth(360)
        line.addWidget(self.input)
        def submit():
            menu.hide()
            self.browse(self.input.text().strip())
        self.input.returnPressed.connect(submit)
        line.addWidget(self.btn("Tìm","search",submit,True))
        action.setDefaultWidget(form)
        menu.addAction(action)
        menu.aboutToShow.connect(lambda:QTimer.singleShot(10,self.input.setFocus))
        self.find.setMenu(menu)
        body=layout(None,False,(14,0,14,8))
        outer.addLayout(body,1)
        self.stack=QStackedWidget()
        body.addWidget(self.stack,1)
        rail=QFrame()
        rail.setObjectName("panel")
        rail.setFixedWidth(156)
        right=layout(rail,True,(10,6,10,6),4)
        body.addWidget(rail)
        self.nav=[]
        for name,icon,callback in [
                ("Khám phá","guide",self.home),("Thư viện","library",self.library),
                ("Đang đọc","sidebar/manga-library",self.resume_read),("Thư mục tải","open",self.open_folder)]:
            b=self.btn(name,icon,callback)
            b.setStyleSheet("text-align:left")
            nav_name=("home","library","reading","folder")[len(self.nav)]
            b.setIcon(QIcon(str(assets/(nav_name+".svg"))))
            b.setIconSize(QSize(20,20))
            b.setAccessibleName(("Khám phá truyện","Thư viện đã tải","Tiếp tục chương đang đọc","Mở thư mục tải manga")[len(self.nav)])
            b.setCheckable(len(self.nav)<3)
            self.nav.append(b)
            right.addWidget(b)
        right.addStretch()
        self.info=label("","muted")
        self.info.setWordWrap(True)
        right.addWidget(self.info)
        self.bar=QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(8)
        self.bar.hide()
        right.addWidget(self.bar)
        self.cancel=self.btn("Dừng tải","cancel",self.stop.set)
        self.cancel.hide()
        right.addWidget(self.cancel)
        self.explore_ui()
        self.detail_ui()
        self.library_ui()
        self.reader=Reader(self)
        self.show_panel(0)
        self.tabs.currentChanged.connect(self.switch)
        self.lang.currentIndexChanged.connect(lambda:self.browse(self.query))

    def btn(self,title,icon="",fn=None,primary=False):
        button=QPushButton(title)
        button.setFixedHeight(36)
        button.setCursor(Qt.PointingHandCursor)
        if primary:
            button.setObjectName("primary")
        if icon:
            button.setIcon(self.host.icon(icon,"#d2d7ff"))
        if fn:
            button.clicked.connect(lambda checked=False:fn())
        return button

    def panel(self):
        w=QWidget()
        self.stack.addWidget(w)
        return layout(w,True,0,5)

    def show_panel(self,i):
        if self.stack.currentIndex()==3 and i!=3:
            self.reader.save_timer.stop()
            self.reader.save()
        self.stack.setCurrentIndex(i)
        for j,b in enumerate(self.nav):
            b.setChecked(j==[0,0,1,2][i])

    def explore_ui(self):
        col=self.panel()
        self.featured=Grid(self,True)
        head=layout()
        head.addWidget(label("Truyện đề cử ›","title"))
        head.addStretch()
        def slide(n):
            sb=self.featured.horizontalScrollBar()
            sb.setValue(sb.value()+n*max(154,(self.featured.width()//154)*154))
        for n in (-1,1):
            head.addWidget(self.btn("","tab-scroll-left" if n<0 else "tab-scroll-right",lambda n=n:slide(n)))
        col.addLayout(head)
        col.addWidget(self.featured)
        col.addSpacing(18)
        row=layout()
        self.caption=label("Khám phá truyện","title")
        row.addWidget(self.caption)
        row.addStretch()
        self.genre=QComboBox()
        self.genre.setMinimumWidth(144)
        self.genre.setFixedHeight(34)
        self.genre.currentIndexChanged.connect(self.filter_books)
        row.addWidget(self.genre)
        self.count=label("","muted")
        row.addWidget(self.count)
        col.addLayout(row)
        self.grid=Grid(self)
        col.addWidget(self.grid,1)
        foot=layout()
        foot.addStretch()
        self.prev=self.btn("Trang trước","previous",lambda:self.browse(self.query,self.page-1))
        self.next=self.btn("Trang sau","next",lambda:self.browse(self.query,self.page+1))
        self.page_num=label()
        for w in (self.prev,self.page_num,self.next):
            foot.addWidget(w)
        foot.addStretch()
        col.addLayout(foot)

    def roots(self):
        extra=self.settings.value("libraryRoots",[])
        return lib.roots(self.root,*(extra if isinstance(extra,list) else [extra]))

    def configure_root(self,root):
        from profile_store import Profile
        current=lib.roots(root)
        if not current:
            if not self.root:self.root=Profile(Path.cwd()).root/"MangaLibrary"
            return
        profile=getattr(self.host,"profile",None)
        defaults=[profile.root/"MangaLibrary",profile.read("manga-library")] if isinstance(profile,Profile) else []
        roots=lib.roots(current[0],*self.roots(),*defaults)
        self.root=roots[0]
        self.settings.setValue("libraryRoots",list(map(str,roots)))

    def activate(self,root,library=False):
        self.configure_root(root)
        if self.busy:
            return
        if library:
            self.library()
        elif not self.started or self.stack.currentIndex()==2:
            self.home()
        self.started=True

    def switch(self,i):
        self.lang.blockSignals(True)
        self.lang.setCurrentIndex(self.settings.value("language",0,int) if i==1 else 0)
        self.lang.blockSignals(False)
        self.lang.setEnabled(i==1)
        self.lang.setToolTip("Lọc ngôn ngữ chương · mặc định Tiếng Anh" if i==1 else self.lang_tip)
        keyword=self.query if not self.query.startswith(("http://","https://")) else ""
        self.input.setText(keyword)
        self.browse(keyword)

    def home(self):
        if self.rows:
            self.show_panel(0)
            self.filter_books()
        else:
            self.browse()

    def language(self):
        if self.tabs.currentIndex()==1:
            self.settings.setValue("language",self.lang.currentIndex())
        return ["en","ja","ko","zh"][self.lang.currentIndex()]

    def browse(self,q="",page=1):
        if self.busy:
            return
        i=self.tabs.currentIndex()
        if i!=self.current:
            self.rows=[]
            self.grid.clear()
            self.featured.clear()
        self.current=i
        self.show_panel(0)
        key=(i,q,page,self.language())
        def display(rows):
            if page>1 and (not rows or [b["url"] for b in rows]==[b["url"] for b in self.rows]):
                self.next.setEnabled(False)
                self.info.setText("Đã đến cuối danh sách.")
                return
            self.page,self.query,self.rows=page,q,rows
            self.caption.setText("Kết quả tìm truyện" if q else "Khám phá truyện · Fantasy" if i==2 else "Khám phá truyện")
            self.page_num.setText(f"Trang {page}")
            self.prev.setEnabled(page>1)
            self.next.setEnabled(bool(rows) and not q.startswith("http"))
            self.genre.blockSignals(True)
            self.genre.clear()
            self.genre.addItems(["Thể loại · tất cả"]+sorted({g for b in rows for g in b["genres"] if g}))
            self.genre.blockSignals(False)
            self.filter_books()
            self.wanted={b["cover"] for b in rows}
            for b in rows:
                self.load_cover(b)
        self.run("Đang quét manga",lambda:self.runtime.catalog.call("search",key),display)

    def filter_books(self):
        rows=[b for b in self.rows if self.genre.currentIndex()<=0 or self.genre.currentText() in b["genres"]]
        self.count.setText(f"{len(rows)} truyện")
        self.featured.fill(rows)
        self.grid.fill(rows)
        self.info.setText(f"{len(rows)} truyện · Bấm bìa để xem chương." if rows else "Không tìm thấy truyện.")

    def load_cover(self,b):
        url=b["cover"]
        if not url or url in self.pending or url in self.images:
            return
        self.pending.add(url)
        def loaded(data):
            self.pending.discard(url)
            pix=QPixmap()
            if data and pix.loadFromData(data):
                if len(self.images)>=120:
                    self.images.pop(next(iter(self.images)))
                self.images[url]=pix.scaled(380,520,Qt.KeepAspectRatio,Qt.SmoothTransformation)
                self.grid.viewport().update()
                self.featured.viewport().update()
                if getattr(self,"book",{}).get("cover")==url:
                    self.show_cover()
        self.submit(self.covers,lambda:self.runtime.cover(url,b["url"]) if url in self.wanted else None,loaded)

    def submit(self,pool,job,callback):
        def worker():
            try:
                result=job()
            except Exception as ex:
                self.done.emit(callback,None,str(ex) or type(ex).__name__)
            else:
                self.done.emit(callback,result,None)
        pool.submit(worker)

    def finish(self,callback,result,error):
        callback(result,error) if getattr(callback,"main_job",False) else callback(result)

    def run(self,title,job,callback,download=False):
        if self.busy:
            return
        self.busy=True
        self.downloading=download
        self.stop.clear()
        self.stack.setDisabled(True)
        self.tabs.setEnabled(False)
        self.lang.setEnabled(False)
        self.find.setEnabled(False)
        for b in self.nav[:3]:
            b.setDisabled(True)
        self.info.setText(title+"…")
        self.bar.setRange(0,0)
        self.bar.show()
        self.cancel.setVisible(download)
        if not download and hasattr(self.host,"video"):
            if not self.loading:
                self.loading=type(self.host.video.loading_dialog)(self)
            if hasattr(self.host,"host_window"):
                self.host_window=self.host.host_window
            self.loading.show_centered(title+"…","manga")
            self.loading.setWindowTitle("Đang quét manga")
            self.loading.title.setText("Đang quét manga")
        def finished(value,error):
            self.busy=self.downloading=False
            self.stack.setEnabled(True)
            self.tabs.setEnabled(True)
            self.lang.setEnabled(self.tabs.currentIndex()==1)
            self.find.setEnabled(True)
            for b in self.nav:
                b.setEnabled(True)
            if self.loading:
                self.loading.hide()
            self.cancel.hide()
            self.bar.hide()
            if error:
                self.info.setText(error)
                QMessageBox.warning(self,title,error)
            else:
                callback(value)
        finished.main_job=True
        self.submit(self.pool,job,finished)

    def update_progress(self,title,n,total):
        self.info.setText(title+f"\n{n} / {total} trang")
        self.transfer.update_page(title,n,total)
        self.bar.setRange(0,total)
        self.bar.setValue(n)


    def detail_ui(self):
        col=self.panel()
        split=QSplitter(Qt.Vertical)
        split.setChildrenCollapsible(False)
        col.addWidget(split)
        header=QFrame()
        header.setObjectName("panel")
        split.addWidget(header)
        row=layout(header,False,(18,12,18,8),12)
        self.pic=label()
        self.pic.setFixedSize(105,144)
        row.addWidget(self.pic,0,Qt.AlignTop)
        desc=layout(None,True)
        row.addLayout(desc,1)
        self.title=label("","book")
        self.title.setWordWrap(True)
        self.meta=label("","muted")
        self.meta.setWordWrap(True)
        self.description=QTextBrowser()
        self.description.setMaximumHeight(48)
        for w in (self.title,self.meta,self.description):
            desc.addWidget(w)
        self.shortcuts=QWidget()
        buttons=layout(self.shortcuts)
        for title,icon,where in [("Đọc từ đầu","play","first"),("Mới nhất","next","last"),("Đọc tiếp","previous","lastRead")]:
            buttons.addWidget(self.btn(title,icon,lambda which=where:self.read_saved(which)))
        buttons.addStretch()
        desc.addWidget(self.shortcuts)
        actions=QWidget()
        split.addWidget(actions)
        bottom=layout(actions,True)
        tools=layout()
        tools.addWidget(self.btn("Quay lại","back",self.home))
        self.chapter_count=label("","title")
        tools.addWidget(self.chapter_count)
        tools.addStretch()
        self.match=entry("Tìm chương…")
        self.match.setMaximumWidth(200)
        self.match.textChanged.connect(self.filter_chapters)
        tools.addWidget(self.match)
        self.sort=QComboBox()
        self.sort.addItems(["Mới nhất trước","Cũ nhất trước"])
        self.sort.setFixedHeight(34)
        self.sort.currentIndexChanged.connect(self.populate)
        tools.addWidget(self.sort)
        tools.addWidget(self.btn("Làm mới","refresh",lambda:self.detail(self.book,True)))
        bottom.addLayout(tools)
        self.tree=QTreeWidget()
        self.tree.setHeaderLabels(["Chương","Trạng thái"])
        self.tree.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.tree.setRootIsDecorated(False)
        self.tree.setAlternatingRowColors(True)
        self.tree.setUniformRowHeights(True)
        self.tree.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tree.header().setStretchLastSection(False)
        self.tree.header().setSectionResizeMode(0,QHeaderView.Stretch)
        self.tree.header().setSectionResizeMode(1,QHeaderView.ResizeToContents)
        self.tree.itemChanged.connect(self.selection)
        self.tree.itemSelectionChanged.connect(self.selection)
        self.tree.itemDoubleClicked.connect(self.open_chapter)
        bottom.addWidget(self.tree)
        foot=layout()
        self.selected=self.btn("Đã chọn 0 chương")
        self.selected.setEnabled(False)
        foot.addWidget(self.selected)
        foot.addWidget(self.btn("Chọn tất cả","check",lambda:self.select_all(True)))
        foot.addWidget(self.btn("Bỏ chọn","clear",lambda:self.select_all(False)))
        foot.addWidget(self.btn("Tải chương đã chọn","download-action",self.download_selected,True))
        self.read_btn=self.btn("Đọc chương","play",self.read_selected)
        foot.addWidget(self.read_btn)
        foot.addStretch()
        bottom.addLayout(foot)
        split.setSizes([300,700])

    def show_cover(self):
        self.pic.clear()
        pix=self.images.get(self.book["cover"])
        if pix:
            self.pic.setPixmap(pix.scaled(96,144,Qt.KeepAspectRatio,Qt.SmoothTransformation))

    def detail(self,b,reload=False):
        language=self.language()
        def display(chapters):
            if not reload:
                self.match.clear()
                self.checked=set()
            self.book=b
            self.chapters=chapters
            self.checked.intersection_update(ch["url"] for ch in chapters)
            self.show_panel(1)
            self.title.setText(b["title"])
            self.meta.setText("Tác giả: "+(b["author"] or "—")+"  ·  "+b["status"]+"\n"+", ".join(b["genres"]))
            self.description.setPlainText(b["description"] or "Nguồn chưa cung cấp giới thiệu truyện.")
            self.show_cover()
            self.populate()
            self.info.setText(f"{len(chapters)} chương · Bấm đúp để đọc hoặc tải chương.")
        self.run("Đang lấy danh sách chương",lambda:self.runtime.catalog.call("chapters",[b,language],refresh=reload),display)

    def populate(self):
        self.tree.blockSignals(True)
        self.tree.clear()
        self.saved_chapters={d["chapter"].get("url"):(f,d) for f,d in lib.inventory(self.roots())
                             if lib.book_key(d["book"])==lib.book_key(self.book)}
        self.ready=[]
        for ch in (self.chapters if not self.sort.currentIndex() else reversed(self.chapters)):
            path,data=self.saved_chapters.get(ch["url"],(None,{}))
            count=len(lib.files(path,data)) if data else 0
            complete=lib.complete(data,count)
            if complete:self.ready.append(path)
            status="Đã tải" if complete else "Tải tiếp" if data else "Chưa tải"
            total=ch.get("pages") or data.get("total")
            meta=ch.get("language","en").upper()+(f" · {total} trang" if total else "")
            item=QTreeWidgetItem([ch["title"],status])
            item.setToolTip(0,meta)
            item.setData(0,Qt.UserRole,ch)
            item.setCheckState(0,Qt.Checked if ch["url"] in self.checked else Qt.Unchecked)
            if complete:
                item.setForeground(1,QColor("#63dfbe"))
            self.tree.addTopLevelItem(item)
        if not self.sort.currentIndex():self.ready.reverse()
        self.shortcuts.setVisible(bool(self.ready))
        self.tree.blockSignals(False)
        self.filter_chapters()

    def items(self):
        for n in range(self.tree.topLevelItemCount()):
            yield self.tree.topLevelItem(n)

    def filter_chapters(self):
        q=self.match.text().strip().casefold()
        count=0
        for item in self.items():
            item.setHidden(q not in item.text(0).casefold())
            count+=not item.isHidden()
        self.chapter_count.setText(f"DANH SÁCH CHƯƠNG · {count}")
        self.selection()

    def select_all(self,checked):
        self.tree.blockSignals(True)
        self.tree.clearSelection()
        for item in self.items():
            if not checked or not item.isHidden():
                item.setCheckState(0,Qt.Checked if checked else Qt.Unchecked)
        self.tree.blockSignals(False)
        self.selection()

    def selection(self,*args):
        items=[x for x in self.items() if not x.isHidden() and (x.checkState(0)==Qt.Checked or x.isSelected())]
        self.checked={x.data(0,Qt.UserRole)["url"] for x in items}
        self.selected.setText(f"Đã chọn {len(items)} chương")
        self.read_btn.setVisible(any(x.text(1)=="Đã tải" for x in items))

    def read_saved(self,which):
        if not self.ready:return
        current=Path(self.settings.value("last",""))
        if which=="lastRead":
            current=next((f for f in self.ready if f==current),self.ready[0])
        else:current=self.ready[-1 if which=="last" else 0]
        self.read(current)

    def open_chapter(self,item,*args):
        ch=item.data(0,Qt.UserRole)
        if item.text(1)=="Đã tải":
            self.read(self.saved_chapters[ch["url"]][0])
        else:
            self.start_download(self.book,[ch])

    def read_selected(self):
        for item in self.items():
            if item.text(1)=="Đã tải" and item.data(0,Qt.UserRole)["url"] in self.checked:
                self.open_chapter(item)
                break

    def download_selected(self):
        todo=[ch for ch in reversed(self.chapters) if ch["url"] in self.checked
              and self.saved_chapters.get(ch["url"],(None,))[0] not in self.ready]
        if not todo and self.checked:
            self.info.setText("Các chương đã chọn đã tải đầy đủ trong Thư viện.")
            return
        self.start_download(self.book,todo)

    def start_download(self,b,chapters,folder=None,links=None):
        if not chapters:
            QMessageBox.information(self,"Tải manga","Chọn ít nhất một chương.")
            return
        what=f'chương «{chapters[0]["title"]}»' if len(chapters)==1 else f"{len(chapters)} chương"
        prompt=f"Bạn có muốn tải {what} này không?"
        if len(chapters)>1:
            prompt+="\n\n"+"\n".join(c["title"] for c in chapters[:6])
            if len(chapters)>6:prompt+=f"\n… và {len(chapters)-6} chương khác"
        if QMessageBox.question(self,"Xác nhận tải chương",prompt)!=QMessageBox.Yes:
            return
        root=self.root
        roots=self.roots()
        saved={d["chapter"].get("url"):f for f,d in lib.inventory(roots) if lib.book_key(d["book"])==lib.book_key(b)}
        thumbnail=self.images.get(b.get("cover"))
        thumbnail=thumbnail.toImage() if thumbnail else None
        if hasattr(self,"transfer"):
            self.transfer.deleteLater()
        self.transfer=ChapterProgress(self,b,chapters)
        self.transfer.show()
        def work():
            errors=[]
            count=0
            for k,ch in enumerate(chapters,1):
                if self.stop.is_set():
                    break
                title=f'{k}/{len(chapters)} · {ch["title"]}'
                def report(n,t):
                    self.progress.emit(title,n,t)
                try:
                    target=folder or saved.get(ch.get("url"))
                    where=lib.owner(roots,target) if target else root
                    if not where:raise ValueError("Thư mục chương không thuộc Kho.")
                    destination=self.runtime.download(where,b,ch,self.stop,report,target,links)
                    if thumbnail is not None and b.get("url") and destination.parent!=where:
                        cache=destination.parent/".sd-cover.png"
                        if not cache.exists() and not cache.is_symlink():
                            thumbnail.save(str(cache),"PNG")
                    if lib.record(destination).get("status")=="Hoàn tất":
                        count+=1
                except Exception as e:
                    errors.append(title+" · "+str(e))
            return count,errors
        def finish(result):
            count,errors=result
            self.transfer.hide()
            if self.stack.currentIndex()==1:
                self.populate()
            else:
                self.library()
            message=("Đã dừng. " if self.stop.is_set() else "")+f"Đã tải {count}/{len(chapters)} chương."
            self.info.setText(message)
            self.transfer.complete(message,errors)
            self.transfer.show()
        self.run("Đang tải manga",work,finish,True)

    def library_ui(self):
        col=self.panel()
        col.setContentsMargins(9,9,9,9)
        col.setSpacing(8)
        head=layout()
        self.local_filter=entry("Tìm bộ truyện đã tải…")
        self.local_filter.textChanged.connect(self.filter_library)
        head.addWidget(self.local_filter,1)
        head.addWidget(self.btn("Làm mới","refresh",lambda:self.library(self.series)))
        col.addLayout(head)
        self.library_title=label("","title")
        col.addWidget(self.library_title)
        self.chapter_head=QWidget()
        row=layout(self.chapter_head)
        row.addWidget(self.btn("Các bộ truyện","back",self.library))
        self.series_name=label("","title")
        row.addWidget(self.series_name,1)
        col.addWidget(self.chapter_head)
        self.chapter_hint=label("Chọn chương · Bấm đúp để đọc hoặc xác nhận tải tiếp.","muted")
        col.addWidget(self.chapter_hint)
        self.series=None
        self.books=ShelfGrid()
        self.books.verticalScrollBar().valueChanged.connect(self.books.refresh_covers)
        self.books.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOn)
        self.books.setViewMode(QListWidget.IconMode)
        self.books.setMovement(QListWidget.Static)
        self.books.setResizeMode(QListWidget.Adjust)
        self.books.setSpacing(4)
        self.books.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.books.setStyleSheet("""
            QListWidget::item {background:#161e2c;border:2px solid #29354a;border-radius:10px}
            QListWidget::item:hover {border-color:#807cc7}
            QListWidget::item:selected {background:#252d3c;border-color:#ad92ec}
            QListWidget[chapters="true"]::item:selected {background:#44385a}
        """)
        self.books.currentItemChanged.connect(self.chapter_status)
        self.books.itemActivated.connect(self.open_entry)
        self.books.setContextMenuPolicy(Qt.CustomContextMenu)
        self.books.customContextMenuRequested.connect(self.shelf_menu)
        col.addWidget(self.books,1)
        self.chapter_info=label("","muted")
        col.addWidget(self.chapter_info)
        foot=layout(None,False,4,2)
        self.library_actions={}
        for name,action in [("Đọc chương","read"),("Dựng / dịch chương","edit"),
                            ("Tải tiếp chương","resume"),("Xuất CBZ","cbz")]:
            icon="open"
            button=self.btn(name,icon,lambda a=action:self.local_action(a))
            self.library_actions[action]=button
            foot.addWidget(button)
        foot.addStretch()
        col.addLayout(foot)

    def shelf_menu(self,pos):
        item=self.books.itemAt(pos)
        if not item:return
        self.books.setCurrentItem(item)
        menu=QMenu(self.books)
        if not self.series:
            menu.addAction("Xem các chương trong bộ",lambda:self.open_entry(item))
        else:
            for action,b in self.library_actions.items():
                if action in ("edit","cbz") and not item.data(Qt.UserRole+3):continue
                if not b.isHidden() and b.isEnabled():
                    menu.addAction(b.icon(),b.text(),lambda checked=False,a=action:self.local_action(a))
        menu.exec(self.books.viewport().mapToGlobal(pos))

    def open_entry(self,item):
        if not self.series:
            QTimer.singleShot(0,lambda key=item.data(Qt.UserRole):self.library(key))
        else:
            self.local_action("read" if item.data(Qt.UserRole+1) else "resume")

    def chapter_status(self,item=None,*_):
        ready=bool(item and self.series)
        self.chapter_info.setText(item.toolTip() if ready else "Chọn một chương để xem trạng thái.")
        for action,button in self.library_actions.items():
            complete=bool(ready and item.data(Qt.UserRole+1))
            button.setVisible(action!="read" or complete)
            button.setEnabled(not ready or action!="resume" or not complete)

    def library(self,series=None):
        self.show_panel(2)
        groups={}
        for folder,data in lib.inventory(self.roots()):
            book=data["book"]
            key=lib.book_key(book)
            count=len(lib.files(folder,data))
            groups.setdefault(key,[]).append((folder,data,count,lib.complete(data,count)))
        series=series if series in groups else None
        if self.series!=series:self.local_filter.clear()
        self.series=series
        self.local_filter.setPlaceholderText("Tìm số hoặc tên chapter trong bộ…" if series else "Tìm bộ truyện đã tải…")
        for widget in (self.chapter_head,self.chapter_hint,self.chapter_info):widget.setVisible(bool(series))
        self.books.clear()
        self.books.setProperty("chapters",bool(series))
        self.books.setAccessibleName("Chọn chương và tên chapter trong bộ truyện" if series else "Các bộ truyện đã lưu trên máy")
        self.books.style().unpolish(self.books)
        self.books.style().polish(self.books)
        if series:
            rows=sorted(groups[series],key=lambda row:lib.natural(row[1]["chapter"]["title"]))
            self.series_name.setText(rows[0][1]["book"]["title"])
            self.library_title.setText(f"{len(rows)} chương · {sum(row[3] for row in rows)} đã tải đủ")
            for folder,data,count,complete in rows:
                name=data["chapter"]["title"]
                state="Đã tải đủ" if complete else "Chưa hoàn tất"
                item=QListWidgetItem()
                item.setSizeHint(QSize(244,75))
                item.setData(Qt.UserRole,str(folder))
                item.setData(Qt.UserRole+1,complete)
                item.setData(Qt.UserRole+2,name)
                item.setData(Qt.UserRole+3,count)
                item.setToolTip(f"{name} · {state} · {count}/{data['total']} trang")
                self.books.addItem(item)
                card=QWidget()
                card.setAttribute(Qt.WA_TransparentForMouseEvents)
                row=layout(card,False,10)
                title=label(name)
                title.setWordWrap(True)
                row.addWidget(title,1)
                dot=label("•")
                dot.setStyleSheet("color:"+("#64d7bd" if complete else "#efb04f"))
                row.addWidget(dot,0,Qt.AlignTop)
                self.books.setItemWidget(item,card)
        else:
            self.library_title.setText(f"Thư viện của bạn · {len(groups)} bộ truyện · {sum(map(len,groups.values()))} chương")
            for key,rows in groups.items():
                folder,data,_,_=rows[0]
                book=data["book"]
                item=QListWidgetItem()
                item.setSizeHint(QSize(244,446))
                item.setData(Qt.UserRole,key)
                item.setToolTip(book["title"])
                self.books.addItem(item)
                card=QWidget()
                card.setCursor(Qt.PointingHandCursor)
                panel=layout(card,True,9,5)
                cover=label("Chưa có ảnh bìa","shelfCover")
                cover.setFixedSize(226,288)
                cover.mouseReleaseEvent=lambda e,k=key:QTimer.singleShot(0,lambda:self.library(k)) if e.button()==Qt.LeftButton else None
                cover.setAlignment(Qt.AlignCenter)
                cover.setStyleSheet("background:#0c111a")
                paths=next((lib.files(f,d) for f,d,n,_ in rows if n),[])
                cache=folder.parent/".sd-cover.png"
                if cache.is_file() and not cache.is_symlink() and folder.parent!=self.root:
                    paths=[cache]
                item.setData(Qt.UserRole+2,str(paths[0]) if paths else "")
                panel.addWidget(cover)
                badge=label(f"{len(rows)} chương")
                badge.setParent(cover)
                badge.setStyleSheet("background:#217676;border-radius:4px;padding:3px 10px")
                badge.adjustSize()
                badge.move(7,7)
                title=label(book["title"])
                title.setStyleSheet("font:bold 13px 'Segoe UI'")
                title.setWordWrap(True)
                title.setFixedHeight(40)
                title.setAlignment(Qt.AlignTop)
                panel.addWidget(title)
                done=sum(row[3] for row in rows)
                panel.addWidget(label(f"{done} chương đã tải đủ · {len(rows)-done} tải dở","muted"))
                panel.addWidget(label(book.get("provider") or "Trên máy","muted"))
                row=layout()
                row.addWidget(self.btn("Xem chương","",lambda k=key:self.library(k),True),1)
                menu=self.btn("…")
                menu.setFixedWidth(36)
                actions=QMenu(menu)
                actions.addAction("Xem chương",lambda checked=False,k=key:self.library(k))
                actions.addAction("Mở thư mục",lambda checked=False,f=folder:QDesktopServices.openUrl(QUrl.fromLocalFile(str(f))))
                menu.setStyleSheet("QPushButton::menu-indicator{image:none;width:0}")
                menu.setMenu(actions)
                row.addWidget(menu)
                panel.addLayout(row)
                self.books.setItemWidget(item,card)
        self.filter_library()
        self.books.doItemsLayout()
        self.books.refresh_covers()

    def filter_library(self):
        q=self.local_filter.text().strip().casefold()
        first=None
        for i in range(self.books.count()):
            x=self.books.item(i)
            x.setHidden(q not in x.toolTip().casefold())
            if not x.isHidden() and first is None:first=x
        self.books.reflow()
        self.books.setCurrentItem(None if self.series else first)
        self.books.refresh_covers()
        self.chapter_status(self.books.currentItem())

    def local_action(self,action):
        x=self.books.currentItem()
        if not x or x.isHidden():
            self.info.setText("Hãy chọn chương trong thư viện.")
            return
        if not self.series:
            self.info.setText("Chọn một chương trong bộ truyện.")
            return
        folder=Path(x.data(Qt.UserRole))
        data=lib.record(folder)
        if action=="read":
            self.read(folder)
        elif action=="edit":
            if not lib.files(folder,data):
                self.info.setText("Chưa có trang để dịch.")
                return
            self.host.comic.import_chapter(folder)
        elif action=="resume":
            if data.get("total") and len(lib.files(folder,data))==data["total"] and data.get("status")=="Hoàn tất":
                self.info.setText("Chương đã đủ trang.")
                return
            ch=data["chapter"]
            links=None
            if "source" not in ch or "url" not in ch:
                saved=data.get("mangadex_chapter") or lib.saved_links(data)
                if not saved or QMessageBox.question(self,"Tải tiếp chương",
                        "Nhập lại danh sách liên kết ảnh theo thứ tự trang?",QMessageBox.Yes|QMessageBox.No,QMessageBox.No)==QMessageBox.Yes:
                    text,ok=QInputDialog.getMultiLineText(self,"Tải tiếp chương","Mỗi dòng một URL, bao gồm cả trang đã tải.")
                    if not ok:return
                    links=[url.strip() for url in text.splitlines() if url.strip()]
            self.start_download(data["book"],[ch],folder,links)
        elif action=="cbz":
            self.export_chapter(folder)

    def export_chapter(self,folder):
        dest=QFileDialog.getSaveFileName(self,"Xuất CBZ",str(folder)+".cbz","Comic Book (*.cbz)")[0]
        if dest:
            try:
                lib.export(folder,dest)
                self.info.setText("Đã xuất CBZ.")
            except OSError as ex:
                QMessageBox.warning(self,"Xuất CBZ",str(ex))

    def open_folder(self):
        self.root.mkdir(exist_ok=True,parents=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.root)))

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self,"reader"):self.reader.responsive()

    def read(self,folder):
        self.reader.open(Path(folder))

    def go(self,step):
        self.canvas.jump(self.index+step)

    def resume_read(self):
        path=Path(self.settings.value("last",""))
        if lib.owner(self.roots(),path) and lib.record(path):
            self.read(path)
        else:
            self.library()
            self.info.setText("Chọn một chương để bắt đầu đọc.")

    def shutdown(self):
        if self.stack.currentIndex()==3:self.reader.save()
        self.stop.set()
        self.runtime.close()
        for pool in (self.pool,self.covers):
            pool.shutdown(wait=False,cancel_futures=True)



class ChapterProgress(QDialog):
    def __init__(self,page,b,chapters):
        super().__init__(page)
        self.setWindowTitle("Tiến độ tải manga")
        self.setObjectName("manga")
        self.setStyleSheet(STYLE)
        self.resize(660,420)
        col=layout(self,True,18,12)
        self.head=label(b["title"],"book")
        self.head.setWordWrap(True)
        col.addWidget(self.head)
        self.status=label("Đang lấy danh sách trang…","muted")
        col.addWidget(self.status)
        self.progress=QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(10)
        self.progress.setRange(0,0)
        col.addWidget(self.progress)
        self.rows=QTreeWidget()
        self.rows.setRootIsDecorated(False)
        self.rows.setAlternatingRowColors(True)
        self.rows.setHeaderLabels(["Chương","Tiến độ"])
        self.rows.header().setSectionResizeMode(0,QHeaderView.Stretch)
        self.rows.header().setStretchLastSection(False)
        self.rows.header().resizeSection(1,140)
        for ch in chapters:
            self.rows.addTopLevelItem(QTreeWidgetItem([ch["title"],"Chờ tải"]))
        col.addWidget(self.rows)
        foot=layout()
        foot.addWidget(page.btn("Mở thư mục","open",page.open_folder))
        foot.addStretch()
        self.hide_btn=page.btn("Ẩn","panel-hide",self.hide)
        self.stop=page.btn("Dừng tải","cancel",page.stop.set)
        foot.addWidget(self.hide_btn)
        foot.addWidget(self.stop)
        col.addLayout(foot)
        self.winId()
        if hasattr(page.host,"host_window"):
            self.windowHandle().setTransientParent(page.host.host_window)

    def update_page(self,title,n,total):
        index=int(title.split("/")[0])-1
        row=self.rows.topLevelItem(index)
        row.setText(1,"Hoàn tất" if n==total else f"{n} / {total} trang")
        self.rows.scrollToItem(row)
        self.progress.setRange(0,self.rows.topLevelItemCount()*100)
        self.progress.setValue(index*100+int(n*100/total))
        self.status.setText(f"{title} · {n}/{total} trang")

    def complete(self,message,errors):
        self.setWindowTitle("Kết quả tải manga")
        self.status.setText(message)
        for e in errors:
            item=self.rows.topLevelItem(int(e.split("/")[0])-1)
            item.setText(1,"Lỗi · xem chi tiết")
            item.setToolTip(1,e)
        if errors:
            self.status.setWordWrap(True)
            self.status.setText(message+"\n"+errors[0])
        for n in range(self.rows.topLevelItemCount()):
            item=self.rows.topLevelItem(n)
            if item.text(1)=="Chờ tải" or "/" in item.text(1):
                item.setText(1,"Đã dừng")
        self.progress.hide()
        self.hide_btn.setText("Đóng")
        self.stop.hide()

