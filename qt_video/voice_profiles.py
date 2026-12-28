"""On-device reference library shared by the Qt workspace and dubbing settings."""
import datetime, json, os, sys, uuid, wave
from pathlib import Path
from PySide6.QtCore import Qt, QUrl, QProcess, QTimer, QSize, QTemporaryDir
from PySide6.QtGui import QIcon
if not getattr(sys,"frozen",False):
    sys.path.append(str(Path(__file__).resolve().parents[1]/"editor"))
from studio_preferences import preference
from PySide6.QtWidgets import (QWidget,QFrame,QLabel,QHBoxLayout,QVBoxLayout,QListWidget,
    QListWidgetItem,QLineEdit,QPushButton,QFileDialog,QMessageBox,QScrollArea,QDialog)
from PySide6.QtMultimedia import (QMediaPlayer,QAudioOutput,QAudioInput,QMediaRecorder,
    QMediaCaptureSession,QMediaFormat,QMediaDevices)

ROOT=Path(os.environ["LOCALAPPDATA"])/"SD Studio"/"TTS"/"create voice"
BASE=Path(sys.executable).resolve().parents[2] if getattr(sys,"frozen",False) else Path(__file__).resolve().parents[1]

def preview_selection():
    engine=preference("tts-clone-model") or "vieneu"
    if engine not in ("vieneu","chatterbox"):
        raise ValueError("Chọn lại model trong Thiết lập chung → Giọng đọc.")
    lang=preference("tts-clone-language") or ("vi" if engine=="vieneu" else "en")
    greeting={"vi":"Xin chào, đây là giọng đọc thử của tôi trong SD Studio.",
              "en":"Hello, this is my voice in SD Studio.",
              "zh":"你好，这是我在 SD Studio 中的声音。","ja":"こんにちは。これは SD Studio での私の声です。",
              "ko":"안녕하세요. SD Studio에서 제 목소리입니다.","es":"Hola, esta es mi voz en SD Studio.",
              "fr":"Bonjour, voici ma voix dans SD Studio.","de":"Hallo, das ist meine Stimme in SD Studio.",
              "it":"Ciao, questa è la mia voce in SD Studio.","pt":"Olá, esta é a minha voz no SD Studio.",
              "ru":"Здравствуйте, это мой голос в SD Studio.","hi":"नमस्ते, यह SD Studio में मेरी आवाज़ है।"}
    if lang not in greeting or (lang not in ("vi","en") if engine=="vieneu" else lang=="vi"):
        raise ValueError("Ngôn ngữ chưa được model hỗ trợ. Kiểm tra Thiết lập chung → Giọng đọc.")
    return engine,lang,greeting[lang]


def profiles():
    result=[]
    for meta in ROOT.resolve().glob("*/profile.json"):
        try:
            path=meta.with_name("reference.wav")
            if path.resolve()!=path or not path.is_file():continue
            data=json.loads(meta.read_text("utf8"))
            result.append((path,str(data["name"]),float(data["duration_seconds"]),str(data["created_at"])))
        except (OSError,ValueError,KeyError,TypeError):continue
    return sorted(result,key=lambda row:row[3],reverse=True)

def write_profile(path,name,source=None):
    name=" ".join(name.split())
    if not 1<=len(name)<=48:raise ValueError("Tên cần từ 1 đến 48 ký tự.")
    meta=path.with_name("profile.json")
    if source:
        with wave.open(str(path),"rb") as wav:
            seconds=wav.getnframes()/wav.getframerate()
            if seconds<3:raise ValueError("Mẫu cần dài ít nhất 3 giây.")
        data=dict(reference="reference.wav",duration_seconds=seconds,source_name=source.name,
                  created_at=datetime.datetime.now().isoformat(timespec="seconds"),mode="zero-shot-local-reference")
    else:data=json.loads(meta.read_text("utf8"))
    data["name"]=name
    tmp=meta.with_suffix(".tmp")
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),"utf8")
    tmp.replace(meta)

class VoiceLibrary(QWidget):
    def __init__(self,shell,settings=None,resources=None,default=""):
        super().__init__()
        self.default=default or preference("voiceover-reference")
        self.tmp=QTemporaryDir()
        self.player=QMediaPlayer(self)
        self.audio=QAudioOutput(self)
        self.player.setAudioOutput(self.audio)
        self.job=QProcess(self)
        self.job.finished.connect(self.finish)
        self.job.errorOccurred.connect(self.error)
        self.rec=None
        self.setStyleSheet("""
        QWidget {color:#edf4ff;font:12px 'Segoe UI';background:transparent}
        QFrame#panel,QFrame#hero,QFrame#drop,QFrame#help {background:#141c2b;border:1px solid #243044;border-radius:13px}
        QFrame#hero {background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #1d2644,stop:1 #141c2b);border-color:#3b4d78}
        QFrame#drop {background:#0e131d;border:1px dashed #4f5d95}
        QFrame#help {background:#1b2435}
        QLabel#badge {color:#c8d3ff;background:#212b4a;border:1px solid #575cc4;border-radius:9px;padding:5px 12px}
        QLineEdit {background:#0b1019;border:1px solid #243044;border-radius:9px;padding:0 12px;min-height:40px}
        QPushButton {background:#233047;border:1px solid #3b506f;border-radius:8px;min-height:34px;padding:0 15px}
        QPushButton#primary {background:#5753eb;border-color:#8086ff;font-weight:bold}
        QPushButton:hover {border-color:#8594ff}
        QPushButton:disabled {color:#8795ad;background:#1b2536;border-color:#344054}
        QListWidget,QScrollArea {border:none}
        QListWidget::item {padding:10px;border-radius:8px}
        QListWidget::item:selected {background:#29355c}
        """)
        def panel(layout,style="panel",horizontal=False):
            w=QFrame()
            w.setObjectName(style)
            layout.addWidget(w)
            box=(QHBoxLayout if horizontal else QVBoxLayout)(w)
            box.setContentsMargins(16,16,16,16)
            box.setSpacing(11)
            return box
        def line(layout):
            h=QHBoxLayout()
            h.setSpacing(12)
            layout.addLayout(h)
            return h
        def label(layout,text,size=12,color="#9babbe",center=False):
            w=QLabel(text)
            w.setTextFormat(Qt.PlainText)
            w.setStyleSheet(f"font-size:{size}px;font-weight:{700 if size>12 else 400};color:{color if size<=12 else '#f4f8ff'}")
            if center:w.setAlignment(Qt.AlignCenter)
            layout.addWidget(w)
            return w
        def badge(layout,text):
            layout.addStretch()
            w=QLabel(text)
            w.setObjectName("badge")
            w.setFixedHeight(27)
            layout.addWidget(w)
            return w
        def btn(layout,title,icon,fn,primary=False):
            b=QPushButton(shell.icon(icon),title)
            if primary:b.setObjectName("primary")
            b.clicked.connect(lambda:fn())
            layout.addWidget(b)
            return b
        def logo(layout,n):
            w=QLabel()
            w.setPixmap(QIcon(str(shell.icons/"sidebar/voice-clone.svg")).pixmap(n,n))
            w.setAlignment(Qt.AlignCenter)
            layout.addWidget(w)
        outer=QVBoxLayout(self)
        outer.setContentsMargins(22,18,22,16)
        outer.setSpacing(14)
        hero=panel(outer,"hero",True)
        hero.parentWidget().setFixedHeight(91)
        logo(hero,52)
        col=QVBoxLayout()
        hero.addLayout(col)
        label(col,"Giọng clone",26)
        label(col,"Thiết kế giọng nói mang dấu ấn của bạn.")
        badge(hero,"PHẦN MỞ RỘNG")
        if settings:btn(hero,"Thiết lập chung","settings",settings)
        body=line(outer)
        body.setSpacing(5)
        outer.setStretch(1,1)
        left=panel(body)
        left.parentWidget().setFixedWidth(300)
        h=line(left)
        label(h,"Hồ sơ giọng",19)
        self.count=badge(h,"0")
        self.search=QLineEdit()
        self.search.setPlaceholderText("Tìm giọng đã lưu…")
        left.addWidget(self.search)
        self.items=QListWidget()
        left.addWidget(self.items,1)
        self.empty=label(left,"Giọng của bạn sẽ xuất hiện ở đây sau khi lưu hồ sơ.")
        self.empty.setWordWrap(True)
        self.new=btn(left,"Hồ sơ mới","add",self.reset,True)
        self.remove=btn(left,"Xóa hồ sơ đã chọn","delete",self.delete)
        label(left,"Lưu cục bộ trên thiết bị.")
        right=panel(body)
        h=line(right)
        label(h,"Thiết kế giọng clone",19)
        self.status=badge(h,"HỒ SƠ MỚI")
        label(right,"Thêm một đoạn giọng rõ, đặt tên và lưu thành hồ sơ dùng chung.")
        scroll=QScrollArea()
        scroll.setWidgetResizable(True)
        right.addWidget(scroll,1)
        pane=QWidget()
        pane.setStyleSheet("QWidget#inner{background:#0e131d}")
        pane.setObjectName("inner")
        scroll.setWidget(pane)
        form=QVBoxLayout(pane)
        form.setContentsMargins(0,0,0,0)
        form.setSpacing(15)
        label(form,"01  MẪU GIỌNG",12,"#989aff")
        drop=panel(form,"drop")
        drop.parentWidget().setMinimumHeight(210)
        logo(drop,46)
        self.title=label(drop,"",18,center=True)
        self.title.setWordWrap(True)
        label(drop,"WAV, MP3, M4A, FLAC… · Nên dùng 5–15 giây lời nói sạch, ít nhạc nền.",center=True).setWordWrap(True)
        h=line(drop)
        h.addStretch()
        self.choose=btn(h,"Chọn tệp","open",self.browse)
        self.mic=btn(h,"Thu âm micro","mic",self.record)
        h.addStretch()
        label(form,"02  TÊN HỒ SƠ",12,"#989aff")
        self.name=QLineEdit()
        self.name.setMaxLength(48)
        self.name.setPlaceholderText("Ví dụ: Giọng kể chuyện của tôi")
        form.addWidget(self.name)
        label(form,"Mẫu được chuẩn hóa và lưu thành hồ sơ trên thiết bị.")
        info=panel(form,"help")
        label(info,"MỘT HỒ SƠ · DÙNG CHUNG",12,"#989aff")
        label(info,"Bật Dùng giọng clone trong Thiết lập chung → Giọng đọc, Lồng tiếng hoặc Review phim và chọn hồ sơ.").setWordWrap(True)
        label(form,"Chỉ dùng mẫu của bạn hoặc mẫu giọng bạn được cho phép sử dụng.").setWordWrap(True)
        form.addStretch()
        h=line(right)
        self.listen=btn(h,"Nghe thử","play",self.preview)
        h.addStretch()
        self.cancel=btn(h,"Hủy xử lý","stop",self.job.kill)
        self.save=btn(h,"Tạo hồ sơ giọng","add",self.commit,True)
        h=line(outer)
        self.note=label(h,"")
        self.note.setWordWrap(True)
        h.setStretch(0,1)
        if resources:btn(h,"Tài nguyên","download",resources)
        self.search.textChanged.connect(self.reload)
        self.items.currentItemChanged.connect(self.select)
        self.name.textChanged.connect(self.sync)
        self.player.errorOccurred.connect(lambda code,msg:self.note.setText(msg))
        self.reset()

    def reload(self):
        self.items.blockSignals(True)
        self.items.clear()
        records=profiles()
        self.count.setText(str(len(records)))
        self.protected={self.default,preference("voiceover-reference"),preference("tts-clone-profile"),preference("review-reference")}
        for path,name,seconds,_ in records:
            if self.search.text().casefold() not in name.casefold():continue
            item=QListWidgetItem(name+"\n"+f"{seconds:.1f} giây"+(" · Mặc định" if str(path)==self.default else ""))
            item.setData(Qt.UserRole,(str(path),name))
            self.items.addItem(item)
            if path==self.current:self.items.setCurrentItem(item)
        self.empty.setVisible(not self.items.count())
        self.items.blockSignals(False)

    def reset(self):
        self.player.stop()
        self.player.setSource(QUrl())
        self.current=self.source=None
        self.title.setText("Bắt đầu từ một đoạn nói rõ")
        self.name.clear()
        self.note.setText("Sẵn sàng tạo hồ sơ giọng mới.")
        self.reload()
        self.sync()

    def select(self,item):
        if item:
            self.player.stop()
            path,name=item.data(Qt.UserRole)
            self.current=self.source=Path(path)
            self.name.setText(name)
            self.title.setText(name)
            self.note.setText(str(self.source))
            self.sync()

    def sync(self):
        busy=self.job.state()!=QProcess.NotRunning
        recording=self.rec and self.rec.recorderState()==QMediaRecorder.RecordingState
        ready=not busy and not recording
        for w in (self.new,self.items,self.search,self.choose,self.name):w.setEnabled(bool(ready))
        self.mic.setEnabled(not busy)
        self.cancel.setVisible(busy)
        self.remove.setEnabled(bool(ready and self.current and str(self.current) not in self.protected))
        self.listen.setEnabled(bool(ready and self.source))
        self.save.setEnabled(bool(ready and self.source and self.name.text().strip()))
        self.save.setText("Lưu tên hồ sơ" if self.current else "Tạo hồ sơ giọng")
        self.status.setText("ĐÃ LƯU" if self.current else "HỒ SƠ MỚI")

    def browse(self):
        path,_=QFileDialog.getOpenFileName(self,"Chọn mẫu giọng","","Âm thanh (*.wav *.mp3 *.m4a *.flac *.ogg *.aac *.opus)")
        if path:self.use(Path(path))

    def use(self,path):
        if not path.is_file() or path.stat().st_size>250*1024**2:
            self.note.setText("Tệp không hợp lệ hoặc vượt quá 250 MB.")
            return
        self.reset()
        self.source=path
        self.title.setText(path.name)
        self.sync()

    def record(self):
        if not self.rec:
            if QMediaDevices.defaultAudioInput().isNull():
                self.note.setText("Không tìm thấy micro.")
                return
            self.capture=QMediaCaptureSession(self)
            self.input=QAudioInput(self)
            self.rec=QMediaRecorder(self)
            self.capture.setAudioInput(self.input)
            self.capture.setRecorder(self.rec)
            self.rec.setMediaFormat(QMediaFormat(QMediaFormat.Wave))
            self.rec.recorderStateChanged.connect(self.record_state)
            self.rec.errorOccurred.connect(lambda code,msg:self.note.setText(msg))
            self.timer=QTimer(self)
            self.timer.setSingleShot(True)
            self.timer.timeout.connect(self.rec.stop)
        if self.rec.recorderState()==QMediaRecorder.RecordingState:
            self.rec.stop()
            return
        self.player.stop()
        self.rec.setOutputLocation(QUrl.fromLocalFile(str(Path(self.tmp.path())/(uuid.uuid4().hex+".wav"))))
        self.rec.record()

    def record_state(self,state):
        if state==QMediaRecorder.RecordingState:
            self.timer.start(30000)
            self.mic.setText("Dừng thu")
            self.note.setText("Đang thu âm · tối đa 30 giây")
        else:
            self.timer.stop()
            self.mic.setText("Thu âm micro")
            if self.rec.actualLocation().isLocalFile():self.use(Path(self.rec.actualLocation().toLocalFile()))
        self.sync()

    def hideEvent(self,event):
        if self.rec:self.rec.stop()
        self.player.stop()
        super().hideEvent(event)

    def delete(self):
        path=self.current
        if not path or str(path) in self.protected or path not in [r[0] for r in profiles()]:return
        if QMessageBox.question(self,"Giọng clone","Xóa hồ sơ đã chọn và mẫu lưu trong thư viện?")!=QMessageBox.Yes:return
        self.reset()
        try:
            path.with_name("profile.json").unlink()
            path.unlink()
            if not any(path.parent.iterdir()):path.parent.rmdir()
        except OSError as e:self.note.setText(str(e))
        self.reload()

    def commit(self):
        try:
            if self.current:
                write_profile(self.current,self.name.text())
                self.title.setText(self.name.text())
                self.reload()
                self.note.setText("Đã lưu tên hồ sơ.")
                return
            self.pending=ROOT.resolve()/uuid.uuid4().hex/"reference.wav"
            self.pending.parent.mkdir(parents=True)
            exe=BASE/"bin/Release/HongguoBridge/ffmpeg.exe"
            self.note.setText("Đang chuẩn hóa mẫu giọng…")
            self.job.start(str(exe) if exe.is_file() else "ffmpeg",["-nostdin","-v","error","-i",str(self.source),"-vn","-ac","1","-ar","24000","-t","30","-c:a","pcm_s16le",str(self.pending)])
            self.sync()
        except (OSError,ValueError) as e:self.note.setText(str(e))

    def preview(self):
        if self.player.isPlaying():
            self.player.stop()
            return
        if not self.current:
            self.play(self.source)
            return
        self.pending=None
        try:engine,language,text=preview_selection()
        except ValueError as exc:
            self.note.setText(str(exc))
            return
        models=Path(preference("models-directory") or BASE/"AI/models")
        if not (models/engine).is_dir():models=BASE/"AI/models"
        self.output=Path(self.tmp.path())/(uuid.uuid4().hex+".wav")
        runtime=BASE/"AI/voice-runtime/Scripts/python.exe"
        if engine=="chatterbox":runtime=BASE/".venv/Scripts/python.exe"
        self.note.setText("Đang tạo giọng thử bằng "+("VieNeu" if engine=="vieneu" else "Chatterbox")+"…")
        self.job.start(str(runtime) if runtime.is_file() else "python",["-X","utf8",str(BASE/"editor/studio_tts.py")])
        self.job.write(json.dumps(dict(engine=engine,voice=language if engine=="chatterbox" else "",text=text,
            target=str(self.output),reference=str(self.current),service=str(models/engine))).encode())
        self.job.closeWriteChannel()
        self.sync()

    def play(self,path):
        self.player.setSource(QUrl.fromLocalFile(str(path)))
        self.player.play()

    def error(self,err):
        if err==QProcess.FailedToStart:self.finish(-1)

    def finish(self,code):
        err=bytes(self.job.readAllStandardError()).decode("utf8","replace").strip()
        try:
            if code:raise ValueError(err[-220:] or "Đã dừng hoặc không thể khởi chạy bộ xử lý âm thanh.")
            if self.pending:
                write_profile(self.pending,self.name.text(),self.source)
                self.current=self.source=self.pending
                self.title.setText(self.name.text())
                self.search.clear()
                self.reload()
                self.note.setText("Đã tạo hồ sơ giọng.")
            else:
                self.play(self.output)
                self.note.setText("Đã tạo giọng nghe thử.")
        except (ValueError,OSError,wave.Error,EOFError) as e:
            if self.pending:
                self.pending.unlink(missing_ok=True)
                if not any(self.pending.parent.iterdir()):self.pending.parent.rmdir()
            self.note.setText(str(e))
        self.sync()
