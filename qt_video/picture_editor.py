"""Shared Qt picture editor for the workspace, media shelf and snapshots."""
from pathlib import Path
import sys,time
from PySide6.QtCore import Qt,QSize,QRect,QPoint,QSettings,QSaveFile,QIODevice,QSignalBlocker
from PySide6.QtGui import QPainter,QLinearGradient,QColor,QImage,QImageReader,QPixmap,QShortcut,QFont,QIcon
from PySide6.QtWidgets import (QApplication,QWidget,QDialog,QFrame,QVBoxLayout,QHBoxLayout,QGridLayout,
    QComboBox,QPushButton,QLabel,QScrollArea,QSlider,QSpinBox,QCheckBox,QListWidget,QListWidgetItem,
    QPlainTextEdit,QFontComboBox,QLineEdit,QMessageBox,QColorDialog,QFileDialog,QInputDialog,QSizePolicy)
from video_page import action_icon
from picture_model import Document,Layer,blank,pixelate,cut_background,FILTERS,BLENDS,ZERO
from picture_canvas import Canvas
from editor_catalog import TITLE_TEMPLATES,TEXT_STYLES

STYLE="""
QDialog#photo,QWidget#dock{background:#101626;color:#ecf0fa}
QDialog#photo QWidget{color:#e1e6f5;font:12px "Segoe UI"}
QDialog#photo QFrame#panel{background:#141c2b;border:1px solid #29364d;border-radius:10px}
QDialog#photo QFrame#stage{background:#0b0f18}
QDialog#photo QFrame#strip{background:#0e1420;border-bottom:1px solid #263042}
QDialog#photo QLabel{background:transparent;border:none}
QDialog#photo QLabel#title{font:bold 15px "Segoe UI";color:white}
QDialog#photo QLabel#sub{font:bold 11px "Segoe UI";color:#b4c3e0}
QDialog#photo QLabel#muted{font:11px "Segoe UI";color:#95a3bb}
QDialog#photo QPushButton {background:#222e44;border:1px solid #394d6d;border-radius:7px;padding:2px 9px}
QDialog#photo QPushButton#rail{background:#182032;border-color:#29334a;font-size:11px;text-align:left;padding-left:7px}
QDialog#photo QPushButton:hover,QDialog#photo QPushButton#rail:hover{border-color:#8a93ef}
QDialog#photo QPushButton:checked,QDialog#photo QPushButton#primary,QDialog#photo QPushButton#rail:checked{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #6968ed,stop:1 #5047dd);border-color:#9493fa;color:white}
QDialog#photo QPushButton:disabled{color:#76839e;background:#192236;border-color:#29354b}
QDialog#photo QComboBox,QDialog#photo QSpinBox,QDialog#photo QPlainTextEdit,QDialog#photo QListWidget,QDialog#photo QAbstractItemView{background:#0b101b;border:1px solid #2b3950;border-radius:6px;padding:3px;selection-background-color:#343b6e}
QDialog#photo QListWidget::item{border-bottom:1px solid #233043;padding:3px}
QDialog#photo QListWidget::item:selected{background:#273553}
QDialog#photo QScrollArea{background:transparent;border:none}
QDialog#photo QScrollBar:vertical{background:#151e2e;width:5px}
QDialog#photo QScrollBar::handle:vertical{background:#354763;min-height:24px}
QDialog#photo QScrollBar::add-line:vertical,QDialog#photo QScrollBar::sub-line:vertical{height:0}
QDialog#photo QScrollBar::add-page:vertical,QDialog#photo QScrollBar::sub-page:vertical{background:transparent;border:none}
QDialog#photo QSlider::groove:horizontal{height:5px;background:#263249}
QDialog#photo QSlider::sub-page:horizontal{background:#7167ed}
QDialog#photo QSlider::handle:horizontal{background:#eef0ff;border:2px solid #8779ff;width:12px;margin:-4px 0}
"""
TOOLS=[("move","Di chuyển","select"),("select","Chọn vùng","split"),("brush","Cọ vẽ","editor-color"),
       ("erase","Tẩy","clear"),("clone","Sao chép","editor-duplicate"),("bg","Tách nền","editor-effects"),
       ("text","Chữ","text"),("crop","Cắt ảnh","editor-crop"),("color","Màu && Lọc","editor-filters"),("shape","Hình && Mờ","mask-sub")]
KEYS="VMBESWTCFU"
PRESETS=[("YouTube / HD 16:9",1280,720),("Full HD ngang 16:9",1920,1080),("TikTok / Reels 9:16",1080,1920),
 ("Vuông 1:1",1080,1080),("Bài đăng dọc 4:5",1080,1350),("Ảnh bìa Facebook",1640,624),("2K QHD 16:9",2560,1440),("4K UHD 16:9",3840,2160)]

def layout(parent=None,h=False,m=0,gap=7):
    lay=(QHBoxLayout if h else QVBoxLayout)(parent)
    lay.setContentsMargins(m,m,m,m)
    lay.setSpacing(gap)
    return lay

def line(l):
    x=layout(h=True)
    l.addLayout(x)
    return x

def label(l,t,role="",wrap=False):
    w=QLabel(t,objectName=role)
    w.setTextFormat(Qt.PlainText)
    w.setWordWrap(wrap)
    l.addWidget(w)
    return w

def icon_pix(name,n):
    pix=action_icon(name).pixmap(24,24).scaled(n,n,Qt.KeepAspectRatio,Qt.SmoothTransformation)
    color={"image":"#a4b6f9","editor-filters":"#c1a8ff","library":"#84c4fa","open":"#f4cc79",
           "add":"#78d8c3","clear":"#efa5b7","select":"#b1c6ed","editor-crop":"#f4b795",
           "mask-sub":"#6be2c7","editor-effects":"#fea3aa","text":"#d2adff"}.get(name)
    if color and not pix.isNull():
        with QPainter(pix) as p:
            p.setCompositionMode(QPainter.CompositionMode_SourceIn)
            p.fillRect(pix.rect(),QColor(color))
    return pix

def button(l,t,fn,icon="",role="",height=34,tip=""):
    b=QPushButton(t,objectName=role)
    if icon:
        n=15 if role=="rail" else 19
        b.setIcon(QIcon(icon_pix(icon,n)))
        b.setIconSize(QSize(n,n))
    b.setAutoDefault(False)
    b.setFixedHeight(height)
    b.setToolTip(tip)
    b.clicked.connect(lambda checked=False:fn())
    if l is not None:l.addWidget(b)
    return b

def panel(l,name,m=0,h=False,width=None,stretch=0):
    w=QFrame(objectName=name)
    if width:w.setFixedWidth(width)
    l.addWidget(w,stretch)
    return layout(w,h,m)

def slider(l,name,lo,hi,v,fn):
    r=line(l)
    if name:label(r,name)
    s=QSlider(Qt.Horizontal,minimum=lo,maximum=hi,value=v)
    r.addWidget(s,1)
    val=label(r,str(v))
    val.setMinimumWidth(28)
    s.valueChanged.connect(lambda n:(val.setText(str(n)),fn(n)))
    return s

def check(l,t,v,fn):
    w=QCheckBox(t,checked=v)
    w.toggled.connect(fn)
    l.addWidget(w)
    return w

class Spectrum(QWidget):
    def __init__(self,parent):
        super().__init__()
        self.editor=parent
        self.setFixedHeight(125)
        self.setCursor(Qt.CrossCursor)
        self.hue=max(0,QColor(parent.color).hue())

    def paintEvent(self,event):
        with QPainter(self) as p:
            w=self.width()-25
            ramp=QLinearGradient(0,0,w,0)
            ramp.setColorAt(0,Qt.white)
            ramp.setColorAt(1,QColor.fromHsv(self.hue,255,255))
            p.fillRect(0,0,w,self.height(),ramp)
            dark=QLinearGradient(0,0,0,self.height())
            dark.setColorAt(0,Qt.transparent)
            dark.setColorAt(1,Qt.black)
            p.fillRect(0,0,w,self.height(),dark)
            hues=QLinearGradient(0,0,0,self.height())
            for i in range(7):hues.setColorAt(i/6,QColor.fromHsv(i*60%360,255,255))
            p.fillRect(w+6,0,19,self.height(),hues)
            p.setPen(Qt.white)
            col=QColor(self.editor.color)
            p.drawEllipse(QPoint(round(w*col.saturationF()),round(self.height()*(1-col.valueF()))),4,4)
            y=round(self.hue*self.height()/359)
            p.drawLine(w+6,y,w+25,y)

    def mousePressEvent(self,e):
        x,y=e.position().toTuple()
        w=self.width()-25
        y=max(0,min(1,y/(self.height()-1)))
        if x>w:
            self.hue=round(y*359)
            color=QColor.fromHsv(self.hue,255,255)
        else:color=QColor.fromHsv(self.hue,max(0,min(255,round(255*x/w))),round(255*(1-y)))
        self.editor.set_color(color.name())
        self.update()

    mouseMoveEvent=mousePressEvent


class SizeDialog(QDialog):
    def __init__(self,parent,current):
        super().__init__(parent)
        self.setObjectName("photo")
        self.setStyleSheet(STYLE)
        self.setMinimumWidth(500)
        self.setWindowTitle("Đổi kích thước ảnh / khung" if current else "Tạo khung ảnh mới")
        settings=QSettings("SD Studio","Snapshots")
        self.bg=settings.value("background","#ffffff")
        self.ratio=current.width()/current.height() if current else 1.
        v=layout(self,m=18,gap=12)
        label(v,self.windowTitle(),"title")
        label(v,"Chọn kích thước mẫu hoặc tự nhập chiều rộng × chiều cao (16 – 8192 px).","muted")
        p=panel(v,"panel",12)
        label(p,"KÍCH THƯỚC TỰ DO (PX)","sub")
        r=line(p)
        self.fields=[]
        for i,t in enumerate(("Rộng","Cao")):
            label(r,t)
            f=QSpinBox(minimum=16,maximum=8192,suffix=" px")
            f.setValue((current.width(),current.height())[i] if current else settings.value(t,(1280,720)[i],int))
            self.fields.append(f)
            r.addWidget(f,1)
        self.keep=check(p,"Giữ tỷ lệ gốc",True,lambda _:None) if current else None
        def adjust(i,val):
            if self.keep and self.keep.isChecked():
                other=self.fields[1-i]
                with QSignalBlocker(other):other.setValue(round(val*(self.ratio if i else 1/self.ratio)))
        for i,f in enumerate(self.fields):f.valueChanged.connect(lambda val,i=i:adjust(i,val))
        def preset(w,h):
            for f,n in zip(self.fields,(w,h)):
                with QSignalBlocker(f):f.setValue(n)
            self.ratio=w/h
        button(r,"⇄ Đảo",lambda:preset(*reversed(self.dims())))
        if current:
            self.mode=QComboBox()
            self.mode.addItems(["Co giãn ảnh theo cỡ mới","Chỉ đổi cỡ khung (giữ nguyên cỡ layer)"])
            p.addWidget(self.mode)
        label(v,"KÍCH THƯỚC MẪU CHỌN NHANH","sub")
        grid=QGridLayout()
        v.addLayout(grid)
        for i,(t,w,h) in enumerate(PRESETS):
            grid.addWidget(button(None,f"{t}\n{w} × {h}",lambda w=w,h=h:preset(w,h),height=45),i//2,i%2)
        if not current:
            label(v,"MÀU NỀN KHUNG","sub")
            r=line(v)
            self.chips={}
            for t,c in zip(("Trắng","Trong suốt","Đen","Xanh tối","Màu khác…"),("#ffffff","transparent","#000000","#0f172a","")):
                b=button(r,t,lambda c=c:self.set_background(c))
                b.setCheckable(True)
                self.chips[c]=b
            self.set_background(self.bg)
        r=line(v)
        r.addStretch()
        button(r,"Hủy",self.reject)
        button(r,"Áp dụng kích thước" if current else "Tạo khung",self.accept,role="primary")

    def dims(self):return tuple(i.value() for i in self.fields)

    def set_background(self,c):
        if c:self.bg=c
        else:
            choice=QColorDialog.getColor(QColor(self.bg),self)
            if choice.isValid():self.bg=choice.name()
        for key,b in self.chips.items():b.setChecked(key==(self.bg if self.bg in self.chips else ""))

def save_file(parent,image,name):
    settings=QSettings("SD Studio","Snapshots")
    folder=Path(settings.value("last_dir",str(Path.home()/"Pictures")))
    path,fmt=QFileDialog.getSaveFileName(parent,"Lưu ảnh đã chỉnh sửa",str(folder/(name+".png")),
                                         "Ảnh PNG (*.png);;Ảnh JPEG (*.jpg *.jpeg);;Ảnh WebP (*.webp)")
    if not path:return
    dest=Path(path)
    if dest.suffix.lower() not in (".png",".jpeg",".jpg",".webp"):
        dest=dest.with_suffix(".jpg" if "JPEG" in fmt else ".webp" if "WebP" in fmt else ".png")
        if dest.exists() and QMessageBox.question(parent,"Ghi đè ảnh?",str(dest),QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:return
    f=QSaveFile(str(dest))
    ext=dest.suffix.lower()[1:]
    if not f.open(QIODevice.WriteOnly) or not image.save(f,ext.upper(),95 if ext!="png" else -1) or not f.commit():
        QMessageBox.warning(parent,"Không lưu được ảnh",str(dest)+"\n"+f.errorString())
        return
    settings.setValue("last_dir",str(dest.parent))
    QApplication.clipboard().setImage(image)
    try:
        from media_picker import remember
        remember(2,[dest])
    except OSError as e:QMessageBox.warning(parent,"Đã lưu ảnh, chưa thêm được vào Kho",str(e))
    return dest

class PictureEditor(QDialog):
    def __init__(self,parent=None,source=None,embedded=False):
        super().__init__(parent)
        self.setObjectName("photo")
        self.setWindowTitle("Chỉnh sửa ảnh · SD Studio")
        self.setStyleSheet(STYLE)
        self.resize(1260,min(790,self.screen().availableGeometry().height()-55))
        self.setMinimumSize(1040,640)
        self.doc=self.original=None
        self.embedded=embedded
        self.saved=None
        self.name="SD Studio"
        self.undo,self.redo=[],[]
        self.last_change=None
        self.color="#ef4444"
        self.brush_size,self.strength,self.soft=18,100,False
        self.shape=0
        self.aspect=None
        self.tolerance,self.feather,self.connected=38,2,True
        self.tool="move"
        self.rail={}
        root=layout(self,gap=0)
        head=panel(root,"strip",8,True)
        label(head,"").setPixmap(icon_pix("editor-filters",20))
        label(head,"Chỉnh sửa ảnh","title")
        self.badge=button(head,"Chưa có ảnh",lambda:self.create(True),height=28,tip="Đổi kích thước ảnh / khung")
        button(head,"Từ đĩa",self.disk,"open")
        button(head,"Từ Kho",self.library,"library")
        button(head,"Khung mới",self.create,"add")
        head.addStretch()
        self.canvas=Canvas(self)
        z=self.canvas
        self.out=button(head,"",lambda:z.zoom_to(z.factor()/1.2),"zoom-out",tip="Thu nhỏ")
        self.percent=button(head,"—",lambda:z.zoom_to(1))
        self.inc=button(head,"",lambda:z.zoom_to(z.factor()*1.2),"zoom-in",tip="Phóng to")
        self.fit=button(head,"Vừa",lambda:z.zoom_to(0),"editor-fit")
        self.back=button(head,"Hoàn tác",lambda:self.history(False),"undo")
        self.forward=button(head,"Làm lại",lambda:self.history(True),"redo")
        self.restore=button(head,"Ảnh gốc",self.reset,"refresh")
        button(head,"Trợ giúp",self.help,"help")
        self.bar=panel(root,"strip",6,True)
        self.bar.parentWidget().setFixedHeight(46)
        center=layout(h=True,gap=0)
        root.addLayout(center,1)
        left=panel(center,"strip",7,width=108)
        left.setSpacing(5)
        for i,(k,t,icon) in enumerate(TOOLS):
            b=button(left,t,lambda k=k:self.choose(k),icon,"rail",48,KEYS[i])
            b.setCheckable(True)
            self.rail[k]=b
        left.addStretch()
        stage=panel(center,"stage",stretch=1)
        stage.addWidget(z)
        self.empty=QFrame(objectName="panel")
        self.empty.setFixedSize(334,266)
        stage.addWidget(self.empty,0,Qt.AlignCenter)
        card=layout(self.empty,m=26,gap=9)
        label(card,"").setPixmap(icon_pix("image",44))
        for t,role in [("Mở ảnh để bắt đầu chỉnh sửa","title"),("Chọn ảnh từ ổ đĩa hoặc từ Kho ảnh của SD Studio.\nHỗ trợ nhiều layer, chữ mẫu ABC, cọ vẽ bảng màu,\nsao chép vùng và tách nền.","muted")]:
            label(card,t,role,True)
        for i in range(3):card.itemAt(i).widget().setAlignment(Qt.AlignCenter)
        r=line(card)
        button(r,"Nhập từ đĩa…",self.disk,"open","primary")
        button(r,"Chọn từ Kho ảnh",self.library,"library")
        button(card,"Tạo khung mới (chọn cỡ / tự nhập)…",self.create,"add")
        dock=panel(center,"dock",8,width=362)
        self.scroll=QScrollArea(widgetResizable=True,horizontalScrollBarPolicy=Qt.ScrollBarAlwaysOff)
        dock.addWidget(self.scroll,1)
        r=line(dock)
        label(r,"LAYER","sub")
        self.count=label(r,"0 layer","muted")
        r.addStretch()
        r=line(dock)
        self.blends=QComboBox()
        self.blends.addItems(BLENDS)
        self.blends.currentIndexChanged.connect(lambda v:self.set_layer("blend",v))
        r.addWidget(self.blends,2)
        label(r,"Mờ:","muted")
        self.opacity=QSlider(Qt.Horizontal,minimum=0,maximum=100,value=100)
        self.opacity.valueChanged.connect(lambda v:self.set_layer("opacity",v))
        r.addWidget(self.opacity,1)
        self.pct=label(r,"100%")
        self.rows=QListWidget()
        self.rows.setFixedHeight(168)
        self.rows.setIconSize(QSize(42,32))
        self.rows.currentRowChanged.connect(self.select)
        self.rows.itemDoubleClicked.connect(self.rename)
        dock.addWidget(self.rows)
        r=line(dock)
        r.setSpacing(4)
        for icon,tip,fn in zip(("editor-layer-add","text","editor-duplicate","editor-layer-up","editor-layer-down","overlay","editor-layer-delete"),
                ("Thêm layer trống","Thêm layer chữ","Nhân bản layer","Đưa lên","Đưa xuống","Gộp xuống","Xóa layer"),
                (self.add_blank,self.add_text,self.duplicate,lambda:self.reorder(1),lambda:self.reorder(-1),lambda:self.change(self.doc.merge) if self.doc else None,self.delete)):
            button(r,"",fn,icon,height=28,tip=tip)
        footer=panel(root,"strip",11,True)
        self.status=label(footer,"","muted")
        self.status.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        footer.setStretch(0,1)
        button(footer,"Hủy" if embedded else "Đóng",self.reject)
        self.save_btn=button(footer,"Áp dụng thay đổi" if embedded else "Lưu ảnh",self.save,"check" if embedded else "save","primary",36)
        for seq,fn in (("Ctrl+Z",self.back.click),("Ctrl+Y",self.forward.click),("Ctrl+Shift+Z",self.forward.click),("Ctrl+D",self.unselect),("Ctrl+J",self.duplicate),("F1",self.help)):
            QShortcut(seq,self,activated=fn)
        self.choose("move")
        self.sync()
        if isinstance(source,QImage):self.load(source)
        elif source:self.open_path(source,False)
        else:self.note("Chọn «Nhập từ đĩa…» hoặc «Chọn từ Kho ảnh» để bắt đầu chỉnh sửa.")

    def note(self,t):
        self.status.setText(t)
        self.status.setToolTip(t)

    def load(self,img,name="SD Studio"):
        if img.isNull():return self.note("Không đọc được ảnh.")
        img=QImage(img)
        img.setDevicePixelRatio(1.)
        self.doc=Document(img)
        self.name=name
        self.original=self.doc.copy()
        self.undo.clear()
        self.redo.clear()
        self.canvas.clear()
        self.choose("move")
        self.sync()
        self.note("Đã mở "+name)

    def disk(self):
        path=QFileDialog.getOpenFileName(self,"Nhập ảnh","","Ảnh (*.png *.jpg *.jpeg *.bmp *.webp *.gif)")[0]
        if path:self.open_path(path)

    def library(self):
        from video_library import pick_media
        release=Path(sys.executable).parent if getattr(sys,"frozen",False) else Path(__file__).resolve().parents[1]/"bin/Release"
        paths=pick_media(self,release,2,single=True)
        if paths:self.open_path(paths[0])

    def open_path(self,path,ask=True):
        reader=QImageReader(str(path))
        reader.setAutoTransform(True)
        img=reader.read()
        if img.isNull():return self.note(reader.errorString())
        if self.doc and ask:
            box=QMessageBox(self)
            box.setWindowTitle("Nhập ảnh vào trình sửa ảnh")
            box.setText("Mở ảnh mới hay chèn thêm một layer vào ảnh hiện tại?")
            insert=box.addButton("Thêm làm Layer mới",QMessageBox.AcceptRole)
            replace=box.addButton("Mở làm ảnh mới",QMessageBox.ActionRole)
            box.addButton("Hủy",QMessageBox.RejectRole)
            box.exec()
            if box.clickedButton()==insert:
                layer=Layer(Path(path).stem,img.convertToFormat(QImage.Format_ARGB32_Premultiplied))
                layer.x=(self.doc.size.width()-img.width())//2
                layer.y=(self.doc.size.height()-img.height())//2
                return self.change(lambda:self.doc.add(layer))
            if box.clickedButton()!=replace:return
        self.load(img,Path(path).stem)

    def create(self,resize=False):
        dlg=SizeDialog(self,self.doc.size if resize and self.doc else None)
        if not dlg.exec():return
        size=QSize(*dlg.dims())
        if resize and self.doc:self.transform("frame" if dlg.mode.currentIndex() else "resize",size)
        else:
            prefs=QSettings("SD Studio","Snapshots")
            for t,n in zip(["Rộng","Cao","background"],(*dlg.dims(),dlg.bg)):prefs.setValue(t,n)
            self.load(blank(size,QColor(dlg.bg)))

    def save(self):
        if not self.doc:return
        if self.embedded:self.accept()
        else:
            dest=save_file(self,self.doc.result(),self.name+"_edited")
            if dest:
                self.saved=dest
                self.note("Đã lưu ảnh và thêm vào Kho ảnh · "+dest.name)

    def push(self,key=None):
        now=time.monotonic()
        if key is None or not self.last_change or self.last_change[0]!=key or now-self.last_change[1]>.55:
            self.undo.append(self.doc.copy())
            del self.undo[:-35]
            used=0
            ids=set()
            for i in reversed(range(len(self.undo))):
                for l in self.undo[i].layers:
                    if l.image.cacheKey() not in ids:
                        ids.add(l.image.cacheKey())
                        used+=l.image.sizeInBytes()
                if used>300*1024**2 and i<len(self.undo)-1:
                    del self.undo[:i+1]
                    break
        self.last_change=(key,now)
        self.redo.clear()
        self.back.setEnabled(True)
        self.forward.setEnabled(False)

    def change(self,fn):
        if not self.doc:return
        self.push()
        try:fn()
        except ValueError as error:
            self.doc=self.undo.pop()
            self.note(str(error))
        self.sync()

    def history(self,fwd):
        src,dst=(self.redo,self.undo) if fwd else (self.undo,self.redo)
        if not src:return
        dst.append(self.doc)
        self.doc=src.pop()
        self.last_change=None
        self.canvas.clear()
        self.choose(self.tool)
        self.sync()

    def reset(self):
        self.push()
        self.doc=self.original.copy()
        self.canvas.clear()
        self.choose("move")
        self.sync()

    def sync(self):
        d=self.doc
        self.empty.setVisible(not d)
        self.canvas.setVisible(bool(d))
        self.back.setEnabled(bool(self.undo))
        self.forward.setEnabled(bool(self.redo))
        self.badge.setText(f"{d.size.width()} × {d.size.height()}" if d else "Chưa có ảnh")
        for w in (self.out,self.percent,self.inc,self.fit,self.restore,self.opacity,self.blends,self.save_btn):
            w.setEnabled(bool(d))
        self.canvas.refresh()
        if not d:return
        self.refresh_layers()
        if self.tool=="text":self.options()

    def refresh_layers(self):
        d=self.doc
        self.count.setText(f"{len(d.layers) if d else 0} layer")
        if not d:return
        with QSignalBlocker(self.rows),QSignalBlocker(self.opacity),QSignalBlocker(self.blends):
            self.rows.clear()
            for index in reversed(range(len(d.layers))):
                l=d.layers[index]
                item=QListWidgetItem(QIcon(QPixmap.fromImage(l.image.scaled(42,32,Qt.KeepAspectRatio,Qt.SmoothTransformation))),l.name)
                item.setToolTip(l.name)
                item.setText(self.rows.fontMetrics().elidedText(l.name,Qt.ElideRight,182))
                item.setSizeHint(QSize(280,39))
                self.rows.addItem(item)
                for n,ico,key in ((0,"visible" if l.visible else "hidden","visible"),(1,"lock" if l.locked else "unlock","locked")):
                    b=button(None,"",lambda i=index,k=key:self.toggle(i,k),"editor-layer-"+ico,height=26,tip="Ẩn / hiện" if n==0 else "Khóa / mở")
                    b.setFixedWidth(30)
                    if n==0:
                        w=QWidget()
                        r=layout(w,True,gap=2)
                        r.addStretch()
                        self.rows.setItemWidget(item,w)
                    r.addWidget(b)
            self.rows.setCurrentRow(len(d.layers)-1-d.index)
            self.blends.setCurrentIndex(d.layer.blend)
            self.opacity.setValue(d.layer.opacity)
            self.pct.setText(str(d.layer.opacity)+"%")

    def toggle(self,i,k):
        l=self.doc.layers[i]
        self.change(lambda:setattr(l,k,not getattr(l,k)))

    def set_layer(self,key,n):
        if self.doc:
            self.push((self.doc.index,key))
            setattr(self.doc.layer,key,n)
            self.pct.setText(str(self.doc.layer.opacity)+"%")
            self.canvas.refresh()

    def select(self,i):
        if self.doc and i>=0:
            self.doc.index=len(self.doc.layers)-1-i
            with QSignalBlocker(self.opacity),QSignalBlocker(self.blends):
                self.opacity.setValue(self.doc.layer.opacity)
                self.pct.setText(str(self.doc.layer.opacity)+"%")
                self.blends.setCurrentIndex(self.doc.layer.blend)
            self.canvas.refresh()
            if self.tool=="text":self.options()

    def rename(self,item):
        l=self.doc.layer
        text,ok=QInputDialog.getText(self,"Đổi tên layer","Tên",text=l.name)
        if ok and text.strip():self.change(lambda:setattr(l,"name",text.strip()))

    def add_blank(self):
        if self.doc:self.change(lambda:self.doc.add(Layer("Layer mới",blank(self.doc.size))))
        else:self.create()

    def duplicate(self):
        if not self.doc:return
        if not self.canvas.selection.isEmpty():return self.region("copy")
        l=self.doc.layer.copy()
        l.name+=" · bản sao"
        self.change(lambda:self.doc.add(l))

    def reorder(self,delta):
        if not self.doc:return
        d=self.doc
        i=d.index+delta
        if 0<=i<len(d.layers):
            self.push()
            d.layers.insert(i,d.layers.pop(d.index))
            d.index=i
            self.sync()

    def delete(self):
        if not self.doc or self.doc.layer.locked:return
        if len(self.doc.layers)==1:return self.note("Cần giữ ít nhất một layer.")
        self.push()
        self.doc.layers.pop(self.doc.index)
        self.doc.index=max(0,self.doc.index-1)
        self.sync()

    def unselect(self):
        self.canvas.selection=QRect()
        self.canvas.update()

    def region(self,action):
        d=self.doc
        rect=self.canvas.selection
        if not d or rect.isEmpty():return self.note("Kéo chuột để chọn vùng trên ảnh.")
        def apply():
            im=d.raster()
            if action=="mosaic":return pixelate(im,rect)
            part=im.copy(rect)
            if action!="copy":
                from PySide6.QtGui import QPainter
                with QPainter(im) as p:
                    p.setCompositionMode(QPainter.CompositionMode_Source)
                    p.fillRect(rect,QColor(self.color) if action=="fill" else Qt.transparent)
            if action in ("cut","copy"):
                d.add(Layer("Vùng chọn",part,rect.x(),rect.y()))
                self.unselect()
        self.change(apply)

    def remove_bg(self,pt=None):
        if not self.doc:return
        def apply():
            im=self.doc.raster()
            self.doc.layer.image=cut_background(im,pt,self.tolerance,self.feather,self.connected)
        self.change(apply)

    def backdrop(self,c):
        if self.doc:
            def apply():
                self.doc.layers.insert(self.doc.index,Layer("Nền",blank(self.doc.size,QColor(c))))
                self.doc.index+=1
            self.change(apply)

    def transform(self,op,arg):
        if not self.doc or (op=="crop" and arg.isEmpty()):return
        self.change(lambda:self.doc.transform(op,arg))
        self.canvas.clear()
        self.aspect=None
        self.choose(self.tool)

    def preset(self,ratio):
        self.aspect=ratio
        if self.doc:
            r=QRect(QPoint(),self.doc.size)
            if ratio:
                r.setSize(QSize(round(ratio*10000),10000).scaled(self.doc.size,Qt.KeepAspectRatio))
                r.moveCenter(QRect(QPoint(),self.doc.size).center())
            self.canvas.crop=r
            self.canvas.update()

    def add_text(self,template="title"):
        if not self.doc:return self.note("Mở ảnh hoặc tạo khung trước.")
        t=TITLE_TEMPLATES[template]
        s=TEXT_STYLES.get(t.get("text_style"),{})
        fx=t.get("text_effects",{})
        d=dict(body=t["text"],family=t.get("font_family","Segoe UI"),size=max(12,min(90,self.doc.size.width()//17)),
               color=t.get("color","#ffffff"),bold=t.get("font_weight",700)>=600,italic=False,box=False,
               edge=s.get("outline","#090a0e"),stroke=round(fx.get("outline_width",s.get("outline_width",2))),
               glow=bool(fx.get("glow_intensity")),halo=fx.get("glow_color","#21ebdd"),align=0,angle=0)
        layer=Layer(t["name"],blank(QSize(1,1)),self.doc.size.width()//2,self.doc.size.height()//2,d)
        layer.render_text()
        self.change(lambda:self.doc.add(layer))
        self.choose("text")

    def text_prop(self,k,v):
        l=self.doc.layer
        if not l.text or l.locked:return
        self.push((self.doc.index,k))
        old=l.text[k]
        l.text[k]=v
        try:l.render_text()
        except ValueError as err:
            l.text[k]=old
            return self.note(str(err))
        self.canvas.refresh()
        self.refresh_layers()

    def set_color(self,c):
        self.color=c
        if self.tool in ("brush","shape","clone","erase","select"):
            self.swatch.setStyleSheet("background:"+c+";color:"+("#111" if QColor(c).lightness()>140 else "#fff"))
            self.swatch.setText(c.upper())
            if QColor(c).hue()>=0:self.spectrum.hue=QColor(c).hue()
            self.spectrum.update()

    def pick_color(self,fn,old=None):
        c=QColorDialog.getColor(QColor(old or self.color),self)
        if c.isValid():fn(c.name())

    def color_change(self,i,n):
        if self.doc:
            self.push(("filter",i))
            values=list(self.doc.values)
            values[i]=n
            self.doc.values=tuple(values)
            self.canvas.refresh()
            if i==0:self.options()

    def clear_filters(self):
        if self.doc:
            self.change(lambda:setattr(self.doc,"values",ZERO))
            self.options()

    def choose(self,key):
        self.tool=key
        for k,b in self.rail.items():b.setChecked(k==key)
        self.canvas.setCursor(Qt.ArrowCursor if key=="move" else Qt.CrossCursor)
        if key=="crop":self.preset(self.aspect)
        self.canvas.update()
        self.options()

    def options(self):
        t=self.tool
        if self.scroll.widget():self.scroll.takeWidget().deleteLater()
        widget=QWidget(objectName="dock")
        v=layout(widget,m=3,gap=9)
        while self.bar.count():
            x=self.bar.takeAt(0)
            if x.widget():
                x.widget().hide()
                x.widget().deleteLater()
        bar=self.bar
        def title(s):label(bar,s,"sub")
        def hint(s):label(v,s,"muted",True)
        def command(tx,fn,ic=""):return button(bar,tx,fn,ic)
        def heading(s):label(v,s,"sub")
        if t=="move":
            title("Di chuyển layer")
            def center(axis):
                d=self.doc
                if d and not d.layer.locked:
                    l=d.layer
                    self.change(lambda:setattr(l,axis,(d.size.width()-l.image.width())//2 if axis=="x" else (d.size.height()-l.image.height())//2))
            command("Căn giữa ngang",lambda:center("x"))
            command("Căn giữa dọc",lambda:center("y"))
            label(bar,"Nhấp chọn layer · Kéo góc xanh để phóng chữ · Nhấp đúp chữ để sửa","muted")
            heading("CHỌN & DI CHUYỂN LAYER (V)")
            hint("Nhấp trực tiếp vào đối tượng trên ảnh để chọn layer, kéo để di chuyển. Nhấp đúp layer chữ để sửa nhanh.")
        elif t=="select":
            title("Vùng chọn")
            heading("CHỌN VÙNG CHỮ NHẬT (M)")
            hint("Kéo trên ảnh để chọn vùng. Ctrl+J nhân bản vùng chọn lên layer mới.")
            for s,k,ic in (("Nhân bản vùng (Ctrl+J)","copy","editor-duplicate"),("Cắt lên layer","cut","split"),("Xóa vùng","clear","delete"),("Che mờ","mosaic","mask-sub"),("Lấp màu","fill","")):
                command(s,lambda k=k:self.region(k),ic)
                button(v,s,lambda k=k:self.region(k),ic)
            command("Bỏ chọn",self.unselect)
        elif t in ("brush","clone","erase","shape"):
            s=next(name for key,name,_ in TOOLS if key==t)
            title(s.replace("&&","&"))
            heading(s.replace("&&","&").upper())
            if t=="clone":
                self.pick=command("Chọn điểm mẫu (Alt+Nhấp)",lambda:None,"pin")
                self.pick.setCheckable(True)
                hint("Alt + nhấp lấy mẫu, kéo chuột để chép đè lên vị trí mới.")
            if t=="shape":
                for i,text in enumerate(("Mũi tên","Khung","Che mờ")):
                    def choose_shape(i=i):
                        self.shape=i
                        self.options()
                    b=command(text,choose_shape)
                    b.setCheckable(True)
                    b.setChecked(i==self.shape)
            command("Màu",lambda:self.pick_color(self.set_color))
            for name,k,low,high in (("Cỡ","brush_size",2,120),("Độ mờ","strength",10,100)):
                title(name)
                a=QSlider(Qt.Horizontal,minimum=low,maximum=high,value=getattr(self,k))
                a.setFixedWidth(98)
                bar.addWidget(a)
                num=label(bar,str(getattr(self,k)))
                a.valueChanged.connect(lambda n,k=k,num=num:(setattr(self,k,n),num.setText(str(n))))
                if k=="brush_size":self.pen_size=a
            check(bar,"Mềm viền",self.soft,lambda v:setattr(self,"soft",v))
        elif t=="bg":
            title("Tách nền")
            command("Tách nền tự động",self.remove_bg,"editor-effects")
            command("Đũa thần (nhấp màu nền)",lambda:self.note("Nhấp vào màu nền cần xóa.")).setChecked(True)
            label(bar,"Nhấp vào nền cần xóa hoặc bấm Tách nền tự động","muted")
            heading("TÁCH NỀN THÔNG MINH")
            button(v,"Tách nền tự động (1 chạm)",self.remove_bg,"editor-effects","primary")
            slider(v,"Độ nhạy / Ngưỡng màu",1,120,self.tolerance,lambda n:setattr(self,"tolerance",n))
            slider(v,"Làm mịn viền",0,8,self.feather,lambda n:setattr(self,"feather",n))
            check(v,"Đũa thần chỉ xóa vùng liền kề",self.connected,lambda n:setattr(self,"connected",n))
            heading("THAY MÀU NỀN SAU KHI TÁCH")
            grid=QGridLayout()
            v.addLayout(grid)
            for i,(s,c) in enumerate(zip(("Trắng","Đen","Xanh dương","Đỏ studio","Xanh lá","Tùy chọn…"),("#ffffff","#0b0f19","#2563eb","#dc2626","#16a34a",None))):
                grid.addWidget(button(None,s,lambda c=c:self.backdrop(c) if c else self.pick_color(self.backdrop)),i//3,i%3)
        elif t=="crop":
            title("Cắt & Xoay")
            for name,ratio in zip(("Tự do","16:9","9:16","1:1","4:3"),(None,16/9,9/16,1.,4/3)):
                command(name,lambda a=ratio:self.preset(a))
            for name,op,arg in (("↺ -90°","rotate",-90),("↻ +90°","rotate",90),("Lật ngang","flip",True),("Lật dọc","flip",False)):
                command(name,lambda op=op,arg=arg:self.transform(op,arg))
            command("Áp dụng cắt",lambda:self.transform("crop",self.canvas.crop),"check")
            heading("CẮT KHUNG HÌNH & XOAY (C)")
            hint("Kéo một trong tám điểm neo để chọn vùng giữ lại. Bấm Áp dụng cắt để hoàn tất.")
        elif t=="color":
            title("Màu sắc & Bộ lọc")
            command("Đặt lại màu",self.clear_filters)
            heading("BỘ LỌC MÀU NHANH")
            vals=self.doc.values if self.doc else ZERO
            grid=QGridLayout()
            v.addLayout(grid)
            for i,name in enumerate(FILTERS):
                b=button(None,name,lambda i=i:self.color_change(0,i))
                b.setCheckable(True)
                b.setChecked(i==vals[0])
                grid.addWidget(b,i//2,i%2)
            for i,name in enumerate(("Độ sáng","Tương phản","Độ bão hòa","Độ ấm"),1):
                slider(v,name,-100,100,vals[i],lambda n,i=i:self.color_change(i,n))
        elif t=="text":
            title("Công cụ chữ")
            command("Thêm chữ mới",self.add_text,"add")
            label(bar,"Chọn mẫu ABC hoặc chỉnh chi tiết ở bảng phải · Kéo chữ trực tiếp trên ảnh","muted")
            heading("KHO MẪU CHỮ (ABC)")
            d=self.doc and self.doc.layer.text
            if d:
                heading("TÙY CHỈNH CHỮ ĐANG CHỌN")
                self.body=QPlainTextEdit(d["body"])
                self.body.setFixedHeight(58)
                v.addWidget(self.body)
                self.body.textChanged.connect(lambda:self.text_prop("body",self.body.toPlainText()))
                r=line(v)
                font=QFontComboBox()
                font.setMinimumWidth(80)
                font.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed)
                font.setCurrentFont(QFont(d["family"]))
                r.addWidget(font,1)
                font.currentFontChanged.connect(lambda f:self.text_prop("family",f.family()))
                size=QSpinBox(minimum=10,maximum=400,value=d["size"],suffix=" px")
                size.valueChanged.connect(lambda n:self.text_prop("size",n))
                r.addWidget(size)
                for text,k in (("B","bold"),("I","italic")):
                    b=button(r,text,lambda:None,height=29)
                    b.setCheckable(True)
                    b.setChecked(d[k])
                    b.toggled.connect(lambda n,k=k:self.text_prop(k,n))
                r=line(v)
                pos=QComboBox()
                pos.addItems(["Căn giữa","Căn trái","Căn phải"])
                pos.setCurrentIndex(d["align"])
                pos.currentIndexChanged.connect(lambda n:self.text_prop("align",n))
                r.addWidget(pos)
                for name,k in (("Nền hộp","box"),("Phát sáng","glow")):
                    check(r,name,d[k],lambda n,k=k:self.text_prop(k,n))
                r=line(v)
                for text,k in (("Màu chữ","color"),("Màu viền","edge"),("Màu sáng","halo")):
                    button(r,text,lambda k=k:self.pick_color(lambda c:self.text_prop(k,c),d[k]),height=28)
                slider(v,"Viền",0,12,d["stroke"],lambda n:self.text_prop("stroke",n))
                slider(v,"Xoay",-180,180,d["angle"],lambda n:self.text_prop("angle",n))
            grid=QGridLayout()
            v.addLayout(grid)
            for i,(key,style) in enumerate(TITLE_TEMPLATES.items()):
                b=button(None,"ABC\n"+style["name"],lambda key=key:self.add_text(key),height=58)
                b.setStyleSheet("color:"+style.get("color","#ffffff")+";font-weight:bold")
                grid.addWidget(b,i//2,i%2)
        if t in ("brush","clone","shape","erase","select"):
            heading("BẢNG MÀU CỌ VẼ")
            self.spectrum=Spectrum(self)
            v.addWidget(self.spectrum)
            self.swatch=button(v,"",lambda:self.pick_color(self.set_color))
            self.set_color(self.color)
            grid=QGridLayout()
            v.addLayout(grid)
            for i,hexcode in enumerate("ffffff cbd5e1 64748b 0f172a ef4444 f97316 f59e0b eab308 84cc16 22c55e 10b981 14b8a6 06b6d4 3b82f6 6366f1 8b5cf6 a855f7 d946ef ec4899 f43f5e fca5a5 fde68a 93c5fd 92400e".split()):
                c="#"+hexcode
                b=button(None,"",lambda c=c:self.set_color(c),height=26,tip=c)
                b.setStyleSheet("background:"+c)
                grid.addWidget(b,i//6,i%6)
            button(v,"Chọn màu khác…",lambda:self.pick_color(self.set_color),"editor-color")
        bar.addStretch()
        v.addStretch()
        self.scroll.setWidget(widget)

    def help(self):
        QMessageBox.information(self,"Chỉnh sửa ảnh · Phím tắt",
            "\n".join(k+"     "+t.replace("&&","&") for k,(_,t,_) in zip(KEYS,TOOLS))+
            "\n\nCtrl+J   Nhân bản vùng hoặc layer\nCtrl+D   Bỏ vùng chọn\nCtrl+Z / Ctrl+Y   Hoàn tác / Làm lại\nAlt + nhấp   Lấy mẫu sao chép\nCtrl + kéo   Di chuyển khung nhìn\nCon lăn   Thu phóng\n[ / ]   Thay đổi cỡ cọ\nDelete   Xóa vùng chọn")

    def keyPressEvent(self,e):
        if not e.modifiers() and not isinstance(self.focusWidget(),(QLineEdit,QPlainTextEdit,QFontComboBox,QSpinBox)):
            key=e.text().upper()
            if key and key in KEYS:return self.choose(TOOLS[KEYS.index(key)][0])
            if e.key()==Qt.Key_Delete:return self.region("clear")
            if key in ("[","]") and self.tool in ("brush","clone","erase","shape"):
                return self.pen_size.setValue(self.brush_size+(-2 if key=="[" else 2))
        super().keyPressEvent(e)

def edit_image(parent,source=None):
    dlg=PictureEditor(parent,source)
    try:
        dlg.exec()
        return dlg.saved
    finally:dlg.deleteLater()

def snapshot(parent,image,name,add=None):
    dlg=QDialog(parent)
    dlg.setObjectName("photo")
    dlg.setStyleSheet(STYLE)
    dlg.setWindowTitle("Xem trước ảnh chụp khung hình · SD Studio")
    dlg.resize(900,620)
    layout_main=layout(dlg,m=14)
    r=line(layout_main)
    label(r,"Ảnh chụp khung hình","title")
    badge=label(r,"","sub")
    r.addStretch()
    button(r,"Sao chép",lambda:QApplication.clipboard().setImage(image),"check")
    preview=QLabel(alignment=Qt.AlignCenter)
    preview.setMinimumSize(100,100)
    preview.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Ignored)
    layout_main.addWidget(preview,1)
    def show():
        preview.setPixmap(QPixmap.fromImage(image).scaled(preview.size(),Qt.KeepAspectRatio,Qt.SmoothTransformation))
        badge.setText(f"{image.width()} × {image.height()}"+("  ·  Đã chỉnh sửa" if edited else ""))
    def edit():
        nonlocal image,edited
        editor=PictureEditor(dlg,image,True)
        if editor.exec():
            image=editor.doc.result()
            edited=True
            show()
        editor.deleteLater()
    def save(insert=False):
        path=save_file(dlg,image,name)
        if path:
            if insert:add(path)
            dlg.accept()
    edited=False
    r=line(layout_main)
    label(r,"Xem trước khung hình đã chụp.","muted")
    r.addStretch()
    button(r,"Hủy",dlg.reject)
    button(r,"Chỉnh sửa",edit,"editor-filters")
    button(r,"Lưu ảnh",save,"save","primary")
    if add:button(r,"Lưu && Thêm vào timeline",lambda:save(True),"add")
    preview.resizeEvent=lambda e:show()
    dlg.exec()
    dlg.deleteLater()
