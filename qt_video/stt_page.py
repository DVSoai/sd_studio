"""Speech recognition and per-job translation settings."""
from pathlib import Path
from PySide6.QtCore import Qt, QUrl, QPointF
from PySide6.QtGui import QPainter, QColor, QPolygonF
from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput
from PySide6.QtWidgets import (QApplication, QButtonGroup, QFileDialog,
    QLineEdit, QMessageBox, QPlainTextEdit, QScrollArea, QSlider, QWidget, QComboBox, QSizePolicy)
from tts_page import SpeechWorkbench, STYLE, label, layout, panel, row

FILTER = "Âm thanh và video (*.wav *.mp3 *.m4a *.aac *.flac *.ogg *.mp4 *.mov *.mkv *.webm *.avi *.wma *.opus *.rnv);;Tất cả tệp (*)"
SKIN = """
QComboBox, QLineEdit, QPlainTextEdit {border-color:#29364b}
QComboBox::drop-down {width:17px;background:#0b111b;border:none}
QComboBox::down-arrow {image:none;width:0;height:0}
QFrame#tabs {background:#161b25;border:1px solid #343d50;border-radius:9px}
QPushButton#choice {background:transparent;border:none;padding:0 3px;color:#c6cfe0}
QPushButton#choice:checked:enabled {background:#2d3c56;color:#f3f4fc}
QPushButton#choice:hover {background:#252d3c}
QPushButton#choice:disabled {color:#687386}
QPushButton#format {background:#191e2a;border:1px solid #30394b;border-radius:10px;
 text-align:left;padding:0 14px;font-size:13px;font-weight:600}
QPushButton#format:checked {background:#241e39;border-color:#a78bfa}
QSlider::sub-page:horizontal {background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #6568ed,stop:1 #39bcf4)}
QSlider::groove:horizontal {height:4px}
QSlider::handle:horizontal {background:#f1f5ff;border:2px solid #868af3;width:12px;margin:-5px 0}
"""


class LanguageChoice(QComboBox):
    def __init__(self,box):
        super().__init__()
        self.setFixedHeight(38)
        self.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed)
        box.addWidget(self)

    def paintEvent(self,event):
        super().paintEvent(event)
        x,y=self.width()-9,self.height()/2
        with QPainter(self) as painter:
            painter.setRenderHint(QPainter.Antialiasing)
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor("#9da6b2" if self.isEnabled() else "#4b5263"))
            painter.drawPolygon(QPolygonF([QPointF(x-4,y-2),QPointF(x+4,y-2),QPointF(x,y+2)]))


def clock(ms):
    sec=ms//1000
    return f"{sec//3600:02}:{sec//60%60:02}:{sec%60:02}"


class RecognitionPage(SpeechWorkbench):
    kind="STT"
    channel="recognize"

    def __init__(self,host,send,queue_type):
        super().__init__()
        self.host,self.send=host,send
        self.setObjectName("speech")
        self.setAttribute(Qt.WA_StyledBackground)
        self.setStyleSheet(STYLE+SKIN)
        self.data={}
        self.jobs={}
        self.queue_box=self.export_box=None
        self.busy=self.direct=False
        self.mode="online"
        self.provider_ids={}
        self.model="small"
        self.source=""
        self.folder=Path.home()
        body=self.build_header(queue_type,"Nhận dạng giọng nói","Chuyển video và âm thanh thành văn bản hoặc phụ đề.")
        left=panel(body,pad=0,stretch=2)
        scroll=QScrollArea()
        scroll.setWidgetResizable(True)
        content=QWidget()
        content.setObjectName("sttControls")
        scroll.setStyleSheet("QScrollArea,#sttControls{background:#151d2b;border:0;border-radius:14px}")
        scroll.setWidget(content)
        left.addWidget(scroll)
        opts=layout(content,pad=18,gap=12)
        src=self.group(opts,"Tệp nguồn")
        line=row(src)
        self.path=QLineEdit()
        self.path.setPlaceholderText("Chọn video hoặc âm thanh…")
        self.path.setReadOnly(True)
        self.path.setFixedHeight(38)
        line.addWidget(self.path,1)
        self.pick=self.button(line,"Chọn tệp",self.choose,"open",101)
        self.pick.setToolTip("Chọn tệp trên máy · Nhấp chuột phải để chọn từ Kho")
        self.pick.setContextMenuPolicy(Qt.CustomContextMenu)
        self.pick.customContextMenuRequested.connect(lambda _:self.choose_library())
        transport=row(opts,12)
        self.play=self.button(transport,"Phát âm thanh",self.toggle,"play",130)
        self.mute=self.button(transport,"Tắt tiếng",self.mute_audio,width=75,height=32)
        transport.addStretch()
        timing=row(opts,12)
        self.seek=QSlider(Qt.Horizontal)
        self.seek.setRange(0,0)
        self.seek.setAccessibleName("Vị trí nghe")
        timing.addWidget(self.seek,1)
        self.time=label(timing,"00:00:00 / 00:00:00",muted=True)
        self.player=QMediaPlayer(self)
        self.audio=QAudioOutput(self)
        self.player.setAudioOutput(self.audio)
        self.player.positionChanged.connect(self.position)
        self.player.durationChanged.connect(self.duration)
        self.player.playbackStateChanged.connect(self.play_state)
        self.player.errorOccurred.connect(lambda *_:self.status.setText(self.player.errorString()))
        self.seek.sliderMoved.connect(self.player.setPosition)
        self.models=self.tabs(opts,"Model nhận dạng · chạy trên máy",
                              [(m,"Whisper "+m.title()) for m in ("small","base","medium")],self.set_model)
        self.model_info=label(opts,"",muted=True,wrap=True)
        languages=row(opts,14)
        self.language=LanguageChoice(self.group(languages,"Ngôn ngữ gốc"))
        self.target=LanguageChoice(self.group(languages,"Ngôn ngữ dịch"))
        self.modes=self.tabs(opts,"Dịch văn bản sau khi nhận dạng",
                             [("online","Trực tuyến"),("local","Cục bộ")],self.set_mode)
        self.provider=LanguageChoice(self.group(opts,"Nguồn dịch"))
        self.provider.setAccessibleName("Nguồn dịch riêng của STT")
        self.badge.setAccessibleName("Mở hàng đợi STT")
        self.provider.activated.connect(self.remember)
        self.target.currentIndexChanged.connect(self.update_hint)
        self.hint=label(opts,"",muted=True,wrap=True)
        opts.addStretch()
        right=panel(body,pad=(18,16,18,16),gap=12,stretch=3)
        title=row(right)
        heading=label(title,"VĂN BẢN NHẬN DẠNG",10,True,True)
        heading.setStyleSheet("color:#798ba7;font-weight:700;letter-spacing:1px;font-size:10px")
        title.addStretch()
        self.status=label(title,"Chưa có kết quả",muted=True,wrap=True)
        self.status.setMaximumWidth(228)
        self.status.setMinimumWidth(64)
        self.status.setFixedWidth(64)
        self.status.setMaximumHeight(100)
        self.result=QPlainTextEdit()
        self.result.setAccessibleName("Văn bản nhận dạng")
        self.result.setPlaceholderText("Bản chép lời sẽ xuất hiện ở đây. Bạn có thể chỉnh sửa trước khi lưu.")
        self.result.setReadOnly(True)
        right.addWidget(self.result,1)
        actions=row(right,12)
        self.start=self.button(actions,"Nhận dạng và lưu tệp",self.start_clicked,"play",178,38,True)
        self.add=self.button(actions,"Thêm hàng đợi",lambda:self.export(True),"add",132)
        self.copy=self.button(actions,"Sao chép",lambda:QApplication.clipboard().setText(self.result.toPlainText()),width=78,height=32)
        actions.addStretch()
        self.result.textChanged.connect(self.enable)
        self.path.setContextMenuPolicy(Qt.CustomContextMenu)
        self.path.customContextMenuRequested.connect(self.source_menu)
        self.path.setToolTip("Nhấp chuột phải để chọn từ Kho hoặc xuất mốc Silero TSV")
        self.setAcceptDrops(True)
        self.enable()
        self.request("init")

    def group(self,parent,title):
        box=layout(None,gap=6)
        parent.addLayout(box)
        label(box,title,12,True)
        return box

    def tabs(self,parent,title,items,callback):
        group=self.group(parent,title)
        bar=panel(group,True,0,0,name="tabs")
        buttons={}
        for i,(key,name) in enumerate(items):
            b=self.button(bar,name,lambda _,k=key:callback(k),height=32)
            b.setObjectName("choice")
            b.setCheckable(True)
            bar.setStretch(i,1)
            buttons[key]=b
        return buttons

    def enable(self):
        ready=bool(self.data and self.source)
        self.start.setEnabled(self.direct or (ready and not self.busy))
        self.start.setText("Dừng nhận dạng" if self.direct else "Nhận dạng và lưu tệp")
        self.start.setIcon(self.host.icon("stop" if self.direct else "play"))
        self.add.setEnabled(ready and not self.direct and self.jobs.get("count",0)<5)
        self.copy.setEnabled(bool(self.result.toPlainText()))
        self.pick.setEnabled(not self.direct)

        self.play.setEnabled(bool(self.source))
        self.mute.setEnabled(bool(self.source))

    def set_model(self,key):
        self.model=key
        for name,b in self.models.items():b.setChecked(name==key)

    def remember(self):
        self.provider_ids[self.mode]=self.provider.currentData()

    def set_mode(self,mode):
        self.mode=mode
        self.provider.clear()
        for key,name in self.data[mode]:self.provider.addItem(name,key)
        self.provider.setCurrentIndex(max(0,self.provider.findData(self.provider_ids.get(mode,""))))
        for key,b in self.modes.items():b.setChecked(key==mode)
        self.update_hint()

    def update_hint(self):
        translate=bool(self.target.currentData())
        for w in [self.provider,*self.modes.values()]:w.setEnabled(translate)
        info="Chỉ nhận dạng bằng Whisper trên máy, giữ nguyên ngôn ngữ gốc."
        if translate:
            info=("Whisper nhận dạng trên máy; văn bản sau đó được gửi đến nguồn dịch trực tuyến đã chọn."
                  if self.mode=="online" else "Nhận dạng và dịch văn bản bằng nguồn cục bộ đã chọn.")
        self.hint.setText(info+"\nLựa chọn chỉ dùng trong tab STT của phiên này, không lưu vào Thiết lập chung. Mỗi mục hàng đợi giữ riêng lựa chọn lúc thêm.")

    def source_menu(self,pos):
        menu=self.path.createStandardContextMenu()
        menu.addSeparator()
        library=menu.addAction(self.host.icon("open"),"Từ Kho")
        library.setEnabled(not self.direct)
        vad=menu.addAction("Xuất mốc Silero TSV")
        vad.setEnabled(bool(self.source) and not self.busy)
        chosen=menu.exec(self.path.mapToGlobal(pos))
        if chosen==library:self.choose_library()
        elif chosen==vad:
            path,_=QFileDialog.getSaveFileName(self,"Mốc Silero",str(self.folder/(Path(self.source).stem+"-vad.tsv")),"Mốc giọng nói (*.tsv)")
            if path:self.request("vad",source=self.source,output=path)
        menu.deleteLater()

    def choose_library(self):
        import sys
        from video_library import pick_media
        from PySide6.QtWidgets import QMessageBox
        if self.direct:return
        release=Path(sys.executable).parent if getattr(sys,"frozen",False) else Path(__file__).resolve().parents[1]/"bin/Release"
        paths=pick_media(self,release,(0,1),single=True)
        if not paths:return
        if len(paths)!=1:
            return QMessageBox.information(self,"Nhận dạng","Chọn một video, tệp ghép ảo hoặc âm thanh.")
        self.load(paths[0])

    def choose(self):
        path,_=QFileDialog.getOpenFileName(self,"Chọn tệp",self.source,FILTER)
        if path:self.load(path)

    def dragEnterEvent(self,event):
        if not self.direct and event.mimeData().hasUrls() and event.mimeData().urls()[0].isLocalFile():
            event.acceptProposedAction()

    def dropEvent(self,event):
        if not self.direct and event.mimeData().hasUrls():
            self.load(event.mimeData().urls()[0].toLocalFile())

    def load(self,path):
        if not Path(path).is_file():return
        self.source=path
        self.path.setText(path)
        self.path.setToolTip(path+"\nNhấp chuột phải để chọn từ Kho hoặc xuất mốc Silero TSV")
        self.path.setCursorPosition(0)
        self.result.clear()
        self.status.setText("Sẵn sàng nhận dạng.")
        virtual=path.lower().endswith(".rnv")
        self.player.setSource(QUrl() if virtual else QUrl.fromLocalFile(path))
        self.seek.setEnabled(not virtual)
        self.play.setText("Phát ghép ảo" if virtual else "Phát âm thanh")
        if virtual:self.status.setText("Ghép ảo · Nhận dạng theo thời gian toàn bộ các tập.")
        self.enable()

    def toggle(self):
        if self.source.lower().endswith(".rnv"):
            from rnv_player import play_video
            play_video(self,Path(self.source))
            return
        if self.player.isPlaying():self.player.pause()
        else:self.player.play()

    def mute_audio(self):
        self.audio.setMuted(not self.audio.isMuted())
        self.mute.setText("Bật tiếng" if self.audio.isMuted() else "Tắt tiếng")

    def duration(self,ms):
        self.seek.setRange(0,min(ms,2147483647))
        self.position(self.player.position())

    def position(self,ms):
        if not self.seek.isSliderDown():self.seek.setValue(ms)
        self.time.setText(clock(ms)+" / "+clock(self.player.duration()))

    def play_state(self,state):
        self.play.setText("Tạm dừng" if state==QMediaPlayer.PlayingState else "Phát âm thanh")

    def hideEvent(self,event):
        self.player.pause()
        super().hideEvent(event)

    def start_clicked(self):
        if self.direct:self.request("stop")
        else:self.export(False)

    def export(self,queued):
        if not Path(self.source).is_file():
            QMessageBox.information(self,"Chưa chọn tệp","Hãy chọn video hoặc âm thanh cần nhận dạng.")
            return
        d,box=self.dialog("Thiết lập tệp xuất bản chép lời",720,413,(26,21,26,22),15)
        self.export_box=d
        d.setMinimumWidth(680)
        d.setStyleSheet(self.styleSheet()+"QDialog{background:#11141d} QLineEdit{background:#191e2a;border:1px solid #343d50}")
        label(box,"SD STUDIO  /  XUẤT BẢN CHÉP LỜI").setStyleSheet("font-size:10px;letter-spacing:1px;color:#a78bfa;font-weight:bold")
        label(box,"Thiết lập tệp xuất",21,True)
        label(box,"Chọn định dạng và nơi lưu trước khi bắt đầu nhận dạng.",muted=True)
        label(box,"ĐỊNH DẠNG TỆP",11,True)
        line=row(box,12)
        group=QButtonGroup(d)
        self.formats={}
        for ext,name in [("txt","Văn bản có mốc thời gian"),("srt","Phụ đề theo từng đoạn")]:
            b=self.button(line,ext.upper()+"     "+name,lambda _,x=ext:self.change_format(x),height=58)
            b.setObjectName("format")
            b.setCheckable(True)
            group.addButton(b)
            self.formats[ext]=b
        label(box,"NƠI LƯU VÀ TÊN TỆP",11,True)
        location=row(box,15)
        self.output=QLineEdit()
        self.output.setFixedHeight(44)
        self.output.textChanged.connect(self.sync_extension)
        location.addWidget(self.output,1)
        self.button(location,"Duyệt tệp...",self.browse,"open",113,44)
        self.formats["srt"].setChecked(True)
        self.change_format("srt")
        self.notice=label(box,"Mặc định lưu trong AppData · có thể đổi thư mục bất kỳ.",muted=True,wrap=True)
        buttons=row(box,10)
        buttons.addStretch()
        self.button(buttons,"Hủy",d.reject,width=60,height=42)
        self.submit_button=self.button(buttons,"Thêm hàng đợi" if queued else "Bắt đầu nhận dạng",
                                       lambda:self.submit(queued),"add" if queued else "play",143 if queued else 166,42,True)
        self.submit_button.setStyleSheet("QPushButton#primary:enabled{background:#8b5cf6;border:0}")
        d.finished.connect(lambda:setattr(self,"export_box",None))
        d.open()

    def sync_extension(self,text):
        suffix=Path(text.strip()).suffix.lower()[1:]
        if suffix in self.formats:
            self.extension=suffix
            self.formats[suffix].setChecked(True)

    def change_format(self,ext):
        self.extension=ext
        path=self.output.text().strip()
        if path and Path(path).name:
            output=Path(path).with_suffix("."+ext)
        else:
            output=self.folder/(Path(self.source).stem+"."+ext)
        self.output.setText(str(output))
        self.output.setCursorPosition(0)
        self.output.setToolTip(str(output))

    def browse(self):
        path,_=QFileDialog.getSaveFileName(self.export_box,"Lưu bản chép lời",self.output.text(),
                                            "Phụ đề (*.srt);;Văn bản (*.txt)" if self.extension=="srt" else "Văn bản (*.txt);;Phụ đề (*.srt)")
        if path:
            self.output.setText(path)
            ext=Path(path).suffix.lower()[1:]
            self.formats.get(ext,self.formats[self.extension]).click()

    def submit(self,queued):
        path=Path(self.output.text().strip())
        if path.is_absolute() and path.parent.is_dir():self.folder=path.parent
        self.submit_button.setEnabled(False)
        self.request("add" if queued else "direct",source=self.source,output=self.output.text().strip(),
                     extension=self.extension,model=self.model,language=self.language.currentData(),
                     target=self.target.currentData(),mode=self.mode,provider=self.provider.currentData())

    def receive(self,d):
        if "languages" in d:
            self.data=d
            self.folder=Path(d["folder"])
            target=self.target.currentData()
            for widget in (self.language,self.target):widget.clear()
            for code,name in d["languages"]:
                self.language.addItem(name,code)
                self.target.addItem(name if code else "Giữ nguyên ngôn ngữ nhận dạng",code)
            self.language.setCurrentIndex(max(0,self.language.findData(d["language"])))
            self.target.setCurrentIndex(max(0,self.target.findData(target)))
            self.set_mode(d["mode"])
            self.set_model(d["model"])
        if "models" in d:
            missing=[]
            available=[]
            for name,button in self.models.items():
                ready=d["models"].get(name,False)
                button.setEnabled(ready)
                if ready:available.append(name)
                else:missing.append(button.text())
            if available and self.model not in available:self.set_model(available[0])
            self.model_info.setText("Chưa cài: "+", ".join(missing)+". Model chưa cài bị khóa. Bạn có thể cài thêm trong Tài nguyên." if missing else "Các model Whisper đã cài và sẵn sàng sử dụng.")
        if "jobs" in d:
            self.jobs=d
            self.busy=d["busy"]
            self.badge.set_count(d["count"])
            self.update_queue()
        if d.get("error"):
            self.status.setFixedWidth(228)
            if self.export_box:
                self.submit_button.setEnabled(True)
                self.notice.setText(d["error"])
            else:self.status.setText(d["error"])
            if d.get("missing") and QMessageBox.question(self.export_box or self,"Tài nguyên",d["error"]+" Mở Trung tâm tài nguyên?")==QMessageBox.Yes:
                if self.export_box:self.export_box.reject()
                self.send("settings-resources")
        if d.get("started") or d.get("queued"):
            if self.export_box:self.export_box.accept()
            if d.get("queued"):self.open_queue()
            else:
                self.direct=True
                if not self.source.lower().endswith('.rnv'):
                    self.player.setPosition(0)
                    self.player.play()
        if d.get("started") or d.get("prepare"):
            self.result.clear()
            self.result.setReadOnly(True)
        if "partial" in d:self.result.appendPlainText(d["partial"])
        if "text" in d:
            self.result.setPlainText(d["text"])
            self.result.setReadOnly(False)
        if d.get("finished"):
            if self.direct:self.player.pause()
            self.direct=False
        if "message" in d:
            self.status.setFixedWidth(228)
            self.status.setText(d["message"])
            self.status.setToolTip(d["message"])
        if d.get("saved") and not d.get("queuedResult"):
            info=QMessageBox(QMessageBox.Information,"Đã lưu kết quả nhận dạng",d["message"],QMessageBox.Ok,self)
            info.setAttribute(Qt.WA_DeleteOnClose)
            info.open()
        self.enable()
