"""Project browser, per-video inspector and batch controller for Fast Edit."""
import json, os, shutil, subprocess, time
from pathlib import Path
from copy import deepcopy
from PySide6.QtCore import Qt,QUrl,QSize,QProcess,QProcessEnvironment,QTimer,QSaveFile,QIODevice,QRectF,QThreadPool,QRunnable,QObject,Signal
from PySide6.QtWidgets import (QWidget,QFrame,QVBoxLayout,QHBoxLayout,QGridLayout,QLabel,QPushButton,QToolButton,
    QCheckBox,QComboBox,QLineEdit,QListWidget,QListWidgetItem,QFileDialog,QMessageBox,QColorDialog,QDialog,
    QScrollArea,QStackedWidget,QSlider,QDoubleSpinBox,QAbstractItemView,QButtonGroup,QMenu,QInputDialog,QSizePolicy)
from PySide6.QtGui import QTransform,QPixmap,QPainter,QColor,QFont,QIcon,QDesktopServices,QImage,QShortcut
# QVideoSink is read back into QImage. Use software decode on Windows for this
# preview path, keeping the separate render process's GPU encoder untouched.
if os.name=="nt":os.environ.setdefault("QT_FFMPEG_DECODING_HW_DEVICE_TYPES",",")
from PySide6.QtMultimedia import QMediaPlayer,QAudioOutput,QVideoSink
from video_worker import state_folder
from subtitle_dubbing import open_dubbing, DragStrip, camera
from video_library import scan,home,pref,atomic
from PySide6.QtWidgets import QProgressBar,QPlainTextEdit
from PySide6.QtCore import QElapsedTimer,QEvent
from effects_engine import apply_preview_image_effects

MODES={"voiceover":"Lồng tiếng","review":"Review","review_summary":"Review tóm tắt"}
TOOLS=["Video","Text","Phụ đề","Logo","Watermark","Che Sub","Bộ lọc","Biến đổi","Xuất"]
FILTERS=["grayscale","sepia","vignette","cinematic","warm_tone","cool_tone","dream","noir","teal_amber","bleach_bypass","vintage_film","matte_fade"]
DEFAULT=dict(mode="voiceover",width=1920,height=1080,format="mp4",fps=30,musicVolume=25)
STYLE="""
QWidget#fast,QDialog{background:#0e121b;color:#edf3ff}
QFrame#panel{background:#131b29;border:1px solid #253147;border-radius:10px}
QToolButton{min-height:84px;padding:3px;font-size:11px}
QLabel,QCheckBox{background:transparent;color:#e3ebff;border:none}
QPushButton,QToolButton{background:#202d43;color:#edf4ff;border:1px solid #374863;border-radius:7px;padding:4px 8px;min-height:20px}
QPushButton:hover,QToolButton:hover{border-color:#8995ff;background:#293954}
QPushButton:checked,QToolButton:checked,QPushButton#go{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #6565ef,stop:1 #5044dd);border-color:#9894ff;color:white;font-weight:600}
QPushButton#voiceover:checked{background:#126578;border-color:#39cdc7}
QPushButton#review_summary:checked{background:#812ee3}
QPushButton:disabled{background:#192232;color:#708099;border-color:#253147}
QLineEdit,QComboBox,QDoubleSpinBox,QListWidget{background:#0c121e;border:1px solid #2e3d56;border-radius:6px;color:#ebf3ff;padding:4px;min-height:20px}
QListWidget{border:none;background:transparent;outline:none}
QListWidget::item{padding:8px;border-radius:6px}
QListWidget::item:selected{background:#2b345c;color:white}
QScrollArea{background:transparent;border:none}
QSlider::groove:horizontal{height:4px;background:#2a3850;border-radius:2px}
QSlider::handle:horizontal{width:11px;background:#fafaff;border:2px solid #565dff;border-radius:6px;margin:-4px 0}
QSlider::sub-page:horizontal{background:#5c6cec}
QPushButton#go:disabled{background:#1e2b40;border-color:#334563;color:#869ab6}
QScrollBar:vertical{width:4px;background:transparent}
QScrollBar::handle:vertical{background:#34435a;min-height:16px}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{height:0}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical{background:transparent}
QComboBox::drop-down{width:20px;border-left:1px solid #2a394e}
QCheckBox::indicator{width:15px;height:15px;border:1px solid #55698c;border-radius:4px;background:#0b1121}
QCheckBox::indicator:checked{background:#605bef;border-color:#a2aaff}
"""

def save(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    raw=json.dumps(data,ensure_ascii=False,indent=1).encode()
    f=QSaveFile(str(path))
    if not f.open(QIODevice.WriteOnly) or f.write(raw)!=len(raw) or not f.commit():
        raise OSError(f.errorString())

def clock(ms):
    s=int(ms)//1000
    return f"{s//3600:02}:{s//60%60:02}:{s%60:02}"

def box(parent=None,pad=5,row=False):
    layout=(QHBoxLayout if row else QVBoxLayout)(parent)
    layout.setContentsMargins(pad,pad,pad,pad)
    layout.setSpacing(5)
    return layout

def line(parent,*widgets):
    h=box(None,0,True)
    parent.addLayout(h)
    for w in widgets:
        if w is None:h.addStretch()
        else:h.addWidget(QLabel(w) if isinstance(w,str) else w)
    return h

def panel(layout,row=False,weight=0,pad=6):
    w=QFrame()
    w.setObjectName("panel")
    layout.addWidget(w,weight)
    return box(w,pad,row)

def title(text,size=16):
    w=QLabel(text)
    w.setStyleSheet(f"font-size:{size}px;font-weight:700")
    return w

def slider(maximum=100):
    w=QSlider(Qt.Horizontal)
    w.setRange(0,maximum)
    return w

from fast_canvas import Preview,Timeline
from fast_style import DEFAULT_CAPTION_FONT, load_caption_fonts, template, TITLE_TEMPLATES, text_rows, new_title, validate_titles
from subtitle_tracks import write_cues,parse_srt
from PySide6.QtWidgets import QFontComboBox


from fast_tools import Tools,StageGraph
from fast_artifacts import INPUTS
class FastEdit(QStackedWidget,Tools):
    def __init__(self,host):
        super().__init__()
        self.host=host
        load_caption_fonts()
        self.exe=Path(host.projects.exe)
        self.assets=self.exe.parents[2]/"assets"
        self.data=state_folder()/"FastEdit"
        self.history=self.data/"recent.json"
        self.setObjectName("fast")
        check=(self.assets/"studio/desktop/assets/icons/check.svg").as_posix()
        arrow=(self.assets/"studio/desktop/assets/icons/chevron-down.svg").as_posix()
        self.setStyleSheet(STYLE+f'QComboBox::down-arrow{{image:url("{arrow}");width:11px;height:11px}} QCheckBox::indicator:checked,QListWidget::indicator:checked{{image:url("{check}");background:#5859de;border-radius:4px}} QDoubleSpinBox{{padding:3px}} QDoubleSpinBox::up-button,QDoubleSpinBox::down-button{{width:0}}')
        self.options=DEFAULT.copy()
        self.new_options=DEFAULT.copy()
        self.records=[]
        self.path=None
        self.index=-1
        self.dirty=self.busy=False
        self.undo,self.redo=[],[]
        self.proc=QProcess(self)
        self.proc.setProcessChannelMode(QProcess.MergedChannels)
        self.proc.readyReadStandardOutput.connect(self.read)
        self.proc.finished.connect(self.finished)
        self.proc.errorOccurred.connect(self.failed)
        self.autosave=QTimer(self,singleShot=True,interval=900)
        self.autosave.timeout.connect(self.persist)
        self.scanning,self.thumbs={},{}
        self.scan_pool=QThreadPool(self)
        self.scan_pool.setMaxThreadCount(2)
        self.browser()
        self.workspace()
        from PySide6.QtWidgets import QApplication
        QApplication.instance().installEventFilter(self)
        self.speech_snapshot={key:self.speech_defaults(key) for key in self.modes}
        self.recent()
        self.setCurrentIndex(0)
        self.currentChanged.connect(lambda i:self.player.pause() if i==0 else None)

    def btn(self,text,slot,icon="",primary=False):
        b=QPushButton(text)
        if icon:
            path=self.assets/"studio/desktop/assets/icons"/(icon.removesuffix("-orange")+".svg")
            if not path.is_file():path=self.assets/"editor-icons"/(icon+".svg")
            if path.is_file():
                pix=QPixmap()
                import re
                tint={"captions-orange":"#ffb16d","open-dark":"#ffda87","sidebar/outline/folder-video":"#8acfff","film":"#8dc7fa","text":"#c39def","captions":"#c79cff","overlay":"#ee94c4","shield":"#75d7c9","mask-sub":"#7ddbcf","audio":"#63dfd1","save":"#71e8b9","mic":"#6ce1d1","review":"#d3c6ff","import-dark":"#ffdb91","export-dark":"#68dfb3","editor-filters":"#dad8ff","settings":"#c0ceee","folder":"#93caff"}.get(icon,"#bac7dc")
                pix.loadFromData(re.sub(rb"#[a-fA-F0-9]{6}",tint.encode(),path.read_bytes()),"SVG")
                b.setIconSize(QSize(18,18))
                b.setIcon(QIcon(pix))
        if icon=="bolt":
            pix=QPixmap()
            pix.loadFromData(b'<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 18 18"><path fill="#ffd071" d="M10 1 3 11h5l-1 6 8-10h-5Z"/></svg>',"SVG")
            b.setIcon(QIcon(pix))
        if primary:b.setObjectName("go")
        b.clicked.connect(lambda checked=False:slot())
        return b

    def browser(self):
        w=QWidget()
        self.addWidget(w)
        l=box(w,26)
        b=self.btn
        line(l,title("Dự án Fast Edit",28),None,b("Tạo từ Kho",lambda:self.shelf(True),"import-dark"),b("Hướng dẫn",self.help,"help"),b("Mở từ tệp",self.pick,"import-dark"),b("+ Tạo dự án",self.create,"",True))
        l.addWidget(QLabel("Tạo hoặc chọn dự án để tiếp tục thiết lập và xử lý video."))
        self.search=QLineEdit()
        self.search.setPlaceholderText("Tìm dự án Fast Edit...")
        self.search.setFixedWidth(300)
        self.search.textChanged.connect(self.recent)
        self.count=title("Gần đây")
        l.addSpacing(15)
        line(l,self.count,None,self.search,b("Làm mới",self.recent))
        self.projects=QListWidget()
        self.projects.setIconSize(QSize(66,52))
        self.projects.setContextMenuPolicy(Qt.CustomContextMenu)
        self.projects.customContextMenuRequested.connect(self.project_menu)
        self.projects.itemDoubleClicked.connect(lambda it:self.load(Path(it.data(Qt.UserRole))))
        l.addWidget(self.projects)
        self.empty=QLabel("Chưa có dự án. Chọn “Tạo dự án” để bắt đầu.",alignment=Qt.AlignCenter)
        l.addWidget(self.empty,1)

    def help(self):
        from PySide6.QtWidgets import QTextBrowser
        dlg=QDialog(self)
        dlg.setWindowTitle("Hướng dẫn Fast Edit")
        dlg.resize(680,510)
        layout=box(dlg,16)
        guide=QTextBrowser()
        guide.setStyleSheet("background:#101827;color:#e7eeff;border:none;padding:10px")
        guide.setHtml("""<h2>Fast Edit</h2><h3>1. Chuẩn bị</h3>Tạo dự án, thêm tệp hoặc chọn nhiều video trong Kho. Chỉ những hàng đã tích mới được xử lý. Tắt Áp dụng cho tất cả video để chỉnh riêng từng hàng.
<h3>2. Chọn nội dung</h3>Lồng tiếng dịch theo câu. Review và Review tóm tắt viết lời dẫn theo diễn biến. Ưu tiên SRT cùng tên khi chưa bật bắt buộc nhận dạng. Chọn nguồn dịch và giọng trong Thiết lập chung.
<h3>3. Chỉnh lớp</h3>Kéo đối tượng để di chuyển, kéo góc để đổi kích thước. Alt + kéo góc video để cắt. Nhấp phải logo để đặt nhanh. Ctrl+Z hoàn tác, Ctrl+Shift+Z làm lại.
<h3>4. Xuất và tiếp tục</h3>Thay đổi kiểu trình bày sẽ dùng lại âm lồng và phụ đề phù hợp. Muốn có giọng mới, nhấp phải hàng và chọn Tạo lại từ đầu. Nếu phiên AI hết hạn, kiểm tra Hồ sơ Web rồi tiếp tục phần thiếu. Xem lỗi trong cửa sổ Kết quả.""")
        layout.addWidget(guide)
        line(layout,None,self.btn("Đóng",dlg.accept))
        dlg.exec()

    def project_menu(self,pos):
        item=self.projects.itemAt(pos)
        if not item:return
        p=Path(item.data(Qt.UserRole))
        m=QMenu(self)
        rename=m.addAction("Đổi tên")
        forget=m.addAction("Xóa khỏi gần đây")
        delete=m.addAction("Xóa dự án")
        a=m.exec(self.projects.viewport().mapToGlobal(pos))
        try:
            if a==rename:
                name,ok=QInputDialog.getText(self,"Đổi tên","Tên dự án",text=p.stem)
                if not ok or not name.strip():return
                dest=p.with_name(name.strip()+".sdfast")
                if dest.exists():return self.warn("Tên dự án đã tồn tại.")
                p.rename(dest)
                if self.path==p:
                    self.path=dest
                    self.mark(self.dirty)
                self.paths[self.paths.index(str(p))]=str(dest)
                thumb=p.with_suffix(".sdfast.png")
                if thumb.exists() and not dest.with_suffix(".sdfast.png").exists():thumb.rename(dest.with_suffix(".sdfast.png"))
            elif a==forget:self.paths.remove(str(p))
            elif a==delete and p.suffix==".sdfast" and QMessageBox.question(self,"Xóa dự án",f"Xóa {p.name}? Media gốc được giữ lại.")==QMessageBox.Yes:
                p.unlink()
                if self.path==p:
                    self.autosave.stop()
                    self.path=None
                    self.dirty=False
                self.paths.remove(str(p))
            else:return
            save(self.history,self.paths)
            self.recent()
        except (ValueError,OSError) as exc:self.warn(exc)

    def recent(self):
        try:self.paths=json.loads(self.history.read_text("utf8"))
        except (OSError,ValueError):self.paths=[]
        self.projects.clear()
        for name in self.paths:
            p=Path(name)
            if p.is_file() and self.search.text().casefold() in p.stem.casefold():
                from datetime import datetime
                try:
                    if p.stat().st_size>32*1024*1024:raise ValueError("Dự án vượt 32 MB.")
                    obj=json.loads(p.read_text("utf8"))
                    stamp=datetime.fromtimestamp(p.stat().st_mtime).strftime("%d/%m/%Y · %H:%M")
                    count=len(obj["records"])
                except (ValueError,KeyError,TypeError,OSError):continue
                it=QListWidgetItem(f"{p.stem}\n{count} video  ·  {stamp}\n{p.parent}")
                it.setSizeHint(QSize(0,92))
                it.setIcon(QIcon(str(self.assets/"studio/desktop/assets/icons/film.svg")))
                it.setData(Qt.UserRole,name)
                self.projects.addItem(it)
                thumbnail=p.with_suffix(".sdfast.png")
                if thumbnail.exists():it.setIcon(QIcon(str(thumbnail)))
                button=self.btn("Mở dự án",lambda path=p:self.load(path),"import-dark")
                button.setFixedWidth(112)
                right=QWidget()
                line(box(right,10),None,button)
                self.projects.setItemWidget(it,right)
        n=self.projects.count()
        self.count.setText(f"Gần đây   {n}")
        self.empty.setVisible(not n)
        self.projects.setVisible(bool(n))

    def create(self):
        d=QDialog(self)
        d.setWindowTitle("Tạo dự án mới")
        d.resize(520,276)
        l=box(d,18)
        name=QLineEdit("Dự án mới")
        folder=QLineEdit(str(self.data/"Projects"))
        l.addWidget(QLabel("Tên dự án"))
        l.addWidget(name)
        l.addWidget(QLabel("Thư mục lưu"))
        line(l,folder,self.btn("Chọn...",lambda:self.folder(folder)))
        l.addWidget(QLabel("Dự án được lưu ngay khi tạo. Media gốc vẫn nằm tại vị trí hiện tại."))
        line(l,None,self.btn("Hủy",d.reject),self.btn("Tạo và mở",d.accept,"",True))
        if d.exec():
            s=name.text().strip()
            if not s or Path(s).name!=s or not folder.text().strip():return self.warn("Tên hoặc thư mục chưa hợp lệ.")
            p=Path(folder.text())/(s+".sdfast")
            if p.exists():return self.warn("Tên dự án đã tồn tại.")
            try:
                options=DEFAULT|self.speech_defaults("voiceover")
                prefpath=self.data/"Presets/default.txt"
                if prefpath.is_file():
                    selected=Path(prefpath.read_text("utf8"))
                    if selected.is_file() and selected.suffix==".sdtemplate":
                        options.update(json.loads(selected.read_text("utf8")))
                        options["presetName"]=selected.stem
                save(p,dict(version=1,records=[],options=options,output=str(home(state_folder())/"Fast Edit")))
            except (ValueError,TypeError,OSError) as e:return self.warn(e)
            self.load(p)
            return self.path==p

    def folder(self,field):
        s=QFileDialog.getExistingDirectory(self,"Chọn thư mục",field.text())
        if s:
            field.setText(s)
            if field is self.output:
                atomic(state_folder()/"video-export-folder.txt",s.encode("utf8"))
                self.mark()

    def pick(self):
        s=QFileDialog.getOpenFileName(self,"Mở dự án","","Fast Edit (*.sdfast *.rnc)")[0]
        if s:self.load(Path(s))

    def import_rnc(self,obj):
        if not isinstance(obj,dict) or obj.get("version")!=1 or obj.get("kind")!="rinachi-fast-edit":
            raise ValueError("Cần dự án Fast Edit phiên bản 1.")
        title=obj.get("title")
        records=obj.get("records")
        if not isinstance(title,str) or not 1<=len(title.strip())<=160 or not isinstance(records,list) or len(records)>5000:
            raise ValueError("Tên hoặc số lượng video không hợp lệ.")
        def config(src):
            if not isinstance(src,dict):raise ValueError("Sai cấu hình video.")
            mode=src.get("mode","voiceover")
            if mode not in MODES:mode="voiceover"
            result=DEFAULT|dict(mode=mode)
            for field,key in (("subtitle_font","font"),("subtitle_color","color"),("voice","speaker"),("voice_engine","engine"),("filter","filter")):
                if isinstance(src.get(field),str):result[key]=src[field]
            for field,key,low,high in (("subtitle_size","size",12,300),("subtitle_x","sx",0,1),("subtitle_y","sy",0,1),("voice_rate","rate",50,200),("review_density","density",25,100),("fps","fps",1,120)):
                if field in src:
                    value=max(low,min(high,float(src[field])))
                    result[key]=value if high==1 else round(value)
            for field,key in (("voice_model","engine"),("filter_id","filter"),("subtitle_file","srt"),("music","music"),("music_file","music"),("logo","logo"),("logo_file","logo"),("stt_language","language"),("stt_model","model"),("format","format"),("export_speed","exportSpeed")):
                if isinstance(src.get(field),str):result[key]=src[field]
            for field,key,low,high in (("subtitle_weight","weight",100,900),("subtitle_columns","columns",12,100),
                                       ("subtitle_lines","lines",1,3),("subtitle_border","border",0,12),
                                       ("subtitle_opacity","opacity",0,1),("subtitle_rotation","angle",-360,360),
                                       ("subtitle_scale","zoom",.05,10),("subtitle_line_spacing","spacing",.5,3),
                                       ("subtitle_stroke","stroke",0,8),("narration_volume","gain",0,10)):
                if field in src:
                    value=max(low,min(high,float(src[field])))
                    result[key]=round(value) if key in ("weight","columns","lines") else value
            if isinstance(src.get("subtitle_outline"),str):result["outline"]=src["subtitle_outline"]
            if src.get("subtitle_alignment") in ("left","right","center"):result["align"]=src["subtitle_alignment"]
            if isinstance(src.get("subtitle_italic"),bool):result["italic"]=src["subtitle_italic"]
            if "output_lufs" in src:result["output_lufs"]=max(-24,min(-10,float(src["output_lufs"])))
            if result.get("filter")=="none":result["filter"]=""
            for field,key,low,high in (("trim_start","start",0,864000),("trim_end","end",0,864000),("speed","speed",.25,4),("original_volume","original",0,10),("voice_volume","gain",0,10),("music_volume","musicVolume",0,100),("logo_size","logoScale",.01,1),("logo_x","logoX",0,1),("logo_y","logoY",0,1),("logo_opacity","logoOpacity",0,1)):
                if field in src:
                    value=max(low,min(high,float(src[field])))
                    result[key]=round(value*100 if value<=1 else value) if key=="musicVolume" else value
            for field,key in (("video_enabled","showVideo"),("narration_enabled","voice"),("subtitles","subtitles"),("voice_gender","gender"),("output_normalize","output_normalize")):
                if isinstance(src.get(field),bool):result[key]=src[field]
            if isinstance(src.get("subtitles_visible"),bool):
                result["subtitlesVisible"]=src["subtitles_visible"]
            tools=src.get("editor_tools") or {}
            if not isinstance(tools,dict):raise ValueError("Công cụ dự án không hợp lệ.")
            transform=tools.get("video_transform",{})
            if isinstance(transform,dict):
                for key in ("rotation","scale","x","y"):
                    if isinstance(transform.get(key),(float,int)):result[key]=transform[key]
                for k in ("flip_x","flip_y"):
                    if k in transform:result[{"flip_x":"flipX","flip_y":"flipY"}[k]]=bool(transform[k])
                if transform.get("aspect") in ("1:1","9:16","16:9"):result["aspect"]=transform["aspect"]
            params=tools.get("filter_params",src.get("filter_params"))
            if isinstance(params,dict) and result.get("filter"):
                fx=result["filter"]
                raw=params.get(fx,params)
                if isinstance(raw,dict):result["filter_params"]={fx:{k:v for k,v in raw.items() if isinstance(v,(float,int))}}
            cover=tools.get("cover") or tools.get("subtitle_cover")
            if isinstance(cover,dict):
                result["cover"]=bool(cover.get("enabled",True))
                if cover.get("mode") in ("blur","strong_blur","mosaic","neighbor","black","reconstruct","color"):result["coverMode"]=cover["mode"]
                region=cover.get("region")
                if isinstance(region,list) and len(region)==4:result.update(zip(("cx","cy","cw","ch"),[max(0,min(1,float(n))) for n in region]))
            rows=src.get("project_texts",[])
            if not isinstance(rows,list) or len(rows)>24:raise ValueError("Danh sách chữ không hợp lệ.")
            from fast_style import TITLE_TEMPLATES,new_title
            for row in rows:
                if not isinstance(row,dict):raise ValueError("Lớp chữ không hợp lệ.")
                template=row.get("template",row.get("template_id"))
                if not isinstance(template,str):template=None
                if template not in TITLE_TEMPLATES and row.get("text_style"):
                    template=next((k for k,v in TITLE_TEMPLATES.items() if v.get("text_style")==row["text_style"]),None)
                spec=new_title(template if template in TITLE_TEMPLATES else next(iter(TITLE_TEMPLATES)))
                spec["text"]=str(row.get("text",""))
                for old,new in (("font","font"),("color","color"),("x","sx"),("y","sy"),("size","size"),("rotation","angle"),("scale","zoom")):
                    if old in row and isinstance(row[old],(str,) if new in ("font","color") else (int,float)):spec[new]=row[old]
                effects=row.get("text_effects",{})
                if not isinstance(effects,dict):effects={}
                values={**effects,**row}
                for old,new in (("font_family","font"),("outline","outline"),("shadow","shadow"),("glow_color","glowColor")):
                    if isinstance(values.get(old),str):spec[new]=values[old]
                for old,new in (("outline_enabled","outlined"),("italic","italic"),("background","background")):
                    if type(values.get(old)) is bool:spec[new]=values[old]
                for old,new,lo,hi in (("opacity","opacity",0,1),("font_weight","weight",100,900),("font_size","size",6,500),
                                      ("outline_width","border",0,30),("glow_intensity","glow",0,100),("glow_blur","blur",0,100),
                                      ("background_padding","padding",0,100),("background_radius","radius",0,100),("text_stroke","stroke",0,30)):
                    if isinstance(values.get(old),(int,float)):spec[new]=max(lo,min(hi,values[old]))
                for key in ("shadow_dx","shadow_dy","shadow_blur"):
                    if type(values.get(key)) in (int,float):spec[key]=max(0 if key=="shadow_blur" else -100,min(100,values[key]))
                if row.get("text_alignment") in ("left","center","right"):spec["align"]=row["text_alignment"]
                result.setdefault("projectTexts",[]).append(spec)
            marks=tools.get("watermark",{})
            if isinstance(marks,dict):marks=marks.get("marks",[])
            if isinstance(marks,list):
                for n,row in enumerate(marks[:24]):
                    if not isinstance(row,dict) or not row.get("text"):continue
                    base=dict(x=.5,y=.5,scale=1,opacity=1,font_size=32)
                    for k in base:
                        v=(row.get("base") or row).get(k)
                        if isinstance(v,(float,int)):base[k]=v
                    from video_overlays import Watermark
                    raw=row.get("settings",row)
                    settings=Watermark()
                    if isinstance(raw,dict):
                        for field in vars(settings):
                            value=raw.get(field)
                            if value is None:continue
                            old=getattr(settings,field)
                            if not isinstance(value,type(old)) and not (type(old)==float and type(value)==int):continue
                            setattr(settings,field,value)
                            try:settings.validate()
                            except ValueError:setattr(settings,field,old)
                    result.setdefault("marks",[]).append(dict(id=f"mark-{n}",text=str(row["text"]),font=str(row.get("font","Segoe UI")),color=str(row.get("color","#ffffff")),base=base,settings=vars(settings)))
            return result
        rows=[]
        for r in records:
            if not isinstance(r,dict) or not isinstance(r.get("path"),str) or not r["path"] or "\0" in r["path"]:
                raise ValueError("Nguồn video không hợp lệ.")
            rows.append(dict(source=r["path"],options=config(r.get("config",{})),checked=bool(r.get("checked",True))))
        return dict(title=title,version=1,records=rows,options=config(obj.get("config",{})),apply_all=bool(obj.get("apply_all",True)),
                    new_video_config=config(obj.get("new_video_config",obj.get("config",{}))),selected=int(obj.get("current",0)),
                    playhead=round(float(obj.get("position",0))*1000),output=str(home(state_folder())/"Fast Edit"))

    def load(self,p):
        missing=0
        try:
            if p.stat().st_size>32*1024*1024:raise ValueError("Dự án vượt 32 MB.")
            if p.suffix.lower()==".rnc":
                from rnv import decode
                from edit_project_key import load_key
                from fast_artifacts import import_record_audio
                import wave, subprocess
                raw=decode(p.read_bytes(),key_loader=load_key)
                obj=self.import_rnc(raw)
                for r,src in zip(obj["records"],raw["records"]):
                    try:
                        missing+=import_record_audio(r,src,p.absolute().parent,self.data/"Imports")
                    except (OSError,ValueError,KeyError,AttributeError,TypeError,OverflowError,EOFError,wave.Error,ZeroDivisionError,subprocess.SubprocessError):
                        missing+=1
                self.data.mkdir(parents=True,exist_ok=True)
                dest=self.data/(p.stem+".sdfast")
                n=1
                while dest.exists():
                    dest=self.data/f"{p.stem} ({n}).sdfast"
                    n+=1
                p=dest
                save(p,obj)
            else:obj=json.loads(p.read_text("utf8"))
            if not isinstance(obj,dict) or not isinstance(obj.get("records"),list):raise ValueError("Sai định dạng")
            if len(obj["records"])>5000:raise ValueError("Tối đa 5000 video.")
            index=int(obj.get("selected",0))
            pos=max(0,int(obj.get("playhead",0)))
            if obj["version"]!=1 or not isinstance(obj["records"],list):raise ValueError("Sai định dạng")
            for r in obj["records"]:
                if not isinstance(r["source"],str) or r["options"]["mode"] not in MODES:raise ValueError("Sai dữ liệu")
                validate_titles(r["options"])
            validate_titles(obj.get("options",{}))
            self.path=p
            self.tool=0
            self.records=obj["records"]
            self.options=DEFAULT|obj.get("options",{})
            self.new_options=deepcopy(DEFAULT|obj.get("new_video_config",self.options))
            self.all.setChecked(bool(obj.get("apply_all",True)))
            self.output.setText(pref(state_folder(),"video-export-folder") or obj["output"])
            self.paths=[str(p)]+[x for x in self.paths if x!=str(p)]
            save(self.history,self.paths[:80])
        except (ValueError,OverflowError,KeyError,TypeError,OSError) as e:return self.warn(e)
        self.undo.clear()
        self.redo.clear()
        self.login_retry=None
        self.last_key=None
        self.setCurrentIndex(1)
        self.refresh(index)
        if pos:self.seek_to(pos)
        self.mark(False)
        if missing:self.warn(f"Đã nhập dự án. Có {missing} bản âm lồng hoặc lịch sử bị thiếu hay không hợp lệ.")

    def mark(self,value=True):
        for btn,stack,label in ((self.undo_btn,self.undo,"Hoàn tác"),(self.redo_btn,self.redo,"Làm lại")):
            btn.setEnabled(bool(stack))
            btn.setToolTip(f"{label} · {stack[-1][-1]} ({len(stack)} bước)" if stack else label)
        self.dirty=value
        self.autosave.stop()
        if value and self.path and not self.busy:self.autosave.start()
        if self.path:
            current=Path(self.record().get("source","")).name
            msg=f"Dự án: {self.path.stem}  ›  "+(current or "Chọn video để thiết lập")
            self.saved_state.setText("Chưa lưu" if value else "Đã lưu")
            self.saved_state.setStyleSheet("font-size:11px;color:"+("#edbd66" if value else "#86c8bb"))
            self.name.setText(msg)
            self.name.setToolTip(msg)

    def persist(self):
        if not self.path:return True
        try:
            payload=dict(version=1,title=self.path.stem,updated=int(time.time()),records=self.records,options=self.options,output=self.output.text(),
                         selected=self.index,playhead=self.seek.value(),apply_all=self.all.isChecked(),new_video_config=self.new_options)
            if len(json.dumps(payload,ensure_ascii=False).encode())>32*1024*1024:raise OSError("Dự án vượt 32 MB.")
            save(self.path,payload)
            if self.record() and self.record()["source"] in self.thumbs:
                thumb=self.thumbs[self.record()["source"]][1]
                if not thumb.isNull():thumb.save(str(self.path.with_suffix(".sdfast.png")))
            self.mark(False)
            return True
        except OSError as e:
            self.warn(e)
            return False

    def warn(self,err):
        QMessageBox.warning(self,"Fast Edit",str(err))

    def leave(self):
        if self.busy:
            self.warn("Hãy dừng hoặc chờ xử lý xong.")
            return False
        if self.dirty:
            a=QMessageBox.question(self,"Fast Edit","Lưu thay đổi của dự án?",QMessageBox.Save|QMessageBox.Discard|QMessageBox.Cancel)
            if a==QMessageBox.Cancel or (a==QMessageBox.Save and not self.persist()):return False
            self.mark(False)
        return True

    def back(self):
        if self.leave():
            self.recent()
            self.setCurrentIndex(0)

    def hideEvent(self,event):
        self.player.pause()
        super().hideEvent(event)

    def workspace(self):
        self.work=QWidget()
        self.addWidget(self.work)
        l=box(self.work,4)
        b=self.btn
        self.head=h=panel(l,True,pad=4)
        self.name=QLabel()
        self.name.setStyleSheet("color:#90a2bc;font-size:11px")
        h.setContentsMargins(6,3,6,3)
        l.setSpacing(4)
        h.setSpacing(6)
        self.name.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        back=b("Dự án",self.back,"back")
        back.setFixedSize(76,32)
        h.addWidget(back)
        bolt=b("",lambda:None,"bolt")
        bolt.setStyleSheet("background:transparent;border:none;padding:0")
        bolt.setFixedWidth(17)
        bolt.setAttribute(Qt.WA_TransparentForMouseEvents)
        h.addWidget(bolt)
        h.addWidget(title("Fast Edit",14))
        h.addWidget(self.name,1)
        self.saved_state=QLabel()
        h.addWidget(self.saved_state)
        self.modes={}
        modes=panel(h,True,pad=3)
        modes.setSpacing(1)
        modes.parentWidget().setFixedSize(344,36)
        modes.parentWidget().setStyleSheet("""
        QFrame#panel{background:#0f1623;border:1px solid #324765;border-radius:9px}
        QPushButton{padding:0 6px;border:1px solid transparent;background:transparent;border-radius:6px}
        QPushButton:hover:!checked{background:#202e45}
        QPushButton#voiceover:checked{background:#086990;border-color:#6ce1ed}
        QPushButton#review:checked{background:#5149d8;border-color:#9688ff}
        QPushButton#review_summary:checked{background:#812ee3;border-color:#c095ff}
        """)
        for k,ic in zip(MODES,("mic","review","review")):
            w=b(MODES[k],lambda k=k:self.switch_mode(k),ic)
            w.setCheckable(True)
            w.setObjectName(k)
            self.modes[k]=w
            w.setIconSize(QSize(14,14))
            w.setFixedHeight(28)
            modes.addWidget(w, [109,90,135][len(self.modes)-1])
        self.templates=b("Chọn mẫu...",self.preset_library,"open-dark")
        self.templates.setMinimumWidth(155)
        for w in [self.templates,b("Lưu mẫu",self.save_preset,"save"),
                  b("",lambda:self.host.open_settings(1 if self.options["mode"]=="voiceover" else 3),"settings"),
                  b("Lưu dự án",self.persist,"save")]:
            w.setFixedHeight(32)
            if not w.text():w.setFixedWidth(30);w.setStyleSheet("padding:0")
            h.addWidget(w)
        mid=box(None,0,True)
        l.addLayout(mid,1)
        self.main=mid
        left=box(None,0)
        mid.addLayout(left)
        left.setSpacing(5)
        mid.setSpacing(4)
        q=panel(left,weight=1)
        q.parentWidget().setFixedWidth(220)
        q.setSpacing(4)
        self.badge=QLabel()
        self.badge.setStyleSheet("background:#202844;border:1px solid #445074;border-radius:8px;padding:2px 9px;font-size:11px")
        line(q,title("Hàng đợi",14),None,self.badge)
        add_row=line(q,b("+ Video",self.pick_video),b("Từ kho",self.shelf,"sidebar/outline/folder-video"))
        for j in range(2):
            add_row.itemAt(j).widget().setStyleSheet("min-height:22px")
            add_row.itemAt(j).widget().setFixedHeight(32)
        self.queue=QListWidget()
        self.queue.setIconSize(QSize(48,54))
        self.queue.setStyleSheet("QListWidget::item{padding:5px 1px;border:1px solid transparent;border-radius:9px} QListWidget::item:selected{border:1px solid #7275db;background:#202a42} QListWidget::indicator:checked{background:#6463f1;border-radius:4px}")
        self.queue.itemChanged.connect(self.checked_item)
        self.queue.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.queue.currentRowChanged.connect(self.select)
        self.delete_selection=None
        self.queue.itemDoubleClicked.connect(self.play_result)
        self.queue.setContextMenuPolicy(Qt.CustomContextMenu)
        self.queue.customContextMenuRequested.connect(self.menu)
        q.addWidget(self.queue,1)
        self.pick_delete=b("Chọn xóa",self.toggle_delete,"delete")
        self.clear_queue=b("Xóa tất cả",lambda:self.remove(True))
        self.pick_all=b("Tích tất cả",self.toggle_all)
        self.pick_all.hide()
        self.cancel_delete=b("Hủy",self.cancel_selection)
        actions=panel(q,True,pad=4)
        actions.setSpacing(4)
        actions.parentWidget().setStyleSheet("QFrame#panel{background:#101827} QPushButton{font-size:11px;padding:4px}")
        for button in (self.pick_delete,self.clear_queue,self.pick_all):actions.addWidget(button,1)
        q.addWidget(self.cancel_delete)
        self.cancel_delete.hide()
        def section(name,icon):
            outer=panel(left,pad=6)
            outer.setSpacing(4)
            body=QWidget()
            body.setSizePolicy(QSizePolicy.Preferred,QSizePolicy.Fixed)
            toggle=b("",lambda:body.setVisible(toggle.isChecked()),"chevron-down")
            toggle.setCheckable(True)
            toggle.setChecked(True)
            toggle.setAccessibleName(name)
            toggle.setToolTip("Thu gọn / mở rộng "+name.lower())
            toggle.setFixedSize(24,20)
            toggle.setStyleSheet("QPushButton{min-height:0;padding:0;background:#1a2539} QPushButton:checked{background:#283052;border-color:#8387ff}")
            down=toggle.icon()
            up=QIcon(down.pixmap(16,16).transformed(QTransform().rotate(180)))
            def arrow(on):
                toggle.setIcon(down if on else up)
            toggle.toggled.connect(arrow)
            label=QLabel()
            label.setPixmap(b("",lambda:None,icon).icon().pixmap(14,14))
            line(outer,label,title(name,13),None,toggle)
            outer.addWidget(body)
            inner=box(body,0)
            inner.setSpacing(4)
            return inner
        m=section("Nhạc nền","audio")
        self.music=b("Chọn nhạc nền...",lambda:self.file("music","Nhạc (*.mp3 *.aac *.wav *.m4a *.flac)"),"audio")
        self.music.setFixedHeight(32)
        self.music.setStyleSheet("min-height:22px")
        clear=b("×",lambda:self.change("music","",True))
        clear.setFixedSize(24,28)
        clear.setStyleSheet("padding:0")
        self.music_level=slider()
        self.music_level.setStyleSheet("QSlider{padding:0 2px}")
        self.music_level.valueChanged.connect(lambda v:self.change("musicVolume",v))
        self.level=QDoubleSpinBox()
        self.level.setDecimals(0)
        self.level.setStyleSheet("min-height:24px")
        self.level.setRange(0,100)
        self.level.setSuffix("%")
        self.level.setFixedSize(58,32)
        self.level.valueChanged.connect(lambda v:self.music_level.setValue(int(v)))
        line(m,self.music,clear)
        vol=QLabel("Âm lượng")
        vol.setStyleSheet("font-size:11px;color:#8c9eb6")
        line(m,vol,self.music_level,self.level)
        out=section("Đầu ra","export-dark")
        out.setSpacing(0)
        self.stats=[]
        for key in ("Định dạng","Độ phân giải","Tốc độ khung"):
            value=QLabel()
            self.stats.append(value)
            row=QWidget()
            row.setFixedHeight(26)
            row.setStyleSheet("QLabel{border-bottom:1px solid #223046}")
            line(box(row,0),QLabel(key),None,value)
            out.addWidget(row)
        center=box(None,0)
        mid.addLayout(center,10)
        center.setSpacing(4)
        bar=panel(center,True,pad=3)
        self.drag_strip=DragStrip()
        bar.addWidget(self.drag_strip)
        h=self.drag_strip.row
        self.tools=[]
        self.tool=0
        for i,ic in enumerate(["film","text","captions","overlay","shield","mask-sub","editor-filters","settings","export-dark"]):
            w=b(TOOLS[i],lambda i=i:self.inspect(i),ic)
            w.setCheckable(True)
            w.setFixedHeight(34)
            w.setStyleSheet("QPushButton{min-height:26px;padding:3px 10px;font-size:11px;font-weight:600;border-radius:8px}")
            w.setToolTip(TOOLS[i])
            self.tools.append(w)
            h.addWidget(w)
        h.addStretch()
        self.drag_strip.bind()
        self.details=False
        self.preview=Preview(self)
        center.addWidget(self.preview,1)
        blank=box(self.preview)
        blank.addStretch()
        h=line(blank,None)
        a=panel(h,pad=16)
        self.intro=a.parentWidget()
        self.intro.setFixedSize(390,188)
        self.intro.setStyleSheet("QLabel{color:#8fa4bf;font-size:11px} QPushButton{min-height:22px}")
        a.setContentsMargins(20,14,20,14)
        intro_title=title("Thêm video để bắt đầu",18)
        intro_title.setStyleSheet("font-size:18px;color:#d5def6;font-weight:600")
        a.addWidget(intro_title,0,Qt.AlignCenter)
        a.addSpacing(19)
        a.addWidget(QLabel("Video hoặc tệp ghép ảo .rnv\nChọn mẫu và xử lý nền khi xuất video",alignment=Qt.AlignCenter))
        a.addSpacing(13)
        line(a,b("Chọn tệp",self.pick_video,"open-dark"),b("Từ kho",self.shelf,"sidebar/outline/folder-video")).setSpacing(9)
        h.addStretch()
        blank.addStretch()
        self.player=QMediaPlayer(self)
        self.audio=QAudioOutput(self)
        self.sink=QVideoSink(self)
        self.player.setAudioOutput(self.audio)
        self.player.setVideoSink(self.sink)
        self.sink.videoFrameChanged.connect(self.preview.frame)
        self.seek=slider(0)
        self.seek.setFixedHeight(22)
        self.seek.setStyleSheet("QSlider{padding:0 5px}")
        self.virtual=None
        self.offset=0
        self.pending_seek=None
        self.player.mediaStatusChanged.connect(self.media_status)
        self.seek_delay=QTimer(self,interval=45,singleShot=True)
        self.seek_delay.timeout.connect(lambda:self.seek_to(self.seek.value()))
        self.seek.sliderMoved.connect(lambda _:self.seek_delay.start())
        self.seek.sliderReleased.connect(lambda:self.mark() if not self.busy else None)
        self.player.positionChanged.connect(self.position)
        self.player.durationChanged.connect(self.duration)
        center.addWidget(self.seek)
        self.timer=QLabel("00:00:00 / 00:00:00")
        self.extra_audio=[]
        for _ in range(2):
            player=QMediaPlayer(self)
            output=QAudioOutput(self)
            player.setAudioOutput(output)
            self.extra_audio.append((player,output))
        self.player.playbackStateChanged.connect(self.sync_sound)
        self.volume=slider()
        self.volume.setMaximumWidth(85)
        self.volume.setStyleSheet("QSlider{padding:0 2px}")
        self.master_volume=25
        self.volume_layer=QComboBox(self)
        self.volume_layer.addItems(["Tổng","Gốc","Lồng","Nhạc"])
        self.volume_layer.hide()
        self.volume_button=b("",self.volume_menu,"audio")
        self.volume_button.setAccessibleName("Chọn lớp âm thanh")
        self.volume_button.setFixedWidth(19)
        self.volume_button.setStyleSheet("QPushButton{padding:0;border:0;background:transparent} QPushButton:hover{background:#253951}")
        self.volume_layer.currentIndexChanged.connect(self.volume_selection)
        self.volume.setValue(25)
        self.volume.valueChanged.connect(self.adjust_volume)
        self.play=b("",self.toggle)
        self.play.setFixedSize(34,34)
        self.play.setIconSize(QSize(20,20))
        self.play.setStyleSheet("QPushButton{border:1px solid #a4a7ff;min-height:32px;max-height:32px;border-radius:16px;padding:0;background:#5857ed;font-size:17px} QPushButton:hover{background:#7572ff}")
        def playback_icon(*_):
            playing=self.player.isPlaying()
            shape="M5 3h4v14H5zM12 3h4v14h-4z" if playing else "M6 2l12 8-12 8z"
            pix=QPixmap()
            pix.loadFromData(f'<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20"><path fill="#fff" d="{shape}"/></svg>'.encode(),"SVG")
            self.play.setIcon(QIcon(pix))
            self.play.setToolTip("Tạm dừng" if playing else "Phát")
        playback_icon()
        self.player.playbackStateChanged.connect(playback_icon)
        self.fit=b("Fit",lambda:self.batch_change(dict(x=.5,y=.5,scale=1),7),"editor-fit")
        self.dub_button=b("Sửa Sub/Lồng",lambda:open_dubbing(self,fast=True),"captions")
        self.dub_button.setToolTip("Chỉnh sửa từng câu phụ đề, tua nhanh và tạo lại âm lồng")
        player_row=line(center,self.timer,None,b("−10s",lambda:self.jump(-10000)),self.play,b("+10s",lambda:self.jump(10000)),None,
             self.volume_button,self.volume,self.fit,self.dub_button,camera(b("",self.snapshot)),b("",lambda:self.inspect(2),"captions-orange"))
        player_row.setSpacing(3)
        for i,width in ((2,47),(4,47),(9,122),(10,36),(11,36)):
            player_row.itemAt(i).widget().setFixedSize(width,32)
            player_row.itemAt(i).widget().setStyleSheet("QPushButton{min-height:22px;padding:4px 6px}")
        t=panel(center,pad=5)
        t.setSpacing(2)
        self.timeline=t.parentWidget()
        self.timeline.setStyleSheet("QScrollArea{background:#101723} QWidget#tracks{background:#182233}")
        self.strip=Timeline(self)
        self.strip.setObjectName("tracks")
        self.strip.setAccessibleName("Timeline Fast Edit")
        self.undo_btn=b("",lambda:self.restore(False),"undo")
        self.redo_btn=b("",lambda:self.restore(True),"redo")
        timeline_title=QLabel("TIMELINE")
        timeline_title.setStyleSheet("color:#94a5bf;font-size:11px")
        remove=self.delete_layer=b("",self.remove_layer,"delete")
        remove.setToolTip("Xóa đối tượng đã chọn (Delete)")
        remove.setEnabled(False)
        self.extra_audio[1][0].durationChanged.connect(lambda _:self.strip.update())
        for button in (self.undo_btn,self.redo_btn,remove):
            button.setFixedSize(24,22)
            button.setStyleSheet("QPushButton{min-height:0;padding:0;background:#1a2436} QPushButton:hover:enabled{border-color:#808bff}")
        line(t,timeline_title,None,self.undo_btn,self.redo_btn,remove)
        scroll=QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.strip)
        scroll.setStyleSheet("QScrollArea{border:0;background:#172130} QScrollBar:vertical{width:5px;background:#131b29;margin:0} QScrollBar::handle:vertical{background:#30405b;min-height:18px} QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{height:0}")
        self.timeline_scroll=scroll
        scroll.setFixedHeight(134)
        t.addWidget(scroll)
        right=panel(mid,weight=5,pad=10)
        self.inspector=right.parentWidget()
        right.setSpacing(8)
        self.inspector.setMaximumWidth(500)
        self.inspector.setMinimumWidth(260)
        self.heading=title("")
        right.addWidget(self.heading)
        self.scroll=QScrollArea()
        self.scroll.setWidgetResizable(True)
        right.addWidget(self.scroll)
        self.all=QCheckBox("Áp dụng cho tất cả video")
        self.all.setChecked(True)
        self.all.clicked.connect(lambda *_:self.mark())
        line(right,self.all,None,b("Đặt lại",lambda:self.apply(DEFAULT|{k:v for k,v in self.options.items() if k in ("engine","speaker","rate","mode","modeVoices")})))
        footer=panel(l,True)
        footer.addWidget(QLabel("Thư mục đầu ra"))
        self.output=QLineEdit()
        self.output.setReadOnly(True)
        footer.addWidget(self.output,1)
        self.browse=b("...",lambda:self.folder(self.output),"open-dark")
        footer.addWidget(self.browse)
        self.status=QLabel()
        self.status.setMaximumWidth(425)
        footer.addWidget(self.status)
        self.run=b("Bắt đầu xử lý",self.start_stop,"bolt",True)
        self.run.setFixedSize(118,32)
        self.run.setStyleSheet("QPushButton{min-height:22px}")
        footer.addWidget(self.run)
        self.reopen=b("",lambda:(self.progress.show(),self.progress.raise_()))
        self.reopen.setFixedSize(246,44)
        self.reopen.setAccessibleName("Đang xử lý · Nhấn để mở tiến độ")
        info=box(self.reopen,6,True)
        self.ring=QLabel()
        info.addWidget(self.ring)
        hint=QLabel('<b>Đang xử lý</b><br><span style="font-size:10px">Nhấn để mở tiến độ</span>')
        info.addWidget(hint,1)
        self.progress_badge=QLabel(alignment=Qt.AlignCenter)
        self.progress_badge.setFixedSize(55,25)
        self.progress_badge.setStyleSheet("background:#315150;color:#91ffe0;border-radius:6px;font-weight:bold")
        info.addWidget(self.progress_badge)
        for part in (hint,self.ring,self.progress_badge):part.setAttribute(Qt.WA_TransparentForMouseEvents)
        footer.insertWidget(footer.count()-1,self.reopen)
        self.reopen.hide()
        self.progress=QFrame(self.work)
        self.progress.setObjectName("panel")
        self.progress.setStyleSheet("""
QFrame#panel{background:rgba(10,17,29,228);border:1px solid #405674;border-radius:11px}
QLabel#pill{background:#1b283a;border:1px solid #485f79;border-radius:8px;padding:6px 12px}
QProgressBar{background:#35425a;border:0;border-radius:4px}
QProgressBar::chunk{background:#ab92ff;border-radius:4px}
QFrame#activity{background:rgba(18,27,41,172);border:1px solid #3b5069;border-radius:8px}
QPlainTextEdit{background:transparent;color:#e2efff;border:none;font:11px Consolas;padding:8px}
""")
        self.reopen.setStyleSheet("QPushButton{background:#193346;border:1px solid #54839a;border-radius:10px;font-weight:600;padding:2px 12px}")
        l=box(self.progress,0)
        l.setContentsMargins(24,12,24,12)
        l.setSpacing(7)
        def pill(text):
            w=QLabel(text)
            w.setObjectName("pill")
            return w
        self.spec=pill("")
        self.run_type=pill("Tự động đến khi xuất")
        line(l,title('<span style="color:#ffcf62">⚡</span> Đang xử lý Fast Edit',21),None,self.spec,self.run_type)
        self.active_title=QLabel()
        self.active_title.setTextFormat(Qt.PlainText)
        l.addWidget(self.active_title)
        self.graph=StageGraph()
        l.addWidget(self.graph,1)
        self.stage=QLabel(self.progress)
        self.stage.hide()
        self.overall=QLabel()
        line(l,"Tổng hàng đợi",None,self.overall)
        self.bar=QProgressBar()
        self.bar.setRange(0,1000)
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(9)
        l.addWidget(self.bar)
        self.sub_count=pill("")
        self.voice_count=pill("")
        line(l,self.sub_count,self.voice_count,None)
        self.activity=QFrame()
        self.activity.setObjectName("activity")
        l.addWidget(self.activity,1)
        journal=box(self.activity,11)
        self.log=QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMinimumHeight(38)
        self.log.setMaximumBlockCount(500)
        self.collapse=b("Thu gọn",self.toggle_log)
        line(journal,"Nhật ký hoạt động",None,self.collapse)
        journal.addWidget(self.log,1)
        self.destination=QLabel("Hoàn tất sẽ lưu vào Kho → Đã xuất")
        journal.addWidget(self.destination)
        self.elapsed=QLabel("Đã chạy 00:00")
        self.see=b("Xem trước",self.preview_stage,"play-dark")
        stop=b("Dừng xử lý",self.start_stop)
        stop.setStyleSheet("QPushButton{background:#312431;border-color:#985f65}")
        line(l,self.elapsed,None,self.see,b("Ẩn tiến độ",self.progress.hide),stop)
        self.foot=footer.parentWidget()
        self.foot.setFixedHeight(42)
        footer.setContentsMargins(6,5,6,5)
        self.foot.setStyleSheet("QLabel{font-size:11px;color:#92a4bd}")
        self.progress.hide()
        self.watch=QElapsedTimer()
        self.tick=QTimer(self)
        self.tick.timeout.connect(lambda:self.elapsed.setText("Đã chạy "+clock(self.watch.elapsed())))
        self.setAcceptDrops(True)
        QShortcut("Ctrl+S",self.work,activated=self.persist)
        QShortcut("Ctrl+Z",self.work,activated=lambda:self.restore(False))
        QShortcut("Ctrl+Shift+Z",self.work,activated=lambda:self.restore(True))
        QShortcut("Ctrl+Y",self.work,activated=lambda:self.restore(True))

    def place_progress(self):
        y=self.head.parentWidget().geometry().bottom()+6
        self.progress.setGeometry(4,y,self.work.width()-8,max(1,self.foot.y()-y-5))

    def toggle_log(self):
        opened=self.log.isHidden()
        self.log.setVisible(opened)
        self.destination.setVisible(opened)
        self.collapse.setText("Thu gọn" if opened else "Mở rộng")
        self.activity.setMaximumHeight(16777215 if opened else 56)
        self.graph.setMaximumHeight(310 if opened else 850)

    def log_event(self,message):
        import unicodedata
        clean=str(message).translate(str.maketrans({"Đ":"D","đ":"d","·":"|","–":"-","—":"-","…":"..."}))
        clean="".join(c for c in unicodedata.normalize("NFD",clean) if not unicodedata.combining(c))
        self.log.appendPlainText(time.strftime("[%H:%M:%S] ")+clean)

    def progress_info(self,r):
        opts=r["options"]
        from fast_style import canvas_size
        width,height=canvas_size(opts,r.get("width"),r.get("height"))
        size=dict(width=width,height=height)
        res=str(opts.get("resolution") or "") or (f'{size["width"]} × {size["height"]}' if size.get("width") else "Gốc")
        self.spec.setText(f'{opts.get("format","mp4").upper()} · {res} · {opts.get("fps",30)} FPS')
        self.sub_count.setText("Phụ đề: 1 đối tượng" if opts.get("subtitles",True) else "Không gắn phụ đề")
        self.voice_count.setText(f'Âm lồng: {int(opts.get("voice",True))} đối tượng · Giữ đúng thời gian')
        self.destination.setText("Hoàn tất sẽ lưu vào Kho → Đã xuất")
        self.destination.setToolTip(self.output.text())

    def show_total(self,n):
        n=round(max(0,min(100,n))*10)/10
        self.total_progress=n
        self.bar.setValue(round(n*10))
        self.bar.setStyleSheet(f"QProgressBar::chunk{{background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #ab92ff,stop:1 {('#ab92ff' if n<15 else '#abbfeb' if n<50 else '#73cbd6')});border-radius:4px}}")
        done=sum(bool(self.records[i].get("result")) for i in self.batch if i not in self.pending)
        self.overall.setText(f"{n:.1f}% · {done} / {len(self.batch)} video hoàn tất")
        self.progress_badge.setText(f"{round(n)}%")
        pix=QPixmap(32,32)
        pix.fill(Qt.transparent)
        painter=QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing)
        from PySide6.QtGui import QPen
        painter.setPen(QPen(QColor("#bbc6da"),3))
        painter.drawEllipse(4,4,24,24)
        painter.setPen(QPen(QColor("#73f2cd"),3))
        painter.drawArc(4,4,24,24,90*16,-round(57.6*n))
        painter.end()
        self.ring.setPixmap(pix)


    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self,"progress"):
            self.resize_tools()
            self.place_progress()

    def resize_tools(self):
        width=270 if self.tool==0 else min(500,max(300,self.width()//3))
        self.inspector.setFixedWidth(width)
        self.drag_strip.sync()
        if hasattr(self,"dub_button"):
            compact = self.width()-width<1020
            self.dub_button.setText("" if compact else "Sửa Sub/Lồng")
            self.dub_button.setFixedWidth(36 if compact else 122)

    def transform_presets(self):
        d=QDialog(self)
        d.setWindowTitle("Biến đổi · Fast Edit")
        layout=box(d,16)
        layout.addWidget(title("Chọn tỷ lệ và hướng video"))
        base=dict(custom=False,scale=1,x=.5,y=.5,crop=[0]*4,aspect="",rotation=0,flipX=False,flipY=False)
        for label,patch in (("Khôi phục bản gốc",{}),("Dọc 9:16",dict(aspect="9:16")),("Ngang 16:9",dict(aspect="16:9")),("Vuông 1:1",dict(aspect="1:1")),("Lật ngang",dict(flipX=True)),("Xoay phải 90°",dict(rotation=90))):
            layout.addWidget(self.btn(label,lambda v=patch:(self.batch_change(base|v,7),d.accept())))
        layout.addWidget(self.btn("Đóng",d.reject))
        d.exec()

    def position_logo(self,x,y):
        brand=self.options.get("brand")
        if brand:self.change("brand",brand|dict(base=brand["base"]|dict(x=x,y=y)),True)
        else:self.batch_change(dict(logoX=x,logoY=y),3)

    def showEvent(self,event):
        super().showEvent(event)
        if hasattr(self,"output") and not self.busy:
            path=pref(state_folder(),"video-export-folder")
            if path:self.output.setText(path)

    def eventFilter(self,obj,event):
        if event.type()==QEvent.KeyPress and event.key()==Qt.Key_Space and not event.modifiers() and self.currentIndex()==1 and self.isVisible():
            from PySide6.QtWidgets import QApplication,QAbstractSpinBox,QAbstractButton,QTextEdit
            if QApplication.activeModalWidget() or QApplication.activePopupWidget():return False
            if isinstance(obj,QWidget) and self.isAncestorOf(obj) and not isinstance(obj,(QLineEdit,QAbstractSpinBox,QTextEdit,QPlainTextEdit,QComboBox)):
                if not event.isAutoRepeat() and (not self.busy or self.progress.isHidden()):self.toggle()
                return True
        return super().eventFilter(obj,event)

    def keyPressEvent(self,event):
        if event.key()==Qt.Key_Space and self.currentIndex()==1 and not event.modifiers() and not event.isAutoRepeat():
            self.toggle()
            return
        super().keyPressEvent(event)

    def remove_layer(self,uid=None):
        if self.busy:return
        keys={"sub":("subtitles",False),"video":("showVideo",False),"voice":("voice",False),
              "text":("text",""),"logo":("logo",""),"watermark":("watermark",""),"music":("music","")}
        if uid or self.strip.selected:
            selected={uid} if uid else self.strip.selected
            keys["placeholder"]=("textSample",False)
            values=dict(keys[k] for k in selected if k in keys)
            if "watermark" in selected:values["marks"]=[]
            if "logo" in selected:values["brand"]=None
            if "watermark" not in selected and any(m["id"] in selected for m in self.options.get("marks",[])):values["marks"]=[m for m in self.options["marks"] if m["id"] not in selected]
            rows=text_rows(self.options)
            if any(r["id"] in selected for r in rows):
                values["projectTexts"]=[r for r in rows if r["id"] not in selected]
            self.batch_change(values,self.tool)
            self.strip.selected.clear()
            self.strip.selection_changed()

    def choose_srt(self):
        path=QFileDialog.getOpenFileName(self,"Chọn SRT có sẵn","","SRT (*.srt)")[0]
        if not path:return
        try:parse_srt(Path(path))
        except (ValueError,OSError) as exc:return self.warn(exc)
        self.batch_change(dict(srt=path,subtitles=True,autoOnly=False),2)

    def save_srt(self):
        if not self.strip.cues:return self.warn("Chưa có lời thoại. Chọn SRT hoặc xử lý video trước.")
        f=QFileDialog.getSaveFileName(self,"Xuất phụ đề ra SRT","Fast Edit.srt","SRT (*.srt)")[0]
        if f:
            try:
                from tempfile import TemporaryDirectory
                with TemporaryDirectory(dir=Path(f).parent) as folder:
                    tmp=Path(folder)/"captions.srt"
                    write_cues(tmp,self.strip.cues)
                    tmp.replace(f)
            except OSError as exc:self.warn(exc)

    def media_status(self,status):
        if not self.virtual and status==QMediaPlayer.LoadedMedia and self.pending_seek is None and self.player.duration()>0:
            if self.player.playbackState()==QMediaPlayer.StoppedState:self.player.pause()
            self.player.setPosition(max(1,round(self.options.get("start",0)*1000)))
        if status==QMediaPlayer.LoadedMedia and self.pending_seek is not None:
            ms,play=self.pending_seek
            self.pending_seek=None
            if not play:self.player.pause()
            self.player.setPosition(max(1,ms))
            if play:self.player.play()
        elif status==QMediaPlayer.EndOfMedia and self.virtual and self.part+1<len(self.virtual["sources"]):
            self.load_part(self.part+1,0,True)

    def load_part(self,index,pos,play):
        self.part=index
        self.offset=round(self.virtual["starts"][index]*1000)
        self.pending_seek=(pos,play)
        url=QUrl.fromLocalFile(self.virtual["sources"][index]["path"])
        if self.player.source()==url and self.player.duration()>0:
            self.media_status(QMediaPlayer.LoadedMedia)
        else:
            self.preview.image=QImage()
            self.player.setSource(url)

    def seek_to(self,n):
        if self.virtual:
            from rnv import source_at
            i,t=source_at(self.virtual,n/1000)
            if i!=self.part:
                self.load_part(i,round(t*1000),self.player.isPlaying())
                return
            if self.pending_seek is not None:
                self.pending_seek=(round(t*1000),self.pending_seek[1])
                return
        if not self.virtual and self.player.mediaStatus()==QMediaPlayer.LoadingMedia:
            self.pending_seek=(n,False)
            return
        self.player.setPosition(n-self.offset)

    def show_info(self):
        if self.tool==0 and hasattr(self,"video_meta"):
            r=self.record()
            self.video_meta.setText(f"Video\n{r.get('width','—')} × {r.get('height','—')} · {clock(r.get('ms',0))}\n"+("Có âm thanh gốc" if r.get("audio") else "Chưa có âm thanh") if r else "Chưa thêm video")

    def duration(self,n):
        if self.virtual:n=round(self.virtual["duration"]*1000)
        self.seek.setMaximum(n)
        if n and self.index>=0:
            self.records[self.index]["ms"]=n
            self.total()
        self.strip.reload()
        self.position(0)

    def position(self,n):
        self.strip.update()
        self.preview.update()
        self.sync_sound()
        n+=self.offset
        end=round(self.options.get("end",0)*1000)
        if end and n>=end and self.player.isPlaying():
            self.player.pause()
            if n>end:self.seek_to(end)
            n=end
        if not self.seek.isSliderDown() and not self.seek_delay.isActive():self.seek.setValue(n)
        self.timer.setText(clock(n)+" / "+clock(self.seek.maximum()))

    def volume_menu(self):
        menu=QMenu(self)
        for i in range(self.volume_layer.count()):
            action=menu.addAction(self.volume_layer.itemText(i))
            action.setCheckable(True)
            action.setChecked(i==self.volume_layer.currentIndex())
            action.triggered.connect(lambda checked,i=i:self.volume_layer.setCurrentIndex(i))
        menu.exec(self.volume_button.mapToGlobal(self.volume_button.rect().bottomLeft()))
        menu.deleteLater()

    def volume_selection(self,*args):
        idx=self.volume_layer.currentIndex()
        c=self.options
        level=(self.master_volume,c.get("original",.3)*100,c.get("gain",1)*100,c.get("musicVolume",25))[idx]
        self.volume.blockSignals(True)
        self.volume.setMaximum(200 if idx in (1,2) else 100)
        self.volume.setValue(round(level))
        self.volume.setToolTip(f"{self.volume_layer.currentText()} · {round(level)}%")
        self.volume_button.setToolTip("Âm lượng · "+self.volume.toolTip())
        self.volume.blockSignals(False)

    def adjust_volume(self,n):
        idx=self.volume_layer.currentIndex()
        if idx:
            if self.busy:return self.volume_selection()
            self.change(("", "original","gain","musicVolume")[idx],n if idx==3 else n/100)
        else:
            self.master_volume=n
            self.sync_sound()
        self.volume_selection()

    def toggle(self):
        if self.player.isPlaying():self.player.pause()
        else:
            pos=self.seek.value()
            end=round(self.options.get("end",0)*1000)
            start=round(self.options.get("start",0)*1000)
            if pos<start or (end and pos>=end):self.seek_to(start)
            self.player.play()

    def jump(self,n):
        self.seek_to(max(0,min(self.seek.maximum(),self.seek.value()+n)))

    def snapshot(self):
        from PySide6.QtGui import QTransform
        self.player.pause()
        self.strip.selected.clear()
        self.strip.selection_changed()
        original=self.preview.grab().toImage().copy(self.preview.canvas.toAlignedRect())
        if original.isNull():return self.warn("Chưa có khung hình.")
        dlg=QDialog(self)
        dlg.setWindowTitle("Chỉnh sửa ảnh chụp · Fast Edit")
        dlg.resize(840,580)
        layout=box(dlg,14)
        from PySide6.QtWidgets import QRubberBand
        from PySide6.QtGui import QPen
        from PySide6.QtCore import QRect,QPoint
        class Editor(QLabel):
            start=None
            tool="crop"
            def pixel(self,point):
                size=self.pixmap().size()
                offset=self.rect().center()-self.pixmap().rect().center()
                pos=point-offset
                return QPoint(max(0,min(image.width()-1,round(pos.x()*image.width()/size.width()))),
                              max(0,min(image.height()-1,round(pos.y()*image.height()/size.height()))))
            def mousePressEvent(self,e):
                if e.button()!=Qt.LeftButton:return
                self.start=e.position().toPoint()
                if self.tool=="crop":
                    band.setGeometry(QRect(self.start,self.start))
                    band.show()
            def mouseMoveEvent(self,e):
                if self.start is None:return
                pt=e.position().toPoint()
                if self.tool=="crop":band.setGeometry(QRect(self.start,pt).normalized())
                else:
                    frame=image.copy()
                    with QPainter(frame) as painter:
                        painter.setRenderHint(QPainter.Antialiasing)
                        painter.setPen(QPen(QColor("#ef4444"),max(2,frame.width()//250),Qt.SolidLine,Qt.RoundCap))
                        painter.drawLine(self.pixel(self.start),self.pixel(pt))
                    show(frame)
                    self.start=pt
            def mouseReleaseEvent(self,e):
                band.hide()
                if self.start is not None and self.tool=="crop":
                    region=QRect(self.pixel(self.start),self.pixel(e.position().toPoint())).normalized()
                    if min(region.width(),region.height())>=8:show(image.copy(region))
                self.start=None
        view=Editor(alignment=Qt.AlignCenter)
        band=QRubberBand(QRubberBand.Rectangle,view)
        layout.addWidget(view,1)
        image=original
        def show(frame):
            nonlocal image
            image=frame
            view.setPixmap(QPixmap.fromImage(image).scaled(790,470,Qt.KeepAspectRatio,Qt.SmoothTransformation))
        def save_image():
            path=QFileDialog.getSaveFileName(dlg,"Lưu ảnh","Fast Edit.png","PNG (*.png)")[0]
            if path:
                if image.save(path):dlg.accept()
                else:self.warn("Không lưu được ảnh.")
        show(original)
        b=self.btn
        line(layout,b("Cắt ảnh",lambda:setattr(view,"tool","crop")),b("Vẽ",lambda:setattr(view,"tool","draw")),b("Xoay 90°",lambda:show(image.transformed(QTransform().rotate(90)))),b("Lật ngang",lambda:show(image.mirrored(True,False))),
             b("Lật dọc",lambda:show(image.mirrored(False,True))),b("Đặt lại",lambda:show(original)),None,b("Đóng",dlg.reject),b("Lưu ảnh",save_image,"save",True))
        dlg.exec()

    def total(self):
        if self.busy:return
        rows=[r for r in self.records if r.get("checked",True)]
        self.status.setText(f"{len(rows)} video · "+clock(sum(x.get("ms",0) for x in rows)))
        self.pick_delete.setEnabled(bool(self.records))
        self.clear_queue.setEnabled(bool(self.records))
        self.fit.setVisible(bool(self.record()))
        self.run.setEnabled(bool(rows) and self.delete_selection is None)
        self.badge.setText(f"{len(rows)}/{len(self.records)} video" if len(rows)!=len(self.records) else f"{len(rows)} video")

    def record(self):
        return self.records[self.index] if self.index>=0 else {}

    def cancel_selection(self):
        self.delete_selection=None
        self.pick_delete.setText("Chọn xóa")
        self.cancel_delete.hide()
        self.pick_all.hide()
        self.clear_queue.show()
        self.run.setEnabled(any(r.get("checked",True) for r in self.records))
        for i in range(min(self.queue.count(),len(self.records))):self.label(i)

    def toggle_all(self):
        if self.busy:return
        checked=not all(self.queue.item(i).checkState()==Qt.Checked for i in range(self.queue.count()))
        for i in range(self.queue.count()):
            self.queue.item(i).setCheckState(Qt.Checked if checked else Qt.Unchecked)

    def toggle_delete(self):
        if self.busy:return
        if self.delete_selection is None:
            self.delete_selection=set()
            self.pick_delete.setText("Xóa lựa chọn")
            self.cancel_delete.show()
            self.pick_all.show()
            self.clear_queue.hide()
            self.run.setEnabled(False)
            for i in range(len(self.records)):self.label(i)
            return
        ids=self.delete_selection
        if not ids:return
        if QMessageBox.question(self,"Xóa lựa chọn",f"Bỏ {len(ids)} video khỏi hàng đợi? Tệp gốc được giữ lại.")!=QMessageBox.Yes:return
        self.remember(action="Xóa video")
        self.records=[r for i,r in enumerate(self.records) if i not in ids]
        self.refresh(self.index)

    def checked_item(self,it):
        i=self.queue.row(it)
        if 0<=i<len(self.records) and it.flags()&Qt.ItemIsUserCheckable:
            enabled=it.checkState()==Qt.Checked
            if self.delete_selection is not None:
                (self.delete_selection.add if enabled else self.delete_selection.discard)(i)
                return
            if enabled!=self.records[i].get("checked",True):
                self.records[i]["checked"]=enabled
                self.total()
                self.mark()

    def label(self,i):
        r=self.records[i]
        it=self.queue.item(i)
        prev=self.queue.blockSignals(True)
        path=Path(r["source"])
        it.setCheckState(Qt.Checked if (i in self.delete_selection if self.delete_selection is not None else r.get("checked",True)) else Qt.Unchecked)
        seconds=int(r.get("ms",0) or 0)//1000
        it.setText((path.name if len(path.name)<=18 else path.stem[:11]+"…"+path.suffix)+"\n"+f"{seconds//60:02}:{seconds%60:02}"+(" · GHÉP ẢO" if path.suffix.lower()==".rnv" else "")+"\n"+(r.get("state") or MODES[r["options"]["mode"]]))
        self.queue.blockSignals(prev)
        it.setToolTip(r.get("error") or r.get("result") or r["source"]+f"\n{r.get('width','–')} × {r.get('height','–')}")

    def refresh(self,i):
        if self.delete_selection is not None:self.cancel_selection()
        self.queue.blockSignals(True)
        self.queue.clear()
        for j in range(len(self.records)):
            self.queue.addItem("")
            self.label(j)
            self.metadata(self.records[j]["source"])
        self.queue.setCurrentRow(min(max(i,0),len(self.records)-1))
        self.queue.blockSignals(False)
        self.badge.setText(f"{len(self.records)} video")
        self.run.setEnabled(bool(self.records))
        self.select(self.queue.currentRow())
        self.total()

    def select(self,i):
        self.player.stop()
        self.seek_delay.stop()
        self.index=i
        self.strip.selected.clear()
        self.strip.selection_changed()
        self.strip.anchor=None
        self.strip.rawkey=None
        self.strip.signature=None
        r=self.record()
        if r:r["options"]=DEFAULT|r["options"]
        self.options=r.get("options",self.options.copy())
        self.preview.image=QImage()
        source=r.get("source","")
        self.virtual=self.pending_seek=None
        self.offset=0
        if source.lower().endswith(".rnv"):
            try:
                from rnv import load
                self.virtual=load(Path(source))
                self.part=0
                self.load_part(0,0,False)
                self.duration(0)
            except Exception as e:
                self.player.setSource(QUrl())
                self.status.setToolTip(str(e))
        else:self.player.setSource(QUrl.fromLocalFile(source) if source else QUrl())
        self.intro.setVisible(not r)
        self.inspect(self.tool)
        if self.path:self.mark(self.dirty)

    def snapshot_history(self,action):
        from zlib import compress
        data=[self.records,self.index,self.options,self.seek.value(),self.all.isChecked(),self.new_options]
        return compress(json.dumps(data,ensure_ascii=False,separators=(",",":")).encode(),1),action

    def trim_history(self):
        total=sum(len(data) for data,_ in self.undo+self.redo)
        while len(self.undo)+len(self.redo)>50 or total>8388608:
            data,_=(self.undo or self.redo).pop(0)
            total-=len(data)

    def remember(self,key=None,action="Chỉnh thiết lập"):
        import time
        now=time.monotonic()
        self.redo.clear()
        if not key or key!=getattr(self,"last_key",None) or not self.undo or now-self.last_time>=.5:
            self.undo.append(self.snapshot_history(action))
            self.trim_history()
        self.last_key,self.last_time=key,now
        self.mark()

    def restore(self,forward):
        if self.busy:return
        a,b=(self.redo,self.undo) if forward else (self.undo,self.redo)
        if not a:return
        from zlib import decompress
        data,action=a[-1]
        current=self.snapshot_history(action)
        self.records,i,self.options,pos,apply_all,self.new_options=json.loads(decompress(data))
        a.pop()
        b.append(current)
        self.trim_history()
        self.last_key=None
        self.all.setChecked(apply_all)
        self.refresh(i)
        if pos:self.seek_to(pos)
        self.mark()

    def change(self,k,v,rebuild=False):
        self.batch_change({k:v},self.tool if rebuild else None,self.details)

    def batch_change(self,values,tool=None,details=False):
        if self.busy:return
        def changed(j,opts):
            patch=values
            if j!=self.index and (not self.all.isChecked() or "srt" in values or "terms" in values):
                patch={k:v for k,v in values.items() if k=="projectTexts"}
            return {k:v for k,v in patch.items() if opts.get(k)!=v}
        changes=[changed(j,r["options"]) for j,r in enumerate(self.records)]
        if not any(changes) and not changed(self.index,self.options):return
        k=next(iter(values),None)
        self.remember((self.index,k) if len(values)==1 and type(values[k]) in (float,int) else None,
                      {"brand":"Sửa logo","marks":"Sửa watermark","projectTexts":"Sửa chữ","filter":"Đổi bộ lọc",
                       "filter_params":"Chỉnh bộ lọc","speed":"Đổi tốc độ","mode":"Đổi chế độ","music":"Đổi nhạc",
                       "original":"Âm lượng gốc","fps":"Tốc độ khung hình","subtitles":"Đổi phụ đề"}.get(k,"Chỉnh thiết lập"))
        self.options.update(values)
        if not self.records or self.all.isChecked():self.new_options.update(deepcopy({k:v for k,v in values.items() if k!="terms"}))
        if "start" in values:self.seek_to(round(values["start"]*1000))
        generation=INPUTS
        for j,r in enumerate(self.records):
            patch=changes[j]
            if not patch:continue
            r["options"].update(deepcopy(patch))
            if set(patch)=={"presetName"}:continue
            for key in ("result","state","error"):r.pop(key,None)
            if generation.intersection(patch):
                for key in ("project","artifact","waiting_for_ai","redub_fast"):r.pop(key,None)
            self.label(j)
        if tool is not None:self.inspect(tool,details)
        else:self.summary()

    def apply(self,c):
        c={k:v for k,v in c.items() if k!="terms"}
        validate_titles(c)
        def same(old):
            return DEFAULT|{k:v for k,v in old.items() if k not in ("terms","srt")}==DEFAULT|{k:v for k,v in c.items() if k!="srt"}
        if self.records and all(same(r["options"]) for j,r in enumerate(self.records) if j==self.index or self.all.isChecked()):return
        self.remember(action="Áp dụng mẫu")
        self.options=DEFAULT|c
        if not self.records or self.all.isChecked():self.new_options=deepcopy(self.options)
        for i,r in enumerate(self.records):
            if i==self.index or self.all.isChecked():
                new=deepcopy(self.options)
                if r["options"].get("terms"):new["terms"]=r["options"]["terms"]
                if r["options"].get("srt"):new["srt"]=r["options"]["srt"]
                if new==r["options"]:continue
                if any(new.get(k)!=r["options"].get(k) for k in INPUTS):
                    for key in ("artifact","project","waiting_for_ai","redub_fast"):r.pop(key,None)
                for key in ("result","state","error"):r.pop(key,None)
                r["options"]=new
            else:
                r["options"]["projectTexts"]=deepcopy(text_rows(self.options))
                for key in ("result","state","error"):r.pop(key,None)
        self.refresh(self.index)

    def edit_film_names(self):
        from fast_names import FilmNames
        if not self.records or self.index<0:return self.warn("Hãy chọn video trước.")
        dialog=QDialog(self)
        b=self.btn
        dialog.setWindowTitle("Tên riêng và lời thoại · "+Path(self.records[self.index]["source"]).name)
        dialog.resize(610,420)
        layout=QVBoxLayout(dialog)
        info=QLabel("Chỉ áp dụng cho video đang chọn. Mỗi dòng nhập tên đúng | cách nhận sai => tên dịch | cách dịch sai.\n"
                    "Dùng @cue 10 12 lời gốc để thay hoặc bù câu có điểm giữa từ giây 10 đến trước giây 12. Dùng @end kèm số giây để bỏ lời sau mốc đó trong video gốc. "
                    "Các cặp tên đúng được gửi kèm yêu cầu khi dùng AI trực tuyến.")
        info.setWordWrap(True)
        layout.addWidget(info)
        field=QPlainTextEdit()
        field.setPlaceholderText("张明|章明 => Trương Minh|Chương Minh\n@end 120")
        field.setPlainText(self.options.get("terms",""))
        layout.addWidget(field)
        buttons=QHBoxLayout()
        layout.addLayout(buttons)
        def read_names():
            path=QFileDialog.getOpenFileName(dialog,"Nhập bảng tên","","Văn bản UTF-8 (*.txt)")[0]
            if not path:return
            try:
                if Path(path).stat().st_size>64000:raise ValueError("Tệp quá lớn.")
                raw=Path(path).read_text("utf-8-sig")
                FilmNames(raw)
                field.setPlainText(raw)
            except (OSError,ValueError) as e:QMessageBox.warning(dialog,"Bảng tên",str(e))
        def confirm():
            try:FilmNames(field.toPlainText())
            except ValueError as e:return QMessageBox.warning(dialog,"Bảng tên",str(e))
            dialog.accept()
        buttons.addWidget(b("Nhập tệp…",read_names))
        buttons.addStretch()
        buttons.addWidget(b("Hủy",dialog.reject))
        buttons.addWidget(b("Áp dụng",confirm))
        if dialog.exec():self.change("terms",field.toPlainText().strip(),True)

    def save_preset(self):
        folder=self.data/"Presets"
        folder.mkdir(parents=True,exist_ok=True)
        name,ok=QInputDialog.getText(self,"Lưu mẫu","Tên mẫu (1–100 ký tự)",text=self.options.get("presetName",""))
        if not ok:return
        name=name.strip()
        if not 1<=len(name)<=100 or any(x in name for x in '<>:"/\\|?*') or name.endswith("."):return self.warn("Tên mẫu không hợp lệ.")
        path=folder/(name+".sdtemplate")
        if path.exists() and QMessageBox.question(self,"Lưu mẫu","Cập nhật mẫu hiện có?")!=QMessageBox.Yes:return
        try:
            save(path,{k:v for k,v in self.options.items() if k not in ("terms","srt")}|dict(presetName=name))
            self.change("presetName",name)
            self.summary()
        except OSError as e:self.warn(e)

    def preset(self):
        f=QFileDialog.getOpenFileName(self,"Chọn mẫu",str(self.data/"Presets"),"Fast Edit (*.sdtemplate)")[0]
        if f:
            try:
                o=json.loads(Path(f).read_text("utf8"))
                if o["mode"] not in MODES:raise ValueError("Mẫu không hợp lệ")
                self.all.setChecked(True)
                self.apply(o)
            except (OSError,KeyError,ValueError,TypeError) as e:self.warn(e)

    def file(self,key,pattern):
        s=QFileDialog.getOpenFileName(self,"Chọn tệp","",pattern)[0]
        if s:self.batch_change({key:s}|({"brand":None} if key=="logo" else {}),self.tool)

    def pick_video(self):
        self.add(QFileDialog.getOpenFileNames(self,"Thêm video","","Video (*.mp4 *.mov *.mkv *.avi *.webm *.m4v *.ts *.rnv)")[0])

    def dragEnterEvent(self,e):
        if self.currentIndex()==1 and not self.busy and e.mimeData().hasUrls():e.acceptProposedAction()

    def dropEvent(self,e):
        self.add([u.toLocalFile() for u in e.mimeData().urls()])

    def shelf(self,new_project=False):
        from video_library import pick_media
        paths=pick_media(self,self.exe.parent)
        if paths:
            if new_project:self.create_from_library(paths)
            else:self.add(paths)

    def create_from_library(self,paths):
        if self.busy or not paths:return
        if self.currentIndex()==1 and not self.leave():return
        if self.create():
            self.add(paths)
            self.persist()

    def add(self,files):
        if not files or self.busy:return
        self.remember(action="Thêm video")
        first=len(self.records)
        seen={os.path.normcase(os.path.abspath(r["source"])) for r in self.records}
        for f in files:
            identity=os.path.normcase(os.path.abspath(f))
            if identity in seen:continue
            seen.add(identity)
            if Path(f).suffix.lower() in ".mp4 .mov .mkv .avi .webm .m4v .ts .rnv".split():
                if len(self.records)>=5000:break
                c=deepcopy(self.new_options)
                c.pop("terms",None)
                c["projectTexts"]=deepcopy(text_rows(self.options))
                if first:c.pop("srt",None)
                self.records.append(dict(source=f,options=c))
        if len(self.records)>first:self.tool=0
        self.refresh(first if len(self.records)>first else self.index)

    def remove(self,all_rows):
        ids={x.row() for x in self.queue.selectedIndexes()}
        if not ids and not all_rows:return
        if all_rows and QMessageBox.question(self,"Hàng đợi","Bỏ tất cả video khỏi hàng đợi?")!=QMessageBox.Yes:return
        self.remember(action="Xóa video")
        self.records=[r for i,r in enumerate(self.records) if not all_rows and i not in ids]
        self.refresh(self.index)

    def add_title(self,key):
        rows=text_rows(self.options)
        if len(rows)>=24:return self.warn("Tối đa 24 Text trong dự án.")
        row=new_title(key)
        self.strip.selected={row["id"]}
        self.batch_change({"projectTexts":rows+[row],"textSample":False},1)
        self.timeline_scroll.ensureVisible(0,40+36*len(rows),0,18)

    def summary(self):
        self.volume_selection()
        self.total()
        self.sync_sound()
        self.templates.setText(self.options.get("presetName","")[:18] or "Chọn mẫu...")
        self.intro.setVisible(not self.record() and not text_rows(self.options))
        c=self.options
        for k,b in self.modes.items():b.setChecked(k==c["mode"])
        self.music.setText(Path(c.get("music","")).name[:17] or "Chọn nhạc nền...")
        self.music_level.blockSignals(True)
        self.music_level.setValue(c["musicVolume"])
        self.music_level.blockSignals(False)
        self.level.blockSignals(True)
        self.level.setValue(c["musicVolume"])
        self.level.blockSignals(False)
        res=f'{c["width"]} × {c["height"]}' if c.get("custom") else "Tự động"
        if not c.get("custom") and self.record().get("width"):
            from fast_style import canvas_size
            r=self.record()
            w,h=canvas_size(c,r["width"],r["height"])
            res=f"{w} × {h}"+(" (Gốc)" if (w,h)==(r["width"],r["height"]) else "")
        if c.get("resolution"):res=str(c["resolution"])+"p"
        for label,value in zip(self.stats,(c["format"].upper(),"Tự động (theo video)" if res=="Tự động" else res,f'{c["fps"]} FPS')):
            label.setText(value)
        self.strip.reload()
        self.timeline_scroll.setFixedHeight(134)
        self.preview.update()

    def inspect(self,i,details=False):
        rows=text_rows(self.options)
        current=next((r for r in rows if r["id"]==details),None) if i==1 else None
        if i==1 and not current:details=False
        self.details=details
        self.tool=i
        self.resize_tools()
        self.heading.setText(TOOLS[i])
        for j,w in enumerate(self.tools):w.setChecked(i==j)
        page=QWidget()
        page.setStyleSheet("QWidget#fields{background:#131b29}")
        page.setObjectName("fields")
        l=box(page,2)
        l.setSpacing(9)
        c=current or self.options
        def edit(key,value,rebuild=False):
            if key=="engine":return self.batch_change(dict(engine=value,speaker=""),0)
            if key=="filter":
                from fast_style import filter_values
                params=deepcopy(c.get("filter_params",{}))
                if value:params[value]=filter_values(c|dict(filter=value))
                return self.batch_change(dict(filter=value,filter_params=params),6)
            if key.startswith("brand_"):
                brand=c["brand"]
                v=brand|dict(base=brand["base"]|dict(rotation=value)) if key=="brand_rotation" else brand|{key:value}
                return self.change("brand",v)
            if not current:return self.change(key,value,rebuild)
            updated=[r|{key:value} if r["id"]==details else r for r in text_rows(self.options)]
            self.batch_change({"projectTexts":updated},1 if rebuild else None,details)
        def row_label(n,row):
            return f"Text {n} · {row['text'].strip().splitlines()[0][:27] if row['text'].strip() else '…'}"
        b=self.btn
        def num(key,label,low,high,default,scale=100):
            l.addWidget(QLabel(label))
            w=QDoubleSpinBox()
            w.setRange(low,high)
            w.setDecimals(2 if scale==100 else 0)
            w.setSingleStep(1/scale)
            w.setValue(c["brand"].get(key,default) if key.startswith("brand_") else c.get(key,default))
            s=slider()
            s.setRange(round(low*scale),round(high*scale))
            s.setValue(round(w.value()*scale))
            s.valueChanged.connect(lambda n:w.setValue(n/scale))
            w.valueChanged.connect(lambda n:(s.setValue(round(n*scale)),edit(key,n if scale>1 else int(n))))
            line(l,s,w)
        def choice(key,label,items,default=None):
            l.addWidget(QLabel(label))
            w=QComboBox()
            for k,v in items.items():w.addItem(v,k)
            actual=c.get(key,default)
            if key=="engine" and actual in ("capcut-direct","capcut-web"):actual="capcut"
            w.setCurrentIndex(max(0,w.findData(actual)))
            w.currentIndexChanged.connect(lambda n:edit(key,w.itemData(n)))
            l.addWidget(w)
            return w
        def check(key,label,default=False):
            w=QCheckBox(label)
            w.setChecked(c.get(key,default))
            w.toggled.connect(lambda v:edit(key,v,key=="output_normalize"))
            l.addWidget(w)
        def field(key,label,default=""):
            l.addWidget(QLabel(label))
            w=QLineEdit(c.get(key,default))
            w.textEdited.connect(lambda s:edit(key,s))
            l.addWidget(w)
        def color(key):
            def pick():
                col=QColorDialog.getColor(QColor(c.get(key,"#ffffff")),self)
                if col.isValid():edit(key,col.name(),True)
            l.addWidget(b("Màu chữ · "+c.get(key,"#ffffff"),pick,"editor-color"))
        def file(key,label,fmt):
            line(l,b(label,lambda:self.file(key,fmt),"import-dark"),b("×",lambda:edit(key,"",True)))
            if c.get(key):l.addWidget(QLabel(Path(c[key]).name[:35]))
        if i==0:
            self.video_meta=QLabel()
            l.addWidget(self.video_meta)
            self.show_info()
            num("original","Âm lượng video gốc",0,2,.3)
            num("gain","Âm lượng lớp lồng",0,2,1)
            check("showVideo","Hiện video trên timeline",True)
            check("voice","Hiện âm lồng trên timeline",True)
            num("start","Bắt đầu (giây)",0,86400,0)
            num("end","Kết thúc · 0 = hết",0,86400,0)
            num("speed","Tốc độ",.25,4,1)
            extra=b("Thiết lập giọng và lời thoại ▾",lambda:self.inspect(0,not details))
            l.addWidget(extra)
            voice_panel=QWidget()
            l.addWidget(voice_panel)
            voice_panel.setVisible(bool(details))
            outer=l
            l=box(voice_panel,1)
            choice("engine","Giọng đọc",{"":"Theo Thiết lập chung","google":"Google TTS","edge":"Microsoft Edge TTS","capcut":"CapCut","vieneu":"VieNeu","piper":"Piper","chatterbox":"Chatterbox","kokoro":"Kokoro","windows":"Windows"})
            field("speaker","Mã giọng · để trống dùng mặc định")
            num("rate","Tốc độ đọc (%)",50,200,100,1)
            check("ocrNames","Tự nhận diện tên riêng từ phụ đề Trung trên phim (OCR)",True)
            names_btn=b("Tên riêng và lời thoại…" + (" ✓" if c.get("terms") else ""),self.edit_film_names)
            names_btn.setEnabled(bool(self.records))
            l.addWidget(names_btn)
            if c["mode"]=="voiceover":
                check("translate","Dịch lời thoại",True)
                check("local","Dịch cục bộ")
                check("gender","Lồng tiếng giọng nam nữ")
                num("gap","Dùng khoảng trống (ms)",0,1000,500,1)
                check("lyrics","Bỏ qua lời hát ♪",True)
                field("target","Ngôn ngữ đích","vi")
            else:
                num("density","Mật độ review (%)",25,100,100,1)
                field("character","Nhân vật chính")
                field("plot","Ngữ cảnh phim")
            l=outer
        elif i==4:
            l.addWidget(b("Xóa watermark gốc…",lambda:self.overlay_dialog("remove_source"),"mask-sub"))
            if c.get("remove_source"):
                l.addWidget(b("Khôi phục watermark gốc",lambda:self.change("remove_source",None,True)))
            l.addWidget(b("+ Thêm watermark",lambda:self.overlay_dialog("mark"),"shield",True))
            for index,row in enumerate(c.get("marks",[])):
                line(l,b(row["text"][:26],lambda j=index:self.overlay_dialog("mark",j)),
                     b("Xóa",lambda j=index:self.change("marks",c["marks"][:j]+c["marks"][j+1:],True)))
            l.addWidget(title("Watermark nhanh",13))
            key="watermark"
            field(key,"Nội dung")
            field(key+"Font","Phông chữ","Segoe UI")
            color(key+"Color")
            num(key+"Size","Cỡ chữ",12,240,36,1)
            num(key+"X","Vị trí X",0,1,.5)
            num(key+"Y","Vị trí Y",0,1,.15 if i==1 else .08)
            num(key+"Opacity","Độ mờ",0,1,1)
        elif i in (1,2) and not details:
            if i==1:
                l.addWidget(QLabel("Chọn mẫu ABC để thêm lên video. Nhấp vào đối tượng chữ trên khung xem hoặc timeline để chỉnh thông số.",wordWrap=True))
                add=b("+ Thêm chữ",lambda:self.add_title("title"),primary=True)
                add.setFixedHeight(44)
                l.addWidget(add)
                l.addWidget(title("KHO CHỮ MẪU (ABC)",11))
            else:l.addWidget(QLabel("Chọn mẫu ABC để áp dụng lên phụ đề. Nhấp vào đối tượng phụ đề để chỉnh thông số.",wordWrap=True))
            grid=QGridLayout()
            l.addLayout(grid)
            names=["Tiêu đề","Ánh kim","Neon","Điện ảnh","Thanh lịch","Sắc hồng","Viết tay","Tối giản","Mono","Cổ điển"]
            for j,(key,label) in enumerate(zip(TITLE_TEMPLATES,names)):
                cfg=template(key)
                btn=b("",lambda key=key:self.add_title(key) if i==1 else self.batch_change(template(key),2))
                inner=box(btn,3)
                inner.setSpacing(0)
                sample=QLabel("ABC",alignment=Qt.AlignCenter)
                sample.setStyleSheet(f"font: {cfg['weight']} 21px '{cfg['font']}';color:{cfg['color']}")
                inner.addWidget(sample)
                inner.addWidget(QLabel(label,alignment=Qt.AlignCenter))
                btn.setStyleSheet("QPushButton{min-height:54px;padding:3px} QLabel{font-size:11px}")
                btn.setCheckable(i==2)
                btn.setChecked(c.get("template")==key)
                grid.addWidget(btn,j//2,j%2)
            if i==1:
                if rows:l.addWidget(title(f"CHỮ ĐANG CÓ ({len(rows)}) · NHẤP ĐỂ CHỈNH",11))
                for n,row in enumerate(rows,1):
                    item=b(row_label(n,row),lambda uid=row["id"]:self.strip.choose(uid),"text")
                    item.setStyleSheet("text-align:left;padding:7px")
                    l.addWidget(item)
            else:
                l.addWidget(b("Chọn SRT có sẵn...",self.choose_srt))
                l.addWidget(b("Dùng nhận dạng tự động",lambda:self.batch_change(dict(srt="",autoOnly=True,subtitles=True),2)))
                visible=c.get("subtitlesVisible",True)
                toggle=b("● Phụ đề: Đang bật" if visible else "○ Phụ đề: Đang ẩn",
                         lambda:edit("subtitlesVisible",not visible,True))
                toggle.setToolTip("Bật hoặc ẩn hiển thị phụ đề trên video xem trước và khi xuất (không xóa lớp phụ đề)")
                toggle.setCheckable(True)
                toggle.setChecked(visible)
                l.addWidget(toggle)
                l.addWidget(b("Sửa phụ đề && Lồng tiếng",lambda:open_dubbing(self,fast=True),"captions"))
                l.addWidget(b("Xuất phụ đề ra SRT",self.save_srt,"save"))
                l.addWidget(b("Chỉnh thông số phụ đề",lambda:self.inspect(2,True)))
                choice("model","Nhận dạng",{"":"Theo Thiết lập chung","base":"Whisper Base","small":"Whisper Small","medium":"Whisper Medium"})
                field("language","Ngôn ngữ nguồn","auto")
        elif i in (1,2):
            if current:
                line(l,b("Kho chữ",lambda:self.inspect(1),"back"),None,f"Text {rows.index(current)+1}/{len(rows)}")
                select=QComboBox()
                for n,row in enumerate(rows,1):select.addItem(row_label(n,row),row["id"])
                select.setCurrentIndex(rows.index(current))
                select.activated.connect(lambda n:self.strip.choose(select.itemData(n)))
                l.addWidget(select)
                l.addWidget(title("NỘI DUNG",11))
                content=QPlainTextEdit()
                content.setPlainText(c["text"])
                content.setFixedHeight(75)
                content.textChanged.connect(lambda:edit("text",content.toPlainText()))
                l.addWidget(content)
                l.addWidget(title("KIỂU CHỮ & MÀU",11))
            else:
                l.addWidget(b("Mẫu phụ đề",lambda:self.inspect(2),"back"))
                check("subtitles","Hiện phụ đề",True)
            fonts=QFontComboBox()
            fonts.setCurrentFont(QFont(c.get("font",DEFAULT_CAPTION_FONT)))
            fonts.currentFontChanged.connect(lambda f:edit("font",f.family()))
            line(l,"Phông chữ",fonts)
            num("size","Cỡ chữ",12,300,33,1)
            num("weight","Độ đậm",100,900,700,1)
            line(l,b("B",lambda:edit("weight",400 if c.get("weight",700)>=600 else 700,True)),
                 b("I",lambda:edit("italic",not c.get("italic",False),True)))
            if not current:num("lines","Số dòng phụ đề",1,3,1,1)
            if not current:num("columns","Ký tự / dòng",12,100,42,1)
            def swatch(k,name,default):
                def choose():
                    col=QColorDialog.getColor(QColor(c.get(k,default)),self)
                    if col.isValid():edit(k,col.name(),True)
                w=b(name+"   "+c.get(k,default),choose)
                w.setStyleSheet("border-left:14px solid "+c.get(k,default))
                return w
            check("outlined","Bật viền chữ",True)
            line(l,swatch("color","Chữ","#ffffff"),swatch("outline","Viền","#000000"))
            l.addWidget(swatch("shadow","Bóng","#000000"))
            num("border","Độ dày viền",0,12,2)
            l.addWidget(swatch("glowColor","Màu phát sáng","#b398ff"))
            num("glow","Cường độ phát sáng",0,100,0,1)
            num("blur","Độ lan sáng",0,40,12)
            if current:l.addWidget(title("NỀN SAU CHỮ",11))
            check("background","Bật nền sau chữ")
            l.addWidget(swatch("bgColor","Màu nền","#0f172a"))
            num("bgAlpha","Độ đậm nền (%)",0,100,75,1)
            num("padding","Đệm lề",0,60,12,1)
            num("radius","Bo góc",0,40,10,1)
            choice("align","Căn chữ",{"left":"Trái","center":"Giữa","right":"Phải"},"center")
            num("sx","Vị trí ngang",-2 if current else 0,3 if current else 1,.5)
            num("sy","Vị trí dọc",-2 if current else 0,3 if current else 1,.86)
            num("spacing","Giãn dòng",.5,3,1)
            num("stroke","Độ dày nét",0,8,0)
            num("opacity","Độ hiện chữ",0,1,1)
            num("zoom","Tỷ lệ chữ",.05,5,1)
            num("angle","Xoay chữ",-360,360,0,1)
            if current:l.addWidget(b("Xóa Text",lambda:self.remove_layer(details),"delete"))
        elif i==3:
            l.addWidget(b("Thiết kế logo",lambda:self.overlay_dialog("logo"),"overlay",True))
            if c.get("brand"):
                num("brand_rotation","Góc xoay",-180,180,c["brand"]["base"].get("rotation",0),1)
                num("brand_in","Mờ vào (giây)",0,15,0)
                num("brand_out","Mờ ra (giây)",0,15,0)
                for label,x,y in [("Trên trái",.13,.13),("Trên phải",.87,.13),("Dưới trái",.13,.87),("Dưới phải",.87,.87),("Giữa",.5,.5)]:
                    l.addWidget(b(label,lambda x=x,y=y:self.position_logo(x,y)))
                line(l,c["brand"]["text"][:18],None,b("Xóa",lambda:self.change("brand",None,True)))
            file("logo","Chọn logo","Ảnh (*.png *.jpg *.jpeg *.webp)")
            num("logoScale","Kích thước",.05,1,.16)
            num("logoX","Vị trí X",0,1,.85)
            num("logoY","Vị trí Y",0,1,.15)
            num("logoOpacity","Độ mờ",0,1,1)
        elif i==5:
            l.addWidget(b("Khoanh vùng trên khung hình",lambda:self.overlay_dialog("cover"),"mask-sub",True))
            check("cover","Che phụ đề gốc")
            choice("coverMode","Cách che",{"neighbor":"Lấp nền lân cận","color":"Phủ màu","blur":"Làm mờ","strong_blur":"Mờ kỹ","mosaic":"Mosaic","reconstruct":"Tái tạo nền","black":"Hộp đen"},"blur")
            for key,name,v in zip(["cx","cy","cw","ch","strength"],["Trái","Trên","Rộng","Cao","Cường độ"],[.1,.76,.8,.16,.7]):
                num(key,name,.01 if key in ("cw","ch") else 0,1,v)
        elif i==6:
            names={k:k.replace("_"," ").title() for k in FILTERS}
            names.update(matte_fade="Soft Matte",teal_amber="Teal_Amber")
            combo=choice("filter","Bộ lọc",{"":"Nguyên bản",**names})
            grid=QGridLayout()
            grid.setSpacing(5)
            l.addLayout(grid)
            group=QButtonGroup(page)
            atlas=QPixmap(str(self.assets/"effect-art/filters/previews.png"))
            for j,key in enumerate(FILTERS):
                w=QToolButton()
                w.setText(names[key])
                w.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
                x,y=j%4,j//4
                rect=[round(x*atlas.width()/4),round(y*atlas.height()/3),atlas.width()//4,atlas.height()//3]
                w.setIcon(QIcon(atlas.copy(*rect)))
                w.setIconSize(QSize(112,63))
                w.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Fixed)
                w.setStyleSheet("QToolButton{min-height:89px;max-height:89px;padding:2px;font-size:11px}")
                w.setCheckable(True)
                w.setChecked(c.get("filter")==key)
                w.clicked.connect(lambda _,j=j:combo.setCurrentIndex(j+1))
                grid.addWidget(w,j//2,j%2)
                group.addButton(w,j+1)
            def mark(n):
                group.setExclusive(False)
                for btn in group.buttons():btn.setChecked(group.id(btn)==n)
                group.setExclusive(True)
            combo.currentIndexChanged.connect(mark)
            from effects_engine import effect_controls
            selected=c.get("filter","")
            for param,label,low,high,step,default in effect_controls("video",selected) if selected else ():
                spin=QDoubleSpinBox()
                spin.setRange(low,high)
                spin.setSingleStep(step)
                spin.setValue(c.get("filter_params",{}).get(selected,{}).get(param,default))
                def adjust(value,key=param):
                    params=deepcopy(c.get("filter_params",{}))
                    params.setdefault(selected,{})[key]=value
                    self.change("filter_params",params)
                spin.valueChanged.connect(adjust)
                line(l,label,None,spin)
            num("brightness","Độ sáng",-.4,.4,0)
            num("contrast","Tương phản",.5,2,1)
            num("saturation","Độ bão hòa",0,2,1)
        elif i==7:
            l.addWidget(b("Mẫu biến đổi…",self.transform_presets,"settings"))
            line(l,b("↶ 90°",lambda:self.change("rotation",(c.get("rotation",0)+90)%360-180,True)),b("↷ 90°",lambda:self.change("rotation",(c.get("rotation",0)+270)%360-180,True)))
            check("flipX","Lật ngang")
            check("flipY","Lật dọc")
            choice("aspect","Cắt theo tỷ lệ",{"":"Gốc","16:9":"16:9","9:16":"9:16","1:1":"1:1"})
            num("scale","Tỷ lệ",.1,4,1)
            num("x","Vị trí X",0,1,.5)
            num("y","Vị trí Y",0,1,.5)
            num("rotation","Góc xoay",-180,180,0)
            for j,name in enumerate(("Trái","Phải","Trên","Dưới")):
                n=QDoubleSpinBox()
                n.setRange(0,99)
                n.setValue(c.get("crop",[0]*4)[j])
                def crop(v,j=j,n=n):
                    edges=list(c.get("crop",[0]*4))
                    edges[j]=min(v,99-edges[j^1])
                    if edges[j]!=v:n.setValue(edges[j])
                    else:self.change("crop",edges)
                n.valueChanged.connect(crop)
                line(l,"Cắt "+name+" (%)",None,n)
        else:
            choice("format","Định dạng",{k:k.upper() for k in ("mp4","mkv","mov","webm")})
            choice("codec","Codec",{"":"Tự động","h264":"H.264","hevc":"H.265","vp9":"VP9"})
            num("kbps","Bitrate kb/s · 0 dùng CRF",0,150000,0,1)
            check("output_normalize","Chuẩn hóa âm lượng đầu ra · hai lượt")
            if c.get("output_normalize"):num("output_lufs","Âm lượng đích (LUFS)",-24,-10,-16)
            choice("resolution","Cạnh ngắn",{0:"Theo thiết lập bên dưới",720:"720p",1080:"1080p",1440:"1440p",2160:"2160p"},0)
            choice("custom","Độ phân giải mẫu",{False:"Tự động · Theo video gốc",True:"Tùy chỉnh"},False)
            num("width","Chiều rộng",64,7680,1920,1)
            num("height","Chiều cao",64,4320,1080,1)
            num("fps","FPS",1,120,30,1)
            choice("exportSpeed","Tốc độ xuất",{"fast":"Nhanh","balanced":"Cân bằng","quality":"Chất lượng"},"balanced")
            num("crf","CRF",0,51,21,1)
            check("gpu","Ưu tiên GPU khi có hỗ trợ",True)
            l.addWidget(QLabel("Dùng cùng bộ render thích nghi CPU/GPU của Edit Video.",wordWrap=True))
        l.addStretch()
        self.scroll.setWidget(page)
        self.summary()

    def play_result(self,it):
        r=self.records[self.queue.row(it)]
        if r.get("result"):
            from rnv_player import play_video
            play_video(self,r["result"],modal=False)
        elif r.get("error"):self.warn(r["error"])
        else:self.toggle()

    def menu(self,pos):
        it=self.queue.itemAt(pos)
        if not it or self.busy:return
        i=self.queue.row(it)
        r=self.records[i]
        m=QMenu(self)
        m.addAction("Bỏ tích tất cả" if all(v.get("checked",True) for v in self.records) else "Tích tất cả",self.toggle_all)
        m.addSeparator()
        if r.get("waiting_for_ai"):m.addAction("Đăng nhập AI Web và tiếp tục video này…",lambda:self.resume_after_login(r))
        if r.get("artifact") or r.get("waiting_for_ai"):
            m.addAction("Tiếp tục phần còn thiếu",lambda:self.begin([i]))
        def fresh():
            r.pop("artifact",None)
            r.pop("redub_fast",None)
            r.pop("project",None)
            self.begin([i])
        m.addAction("Tạo lại từ đầu · Giọng mới",fresh)
        m.addAction("Xuất lại toàn hàng",lambda:self.begin([i for i,row in enumerate(self.records) if row.get("checked",True)],True))
        if (r.get("project") and Path(r["project"]).is_file()) or "generated" in (r.get("artifact") or {}).get("done",[]):
            m.addAction("Xuất lại · Dùng kết quả đã lưu",lambda:self.begin([i],True))
        m.addAction("Xử lý lại" if r.get("result") else "Thử lại" if r.get("error") else "Xử lý video",lambda:self.begin([i]))
        if r.get("result"):
            d=Path(r.get("project") or r["result"]).parent
            wav=d/("voice.wav" if r["options"]["mode"]=="voiceover" else "Review-phim.wav")
            if wav.is_file():m.addAction("Xuất âm lồng MP3",lambda:self.mp3(wav))
            m.addAction("Mở thư mục",lambda:QDesktopServices.openUrl(QUrl.fromLocalFile(str(d))))
            m.addAction("Mở trong Edit Video",lambda:self.host.projects.file_command("open",r["project"]))
            for f in ["Review-phim.srt","spoken.srt","translation.srt","aligned.srt","Review-phim.wav","voice.wav"]:
                if (d/f).is_file():m.addAction("Lưu "+f,lambda f=f:self.copy_file(d/f))
        m.exec(self.queue.viewport().mapToGlobal(pos))

    def mp3(self,wav):
        from timeline_project import ffmpeg_tool
        target=QFileDialog.getSaveFileName(self,"Xuất âm lồng",str(wav.with_suffix(".mp3")),"MP3 (*.mp3)")[0]
        if target:
            proc=QProcess(self)
            proc.finished.connect(lambda rc:self.warn("Không xuất được MP3.") if rc else self.status.setText("Đã xuất MP3"))
            proc.start(ffmpeg_tool("ffmpeg"),["-v","error","-y","-i",str(wav),"-c:a","libmp3lame","-q:a","2",target])

    def copy_file(self,p):
        f=QFileDialog.getSaveFileName(self,"Lưu tệp",p.name)[0]
        if f:
            try:shutil.copyfile(p,f)
            except OSError as e:self.warn(e)

    def preview_stage(self):
        self.progress.hide()
        self.queue.setCurrentRow(self.job)
        self.strip.reload()
        self.player.play()

    def resume_after_login(self,row):
        if self.busy or not row.get("waiting_for_ai"):return
        self.login_retry=(self.path,row)
        self.host.fast_login_provider="chatgpt-web" if "chatgpt" in row.get("error","").lower() else "gemini-web"
        self.host.open_settings(0)

    def session_ready(self,provider):
        pending=getattr(self,"login_retry",None)
        if not pending:return
        path,row=pending
        if self.busy or path!=self.path or not row.get("waiting_for_ai") or not row.get("checked",True):
            self.login_retry=None
            return
        reason=row.get("error","").lower()
        if ("gemini" in reason and provider!="gemini-web") or ("chatgpt" in reason and provider!="chatgpt-web"):return
        self.login_retry=None
        for i,r in enumerate(self.records):
            if r is row:
                self.begin([i])
                break

    def start_stop(self):
        if self.delete_selection is not None:return
        if not self.busy:
            selected=[i for i,r in enumerate(self.records) if r.get("checked",True)]
            if not selected:return self.warn("Chọn ít nhất một video trong hàng đợi.")
            pending=[i for i in selected if not self.records[i].get("result") or not Path(self.records[i]["result"]).is_file()]
            if not pending and QMessageBox.question(self,"Fast Edit","Xuất lại toàn bộ sang tệp mới?")!=QMessageBox.Yes:return
            if pending:self.begin(pending)
            else:self.begin(selected,reuse=True)
        elif QMessageBox.question(self,"Fast Edit","Dừng xử lý? Các video hoàn thành sẽ được giữ lại.")==QMessageBox.Yes:
            self.cancelled=True
            self.pending.clear()
            pid=self.proc.processId()
            if pid:
                subprocess.run(["taskkill","/PID",str(pid),"/T","/F"],creationflags=subprocess.CREATE_NO_WINDOW,capture_output=True)
                if self.proc.processId()==pid:self.proc.kill()

    def begin(self,ids,reuse=False):
        if self.busy or not ids:return
        self.reuse=reuse
        synced=pref(state_folder(),"video-export-folder")
        if synced:self.output.setText(synced)
        if not self.output.text().strip():return self.warn("Hãy chọn thư mục đầu ra.")
        if not self.persist():return
        for idx in ids:
            v=self.records[idx]["options"]
            if v.get("end") and v["end"]<=v.get("start",0):return self.warn("Kết thúc phải sau thời điểm bắt đầu.")
            if v.get("custom") and not v.get("resolution") and (v["width"]%2 or v["height"]%2):
                return self.warn("Chiều rộng và chiều cao phải là số chẵn.")
            from export_options import CONTAINER_CODECS
            if v.get("codec") and v["codec"] not in CONTAINER_CODECS["."+v["format"]]:
                return self.warn("Codec không tương thích định dạng xuất.")
        self.login_retry=None
        self.player.pause()
        self.busy=True
        self.cancelled=False
        self.pending=list(ids)
        self.batch=list(ids)
        self.log.clear()
        if self.reuse:self.log.appendPlainText("Xuất lại · Dùng phụ đề và âm lồng đã lưu")
        self.elapsed.setText("Đã chạy 00:00")
        self.watch.start()
        self.tick.start(500)
        self.place_progress()
        self.progress.show()
        self.progress.raise_()
        self.lock(True)
        self.next_job()

    def lock(self,busy):
        for w in (self.head.parentWidget(),self.output,self.browse,self.inspector,self.queue.parentWidget(),self.music.parentWidget()):
            w.setDisabled(busy)
        self.foot.setFixedHeight(56 if busy else 42)
        self.reopen.setVisible(busy)
        self.run.setVisible(not busy)
        self.work.layout().activate()
        self.place_progress()
        QTimer.singleShot(0,self.place_progress)
        self.timeline.setDisabled(busy)
        self.strip.selection_changed()
        self.see.setEnabled(False)
        self.preview.setEnabled(True)
        self.run.setText("Dừng xử lý" if busy else "Bắt đầu xử lý")

    def next_job(self):
        if not self.pending:
            self.player.pause()
            self.busy=False
            self.lock(False)
            self.tick.stop()
            self.progress.hide()
            ok=sum(bool(self.records[i].get("result")) for i in self.batch)
            errors=sum(bool(self.records[i].get("error")) for i in self.batch)
            self.status.setText(("Đã dừng · " if self.cancelled else "")+f"Hoàn tất {ok}/{len(self.batch)} · {errors} lỗi")
            self.summary()
            self.result_dialog()
            return
        self.player.pause()
        self.job=self.pending.pop(0)
        r=self.records[self.job]
        cached=r.get("project","") if self.reuse and r.get("project") and Path(r["project"]).is_file() else ""
        self.see.setEnabled(False)
        self.progress_info(r)
        r.pop("waiting_for_ai",None)
        self.skip_ai=bool(self.reuse)
        self.run_type.setText("Dùng phụ đề và âm lồng đã lưu" if self.skip_ai else "Tự động đến khi xuất")
        self.graph.setStage(0,r["options"]["mode"],self.skip_ai)
        for k in ("result","error"):r.pop(k,None)
        r["state"]="Đang xử lý"
        self.label(self.job)
        self.status.setText(f'{self.job+1} · {MODES[r["options"]["mode"]]}')
        self.active_title.setText(f'Video {self.batch.index(self.job)+1} / {len(self.batch)} · {Path(r["source"]).name[:46]}')
        if len(self.batch)>1:self.log_event(self.active_title.text())
        self._last_message=None
        self.stage.setText("Đang chuẩn bị")
        self.show_total(100*self.batch.index(self.job)/len(self.batch))
        self.buf=b""
        self.tail=""
        env=QProcessEnvironment.systemEnvironment()
        env.insert("RINACHI_CLONE_EXE",str(self.exe))
        for k in ("PYTHONHOME","PYTHONPATH"):env.remove(k)
        self.proc.setProcessEnvironment(env)
        root=self.exe.parents[2]
        self.proc.setWorkingDirectory(str(root))
        self.proc.start(shutil.which("python.exe") or "python.exe",["-B","-X","utf8",str(root/"editor/fast_worker.py")])
        self.proc.write(json.dumps(dict(cached=cached,exportOnly=self.reuse,artifact=r.get("artifact"),source=r["source"],options=r["options"],output=self.output.text())).encode())
        self.proc.closeWriteChannel()

    def read(self):
        self.buf+=bytes(self.proc.readAllStandardOutput())
        r=self.records[self.job]
        while b"\n" in self.buf:
            raw,self.buf=self.buf.split(b"\n",1)
            if not raw.startswith(b"@AUTO "):
                self.tail=raw.decode("utf8","replace")[-250:]
                continue
            try:data=json.loads(raw[6:])
            except ValueError:continue
            if "percent" in data:r["state"]=str(round(data["percent"]))+"%"
            for k in ("error","result","project"):
                if data.get(k):r[k]=data[k]
            if data.get("artifact"):
                r["artifact"]=data["artifact"]
                self.see.setEnabled("generated" in r["artifact"]["done"])
                self.see.setToolTip("Xem trước với giọng vừa tạo")
                self.persist()
            if data.get("destination"):
                path=data["destination"]
                self.destination.setToolTip(path)
                self.destination.setText(self.destination.fontMetrics().elidedText(path,Qt.ElideMiddle,max(200,self.progress.width()-96)))
            if data.get("waiting_for_ai"):r["waiting_for_ai"]=True
            if data.get("cues") and r["options"].get("subtitles",True):self.sub_count.setText(f"Phụ đề: 1 đối tượng · {data['cues']} câu")
            message=data.get("message","")
            if message and message!=getattr(self,"_last_message",None):
                self._last_message=message
                self.stage.setText(message[:84])
                self.log_event(message)
            if "percent" in data:
                if message.startswith("Dùng phụ đề và âm lồng"):
                    self.skip_ai=True
                    self.run_type.setText("Dùng phụ đề và âm lồng đã lưu")
                self.graph.setStage(max(self.graph.value,data["percent"]),r["options"]["mode"],self.skip_ai)
                n=(100*self.batch.index(self.job)+self.graph.weighted())/len(self.batch)
                if not r.get("result"):n=min(99.9,n)
                self.show_total(max(self.total_progress,n))
                r["state"]=f"{round(self.graph.weighted())}%"
            self.label(self.job)
            self.status.setText(f"{len(self.batch)} video · "+clock(sum(self.records[i].get("ms",0) for i in self.batch)))

    def failed(self,code):
        if code==QProcess.FailedToStart:
            self.tail=self.proc.errorString()
            self.finished(1)

    def finished(self,code,*_):
        if not self.busy:return
        self.read()
        r=self.records[self.job]
        if r.get("result") and not code:
            r["state"]="Hoàn tất"
            root=state_folder()
            try:
                root.mkdir(parents=True,exist_ok=True)
                paths=[r["result"]]+pref(root,"shelf-references-0").splitlines()
                atomic(root/"shelf-references-0.txt","\n".join(dict.fromkeys(paths)).encode())
            except OSError as exc:self.warn(exc)
        elif self.cancelled:r["state"]="Đã dừng"
        else:
            r["state"]="Chờ AI" if r.get("waiting_for_ai") else "Lỗi"
            r["error"]=r.get("error") or self.tail or "Không xuất được video"
        self.log_event(r.get("error") or r["state"])
        self.label(self.job)
        self.sync_sound()
        self.persist()
        QTimer.singleShot(0,self.next_job)

