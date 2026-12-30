"""SD Studio comic projects and page editor."""
import copy, json, uuid, shutil, tempfile, subprocess, threading, zipfile, os
from pathlib import Path
from datetime import datetime
from PySide6.QtCore import Qt, Signal, QSize, QTimer, QRectF, QSettings
from PySide6.QtGui import QImage, QPixmap, QIcon, QPen, QColor, QPainter, QDesktopServices
from PySide6.QtWidgets import (QApplication,QWidget,QFrame,QDialog,QStackedWidget,QFileDialog,
    QLineEdit,QPlainTextEdit,QListWidget,QListWidgetItem,QGraphicsView,QGraphicsScene,QTabWidget,
    QMenu,QMessageBox,QSpinBox,QComboBox,QCheckBox,QFormLayout,QSlider,QInputDialog,QColorDialog,
    QGraphicsPixmapItem,QStyledItemDelegate,QTableWidget,QTableWidgetItem,QTreeWidget,QTreeWidgetItem,QHeaderView,QAbstractItemView)
from studio_workspace import Projects,box,label,send
import manga_library as lib
import comic_engine as eng
import comic_document as doc
from comic_brush import Brush,layer

STYLE="""
QWidget#comic {background:#0d121c;color:#edf2ff}
#comic QFrame#strip {background:#121a28;border:1px solid #26334a;border-radius:8px}
#comic QListWidget,#comic QPlainTextEdit,#comic QSpinBox,#comic QComboBox,#comic QGraphicsView,#comic QTreeWidget {
background:#101927;color:#edf2ff;border:1px solid #26344b;border-radius:7px;padding:4px;selection-background-color:#374579}
#comic QGraphicsView {background:#0b1018}
#comic QListWidget::item:selected {background:#303961;border-radius:5px}
#comic QTabWidget::pane {border:none}
#comic QTabBar::tab {color:#c4d1e5;background:#182336;padding:8px 10px;margin-right:3px}
#comic QTabBar::tab:selected {background:#222d4a;border-bottom:2px solid #8788ef;color:white}
#comic QPushButton:checked {background:#29365c;border-color:#8189f3}
#comic QPushButton#comicTab {background:#192237;border:none;border-radius:0;color:#d9e1f1;padding:0 5px;font-size:13px}
#comic QPushButton#comicTab:hover {background:#24324a}
#comic QPushButton#comicTab:checked {background:#202b46;color:white;border-bottom:2px solid #8787ff;font-weight:600}
#comic QCheckBox {color:white}
#comic QDialog, #comic QMessageBox, #comic QInputDialog {background-color:#0e141f;color:#edf2ff}
#comic QDialog QLabel,#comic QDialog QCheckBox {background:transparent;color:#e3ebfd}
"""


class Catalog(Projects):
    def __init__(self,editor):
        self.owner=editor
        super().__init__(editor.shell,editor.exe)
        head=self.layout().itemAt(0).layout()
        head.itemAt(1).widget().hide()
        row=self.layout().itemAt(2).layout()
        b=row.itemAt(4).widget()
        b.clicked.disconnect()
        b.clicked.connect(self.refresh)
        self.layout().insertWidget(4,label("Dự án lưu trên thiết bị · Mở để tiếp tục biên tập, dịch và sản xuất video · .rcomic","muted"))
        self.mode(False)

    def refresh(self):
        files=set(eng.ROOT.glob("*.rcomic"))
        files.update(Path(p) for p in self.owner.cfg.value("recent",[],list))
        data=[]
        for path in files:
            try:
                d=json.loads(path.read_text("utf-8-sig"))
                if d.get("format")!="sd-comic":continue
                stamp=path.stat().st_mtime
                data.append(dict(name=d["title"],path=str(path),stamp=stamp,
                    date=datetime.fromtimestamp(stamp).strftime("%d/%m/%Y · %H:%M"),
                    source=str(path.with_suffix(".assets")/d["pages"][0]["image"]) if d["pages"] else ""))
            except (OSError,ValueError,KeyError,TypeError):continue
        self.set_projects(sorted(data,key=lambda r:-r["stamp"]))

    def create(self):
        self.owner.create()

    def browse(self):
        path=QFileDialog.getOpenFileName(self,"Mở từ tệp",str(eng.ROOT),"Dự án truyện (*.rcomic *.rcomicclone)")[0]
        if path:self.owner.open(Path(path))

    def file_command(self,action,path):
        self.owner.open(Path(path))


class Tracks(QTableWidget):
    def mouseReleaseEvent(self,event):
        point=event.position().toPoint()
        index=self.indexAt(point)
        self.fraction=0
        if index.isValid():
            box=self.visualRect(index).adjusted(2,0,-2,0)
            self.fraction=max(0,min(.999,(point.x()-box.left())/max(1,box.width())))
        super().mouseReleaseEvent(event)
        self.fraction=0


class TrackPainter(QStyledItemDelegate):
    def __init__(self,editor):
        super().__init__(editor.timeline)
        self.editor=editor

    def paint(self,p,option,index):
        n=index.column()
        pages=self.editor.data["pages"]
        if not 0<=n<len(pages):return
        page=pages[n]
        row=index.row()
        selected=n==self.editor.pages.currentRow()
        box=option.rect.adjusted(2,1,-2,-2)
        p.save()
        p.setClipRect(box)
        p.fillRect(box,QColor("#0b1019"))
        p.setPen(QColor("#2c3a53"))
        if row==0:
            p.fillRect(box,QColor("#151e2d"))
            icon=index.data(Qt.DecorationRole)
            if icon:
                thumb=box.adjusted(4,1,0,-1)
                thumb.setWidth(23)
                icon.paint(p,thumb,Qt.AlignCenter)
            p.setPen(QColor("#edf3ff"))
            font=p.font()
            font.setPixelSize(16)
            font.setBold(False)
            p.setFont(font)
            p.drawText(box,Qt.AlignCenter,f"Trang {n+1:03}")
        elif row==1:
            clips=[(i,r) for i,r in enumerate(page["regions"]) if not r.get("hidden")]
            for j,(i,r) in enumerate(clips):
                part=box.adjusted(j*box.width()//len(clips),0,(j+1)*box.width()//len(clips)-box.width()-2,0)
                active=selected and i==self.editor.dialogues.currentRow() and not self.editor.clean_preview
                p.fillRect(part,QColor(("#6659df" if active else "#483bc5") if r["translated"] else "#323859"))
                if part.width()>46:
                    p.setPen(QColor("white"))
                    text=p.fontMetrics().elidedText(r["translated"] or r["original"],Qt.ElideRight,part.width()-8)
                    p.drawText(part,Qt.AlignCenter,text)
        else:
            ready=page.get("processed") or any(not r.get("hidden") and (r.get("background") or r["translated"]) for r in page["regions"])
            p.fillRect(box,QColor("#174d49" if ready else "#1c273b"))
        if row!=1:
            p.setPen(QPen(QColor("#9699ff" if selected else "#2c3a53"),2 if selected else 1))
            p.drawRect(box.adjusted(0,0,-1,-1))
        p.restore()


class ComicImage(QGraphicsPixmapItem):
    def __init__(self,image,runs):
        super().__init__(QPixmap.fromImage(image))
        self.runs=runs
        self.setTransformationMode(Qt.SmoothTransformation)

    def paint(self,painter,option,widget=None):
        super().paint(painter,option,widget)
        eng.draw_text(painter,self.runs)


from comic_interaction import CanvasEditing,LayerEditing


class Canvas(CanvasEditing,QGraphicsView):
    def mousePressEvent(self,e):
        if e.button()==Qt.LeftButton and self.editor.editable():
            point=self.mapToScene(e.position().toPoint())
            if self.editor.brush.mode:
                if e.modifiers() & Qt.AltModifier:self.editor.brush.activate('clone')
                self.editor.brush.start(point)
                return
            if self.editor.drawing:
                self.origin=point
                self.band=self.scene().addRect(QRectF(point,point),QPen(QColor("#8beaff"),2))
                return
            if self.pick(point):return
        super().mousePressEvent(e)

    def mouseMoveEvent(self,e):
        if self.drag:return self.shift_drag(self.mapToScene(e.position().toPoint()))
        if self.editor.brush.live is not None:
            self.editor.brush.move(self.mapToScene(e.position().toPoint()))
            return
        if getattr(self,"band",None):
            self.band.setRect(QRectF(self.origin,self.mapToScene(e.position().toPoint())).normalized())
        else:super().mouseMoveEvent(e)

    def mouseReleaseEvent(self,e):
        if self.drag:
            self.shift_drag(self.mapToScene(e.position().toPoint()))
            i,_,_,_,rect=self.drag
            self.drag=None
            self.editor.commit_rect(i,list(rect.toRect().getRect()))
            self.viewport().update()
            return
        if self.editor.brush.live is not None:
            self.editor.brush.finish()
            return
        if getattr(self,"band",None):
            r=self.band.rect().intersected(self.sceneRect()).toRect()
            self.scene().removeItem(self.band)
            self.band=None
            self.editor.drawing=False
            self.setDragMode(QGraphicsView.ScrollHandDrag)
            if min(r.width(),r.height())>5:self.editor.add_region(list(r.getRect()))
        else:super().mouseReleaseEvent(e)


class ComicPage(LayerEditing,QWidget):
    output=Signal(int,object,str)
    done=Signal(str)

    def __init__(self,shell,exe):
        super().__init__()
        self.shell,self.exe=shell,exe
        self.setObjectName("comic")
        self.setStyleSheet(STYLE)
        from PySide6.QtGui import QShortcut
        for key,action in [("Ctrl+S",self.save),("Ctrl+Z",lambda:self.undo(False)),("Ctrl+Y",lambda:self.undo(True)),("Ctrl+Shift+Z",lambda:self.undo(True))]:
            QShortcut(key,self,activated=lambda fn=action:fn() if self.path and not self.busy and self.stack.currentWidget()==self.work else None,context=Qt.WidgetWithChildrenShortcut)
        self.cfg=QSettings("SD Studio","StoryTranslation")
        self.root=eng.ROOT.parent/"MangaLibrary"
        self.production=None
        self.path=None
        self.data={"pages":[]}
        self.busy=self.sync=self.drawing=False
        self.history,self.future=[],[]
        self.log=[]
        self.reference=""
        self.stop=threading.Event()
        self.output.connect(self.accept_page)
        self.done.connect(self.finish)
        self.timer=QTimer(self,singleShot=True,interval=450)
        self.timer.timeout.connect(self.save)
        layout=box(self,True)
        heading=label("    Dịch truyện","brand")
        heading.setFixedHeight(38)
        layout.addWidget(heading)
        self.stack=QStackedWidget()
        layout.addWidget(self.stack)
        self.catalog=Catalog(self)
        self.stack.addWidget(self.catalog)
        self.work=QWidget()
        self.stack.addWidget(self.work)
        self.build()
        from comic_reading import Reading
        self.reading=Reading(self)
        self.stack.addWidget(self.reading)
        QApplication.instance().installEventFilter(self)

    def button(self,text,icon,fn,w=100,primary=False):
        button=self.shell.button(text,icon,w,34,fn,"create" if primary else "","#c9c3dc")
        if icon:button.setIconSize(QSize(19,19))
        return button

    def menu(self,text,icon,items,w=126):
        b=self.button(text,icon,lambda:None,w)
        m=QMenu(b)
        for name,fn in items:m.addAction(name,fn)
        b.setMenu(m)
        return b

    def strip(self,parent,vertical=False):
        f=QFrame()
        f.setObjectName("strip")
        parent.addWidget(f)
        return f,box(f,vertical,(4,4,4,4),4)

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self,"page_toggle"):
            self.page_toggle.setVisible(self.width()>=1160)
            if self.isVisible() and not self.drawing:QTimer.singleShot(10,self.resize_canvas)


    def build(self):
        layout=box(self.work,True,(6,6,6,5),4)
        top=box(spacing=8)
        layout.addLayout(top)
        top.setContentsMargins(7,0,7,4)
        self.name=QLineEdit()
        self.name.setFixedHeight(34)
        self.name.setMaximumWidth(270)
        self.name.textEdited.connect(lambda:(self.saved.setText("Chưa lưu thay đổi"),self.timer.start()))
        top.addWidget(self.name,1)
        top.addWidget(self.button("Quay lại dự án","back",self.back,130))
        self.project_menu=self.menu("…","",[
            ("Quản lý dự án",self.back),("Dự án mới",self.create),("Mở dự án",self.catalog.browse),
            ("Khôi phục bản tự lưu",self.recover),
            *[(name,lambda key=name:send(key)) for name in
              ("Thiết lập chung","Tài nguyên","Kho video","Kho âm thanh","Kho ảnh","Kho phụ đề")]],44)
        top.addWidget(self.project_menu)
        self.saved=label("Đã lưu","muted")
        top.addWidget(self.saved)
        self.modes=[]
        for i,t in enumerate(["Biên tập","Chế độ xem","Sản xuất video"]):
            b=self.button(t,"",lambda n=i:self.mode(n),[78,98,117][i])
            b.setCheckable(True)
            b.setObjectName("comicTab")
            self.modes.append(b)
            top.addWidget(b)
        self.stop_btn=self.button("Hủy dịch","stop",self.stop.set,98)
        self.stop_btn.hide()
        top.addWidget(self.stop_btn)
        top.addStretch()
        top.addWidget(self.button("Lưu","save",self.save,67))
        self.export_menu=self.menu("Xuất truyện","save",[(t,lambda k=k:self.export(k)) for t,k in
            [("Xuất ảnh trang / toàn bộ","images"),("Sản xuất video MP4","mp4"),("Truyện CBZ","cbz"),("Lời thoại","txt")]],132)
        top.addWidget(self.export_menu)
        self.video_button=self.button("Xuất video","save",lambda:self.production.export(),122,True)
        self.video_button.hide()
        top.addWidget(self.video_button)
        self.export_menu.setObjectName("create")
        self.editor_body=QWidget()
        body=box(self.editor_body,True,(0,0,0,0),4)
        self.body_stack=QStackedWidget()
        self.body_stack.addWidget(self.editor_body)
        layout.addWidget(self.body_stack,1)
        outer=layout
        layout=body
        self.toolbar,bar=self.strip(layout)
        self.toolbar.setFixedHeight(46)
        self.brush=Brush(self)
        bar.setSpacing(4)


        bar.addWidget(self.menu("Thêm truyện","image",[("Ảnh từ đĩa",self.disk),("Thư viện",self.library)],132))
        bar.addWidget(self.menu("Ghép trang","image",[("Ghép trái–phải",lambda:self.merge(False)),("Ghép trên–dưới",lambda:self.merge(True))]))
        for t,icon,fn,w in [("","undo",lambda:self.undo(False),38),("","redo",lambda:self.undo(True),38),
                ("Thêm vùng","add",self.draw,110),("Gốc","",lambda:self.toggle(False),52),("Bản dịch","",lambda:self.toggle(True),83)]:
            if t=="Gốc":bar.addWidget(self.brush.button)
            b=self.button(t,icon,fn,w)
            bar.addWidget(b)
            if t in ("Gốc","Bản dịch"):
                b.setCheckable(True)
                b.setObjectName("comicTab")
                if t=="Gốc":self.original=b
                else:self.translated=b
        self.translated.setChecked(True)
        bar.addStretch()
        bar.addWidget(self.button("Dịch trang","translate",lambda:self.run(False),112,True))
        bar.addWidget(self.button("Dịch toàn bộ","translate",lambda:self.run(True),132,True))
        self.page_toggle=self.button("Trang","image",lambda:self.left.setVisible(self.left.isHidden()),82)
        bar.addWidget(self.page_toggle)
        bar.addWidget(self.button("Thuộc tính","settings",lambda:self.right.setVisible(self.right.isHidden()),111))
        row=box(spacing=5)
        layout.addLayout(row,1)
        self.left,col=self.strip(row,True)
        self.left.setFixedWidth(143)
        self.count=label("Trang · 0")
        col.addWidget(self.count)
        from comic_interaction import PageList,PageDelegate
        self.pages=PageList(self)
        self.pages.setItemDelegate(PageDelegate(self.pages))
        self.pages.verticalScrollBar().valueChanged.connect(self.pages.thumbnails)
        self._thumb_rows=set()
        self.pages.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.pages.setDragDropMode(QAbstractItemView.InternalMove)
        self.pages.setDefaultDropAction(Qt.MoveAction)
        self.pages.setFlow(QListWidget.TopToBottom)
        self.pages.setWrapping(False)
        self.pages.setIconSize(QSize(104,80))
        self.pages.setUniformItemSizes(True)
        self.pages.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.pages.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.pages.setStyleSheet("QListWidget::item{width:110px;padding:1px;border:1px solid #27364e;border-radius:6px;background:#151e2c} QListWidget::item:selected{background:#252c49;border:2px solid #9092ff}")
        self.pages.currentRowChanged.connect(self.select)
        col.addWidget(self.pages,1)
        col.addWidget(self.button("Bỏ trang","delete",self.remove_page,131))
        col.addWidget(self.menu("OCR","captions",[("OCR trang",lambda:self.run(False,True)),("OCR toàn bộ",lambda:self.run(True,True)),("OCR vùng chọn",self.region_ocr)],131))
        col.addWidget(self.button("Nguồn dịch","translate",self.settings,131))
        mid=box(vertical=True,spacing=4)
        row.addLayout(mid,1)
        self.canvas=Canvas()
        self.canvas.editor=self
        self.canvas.setScene(QGraphicsScene(self.canvas))
        self.canvas.setDragMode(QGraphicsView.ScrollHandDrag)
        self.canvas.setRenderHint(QPainter.SmoothPixmapTransform)
        mid.addWidget(self.canvas,1)
        z=box(spacing=6)
        mid.addLayout(z)
        self.position=label("","muted")
        z.addWidget(self.position,1)
        z.addWidget(self.button("Vừa trang","editor-fit",self.fit,109))
        self.zoom_mode="reading"
        self.zoom=QSlider(Qt.Horizontal)
        self.zoom.setFixedWidth(110)
        self.zoom.setRange(5,300)
        self.zoom.valueChanged.connect(self.scale)
        self.zoom.sliderPressed.connect(lambda:setattr(self,"zoom_mode","manual"))
        z.addWidget(self.zoom)
        self.percent=label("50%")
        z.addWidget(self.percent)
        self.right,panel=self.strip(row,True)
        self.right.setFixedWidth(306)
        tabs=QTabWidget()
        tabs.tabBar().setDrawBase(False)
        tabs.setUsesScrollButtons(True)
        panel.addWidget(tabs,1)
        content=QWidget()
        tabs.addTab(content,"Nội dung")
        form=box(content,True,(2,5,2,4),6)
        self.dialogues=QListWidget()
        self.dialogues.setMaximumHeight(95)
        self.dialogues.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.dialogues.setTextElideMode(Qt.ElideRight)
        self.dialogues.setToolTip("Chọn lớp · Ctrl+C/X/V để sao chép, cắt, dán · Delete để xóa")
        self.dialogues.currentRowChanged.connect(self.region)
        form.addWidget(self.dialogues)
        self.fields={}
        for key,title in [("original","Chữ gốc / OCR"),("translated","Bản dịch")]:
            form.addWidget(label(title))
            f=QPlainTextEdit()
            f.setMaximumHeight(100 if key=="original" else 155)
            f.setMinimumHeight(44)
            f.textChanged.connect(self.change)
            self.fields[key]=f
            form.addWidget(f)
        form.addStretch()
        self.outlines=QCheckBox("Hiện lớp chữ / ảnh")
        self.outlines.toggled.connect(self.paint)
        form.addWidget(self.outlines)
        style=QWidget()
        tabs.addTab(style,"Kiểu chữ")
        fmt=QFormLayout(style)
        self.font=QComboBox()
        from PySide6.QtGui import QFontDatabase
        self.font.addItems(QFontDatabase.families())
        self.font.currentIndexChanged.connect(self.change)
        fmt.addRow("Phông chữ",self.font)
        self.align=QComboBox()
        for t,key in [("Trái","left"),("Giữa","center"),("Phải","right")]:self.align.addItem(t,key)
        self.align.currentIndexChanged.connect(self.change)
        fmt.addRow("Căn chữ",self.align)
        self.rotation=QSpinBox()
        self.rotation.setRange(-360,360)
        self.rotation.setSuffix("°")
        self.rotation.valueChanged.connect(self.change)
        fmt.addRow("Góc xoay",self.rotation)
        self.size=QSpinBox()
        self.size.setRange(0,300)
        self.size.setSpecialValueText("Tự động")
        self.size.valueChanged.connect(self.change)
        fmt.addRow("Cỡ chữ",self.size)
        self.bold=QCheckBox("In đậm")
        self.bold.toggled.connect(self.change)
        fmt.addRow(self.bold)
        fmt.addRow(self.button("Màu chữ","text",self.color,115))
        pos=QWidget()
        tabs.addTab(pos,"Vị trí")
        form=QFormLayout(pos)
        self.coords=[]
        for t in ["X","Y","Rộng","Cao"]:
            spin=QSpinBox()
            spin.setRange(0 if len(self.coords)<2 else 1,50000)
            spin.setKeyboardTracking(False)
            spin.valueChanged.connect(self.change)
            form.addRow(t,spin)
            self.coords.append(spin)
        layer=QWidget()
        tabs.addTab(layer,"Lớp")
        form=box(layer,True,(6,6,6,6),6)
        self.hide_text=QCheckBox("Ẩn bản dịch vùng chọn")
        self.hide_text.toggled.connect(self.change)
        form.addWidget(self.hide_text)
        form.addWidget(self.button("Đưa lên trên","editor-layer-up",lambda:self.move(1),170))
        form.addWidget(self.button("Đưa xuống dưới","editor-layer-down",lambda:self.move(-1),170))
        form.addStretch()
        acts=box(spacing=4)
        acts.addWidget(self.button("Thêm vùng","add",self.draw,144))
        acts.addWidget(self.button("Xóa vùng","delete",self.delete_region,144))
        panel.addLayout(acts)
        tl=box(spacing=5)
        layout.addLayout(tl)
        for redo in (False,True):
            b=self.button("","redo" if redo else "undo",lambda flag=redo:self.undo(flag),46)
            b.setToolTip("Làm lại" if redo else "Hoàn tác")
            tl.addWidget(b)
        tl.addWidget(label("Timeline"),1)

        for sign,step in [("−",-24),("+",24)]:
            tl.addWidget(self.button(sign,"",lambda n=step:self.timeline_zoom(n),32))
        self.collapse=self.button("Thu gọn","",self.toggle_timeline,77)
        tl.addWidget(self.collapse)
        self.clean_preview=False
        self.timeline=Tracks(3,0)
        self.timeline.setItemDelegate(TrackPainter(self))
        self.timeline.horizontalScrollBar().valueChanged.connect(self.pages.thumbnails)
        t=self.timeline
        t.setVerticalHeaderLabels(["Trang","Lời thoại","Nền sạch"])
        t.verticalHeader().setFixedWidth(100)
        t.verticalHeader().setDefaultAlignment(Qt.AlignLeft|Qt.AlignVCenter)
        t.verticalHeader().setDefaultSectionSize(32)
        t.verticalHeader().setSectionResizeMode(QHeaderView.Fixed)
        t.horizontalHeader().hide()
        t.horizontalHeader().setDefaultSectionSize(190)
        t.setIconSize(QSize(23,27))
        t.setShowGrid(False)
        t.setEditTriggers(QAbstractItemView.NoEditTriggers)
        t.setSelectionMode(QAbstractItemView.SingleSelection)
        t.setSelectionBehavior(QAbstractItemView.SelectColumns)
        t.setFixedHeight(109)
        t.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
        t.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        t.setStyleSheet("""
        QTableWidget{background:#0b1019;color:#edf2ff;border:0}
        QHeaderView::section{background:#0e141f;color:#e3eafe;border:none;padding-left:4px}
        QTableWidget::item{margin:1px 2px;background:#151e2e;border:1px solid #293750;padding-left:4px}
        QTableWidget::item:selected{border:2px solid #8e94ff;background:#202944;color:white}
        QScrollBar:horizontal{height:8px;background:#0b1019}
        QScrollBar::handle:horizontal{background:#394b68;min-width:30px;border-radius:4px}
        QScrollBar::add-page:horizontal,QScrollBar::sub-page:horizontal{background:transparent}
        QScrollBar::add-line:horizontal,QScrollBar::sub-line:horizontal{width:0}
        """)
        t.cellClicked.connect(self.track_click)
        t.cellActivated.connect(self.track_click)
        t.currentCellChanged.connect(lambda row,col,*_:self.pages.setCurrentRow(col) if col>=0 and col!=self.pages.currentRow() else None)
        layout.addWidget(t)
        foot=box(spacing=5)
        outer.addLayout(foot)
        self.status=label("Tạo dự án hoặc thêm trang truyện để bắt đầu.","muted")
        self.status.setMinimumWidth(0)
        foot.addWidget(self.status,1)
        foot.addWidget(self.button("Phím tắt","",self.shortcuts_help,87))
        foot.addWidget(self.button("Nhật ký","review",lambda:self.info("\n".join(self.log[-30:]) or "Chưa có tác vụ."),97))


    def shortcuts_help(self):
        QMessageBox.information(self,"Phím tắt · Dịch truyện",
            "Ctrl+N / O / S   Tạo, mở, lưu dự án\nCtrl+Z / Ctrl+Shift+Z   Hoàn tác, làm lại\n"
            "Ctrl+C / X / V   Sao chép, cắt, dán lớp\nDelete   Xóa lớp đã chọn\n"
            "Phím mũi tên   Di chuyển 1 px, giữ Shift để đi 10 px\n"
            "Ctrl+0   Vừa trang\nCtrl + lăn chuột hoặc + / −   Thu phóng\n"
            "B / E / I   Cọ, tẩy, lấy mẫu\n1 / 2 / 3   Tròn, vuông, mềm\n"
            "C   Chọn màu cọ\n[ / ]   Cỡ cọ\nEsc   Thoát cọ hoặc chế độ xem")

    def info(self,message):
        QMessageBox.information(self,"Dịch truyện",str(message))

    def create(self):
        d=QDialog(self)
        d.setWindowTitle("Tạo dự án truyện")
        d.resize(520,285)
        form=box(d,True,(20,20,20,20),10)
        name=QLineEdit("Truyện mới")
        name.selectAll()
        dest=QLineEdit(str(eng.ROOT))
        for title,field in [("Tên dự án",name),("Thư mục lưu",dest)]:
            form.addWidget(label(title))
            field.setFixedHeight(34)
            row=box(spacing=8)
            row.addWidget(field)
            if field==dest:
                row.addWidget(self.button("Chọn…","",lambda:dest.setText(QFileDialog.getExistingDirectory(d,"Thư mục lưu") or dest.text()),72))
            form.addLayout(row)
        note=label("Dự án .rcomic được lưu ngay khi tạo. Ảnh đi kèm nằm trong thư mục .assets bên cạnh.","muted")
        note.setWordWrap(True)
        form.addWidget(note)
        row=box(spacing=8)
        row.addStretch()
        row.addWidget(self.button("Hủy","",d.reject,65))
        row.addWidget(self.button("Tạo và mở","",d.accept,104,True))
        form.addLayout(row)
        if d.exec():self.new(name.text(),Path(dest.text()))

    def new(self,title,parent=eng.ROOT):
        import re
        if self.busy or not self.save():return False
        title=title.strip()
        name=re.sub(r'[\\/:*?"<>|]',"_",title)[:100].strip(". ")
        if not name:return False
        path=parent/(name+".rcomic")
        i=1
        while path.exists() or path.with_suffix(".assets").exists():
            i+=1
            path=parent/f"{name} ({i}).rcomic"
        try:
            path.parent.mkdir(parents=True,exist_ok=True)
            path.with_suffix(".assets").mkdir()
            path.write_text(json.dumps(dict(format="sd-comic",version=1,title=title,pages=[])),encoding="utf8")
        except OSError as e:
            self.info(e)
            return False
        return self.open(path)

    def open(self,path):
        if self.busy or not self.save():return False
        if self.stack.currentWidget()==self.reading:self.mode(0)
        try:
            if path.suffix==".rcomicclone":
                files=json.loads(Path(str(path)+".pages.json").read_text("utf-8-sig"))
                if self.new(path.stem):self.add(files)
                return True
            assets=path.with_suffix(".assets")
            try:
                data=doc.read_json(path)
                if data.get("format")=="sd-comic":doc.validate(data,assets)
            except (ValueError,OSError,KeyError,TypeError,AttributeError):
                backup=path.with_suffix(".autosave")
                if not backup.is_file():raise
                data=doc.validate(doc.read_json(backup),assets)
                if QMessageBox.question(self,"Khôi phục dự án","Tệp lỗi. Giữ bản lỗi riêng và khôi phục từ bản tự lưu?")!=QMessageBox.Yes:return False
                if path.exists():shutil.copyfile(path,path.with_suffix("."+uuid.uuid4().hex+".damaged"))
                tmp=path.with_suffix(".recovery.tmp")
                shutil.copyfile(backup,tmp)
                tmp.replace(path)
            if data.get("format")!="sd-comic":
                path,data=doc.import_project(path,data,eng.ROOT)
                assets=path.with_suffix(".assets")
        except Exception as e:
            self.info(e)
            return False
        if not self.end_video():return False
        self.path,self.data,self.assets=path,data,assets
        self.name.setText(data["title"])
        self.log.clear()
        self.reference=""
        self.saved.setText("Đã lưu")
        self.status.setText(f"Đã mở {data['title']} · {len(data['pages'])} trang" if data["pages"] else "Thêm trang truyện để bắt đầu.")
        if data.get("video_warnings"):self.status.setText("Chưa chuyển được · "+", ".join(data["video_warnings"]))
        self.history.clear()
        self.future.clear()
        self.cfg.setValue("recent",([str(path)]+[f for f in self.cfg.value("recent",[],list) if f!=str(path)])[:100])
        self.stack.setCurrentWidget(self.work)
        self.mode(0)
        self.populate(data.get("current",0))
        return True

    def recover(self):
        if not self.path or self.busy:return
        backup=self.path.with_suffix(".autosave")
        if not backup.is_file():return self.info("Chưa có bản tự lưu trước đó.")
        try:
            saved=doc.validate(doc.read_json(backup),self.assets)
            if QMessageBox.question(self,"Khôi phục bản tự lưu","Khôi phục thay đổi trước lần lưu gần nhất?")!=QMessageBox.Yes:return
            self.snapshot()
            self.data=saved
            self.name.setText(saved["title"])
            self.populate(saved.get("current",0))
            self.save()
        except (ValueError,OSError,KeyError,TypeError,AttributeError) as exc:self.info(exc)

    def save(self):
        self.timer.stop()
        if not self.path:return True
        if self.production:self.data["video_position"]=int(self.production.position)
        if self.production and (self.production.dirty or self.production.project.name!=self.name.text()) and not self.production.save():return False
        try:
            current=self.reading.strip.anchor()[0] if self.stack.currentWidget()==self.reading else self.pages.currentRow()
            self.data.update(title=self.name.text().strip() or self.path.stem,current=max(current,0))
            tmp=self.path.with_suffix(".rcomic.tmp")
            content=json.dumps(self.data,ensure_ascii=False,indent=2).encode("utf8")
            if len(content)>16*1024*1024:raise ValueError("Dự án vượt 16 MB. Hãy tách bớt trang trước khi lưu.")
            tmp.write_bytes(content)
            if self.path.exists():
                old=doc.read_json(self.path)
                if old["pages"]!=self.data["pages"] or old["title"]!=self.data["title"] or old.get("review_scripts")!=self.data.get("review_scripts"):
                    backup=self.path.with_suffix(".autosave.tmp")
                    shutil.copyfile(self.path,backup)
                    backup.replace(self.path.with_suffix(".autosave"))
            tmp.replace(self.path)
            self.saved.setText("Đã lưu")
            return True
        except (OSError,ValueError,KeyError,TypeError) as e:
            self.saved.setText("Lỗi lưu")
            self.status.setText(str(e))
            return False

    def back(self):
        if self.stack.currentWidget()==self.reading:self.mode(0)
        if not self.busy and self.save() and self.end_video():
            self.path=None
            self.catalog.refresh()
            self.stack.setCurrentWidget(self.catalog)

    def disk(self):
        paths=QFileDialog.getOpenFileNames(self,"Thêm truyện","","Ảnh (*.png *.jpg *.jpeg *.webp *.bmp)")[0]
        if paths:self.add(sorted(paths,key=lib.natural))

    def library(self):
        d=QDialog(self)
        d.setWindowTitle("Thêm truyện · Thư viện manga")
        d.resize(900,600)
        form=box(d,True,(20,20,20,20),12)
        form.addWidget(label("Thêm chương từ thư viện","recent"))
        form.addWidget(label("Chọn chương đã tải đủ để thêm toàn bộ ảnh vào dự án đang mở. Thứ tự trang được giữ nguyên."))
        search=QLineEdit()
        search.setPlaceholderText("Tìm tên truyện hoặc chương…")
        search.setFixedHeight(34)
        form.addWidget(search)
        tree=QTreeWidget()
        tree.setHeaderLabels(["Truyện / chương","Số trang","Trạng thái"])
        tree.header().setSectionResizeMode(0,QHeaderView.Stretch)
        form.addWidget(tree)
        items=[]
        for folder,data in lib.inventory(lib.roots(self.root,*self.shell.manga.roots())):
            pics=lib.files(folder,data)
            it=QTreeWidgetItem([data["book"]["title"]+" · "+data["chapter"]["title"],
                f'{len(pics)}/{data["total"]}',"Đã tải đủ" if len(pics)==data["total"] else "Chưa đủ"])
            tree.addTopLevelItem(it)
            it.setCheckState(0,Qt.Unchecked)
            it.setDisabled(not pics or len(pics)!=data["total"])
            items.append((it,pics))
        search.textChanged.connect(lambda q:[it.setHidden(q.casefold() not in it.text(0).casefold()) for it,_ in items])
        row=box(spacing=8)
        form.addLayout(row)
        status=label("")
        row.addWidget(status,1)
        add=self.button("Thêm chương đã chọn","add",d.accept,195,True)
        row.addWidget(add)
        row.addWidget(self.button("Đóng","",d.reject,68))
        paths=[]
        def update():
            paths[:]=[f for it,pics in items if it.checkState(0)==Qt.Checked for f in pics]
            left=500-len(self.data["pages"])
            status.setText(f"{len(paths)} trang · Có thể thêm {left} trang")
            add.setEnabled(0<len(paths)<=left)
        tree.itemChanged.connect(update)
        update()
        if d.exec():self.add(paths)

    def add(self,files):
        import hashlib
        if self.busy:return
        seen={p["image"] for p in self.data["pages"]}
        new=[]
        try:
            for f in files:
                src=Path(f)
                name=hashlib.sha256(src.read_bytes()).hexdigest()+src.suffix.lower()
                if name in seen:continue
                if len(self.data['pages'])+len(new)>=500:raise ValueError("Mỗi dự án tối đa 500 trang.")
                doc.dimensions(src)
                if QImage(str(src)).isNull():raise ValueError("Không đọc được "+src.name)
                seen.add(name)
                shutil.copyfile(src,self.assets/name)
                new.append(dict(image=name,regions=[]))
        except Exception as e:
            self.info(e)
            return
        if new:
            self.snapshot()
            self.data["pages"].extend(new)
            self.populate(len(self.data['pages'])-len(new))
            self.save()
        self.status.setText(f"Đã thêm {len(new)} trang · Bỏ qua {len(files)-len(new)} ảnh trùng.")

    def selected_pages(self):
        selected=sorted(i.row() for i in self.pages.selectedIndexes())
        return selected or ([self.pages.currentRow()] if self.editable() else [])

    def merge(self,vertical):
        if not self.editable():return
        pages=self.data["pages"]
        indexes=self.selected_pages()
        if len(indexes)<2:return self.info("Giữ Ctrl hoặc Shift để chọn ít nhất hai trang cần ghép.")
        if len(pages)>=500:return self.info("Mỗi dự án tối đa 500 trang.")
        try:
            new=doc.merge([pages[i] for i in indexes],self.assets,vertical)
        except (ValueError,OSError) as exc:return self.info(exc)
        self.snapshot()
        pages.append(new)
        self.populate(len(pages)-1)
        self.save()

    def snapshot(self):
        self.history=(self.history+[copy.deepcopy(self.data["pages"])])[-20:]
        self.future.clear()

    def undo(self,redo):
        if self.production:return self.production.redo() if redo else self.production.undo()
        if self.busy:return
        source,dest=(self.future,self.history) if redo else (self.history,self.future)
        if source:
            dest.append(self.data["pages"])
            self.data["pages"]=source.pop()
            self.populate(self.pages.currentRow())
            self.save()

    def remove_page(self):
        if self.editable():
            indexes=self.selected_pages()
            if len(indexes)>1 and QMessageBox.question(self,"Bỏ trang",f"Bỏ {len(indexes)} trang đã chọn?")!=QMessageBox.Yes:return
            self.snapshot()
            for n in reversed(indexes):self.data["pages"].pop(n)
            self.populate(indexes[0])
            self.save()

    def image(self,page):
        return QImage(str(self.assets/page["image"]))

    def populate(self,n):
        self.canvas.drag=None
        self.pages.blockSignals(True)
        self.timeline.blockSignals(True)
        self._thumb_rows.clear()
        self.pages.clear()
        self.timeline.clearContents()
        self.timeline.setColumnCount(len(self.data["pages"]))
        for i,page in enumerate(self.data["pages"],1):
            self.pages.addItem(QListWidgetItem(f"Trang {i:03}"))
            self.update_track(i-1)
        self.count.setText(f"Trang · {self.pages.count()}")
        self.pages.blockSignals(False)
        self.timeline.blockSignals(False)
        if self.pages.count():self.pages.setCurrentRow(min(max(n,0),self.pages.count()-1))
        else:self.select(-1)
        QTimer.singleShot(0,self.pages.thumbnails)

    def toggle_timeline(self):
        visible=self.timeline.isHidden()
        self.timeline.setVisible(visible)
        self.collapse.setText("Thu gọn" if visible else "Mở rộng")
        QTimer.singleShot(0,self.resize_canvas)

    def timeline_zoom(self,step):
        header=self.timeline.horizontalHeader()
        header.setDefaultSectionSize(max(116,min(380,header.defaultSectionSize()+step)))
        if self.timeline.currentItem():self.timeline.scrollToItem(self.timeline.currentItem())

    def update_track(self,n):
        if n<0 or n>=self.timeline.columnCount():return
        regs=[r for r in self.data["pages"][n]["regions"] if not r.get("hidden")]
        count=sum(bool(r["translated"]) for r in regs)
        for row,value in enumerate([f"Trang {n+1:03}",f"{count}/{len(regs)} lời thoại" if regs else "",
                                    f"{len(regs)} vùng" if regs else ""]):
            item=self.timeline.item(row,n)
            if item is None:
                item=QTableWidgetItem()
                if row==0:item.setIcon(self.pages.item(n).icon())
                self.timeline.setItem(row,n,item)
            item.setText(value)
            item.setToolTip(["Mở trang","Xem bản dịch","Xem nền đã xóa chữ"][row])

    def track_click(self,row,col):
        self.pages.setCurrentRow(col)
        if row==2:
            if self.brush.mode:self.brush.activate(None)
            self.position.setText(f"Trang {col+1:03} / {self.pages.count():03} · Nền sạch")
            self.clean_preview=True
            self.original.setChecked(False)
            self.translated.setChecked(False)
            self.paint()
        else:
            self.toggle(True)
            if row==1:
                clips=[i for i,r in enumerate(self.regions()) if not r.get("hidden")]
                if clips:
                    i=clips[int(getattr(self.timeline,"fraction",0)*len(clips))]
                    self.dialogues.setCurrentRow(i)
                    self.canvas.ensureVisible(QRectF(*self.regions()[i]["rect"]),25,25)

    def editable(self):
        return self.pages.currentRow()>=0 and not self.busy

    def regions(self):
        i=self.pages.currentRow()
        return self.data["pages"][i]["regions"] if i>=0 else []

    def select(self,n):
        if self.brush.mode:self.brush.activate(None)
        if self.clean_preview:
            self.clean_preview=False
            self.translated.setChecked(True)
        if n>=0 and self.timeline.currentColumn()!=n:self.timeline.setCurrentCell(0,n)
        self.position.setText(f"Trang {n+1:03} / {self.pages.count():03}")
        self.drawing=False
        self.canvas.setDragMode(QGraphicsView.ScrollHandDrag)
        self.canvas.drag=None
        if n>=0:doc.ensure(self.page(),self.assets)
        self.source=self.image(self.data["pages"][n]) if n>=0 else QImage()
        self.populate_regions()
        self.resize_canvas()
        self.canvas.verticalScrollBar().setValue(0)

    def populate_regions(self,n=0):
        self.canvas.drag=None
        self.dialogues.blockSignals(True)
        self.dialogues.clear()
        for i,r in enumerate(self.regions()):
            self.dialogues.addItem(f'{i+1:02}   '+(r["translated"] or r["original"] or "Vùng mới"))
        if self.pages.currentRow()>=0:
            for j,p in enumerate(self.page()["panels"]):
                self.dialogues.addItem(f"Ảnh {j+1}"+(" · Ẩn" if p.get("hidden") else ""))
        self.dialogues.blockSignals(False)
        if self.dialogues.count():self.dialogues.setCurrentRow(max(0,min(n,self.dialogues.count()-1)))
        else:self.region(-1)

    def region(self,n):
        self.sync=True
        r=self.layers()[n] if n>=0 else {}
        panel="image" in r
        self.rotation.setValue(round(r.get("rotation",0)))
        self.align.setCurrentIndex(self.align.findData(r.get("align","center")))
        for w in [self.font,self.size,self.bold,self.align,self.rotation]:w.setEnabled(n>=0 and not panel)
        self.hide_text.setText("Ẩn lớp ảnh" if panel else "Ẩn bản dịch vùng chọn")
        if r.get("font") and self.font.findText(r["font"])<0:self.font.addItem(r["font"])
        for k,f in self.fields.items():
            f.setPlainText(r.get(k,""))
            f.setEnabled(n>=0 and not panel)
        self.font.setCurrentText(r.get("font","Segoe UI"))
        self.size.setValue(r.get("size",0))
        self.bold.setChecked(r.get("bold",True))
        self.hide_text.setChecked(r.get("hidden",False))
        for spin,v in zip(self.coords,r.get("rect",[0,0,1,1])):spin.setValue(v)
        self.sync=False
        self.paint()

    def change(self):
        n=self.dialogues.currentRow()
        if self.sync or n<0 or not self.editable():return
        if n>=len(self.regions()):
            return self.commit_rect(n,[s.value() for s in self.coords],self.hide_text.isChecked())
        if self.sender() in self.coords:
            return self.commit_rect(n,[s.value() for s in self.coords])
        if self.sender() is self.fields["translated"] and self.hide_text.isChecked():
            self.hide_text.blockSignals(True)
            self.hide_text.setChecked(False)
            self.hide_text.blockSignals(False)
        if not self.timer.isActive():self.snapshot()
        r=self.regions()[n]
        if self.sender() is self.hide_text:r["manual_visibility"]=True
        r.update(font=self.font.currentText(),size=self.size.value(),bold=self.bold.isChecked(),
            rotation=self.rotation.value(),align=self.align.currentData(),
            rect=[s.value() for s in self.coords],hidden=self.hide_text.isChecked())
        for k,f in self.fields.items():r[k]=f.toPlainText()
        self.dialogues.item(n).setText(f'{n+1:02}   '+(r["translated"] or r["original"]))
        self.saved.setText("Chưa lưu thay đổi")
        self.timer.start()
        self.paint()

    def draw(self):
        if not self.editable():return
        if self.brush.mode:self.brush.activate(None)
        self.drawing=True
        self.canvas.setDragMode(QGraphicsView.NoDrag)
        self.status.setText("Kéo trên ảnh để tạo vùng thoại.")

    def add_region(self,rect):
        self.snapshot()
        self.regions().append(dict(rect=rect,lines=[rect.copy()],original="",translated="",panel_id=self.panel_for(rect)))
        self.populate_regions(len(self.regions())-1)
        self.save()

    def delete_region(self):
        i=self.dialogues.currentRow()
        if 0<=i<len(self.regions()):
            self.snapshot()
            self.regions().pop(i)
            self.populate_regions()
            self.save()

    def color(self):
        i=self.dialogues.currentRow()
        if 0<=i<len(self.regions()):
            c=QColorDialog.getColor(parent=self)
            if c.isValid():
                self.snapshot()
                self.regions()[i]["color"]=c.name()
                self.paint()
                self.save()

    def move(self,step):
        i=self.dialogues.currentRow()
        regs=self.regions()
        if i>=len(regs):
            page=copy.deepcopy(self.page())
            j=i-len(regs)
            panels=page["panels"]
            if 0<=j+step<len(panels):
                panels.insert(j+step,panels.pop(j))
                self.apply_panels(page,i+step)
            return
        if i>=0 and 0<=i+step<len(regs):
            self.snapshot()
            regs.insert(i+step,regs.pop(i))
            self.populate_regions(i+step)
            self.save()

    def toggle(self,translated):
        if not translated and self.brush.mode:self.brush.activate(None)
        self.position.setText(f"Trang {self.pages.currentRow()+1:03} / {self.pages.count():03}")
        self.clean_preview=False
        self.original.setChecked(not translated)
        self.translated.setChecked(translated)
        self.paint()

    def paint(self):
        scene=self.canvas.scene()
        self.canvas.band=None
        scene.clear()
        if not hasattr(self,"source") or self.source.isNull():return
        im,runs=eng.prepare(self.source,self.regions(),self.clean_preview,self.assets,self.data['pages'][self.pages.currentRow()]) if self.translated.isChecked() or self.clean_preview else (self.source,[])
        if self.translated.isChecked() or self.clean_preview:
            eng.composite(im,self.data["pages"][self.pages.currentRow()],self.assets)
        self.display_image=im
        scene.addItem(ComicImage(im,runs))
        scene.setSceneRect(QRectF(im.rect()))
        self.update_track(self.pages.currentRow())
        self.timeline.viewport().update()

    def scale(self,v):
        self.canvas.resetTransform()
        if hasattr(self,"source") and not self.source.isNull():
            factor=max(1,self.canvas.viewport().width()-20)*1.4/self.source.width()*v/100
            self.canvas.scale(factor,factor)
        self.percent.setText(str(v)+"%")

    def resize_canvas(self):
        if self.zoom_mode!="manual":self.zoom.setValue(50)
        self.scale(self.zoom.value())

    def fit(self):
        self.zoom_mode="fit"
        self.resize_canvas()
        self.canvas.verticalScrollBar().setValue(0)

    def end_video(self):
        video=self.production
        if not video:return True
        if video.pending or video.voice_job or video.subtitle_job:
            self.info("Chờ tác vụ video hoàn tất.")
            return False
        if not video.save() or not video.close():return False
        video.message.stop()
        self.body_stack.removeWidget(video)
        video.deleteLater()
        self.production=None
        return True

    def mode(self,i):
        if self.stack.currentWidget()==self.reading and i!=1:
            self.reading.leave()
            self.stack.setCurrentWidget(self.work)
        if i==1:
            if self.stack.currentWidget()==self.reading:return
            if not self.editable() or not self.save() or not self.end_video():
                self.modes[1].setChecked(False)
                self.info("Thêm trang truyện và lưu dự án trước khi đọc.")
                return
            if self.brush.mode:self.brush.activate(None)
            self.stack.setCurrentWidget(self.reading)
            self.reading.enter()
            return
        if i==2 and not self.production:
            if not self.editable() or not self.save():
                self.info("Thêm trang truyện và lưu dự án trước khi sản xuất video.")
                self.modes[2].setChecked(False)
                return
            try:
                from comic_production import Production,prepare
                self.production=Production(self,*prepare(self))
                self.body_stack.addWidget(self.production)
                self.status.setText("Ảnh tĩnh mặc định · Tự thêm hiệu ứng khi cần.")
            except Exception as exc:
                self.modes[2].setChecked(False)
                self.info(exc)
                return
        elif i!=2 and not self.end_video():
            self.modes[i].setChecked(False)
            return
        self.body_stack.setCurrentWidget(self.production if i==2 else self.editor_body)
        self.export_menu.setVisible(i!=2)
        self.video_button.setVisible(i==2)
        for n,b in enumerate(self.modes):b.setChecked(i==n)
        for w in [self.left,self.right,self.toolbar]:w.setVisible(i==0)
        self.timeline.setVisible(i==0 and self.collapse.text()=="Thu gọn")
        QTimer.singleShot(40,self.resize_canvas)

    def settings(self):
        d=QDialog(self)
        d.setWindowTitle("Nguồn dịch")
        d.setObjectName("translationOptions")
        d.setMinimumWidth(552)
        d.setStyleSheet("""
        QDialog#translationOptions {background-color:#101723;color:#eff4ff}
        QDialog#translationOptions QLabel,QDialog#translationOptions QCheckBox {
            color:#e5edff;background:transparent;font-size:13px;spacing:8px}
        QDialog#translationOptions QLabel#heading {font-size:21px;font-weight:700;color:#f4f7ff}
        QDialog#translationOptions QLabel#hint {color:#a6b9d4;font-size:12px}
        QDialog#translationOptions QLineEdit,QDialog#translationOptions QComboBox {
            color:#f0f5ff;background:#1c283b;border:1px solid #354969;border-radius:8px;
            padding:0 10px;font-size:13px;min-height:34px}
        QDialog#translationOptions QLineEdit:focus,QDialog#translationOptions QComboBox:focus {
            border:1px solid #898bff}
        QComboBox QAbstractItemView {color:#e5edff;background:#192335;selection-background-color:#393e70}
        """)
        layout=QFormLayout(d)
        layout.setContentsMargins(22,18,22,17)
        layout.setVerticalSpacing(10)
        layout.setHorizontalSpacing(25)
        layout.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        layout.setLabelAlignment(Qt.AlignLeft|Qt.AlignVCenter)
        layout.addRow(label("Nguồn dịch","heading"))
        opts={}
        for key,title,items in [
            ("engine","OCR",["RapidOCR","Manga OCR 48px","Windows"]),
            ("method","Xóa chữ",["fast","lama","flat"]),
            ("source","Ngôn ngữ gốc",["auto","en","ja","zh-CN","ko","fr","vi"]),
            ("target","Ngôn ngữ đích",["vi","en","ja","zh-CN","ko","fr"])]:
            c=QComboBox()
            names={"fast":"Phục hồi nhanh · OpenCV","lama":"LaMa · CPU trên máy","flat":"Nền đồng màu","auto":"Tự động","en":"Tiếng Anh","vi":"Tiếng Việt","ja":"Tiếng Nhật","zh-CN":"Tiếng Trung","ko":"Tiếng Hàn","fr":"Tiếng Pháp"}
            for v in items:c.addItem(names.get(v,v),v)
            c.setCurrentIndex(max(0,c.findData(self.cfg.value(key,items[0]))))
            opts[key]=c
            layout.addRow(title,c)
        effects=QCheckBox("Dịch cả từ tượng thanh")
        effects.setChecked(self.cfg.value("effects",False,type=bool))
        layout.addRow("",effects)
        ref=QLineEdit(self.reference)
        ref.setPlaceholderText("Tệp .rcomic cùng ngôn ngữ đích")
        ref.setClearButtonEnabled(True)
        row=box(spacing=5)
        row.addWidget(ref,1)
        def choose():
            path=QFileDialog.getOpenFileName(d,"Chọn bản đã duyệt",str(eng.ROOT),"SD Studio (*.rcomic)")[0]
            if path:ref.setText(path)
        row.addWidget(self.button("Chọn…","",choose,72))
        layout.addRow("Bản đã duyệt",row)
        for note in ("Bản đã duyệt là tùy chọn và chỉ áp dụng trong lần mở dự án này.",
                     "OCR và phục hồi nền chạy trên máy. Nguồn dịch lấy từ Thiết lập chung."):
            hint=label(note,"hint")
            hint.setWordWrap(True)
            layout.addRow(hint)
        actions=box(spacing=8)
        actions.addStretch()
        if hasattr(self.shell,"open_settings"):
            actions.addWidget(self.button("Thiết lập nguồn dịch","settings",lambda:(d.reject(),self.shell.open_settings(2)),177))
        actions.addWidget(self.button("Đóng","",d.reject,78))
        actions.addWidget(self.button("Lưu","save",d.accept,90,True))
        layout.addRow(actions)
        if d.exec():
            self.cfg.setValue("effects",effects.isChecked())
            self.reference=ref.text().strip()
            for k,c in opts.items():self.cfg.setValue(k,c.currentData())

    def region_ocr(self):
        if 0<=self.dialogues.currentRow()<len(self.regions()):self.run(False,True,self.dialogues.currentRow())
        else:self.info("Chọn hoặc vẽ một vùng trước.")

    def run(self,all_pages,ocr=False,region=-1):
        if not self.editable():return
        ids=list(range(self.pages.count())) if all_pages else [self.pages.currentRow()]
        src=self.cfg.value("source","auto")
        tgt=self.cfg.value("target","vi")
        engine=self.cfg.value("engine","RapidOCR")
        method=self.cfg.value("method","fast")
        effects=self.cfg.value("effects",False,type=bool)
        try:memory=eng.reviewed_phrases(self.reference) if not ocr else {}
        except Exception as error:return self.info(error)
        mode,provider=eng.route()
        message=f"{engine} · {len(ids)} trang\n"
        message+=("Thay nội dung vùng đã chọn bằng kết quả OCR mới." if region>=0 else "Nhận dạng lại sẽ thay các vùng và lời dịch hiện có.") if ocr else f"{provider} · {src} → {tgt}\nChỉ gửi văn bản và ngữ cảnh cho nguồn dịch. Giữ nguyên lời đã dịch."
        if memory:message+=f"\nĐối chiếu {len(memory)} câu đã duyệt trước khi gửi dịch."
        if QMessageBox.question(self,"OCR" if ocr else "Dịch truyện",message+"\nTiếp tục?")!=QMessageBox.Yes:return
        self.snapshot()
        self.stop.clear()
        self.busy=True
        if self.brush.mode:self.brush.activate(None)
        self.stop_btn.show()
        self.project_menu.setEnabled(False)
        self.timeline.setDisabled(True)
        self.status.setToolTip("")
        for w in [self.toolbar,self.left,self.right]:w.setDisabled(True)
        self.status.setText("Đang nhận dạng…")
        tasks=[(i,self.assets/self.data["pages"][i]["image"],copy.deepcopy(self.data["pages"][i]["regions"])) for i in ids]
        def job():
            count=failed=0
            for i,path,regs in tasks:
                if self.stop.is_set():break
                try:
                    if region>=0:
                        with tempfile.TemporaryDirectory() as tmp:
                            pic=Path(tmp)/"crop.png"
                            QImage(str(path)).copy(*regs[region]["rect"]).save(str(pic))
                            lines=eng.recognize(pic,src,engine)
                            if not lines:raise ValueError("Không tìm thấy chữ trong vùng.")
                            regs[region].update(original=" ".join(r["original"] for r in lines),translated="")
                    else:regs=eng.process(path,regs,src,tgt,ocr,engine,method,effects,memory,self.exe,mode)
                    self.output.emit(i,regs,"")
                    count+=1
                except Exception as e:
                    failed+=1
                    self.output.emit(i,None,str(e))
            self.done.emit(("Đã dừng" if self.stop.is_set() else "Đã xử lý")+f" · {count}/{len(ids)} trang · {failed} lỗi")
        threading.Thread(target=job,daemon=True).start()

    def accept_page(self,i,regs,error):
        if regs is not None:
            self.data["pages"][i]["regions"]=regs
            page=self.data["pages"][i]
            doc.ensure(page,self.assets)
            for r in regs:
                point=QRectF(*r["rect"]).center()
                for panel in reversed(page["panels"]):
                    if not panel.get("hidden") and QRectF(*panel["rect"]).contains(point):
                        r["panel_id"]=panel["id"]
                        break
            self.data["pages"][i]["processed"]=True
            self.update_track(i)
            self.timeline.viewport().update()
            self.timeline.scrollToItem(self.timeline.item(0,i))
            if self.pages.currentRow()==i:self.populate_regions()
            if not self.save():
                error="Không lưu được dự án"
                self.stop.set()
        message=f"Trang {i+1}/{self.pages.count()} · "+(error or f"{len(regs)} vùng chữ")
        self.log.append(message)
        self.status.setText(message[:120])
        self.status.setToolTip(message)

    def finish(self,message):
        self.busy=False
        self.project_menu.setEnabled(True)
        self.timeline.setEnabled(True)
        self.stop_btn.hide()
        for w in [self.toolbar,self.left,self.right]:w.setEnabled(True)
        self.log.append(message)
        self.status.setText(message)
        self.status.setToolTip(message)
        self.toggle(True)
        self.timeline.scrollToItem(self.timeline.currentItem())

    def export(self,kind):
        if not self.editable():return
        if kind=="mp4":return self.mode(2)
        if kind=="images":
            choice,ok=QInputDialog.getItem(self,"Xuất ảnh","Phạm vi",["Trang hiện tại","Toàn bộ ảnh PNG"],0,False)
            if not ok:return
            kind="page" if choice=="Trang hiện tại" else "png"
        if kind=="png":dest=QFileDialog.getExistingDirectory(self,"Thư mục xuất ảnh")
        else:
            ext="png" if kind=="page" else kind
            dest=QFileDialog.getSaveFileName(self,"Xuất truyện",str(self.path.with_suffix("."+ext)),f"{ext.upper()} (*.{ext})")[0]
        if not dest:return
        seconds=4
        try:
            scale=1
            if kind in ("png","cbz","page"):
                choice,ok=QInputDialog.getItem(self,"Độ phân giải","Kích thước ảnh",["2× · Vẽ chữ độ nét cao","1× · Kích thước gốc"],0,False)
                if not ok:return
                scale=2 if choice.startswith("2") else 1
            self.write_export(kind,Path(dest),seconds,scale)
            self.status.setText("Đã xuất · "+dest)
        except Exception as e:self.info(e)

    def write_export(self,kind,dest,seconds=4,scale=1):
        if kind=="mp4":
            from comic_production import prepare,export_timeline
            if not self.save():raise OSError("Lưu dự án thất bại.")
            from export_options import ExportOptions
            return export_timeline(prepare(self)[1],dest,ExportOptions(sample_rate=44100))
        pages=self.data["pages"]
        if kind=="txt":
            dest.write_text("\n\n".join(f'Trang {n}\n'+"\n".join(r["original"]+" → "+r["translated"] for r in p["regions"]) for n,p in enumerate(pages,1)),encoding="utf8")
            return
        with tempfile.TemporaryDirectory() as tmp:
            if kind=="page":pages=[pages[self.pages.currentRow()]]
            for i,page in enumerate(pages,1):
                pic=eng.render(self.image(page),page["regions"],scale=scale,assets=self.assets,page=page)
                file=Path(tmp)/f"{i:04}.png"
                if kind=="png":file=dest/file.name
                if kind=="page":file=dest
                if kind=="png" and file.exists():raise FileExistsError(file)
                if not pic.save(str(file),"PNG"):raise OSError(f"Lỗi ghi {file}")
            if kind=="cbz":
                with zipfile.ZipFile(dest,"w") as archive:
                    for f in sorted(Path(tmp).glob("*.png")):archive.write(f,f.name)
    def import_chapter(self,folder):
        if self.busy:return self.info("Đang xử lý dự án khác.")
        data=lib.record(folder)
        images=lib.files(folder,data)
        if not images or len(images)!=data["total"] or len(images)>500:
            return self.info("Chỉ nhập chương đã tải đủ, tối đa 500 trang.")
        if self.new(data["book"]["title"]+" · "+data["chapter"]["title"]):
            self.add(images)
            send("Dịch truyện")

