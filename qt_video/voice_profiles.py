"""On-device reference library shared by the Qt workspace and dubbing settings."""
import datetime, json, os, sys, uuid, wave
from pathlib import Path
from PySide6.QtCore import Qt, QUrl, QProcess, QSize, QTemporaryDir
from PySide6.QtGui import QIcon
if not getattr(sys,"frozen",False):
    sys.path.append(str(Path(__file__).resolve().parents[1]/"editor"))
from studio_preferences import preference
from PySide6.QtWidgets import (QWidget,QFrame,QLabel,QHBoxLayout,QVBoxLayout,QListWidget,
    QListWidgetItem,QLineEdit,QPushButton,QFileDialog,QMessageBox,QScrollArea,QDialog,QProgressBar,QSplitter)
from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput, QSoundEffect
from voice_recording import RecordDialog

ROOT=Path(os.environ["LOCALAPPDATA"])/"SD Studio"/"TTS"/"create voice"
BASE=Path(sys.executable).resolve().parents[2] if getattr(sys,"frozen",False) else Path(__file__).resolve().parents[1]

def preview_selection():
    engine=preference("tts-clone-model") or "vieneu"
    if engine not in ("vieneu","chatterbox"):
        raise ValueError("Chọn lại model trong Thiết lập chung → Giọng đọc.")
    lang=preference("tts-clone-language") or ("vi" if engine=="vieneu" else "en")
    greeting={"vi":"Xin chào, đây là giọng nói của tôi trong SD Studio.",
              "en":"Hello, this is my voice in S D Studio.",
              "zh":"你好，这是我在 SD Studio 中的声音。","ja":"こんにちは。これは SD Studio での私の声です。",
              "ko":"안녕하세요. SD Studio에서 제 목소리입니다.","es":"Hola, esta es mi voz en SD Studio.",
              "fr":"Bonjour, voici ma voix dans SD Studio.","de":"Hallo, das ist meine Stimme in SD Studio.",
              "it":"Ciao, questa è la mia voce in SD Studio.","pt":"Olá, esta é a minha voz no SD Studio.",
              "ru":"Здравствуйте, это мой голос в SD Studio.","hi":"नमस्ते, यह SD Studio में मेरी आवाज़ है।"}
    if lang not in greeting or (lang not in ("vi","en") if engine=="vieneu" else lang=="vi"):
        raise ValueError("Ngôn ngữ chưa được model hỗ trợ. Kiểm tra Thiết lập chung → Giọng đọc.")
    return engine,lang,greeting[lang]


def resolve_profile(reference, root=None):
    library=(ROOT if root is None else Path(root)).resolve()
    path=Path(reference).expanduser().resolve()
    if path.name!="reference.wav" or path.parent.parent!=library:
        raise ValueError("Hồ sơ giọng không thuộc thư viện Giọng clone.")
    meta=path.with_name("profile.json")
    if not path.is_file() or not meta.is_file() or meta.resolve()!=meta:
        raise ValueError("Hồ sơ đã bị xóa hoặc thiếu mẫu. Chọn lại trong tab Giọng clone.")
    data=json.loads(meta.read_text("utf-8-sig"))
    if not isinstance(data,dict) or not isinstance(data.get("name"),str):
        raise ValueError("Thông tin hồ sơ giọng không hợp lệ.")
    return path,data


def profiles():
    result=[]
    for meta in ROOT.resolve().glob("*/profile.json"):
        try:
            path=meta.with_name("reference.wav")
            if path.resolve()!=path or not path.is_file():continue
            _,data=resolve_profile(path)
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
        data=dict(reference="reference.wav",duration_seconds=round(seconds,2),source_name=source.name,
                  created_at=datetime.datetime.now().isoformat(timespec="seconds"),mode="zero-shot-local-reference")
    else:_,data=resolve_profile(path)
    data["name"]=name
    tmp=meta.with_suffix(".tmp")
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),"utf8")
    tmp.replace(meta)

class VoiceLibrary(QWidget):
    def __init__(self,shell,settings=None,resources=None,default=""):
        super().__init__()
        self.default=default
        self.icon=shell.icon
        self.cache_key=self.cache_file=self.pending=None
        self.original_name=""
        self.current=self.source=None
        self.tmp=QTemporaryDir()
        self.player=QMediaPlayer(self)
        self.audio=QAudioOutput(self)
        self.player.setAudioOutput(self.audio)
        # Short, normalized PCM clips can be stopped immediately, even during replay.
        self.sample=QSoundEffect(self)
        self.job=QProcess(self)
        self.job.finished.connect(self.finish)
        self.job.errorOccurred.connect(self.error)
        self.record_dialog=None
        self.setStyleSheet("""
        QWidget {color:#edf4ff;font:12px 'Segoe UI';background:transparent}
        QFrame#panel,QFrame#hero,QFrame#drop,QFrame#help {background:#141c2b;border:1px solid #243044;border-radius:13px}
        QFrame#hero {background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #1d2644,stop:1 #141c2b);border-color:#3b4d78}
        QFrame#drop {background:#0e131d;border:1px dashed #4f5d95}
        QFrame#help {background:#1b2435}
        QLabel#badge {color:#c8d3ff;background:#212b4a;border:1px solid #575cc4;border-radius:9px;padding:5px 12px}
        QLineEdit {background:#0b1019;border:1px solid #243044;border-radius:9px;padding:0 12px;min-height:40px}
        QPushButton {background:#233047;border:1px solid #3b506f;border-radius:8px;min-height:34px;padding:0 15px}
        QPushButton#primary {min-height:36px;background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #6366f1,stop:1 #5148e6);border-color:#8086ff;font-weight:bold}
        QPushButton:hover {border-color:#8594ff}
        QPushButton:disabled,QPushButton#primary:disabled {color:#8795ad;background:#1b2536;border-color:#344054}
        QListWidget,QScrollArea {border:none}
        QListWidget::item {padding:6px 13px;border:1px solid transparent;border-radius:10px}
        QListWidget::item:selected {background:#232e50;border-color:#6566df}
        QSplitter::handle {background:#263148}
        QProgressBar {background:#1e293b;border:none;border-radius:3px}
        QProgressBar::chunk {background:#6565eb}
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
            b.setIconSize(QSize(19,19))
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
        hero.setContentsMargins(21,17,21,17)
        hero.setSpacing(15)
        logo(hero,52)
        col=QVBoxLayout()
        hero.addLayout(col)
        label(col,"Giọng clone",26)
        label(col,"Thiết kế giọng nói mang dấu ấn của bạn.")
        badge(hero,"PHẦN MỞ RỘNG")
        if settings:btn(hero,"Thiết lập chung","settings",settings)
        body=QSplitter(Qt.Horizontal)
        body.setChildrenCollapsible(False)
        body.setHandleWidth(5)
        outer.addWidget(body)
        outer.setStretch(1,1)
        left=panel(body)
        left.parentWidget().setMinimumWidth(266)
        h=line(left)
        label(h,"Hồ sơ giọng",19)
        self.count=badge(h,"0")
        self.search=QLineEdit()
        self.search.setPlaceholderText("Tìm giọng đã lưu…")
        left.addWidget(self.search)
        self.items=QListWidget()
        self.items.setWordWrap(True)
        self.items.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        left.addWidget(self.items,1)
        self.empty=label(left,"Giọng của bạn sẽ xuất hiện ở đây sau khi lưu hồ sơ.")
        self.empty.setWordWrap(True)
        self.new=btn(left,"Hồ sơ mới","add",self.reset,True)
        self.remove=btn(left,"Xóa hồ sơ đã chọn","delete",self.delete)
        label(left,"Lưu cục bộ trên thiết bị.")
        right=panel(body)
        right.setContentsMargins(19,16,19,16)
        right.setSpacing(12)
        body.setSizes([300,900])
        body.setStretchFactor(0,0)
        body.setStretchFactor(1,1)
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
        form.setSpacing(16)
        label(form,"01  MẪU GIỌNG",12,"#989aff")
        drop=panel(form,"drop")
        drop.parentWidget().setMinimumHeight(210)
        drop.setContentsMargins(23,24,23,24)
        logo(drop,46)
        self.title=label(drop,"",18,center=True)
        self.title.setWordWrap(True)
        self.source_note=label(drop,"",center=True)
        self.source_note.setWordWrap(True)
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
        self.metadata=label(form,"")
        info=panel(form,"help")
        info.setSpacing(6)
        info.setContentsMargins(15,12,15,12)
        label(info,"MỘT HỒ SƠ · DÙNG CHUNG",12,"#989aff")
        label(info,"TTS · Lồng tiếng · Review phim · Phụ đề · Auto")
        label(info,"Bật tùy chọn Giọng clone trong Thiết lập chung → Giọng đọc, Lồng tiếng hoặc Review phim. Chọn hồ sơ ngay trong chức năng cần dùng.").setWordWrap(True)
        label(form,"Chỉ dùng mẫu của bạn hoặc mẫu giọng bạn được cho phép sử dụng.").setWordWrap(True)
        form.addStretch()
        h=line(right)
        self.listen=btn(h,"Nghe thử","play",self.preview)
        h.addStretch()
        self.save=btn(h,"Tạo hồ sơ giọng","add",self.commit,True)
        h=line(outer)
        self.note=label(h,"")
        self.note.setWordWrap(True)
        self.note.setMaximumHeight(56)
        self.cancel=btn(h,"Hủy xử lý","stop",self.job.kill)
        self.progress=QProgressBar()
        self.progress.setRange(0,0)
        self.progress.setFixedSize(170,6)
        h.addWidget(self.progress)
        h.setStretch(0,1)
        if resources:btn(h,"Tài nguyên","download",resources)
        self.search.textChanged.connect(self.filter_profiles)
        self.items.currentItemChanged.connect(self.select)
        self.name.textChanged.connect(self.sync)
        self.player.errorOccurred.connect(lambda code,msg:self.note.setText(msg))
        self.player.playbackStateChanged.connect(self.sync)
        self.sample.playingChanged.connect(self.sync)
        self.sample.statusChanged.connect(self.sample_status)
        self.reset()
        self.reload()
        self.note.setText("Sẵn sàng tạo hồ sơ giọng mới.")

    def filter_profiles(self):
        needle=self.search.text().casefold().strip()
        for i in range(self.items.count()):
            item=self.items.item(i)
            item.setHidden(needle not in item.data(Qt.UserRole)[1].casefold())

    def reload(self):
        if self.job.state()!=QProcess.NotRunning:return
        self.items.blockSignals(True)
        self.items.clear()
        records=profiles()
        self.count.setText(str(len(records)))
        default=self.default or preference("tts-clone-profile")
        self.protected={default,preference("voiceover-reference"),preference("tts-clone-profile"),preference("review-reference")}
        for path,name,seconds,created in records:
            item=QListWidgetItem(name+"\n"+f"{seconds:g} giây"+(" · Mặc định" if str(path)==default else ""))
            item.setData(Qt.UserRole,(str(path),name,seconds,created))
            self.items.addItem(item)
            if path==self.current or (not self.current and str(path)==default):
                self.items.setCurrentItem(item)
        self.empty.setVisible(not records)
        if self.items.currentRow()<0 and records and (self.current or not self.source and not self.name.text()):
            self.items.setCurrentRow(0)
        self.items.blockSignals(False)
        self.filter_profiles()
        if self.items.currentItem():
            self.select(self.items.currentItem())
        elif self.current:
            self.reset()
        self.sync()

    def reset(self):
        self.items.setCurrentRow(-1)
        self.stop_playback()
        self.player.setSource(QUrl())
        self.current=self.source=None
        self.original_name=""
        self.title.setText("Bắt đầu từ một đoạn nói rõ")
        self.title.setToolTip("")
        self.source_note.setText("WAV, MP3, M4A, FLAC… · Nên dùng 5–15 giây lời nói sạch, ít nhạc nền.")
        self.metadata.setText("Mẫu được chuẩn hóa và lưu thành hồ sơ trên thiết bị.")
        self.name.clear()
        self.name.setFocus()
        self.note.setText("Thêm mẫu âm thanh và đặt tên cho hồ sơ mới.")
        self.sync()

    def select(self,item):
        if not item:return
        path,name,seconds,created=item.data(Qt.UserRole)
        try:
            reference,meta=resolve_profile(path)
        except (OSError,ValueError) as exc:
            self.reset()
            self.note.setText(str(exc))
            return
        self.stop_playback()
        self.current=self.source=reference
        self.original_name=name
        self.name.setText(name)
        self.title.setText(str(meta.get("source_name") or "Mẫu giọng đã lưu"))
        self.title.setToolTip(path)
        self.source_note.setText(f"Mẫu giọng {seconds:g} giây · Lưu trên thiết bị")
        self.metadata.setText("Tạo ngày "+created.replace("T"," · "))
        self.note.setText("Sẵn sàng nghe thử giọng đã lưu.")
        self.sync()

    def sync(self):
        busy=self.job.state()!=QProcess.NotRunning
        for w in (self.new,self.items,self.search,self.choose,self.name,self.mic):
            w.setEnabled(not busy)
        self.cancel.setVisible(busy)
        self.progress.setVisible(busy)
        self.remove.setEnabled(bool(not busy and self.current and str(self.current) not in self.protected))
        self.listen.setEnabled(bool(not busy and self.source))
        self.listen.setText("Dừng nghe" if self.playing() else "Nghe thử")
        self.listen.setIcon(self.icon("stop" if self.playing() else "play"))
        name=" ".join(self.name.text().split())
        self.save.setEnabled(bool(not busy and self.source and name and name!=self.original_name))
        self.save.setText("Lưu tên hồ sơ" if self.current else "Tạo hồ sơ giọng")
        self.status.setText("ĐÃ LƯU" if self.current else "HỒ SƠ MỚI")

    def browse(self):
        path,_=QFileDialog.getOpenFileName(self,"Chọn mẫu giọng","","Âm thanh (*.wav *.mp3 *.m4a *.flac *.ogg *.aac *.opus)")
        if path:self.use(Path(path))

    def use(self,path):
        if not path.is_file() or path.stat().st_size>250*1024**2:
            self.note.setText("Tệp không hợp lệ hoặc vượt quá 250 MB.")
            return
        name=self.name.text() if not self.current else ""
        self.reset()
        self.source=path
        self.title.setText(path.name)
        self.title.setToolTip(str(path))
        self.source_note.setText("Mẫu đã sẵn sàng · Bấm Nghe thử để kiểm tra âm thanh.")
        self.name.setText(name or path.stem[:48])
        self.metadata.setText("Đặt tên và lưu mẫu thành một hồ sơ mới.")
        self.note.setText("Đã chọn mẫu giọng.")
        self.sync()

    def record(self):
        self.stop_playback()
        if not self.tmp.isValid():
            self.note.setText("Không tạo được thư mục tạm để lưu bản ghi.")
            return
        folder=Path(self.tmp.path())/uuid.uuid4().hex
        path=folder/"voice-sample.wav"
        try:
            folder.mkdir()
            self.record_dialog=RecordDialog(self,path,self.icon)
            if self.record_dialog.exec()==QDialog.Accepted:
                self.use(path)
        except OSError as exc:
            self.note.setText(str(exc))
        finally:
            if self.record_dialog:self.record_dialog.deleteLater()
            self.record_dialog=None

    def hideEvent(self,event):
        if self.record_dialog:self.record_dialog.reject()
        self.stop_playback()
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
        if not self.source or not self.name.text().strip() or self.job.state()!=QProcess.NotRunning:return
        self.stop_playback()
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
        if self.playing():
            self.stop_playback()
            return
        if not self.current:
            if self.source:self.play(self.source)
            return
        from dubbing_local_voice import local_runtime
        from speech_engine import python_for
        self.pending=None
        try:
            engine,language,text=preview_selection()
            reference,_=resolve_profile(self.current)
            if not self.tmp.isValid():raise ValueError("Không tạo được thư mục nghe thử.")
            key=(reference,reference.stat().st_mtime_ns,engine,language)
            if self.cache_key==key and self.cache_file and self.cache_file.is_file():
                self.play(self.cache_file)
                return
        except (OSError,ValueError) as exc:
            self.note.setText(str(exc))
            return
        models=Path(preference("models-directory") or BASE/"AI/models")
        if not (models/engine).is_dir():models=BASE/"AI/models"
        service=models/engine
        if not service.is_dir():
            self.note.setText("Thiếu model "+engine+". Mở Tài nguyên để cài đặt.")
            return
        self.preview_key=key
        self.output=Path(self.tmp.path())/(uuid.uuid4().hex+".wav")
        runtime=local_runtime(BASE,engine,python_for(BASE),service)
        self.note.setText("Đang tạo giọng thử bằng "+("VieNeu" if engine=="vieneu" else "Chatterbox")+"…")
        self.job.start(str(runtime),["-X","utf8",str(BASE/"editor/studio_tts.py")])
        self.job.write(json.dumps(dict(engine=engine,voice=language if engine=="chatterbox" else "",text=text,
            target=str(self.output),reference=str(reference),service=str(service),profilePreview=True)).encode())
        self.job.closeWriteChannel()
        self.sync()

    def playing(self):
        return self.sample.isPlaying() or self.player.isPlaying()

    def stop_playback(self):
        self.sample.stop()
        self.player.stop()

    def sample_status(self):
        if self.sample.status()==QSoundEffect.Status.Error:
            self.note.setText("Không phát được mẫu WAV. Kiểm tra tệp và thiết bị phát âm thanh.")

    def play(self,path):
        url=QUrl.fromLocalFile(str(path))
        if path==self.cache_file or (path.suffix.lower()==".wav" and Path(self.tmp.path()) in path.parents):
            if self.sample.source()!=url:self.sample.setSource(url)
            self.sample.play()
        else:
            self.player.setSource(url)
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
                with wave.open(str(self.output),"rb") as w:
                    if not w.getnframes():raise ValueError("Mẫu nghe thử không có âm thanh.")
                self.cache_key,self.cache_file=self.preview_key,self.output
                if self.isVisible():self.play(self.output)
                self.note.setText("Đã tạo giọng nghe thử.")
        except (ValueError,OSError,wave.Error,EOFError) as e:
            if self.pending:
                self.pending.unlink(missing_ok=True)
                if not any(self.pending.parent.iterdir()):self.pending.parent.rmdir()
            self.note.setText(str(e))
        self.pending=None
        self.sync()
