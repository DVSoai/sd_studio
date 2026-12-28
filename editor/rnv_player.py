"""Play virtual episodes using one global seek bar, without transcoding."""
import os
os.environ["QT_MEDIA_BACKEND"] = "ffmpeg"
if os.name=="nt":os.environ.setdefault("QT_FFMPEG_DECODING_HW_DEVICE_TYPES",",")

from PySide6.QtCore import Qt, QEvent, QUrl, QTimer
from PySide6.QtGui import QShortcut
from PySide6.QtWidgets import QComboBox
from PySide6.QtWidgets import QFrame,QGridLayout,QStyle,QApplication, QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QSlider
from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput
from PySide6.QtMultimediaWidgets import QVideoWidget
from rnv import source_at, verify


def clock(ms):
    return f"{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02}"


class Player(QWidget):
    def __init__(self, data):
        super().__init__()
        self.data = data
        self.total = round(data["duration"] * 1000)
        self.scale = max(1, (self.total + 1999999999) // 2000000000)
        self.index = -1
        self.pending = None
        self.running = True
        self.position = 0
        self.video = QVideoWidget()
        self.video.setStyleSheet("background:black")
        self.audio = QAudioOutput(self)
        self.player = QMediaPlayer(self)
        self.player.setAudioOutput(self.audio)
        self.player.setVideoOutput(self.video)
        self.freeze = None
        self.video.videoSink().videoFrameChanged.connect(self.frame_ready)
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(0, self.total // self.scale)
        self.slider.sliderReleased.connect(lambda: self.seek(self.slider.value() * self.scale))
        self.slider.actionTriggered.connect(self.step)
        self.label=QLabel(clock(0))
        self.caption=QLabel("Ghép ảo")
        self.caption.setTextFormat(Qt.PlainText)
        self.caption.setMinimumWidth(0)
        self.caption.setSizePolicy(self.caption.sizePolicy().Policy.Ignored,self.caption.sizePolicy().Policy.Preferred)
        self.slider.setAccessibleName("Thanh thời gian")
        self.episode=QLabel()
        self.hint=QLabel(f"Sẵn sàng {len(data['sources'])} tập · F: Toàn màn hình")
        self.hint.setMinimumWidth(0)
        stage=QGridLayout(self)
        stage.setContentsMargins(0,0,0,0)
        stage.addWidget(self.video,0,0)
        header=QFrame()
        head=QHBoxLayout(header)
        head.addWidget(self.caption,1)
        head.addWidget(self.episode)
        head.addWidget(QLabel(f"GHÉP ẢO · {len(data['sources'])} TẬP"))
        stage.addWidget(header,0,0,Qt.AlignTop)
        panel=QFrame()
        rows=QVBoxLayout(panel)
        seek=QHBoxLayout()
        rows.addLayout(seek)
        seek.addWidget(self.label)
        seek.addWidget(self.slider,1)
        seek.addWidget(QLabel(clock(self.total)))
        bar=QGridLayout()
        rows.addLayout(bar)
        bar.setColumnStretch(0,1)
        bar.setColumnStretch(2,1)
        bar.addWidget(self.hint,0,0)
        center=QHBoxLayout()
        bar.addLayout(center,0,1)
        right=QHBoxLayout()
        right.addStretch()
        bar.addLayout(right,0,2)
        stage.addWidget(panel,0,0,Qt.AlignBottom)
        self.controls=(header,panel)
        self.hide_timer=QTimer(self,interval=2600,singleShot=True)
        self.hide_timer.timeout.connect(self.hide_controls)
        self.setStyleSheet("""
            QWidget{background:#0c111b;color:#edf3ff}
            QFrame{background:rgba(14,20,35,235);border-radius:12px}
            QLabel{background:transparent;padding:5px}
            QPushButton,QComboBox{background:#1a2337;border:none;border-radius:10px;padding:7px}
            QPushButton:hover{background:#384469}
            QPushButton:disabled{color:#63728a}
            QPushButton#play{background:#5554eb;border-radius:20px}
            QSlider{background:transparent}
            QSlider::groove:horizontal{height:5px;background:#35405a;border-radius:2px}
            QSlider::sub-page:horizontal{background:#766dff}
            QSlider::handle:horizontal{background:white;width:13px;margin:-4px 0;border-radius:6px}
        """)
        def control(box,name,fn,icon=None,text=""):
            btn=QPushButton(text)
            if icon:btn.setIcon(self.style().standardIcon(icon))
            btn.setToolTip(name)
            btn.setAccessibleName(name)
            btn.clicked.connect(fn)
            box.addWidget(btn)
            return btn
        self.prev=control(center,"Tập trước ([)",lambda:self.jump(-1),QStyle.SP_MediaSkipBackward)
        control(center,"Lùi 10 giây (J)",lambda:self.relative(-10000),text="−10")
        self.toggle=control(center,"Tạm dừng",self.pause_resume,QStyle.SP_MediaPause)
        self.toggle.setObjectName("play")
        self.toggle.setFixedSize(40,40)
        control(center,"Tiến 10 giây (L)",lambda:self.relative(10000),text="+10")
        self.next=control(center,"Tập sau (])",lambda:self.jump(1),QStyle.SP_MediaSkipForward)
        self.rate=QComboBox()
        for r in (.5,.75,1,1.25,1.5,1.75,2):self.rate.addItem(f"{r:g}×",r)
        self.rate.setCurrentIndex(2)
        self.rate.currentIndexChanged.connect(lambda _:self.player.setPlaybackRate(self.rate.currentData()))
        self.rate.setAccessibleName("Tốc độ phát")
        right.addWidget(self.rate)
        self.mute=control(right,"Tắt / mở tiếng (M)",self.toggle_mute,QStyle.SP_MediaVolume)
        self.volume=QSlider(Qt.Horizontal)
        self.volume.setRange(0,100)
        self.volume.setValue(round(self.audio.volume()*100))
        self.volume.setAccessibleName("Âm lượng")
        self.volume.setFixedWidth(84)
        self.volume.valueChanged.connect(self.change_volume)
        right.addWidget(self.volume)
        control(right,"Toàn màn hình (F / F11)",self.full,text="⛶")
        for key,fn in (("Space",self.pause_resume),("K",self.pause_resume),("M",self.toggle_mute),
                       ("F",self.full),("F11",self.full),("Esc",lambda:self.showNormal() if self.isFullScreen() else None),
                       ("Home",lambda:self.seek(0)),("End",lambda:self.seek(self.total)),
                       ("PgUp",lambda:self.jump(-1)),("PgDown",lambda:self.jump(1)),
                       ("[",lambda:self.jump(-1)),("]",lambda:self.jump(1)),
                       ("Up",lambda:self.adjust(5)),("Down",lambda:self.adjust(-5))):
            QShortcut(key,self,activated=fn)
        for key,offset in (("J",-10000),("L",10000),("Left",-5000),("Right",5000)):
            QShortcut(key,self,activated=lambda n=offset:self.relative(n))
        for widget in [self.video,self.slider,self.volume,*self.findChildren(QPushButton)]:
            widget.setFocusPolicy(Qt.NoFocus)
            widget.setMouseTracking(True)
            widget.installEventFilter(self)
        self.reveal()
        self.staged=None
        self.bind_player()
        self.resize(1120,680)
        self.seek(0)

    def full(self):
        self.showNormal() if self.isFullScreen() else self.showFullScreen()
        self.reveal()

    def eventFilter(self,obj,event):
        if event.type()==QEvent.MouseMove:self.reveal()
        if obj is self.video:
            if event.type()==QEvent.Wheel:
                self.adjust(5 if event.angleDelta().y()>0 else -5)
                return True
            if event.type()==QEvent.MouseButtonDblClick:
                self.full()
                return True
        return super().eventFilter(obj,event)

    def hide_controls(self):
        if self.running and not self.slider.isSliderDown() and not self.rate.view().isVisible():
            for widget in self.controls:widget.hide()

    def reveal(self):
        for widget in self.controls:widget.show()
        self.hide_timer.start()

    def play_state(self,name):
        self.toggle.setAccessibleName(name)
        self.toggle.setToolTip(name)
        self.toggle.setIcon(self.style().standardIcon(QStyle.SP_MediaPause if self.running else QStyle.SP_MediaPlay))
        self.reveal()

    def jump(self,delta):
        import math
        target=self.index+delta
        if 0<=target<len(self.data["starts"]):
            self.seek(math.ceil(self.data["starts"][target]*1000))
            self.reveal()

    def relative(self,offset):
        self.seek(self.position+offset)
        self.reveal()

    def adjust(self,delta):
        self.volume.setValue(self.volume.value()+delta)

    def toggle_mute(self):
        muted=not (self.was_muted if self.freeze is not None else self.audio.isMuted())
        if self.freeze is not None:self.was_muted=muted
        else:self.audio.setMuted(muted)
        self.mute.setIcon(self.style().standardIcon(QStyle.SP_MediaVolumeMuted if muted else QStyle.SP_MediaVolume))
        self.reveal()

    def change_volume(self,value):
        self.audio.setVolume(value/100)
        if value and (self.was_muted if self.freeze is not None else self.audio.isMuted()):self.toggle_mute()
        self.volume.setToolTip(f"Âm lượng {value}%")
        self.reveal()

    def bind_player(self):
        self.player.mediaStatusChanged.connect(self.status)
        self.player.positionChanged.connect(self.tick)
        self.player.errorOccurred.connect(self.player_error)

    def player_error(self,_,message):
        if self.sender()==self.player:self.fail(message)

    def discard_next(self):
        if self.staged:
            self.staged.stop()
            self.staged.setSource(QUrl())
            self.staged.deleteLater()
            self.staged=None

    def preload(self):
        if self.staged or self.index+1>=len(self.data["sources"]):return
        try:path=verify(self.data["sources"][self.index+1])
        except (ValueError,OSError):return
        self.staged=QMediaPlayer(self)
        self.staged.setSource(QUrl.fromLocalFile(str(path)))

    def promote(self,url):
        other=self.staged
        if other is None:return False
        if other.source()!=url or other.mediaStatus()!=QMediaPlayer.LoadedMedia:
            self.discard_next()
            return False
        self.staged=None
        old=self.player
        old.mediaStatusChanged.disconnect(self.status)
        old.positionChanged.disconnect(self.tick)
        old.errorOccurred.disconnect(self.player_error)
        old.setAudioOutput(None)
        old.setVideoOutput(None)
        old.stop()
        old.setSource(QUrl())
        old.deleteLater()
        self.player=other
        other.setAudioOutput(self.audio)
        other.setVideoOutput(self.video)
        other.setPlaybackRate(self.rate.currentData())
        self.bind_player()
        return True

    def fail(self, message):
        self.unfreeze()
        self.running = False
        self.pending = None
        self.index = -1
        self.player.stop()
        self.play_state("Thử lại")
        self.hint.setText(message)

    def step(self, action):
        if not self.slider.isSliderDown() and action != QSlider.SliderAction.SliderMove.value:
            self.seek(self.slider.sliderPosition() * self.scale)

    def pause_resume(self):
        self.unfreeze()
        self.running = not self.running
        self.play_state("Tạm dừng" if self.running else "Phát")
        if not self.running:
            self.player.pause()
        elif self.position >= self.total or self.index < 0:
            self.seek(0)
        elif self.pending is None:
            self.player.play()

    def seek(self, ms):
        self.unfreeze()
        ms = max(0, min(self.total - 1, ms))
        index, local = source_at(self.data, ms / 1000)
        if index != self.index:
            try:
                path = verify(self.data["sources"][index])
            except (OSError, ValueError) as e:
                self.fail(str(e))
                return
            self.pending = None
            self.player.stop()
            self.pending = round(local * 1000)
            self.index = index
            url = QUrl.fromLocalFile(str(path))
            if self.promote(url):
                self.apply_seek()
                return
            if self.player.source() != url:
                self.player.setSource(url)
                return
        self.pending = round(local * 1000)
        if self.player.mediaStatus() != QMediaPlayer.LoadingMedia:
            self.apply_seek()

    def apply_seek(self):
        target, self.pending = self.pending, None
        if not self.running:
            self.was_muted = self.audio.isMuted()
            self.freeze = target
            self.audio.setMuted(True)
        if not self.running and self.player.playbackState() == QMediaPlayer.PausedState:
            self.player.setPosition(target)
            self.unfreeze()
            self.tick(target)
            return
        self.player.play()
        self.player.setPosition(target)
        self.tick(target)

    def frame_ready(self, frame):
        if self.freeze is not None and frame.isValid() and (frame.startTime() < 0 or frame.startTime() // 1000 >= self.freeze - 60):
            QTimer.singleShot(0, self.freeze_now)

    def freeze_now(self):
        if self.freeze is not None and not self.running:
            target = self.freeze
            self.player.pause()
            self.unfreeze()
            self.player.setPosition(target)
            self.tick(target)

    def unfreeze(self):
        if self.freeze is not None:
            self.freeze = None
            self.audio.setMuted(self.was_muted)

    def loaded(self):
        if self.pending is not None and self.player.mediaStatus() == QMediaPlayer.LoadedMedia:
            self.apply_seek()

    def status(self, state):
        if state == QMediaPlayer.LoadedMedia and self.pending is not None:
            QTimer.singleShot(0, self.loaded)
        elif state == QMediaPlayer.EndOfMedia and self.freeze is not None:
            self.freeze_now()
        elif state == QMediaPlayer.EndOfMedia and self.running and self.pending is None:
            if self.index + 1 < len(self.data["sources"]):
                import math
                self.seek(math.ceil(self.data["starts"][self.index+1] * 1000))
            else:
                self.position = self.total
                self.running = False
                self.play_state("Phát lại")

    def tick(self, ms):
        if self.index < 0 or self.pending is not None:
            return
        self.position = min(self.total, round(self.data["starts"][self.index] * 1000) + ms)
        if self.running and self.index+1<len(self.data["starts"]) and self.data["starts"][self.index+1]*1000-self.position<=5000:
            self.preload()
        if not self.slider.isSliderDown():
            self.slider.setValue(self.position // self.scale)
        self.label.setText(clock(self.position))
        self.episode.setText(f"Tập {self.index+1} / {len(self.data['sources'])}")
        self.prev.setEnabled(self.index>0)
        self.next.setEnabled(self.index+1<len(self.data["sources"]))

    def closeEvent(self, event):
        self.running = False
        self.discard_next()
        self.pending=None
        self.player.stop()
        self.player.setSource(QUrl())
        super().closeEvent(event)


def show(path, data):
    app = QApplication([])
    window = Player(data)
    window.caption.setText(path.stem)
    window.setWindowTitle(path.stem + " · Trình phát SD Studio")
    window.show()
    app.exec()
