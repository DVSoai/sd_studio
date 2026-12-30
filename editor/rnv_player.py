"""Local Qt player shared by the library, media picker and Fast Edit."""
import os
import subprocess
from pathlib import Path
from threading import Event
os.environ.setdefault("QT_MEDIA_BACKEND", "ffmpeg")
if os.name == "nt":
    os.environ.setdefault("QT_FFMPEG_DECODING_HW_DEVICE_TYPES", ",")

from PySide6.QtCore import (Qt, QEvent, QUrl, QTimer, QObject, Signal, QSize,
                            QRunnable, QThreadPool)
from PySide6.QtGui import QShortcut
from PySide6.QtWidgets import (QDialog, QFrame, QApplication, QVBoxLayout, QHBoxLayout,
                               QGridLayout, QPushButton, QLabel, QComboBox, QSizePolicy, QSlider)
from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput
import rnv
from player_cache import PlaybackCache
from player_controls import SeekBar, Stage, STYLE, clock, icon


class Signals(QObject):
    loaded = Signal(object, str)
    progress = Signal(int, int)


class Prepare(QRunnable):
    """Read the local index off the GUI thread, including source integrity checks."""
    def __init__(self,path,stopped):
        super().__init__()
        self.path = path
        self.stopped = stopped
        self.signals = Signals()

    def run(self):
        def progress(done,total):
            if self.stopped.is_set():
                raise InterruptedError()
            if done==total or done%32==0:
                self.signals.progress.emit(done,total)
        try:
            if self.path.suffix.lower()==".rnv":
                data = rnv.load(self.path,progress=progress)
            else:
                row = rnv.inspect(self.path)
                row["start"] = 0.
                data = dict(sources=[row],duration=row["duration"],starts=[0.])
            if not self.stopped.is_set():
                self.signals.loaded.emit(data,"")
        except (OSError,ValueError,RuntimeError,TypeError,KeyError,OverflowError,subprocess.SubprocessError) as exc:
            if not self.stopped.is_set():
                self.signals.loaded.emit(None,str(exc))


class PrepareSources(QRunnable):
    def __init__(self,cache,rows,warm=False):
        super().__init__()
        self.cache = cache
        self.rows = rows
        self.warm = warm
        self.signals = Signals()

    def run(self):
        errors = 0
        for i,row in enumerate(self.rows,1):
            if self.cache.stopped.is_set():
                return
            try:
                source = self.cache.prepare(row)
                message = ""
            except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as exc:
                source,message = None,str(exc)
                errors+=1
            if self.cache.stopped.is_set():
                return
            if self.warm:
                self.signals.progress.emit(i,errors)
            else:
                self.signals.loaded.emit(source,message)


class Channel(QObject):
    """Own a decoder, video surface and audio route throughout an episode."""
    def __init__(self,owner):
        super().__init__(owner)
        self.owner = owner
        self.item = owner.stage.add_video()
        self.audio = QAudioOutput(self)
        self.audio.setMuted(True)
        self.audio.setVolume(0.)
        self.index = -1
        self.ready = False
        self.pending = None
        self.error = ""
        self.player = None

    def release(self):
        self.index = -1
        self.ready = False
        self.pending = None
        self.error = ""
        self.request = None
        self.audio.setMuted(True)
        self.item.setVisible(False)
        old, self.player = self.player, None
        if old:
            old.stop()
            old.setVideoOutput(None)
            old.setAudioOutput(None)
            old.setSource(QUrl())
            old.deleteLater()

    def load(self,index,offset):
        self.release()
        self.index = index
        self.pending = offset
        # Bind signals to this source only. Queued EOF/errors from the old
        # decoder must never advance a second time after a jump.
        p = self.player = QMediaPlayer(self)
        p.setAudioOutput(self.audio)
        p.setVideoOutput(self.item)
        p.setPlaybackRate(self.owner.rate.currentData())
        p.mediaStatusChanged.connect(self.status)
        p.positionChanged.connect(self.tick)
        p.errorOccurred.connect(self.failed)
        job = PrepareSources(self.owner.cache,[self.owner.data["sources"][index]])
        self.request = job.signals
        self.request.loaded.connect(self.prepared,Qt.QueuedConnection)
        QThreadPool.globalInstance().start(job,1)

    def prepared(self,path,error):
        if self.owner.closed or self.request is None or self.sender() is not self.request:
            return
        if error or not path:
            self.fail(error or "Không chuẩn bị được tập.")
        else:
            self.player.setSource(QUrl.fromLocalFile(str(path)))

    def failed(self,code,message):
        if self.sender() is self.player:
            self.fail(message or "Không giải mã được video.")

    def fail(self,message):
        self.error = message
        self.ready = False
        if self is self.owner.active:
            self.owner.fail(message)

    def status(self,status):
        if self.sender() is not self.player or self.owner.closed:
            return
        if status in (QMediaPlayer.LoadedMedia,QMediaPlayer.BufferedMedia):
            self.ready = True
            if self.pending is not None:
                self.apply()
        elif status==QMediaPlayer.EndOfMedia and self is self.owner.active:
            QTimer.singleShot(0,self,self.advance)

    def advance(self):
        d = self.owner
        if (d.closed or not d.running or d.active is not self or not self.player
                or self.pending is not None or self.player.mediaStatus()!=QMediaPlayer.EndOfMedia):
            return
        if self.index+1 < len(d.starts):
            d.seek(d.starts[self.index+1])
        else:
            d.running = False
            d.update_time(d.total)
            d.sync()
            d.reveal()

    def apply(self):
        if not self.ready or self.pending is None:
            return
        ms, self.pending = self.pending, None
        # Position before opening the audio gate, even on a paused seek.
        self.audio.setMuted(True)
        # Seeking to zero on a prepared decoder flushes its first buffered frame.
        if ms or self.player.position() or self.player.mediaStatus()==QMediaPlayer.EndOfMedia:
            self.player.setPosition(ms)
        if self is self.owner.active and self.owner.running:
            self.player.play()
        else:
            self.player.pause()
        self.owner.apply_audio()

    def tick(self,ms):
        d = self.owner
        if (self.sender() is self.player and self is d.active and not d.closed and
                self.pending is None and not d.seeking and not d.slider.isSliderDown()):
            d.update_time(min(d.starts[self.index]+ms,d.starts[self.index+1]
                              if self.index+1<len(d.starts) else d.total))


class Player(QDialog):
    def __init__(self,data=None,parent=None,*,path=None):
        super().__init__(parent,Qt.Window | Qt.WindowTitleHint | Qt.WindowSystemMenuHint |
                         Qt.WindowMinMaxButtonsHint | Qt.WindowCloseButtonHint)
        self.setObjectName("libraryPlayer")
        self.setStyleSheet(STYLE)
        self.resize(1120,680)
        self.setMinimumSize(680,420)
        self.setMouseTracking(True)
        self.was_maximized = False
        self.running = True
        self.closed = self.seeking = self.muted = False
        self.stopped = Event()
        self.cache = PlaybackCache(self.stopped)
        self.prepared_count = self.errors = 0
        self.index = -1
        self.position = self.total = 0
        self.starts = []
        self.channels = []
        self.active = None
        self.data = None
        self.path = Path(path).absolute() if path else None
        title = self.path.stem if path else "Ghép ảo"
        self.setWindowTitle(title+" · Trình phát SD Studio")
        self.stage = Stage()
        area = QVBoxLayout(self)
        area.setContentsMargins(0,0,0,0)
        area.addWidget(self.stage)
        self.stage.toggle.connect(self.pause_resume)
        self.stage.activity.connect(self.reveal)
        self.stage.fullscreen.connect(self.full)
        self.stage.volume.connect(self.adjust)
        self.hide_timer = QTimer(self,interval=2000,singleShot=True)
        self.hide_timer.timeout.connect(self.hide_controls)
        self.osd_timer = QTimer(self,interval=900,singleShot=True)
        self.scrub_timer = QTimer(self,interval=35,singleShot=True)
        self.scrub_timer.timeout.connect(self.scrub)
        self.build_controls(title)
        self.shortcuts()
        self.panel.setEnabled(False)
        if data:
            self.initialized(data,"")
        else:
            self.prepare()

    @property
    def player(self):
        return self.active.player if self.active else None

    @property
    def staged(self):
        return next((c.player for c in self.channels if c is not self.active and c.index>=0),None)

    @property
    def audio(self):
        return self.active.audio

    @property
    def pending(self):
        return self.active.pending if self.active else None

    def build_controls(self,title):
        def text(name,value="",parent=None):
            label = QLabel(value,parent or self.panel,objectName=name)
            label.setTextFormat(Qt.PlainText)
            return label

        def button(layout,shape,tip,callback,style="control"):
            b = QPushButton(objectName=style)
            b.setFocusPolicy(Qt.NoFocus)
            b.setAutoDefault(False)
            size = {"primary":42,"exit":32}.get(style,34)
            b.setFixedSize(size,size)
            n = 21 if style=="primary" else 19
            b.setIconSize(QSize(n,n))
            b.setIcon(icon(shape))
            b.setAccessibleName(tip)
            b.setToolTip(tip)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(callback)
            layout.addWidget(b)
            return b

        self.header = QFrame(self,objectName="header")
        head = QHBoxLayout(self.header)
        head.setContentsMargins(18,12,18,16)
        head.setSpacing(10)
        self.caption = text("title",title,self.header)
        self.caption.setToolTip(title)
        self.caption.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        self.episode = text("chapter",parent=self.header)
        self.badge = text("badge",parent=self.header)
        head.addWidget(self.caption,1)
        head.addWidget(self.episode)
        head.addWidget(self.badge)
        self.exit_full = button(head,"close","Thoát toàn màn hình (Esc)",self.full,"exit")
        self.exit_full.hide()
        self.episode.hide()
        self.badge.hide()
        self.osd = text("osd",parent=self)
        self.osd.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.osd.hide()
        self.osd_timer.timeout.connect(self.osd.hide)
        self.panel = QFrame(self,objectName="panel")
        outer = QVBoxLayout(self.panel)
        outer.setContentsMargins(16,10,16,14)
        outer.setSpacing(8)
        line = QHBoxLayout()
        line.setSpacing(10)
        self.label = text("time",clock(0))
        self.end_label = text("time",clock(0))
        self.end_label.setAlignment(Qt.AlignRight|Qt.AlignVCenter)
        self.label.setFixedWidth(58)
        self.end_label.setFixedWidth(58)
        self.slider = SeekBar()
        self.slider.setFixedHeight(24)
        self.slider.sliderPressed.connect(self.start_scrub)
        self.slider.sliderMoved.connect(self.move_scrub)
        self.slider.sliderReleased.connect(self.end_scrub)
        self.slider.actionTriggered.connect(self.step)
        line.addWidget(self.label)
        line.addWidget(self.slider,1)
        line.addWidget(self.end_label)
        outer.addLayout(line)
        row = QGridLayout()
        outer.addLayout(row)
        self.hint = text("hint","Đang chuẩn bị…")
        self.hint.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        row.addWidget(self.hint,0,0)
        row.setColumnStretch(0,1)
        row.setColumnStretch(2,1)
        mid = QHBoxLayout()
        mid.setSpacing(6)
        row.addLayout(mid,0,1)
        self.prev = button(mid,"previous","Tập trước ([)",lambda:self.jump(-1))
        button(mid,"back","Lùi 10 giây (J)",lambda:self.relative(-10000))
        self.toggle = button(mid,"pause","Phát / Tạm dừng (Space)",self.pause_resume,"primary")
        button(mid,"forward","Tiến 10 giây (L)",lambda:self.relative(10000))
        self.next = button(mid,"next","Tập sau (])",lambda:self.jump(1))
        right = QHBoxLayout()
        right.setSpacing(6)
        row.addLayout(right,0,2)
        right.addStretch()
        self.rate = QComboBox(objectName="rate")
        self.rate.setFixedSize(64,32)
        self.rate.setAccessibleName("Tốc độ phát")
        self.rate.setToolTip("Tốc độ phát")
        for r in (.5,.75,1.,1.25,1.5,1.75,2.):
            self.rate.addItem(f"{r:g}×",r)
        self.rate.setCurrentIndex(2)
        self.rate.currentIndexChanged.connect(self.set_rate)
        right.addWidget(self.rate)
        self.mute = button(right,"volume","Tắt / mở tiếng (M)",self.toggle_mute)
        self.volume = QSlider(Qt.Horizontal,objectName="volume")
        self.volume.setFixedWidth(84)
        self.volume.setRange(0,100)
        self.volume.setValue(100)
        self.volume.setAccessibleName("Âm lượng")
        self.volume.valueChanged.connect(self.change_volume)
        self.change_volume(100)
        right.addWidget(self.volume)
        self.fs = button(right,"fullscreen","Toàn màn hình (F / F11)",self.full)
        for widget in [self.header,self.panel,*self.header.findChildren(QObject),*self.panel.findChildren(QObject)]:
            if hasattr(widget,"setMouseTracking"):
                widget.setMouseTracking(True)
                widget.installEventFilter(self)
                widget.setFocusPolicy(Qt.NoFocus)

    def shortcuts(self):
        for key,fn in (("Space",self.pause_resume),("K",self.pause_resume),("M",self.toggle_mute),
                       ("F",self.full),("F11",self.full),("Home",lambda:self.seek(0)),
                       ("End",lambda:self.seek(self.total)),("PgUp",lambda:self.jump(-1)),
                       ("PgDown",lambda:self.jump(1)),("[",lambda:self.jump(-1)),("]",lambda:self.jump(1)),
                       ("Up",lambda:self.adjust(5)),("Down",lambda:self.adjust(-5))):
            QShortcut(key,self,activated=fn)
        for key,offset in (("J",-10000),("L",10000),("Left",-5000),("Right",5000)):
            QShortcut(key,self,activated=lambda n=offset:self.relative(n))

    def position_controls(self):
        w,h = self.width(),self.height()
        full = self.isFullScreen()
        self.header.setGeometry(0,0,w,58)
        width = min(1120,w-48) if full else w-28
        self.panel.setGeometry((w-width)//2,h-102-(22 if full else 12),width,102)
        self.osd.move((w-self.osd.width())//2,round(.44*h)-self.osd.height()//2)

    def resizeEvent(self,e):
        super().resizeEvent(e)
        self.position_controls()

    def eventFilter(self,obj,event):
        if event.type() in (QEvent.MouseMove,QEvent.MouseButtonPress):
            self.reveal()
        return super().eventFilter(obj,event)

    def hide_controls(self):
        if self.slider.isSliderDown() or self.rate.view().isVisible():
            self.hide_timer.start()
        elif self.running:
            self.panel.hide()
            self.header.hide()
            if self.isFullScreen():
                self.stage.viewport().setCursor(Qt.BlankCursor)

    def reveal(self):
        if self.closed:
            return
        self.stage.viewport().unsetCursor()
        self.header.show()
        self.panel.show()
        self.position_controls()
        self.hide_timer.start()

    def notify(self,msg):
        self.osd.setText(msg)
        self.osd.adjustSize()
        self.osd.show()
        self.reveal()
        self.osd_timer.start()

    def full(self):
        if self.isFullScreen():
            self.showMaximized() if self.was_maximized else self.showNormal()
        else:
            self.was_maximized = self.isMaximized()
            self.showFullScreen()
        self.fs.setIcon(icon("restore" if self.isFullScreen() else "fullscreen"))
        self.exit_full.setVisible(self.isFullScreen())
        self.reveal()

    def keyPressEvent(self,event):
        if event.key()==Qt.Key_Escape and self.isFullScreen():
            self.full()
        else:
            super().keyPressEvent(event)

    def prepare(self):
        self.task = Prepare(self.path,self.stopped)
        self.task.signals.loaded.connect(self.initialized)
        self.task.signals.progress.connect(self.progress)
        QThreadPool.globalInstance().start(self.task)

    def progress(self,done,total):
        if not self.closed:
            self.hint.setText(f"Đang chuẩn bị · {done}/{total} tập")

    def initialized(self,data,error):
        if self.closed:
            return
        self.panel.setEnabled(True)
        self.slider.setEnabled(not error)
        if error:
            self.fail(error)
            return
        self.data = data
        self.starts = [round(t*1000) for t in data["starts"]]
        self.total = max(1,round(data["duration"]*1000))
        self.slider.scale = max(1,(self.total+1999999999)//2000000000)
        self.slider.setRange(0,self.total//self.slider.scale)
        self.end_label.setText(clock(self.total))
        count = len(self.starts)
        self.channels = [Channel(self) for _ in range(min(count,2))]
        self.episode.setVisible(count>1)
        self.badge.setText(f"GHÉP ẢO · {count} TẬP" if count>1 else Path(data["sources"][0]["path"]).suffix[1:].upper())
        self.badge.show()
        self.seek(0)
        self.warmer = PrepareSources(self.cache,data["sources"],True)
        self.warmer.signals.progress.connect(self.warmed,Qt.QueuedConnection)
        QThreadPool.globalInstance().start(self.warmer,-1)
        self.reveal()

    def warmed(self,count,errors):
        if self.closed or (self.active and self.active.error):
            return
        self.prepared_count,self.errors = count,errors
        total = len(self.starts)
        if count<total:
            self.hint.setText(f"Đang chuẩn bị · {count}/{total} tập")
        elif errors:
            self.hint.setText(f"Sẵn sàng {count-errors}/{total} tập · {errors} cần kiểm tra")
        else:
            self.hint.setText(f"Sẵn sàng {total} tập · F: Toàn màn hình")

    def sync(self):
        self.toggle.setIcon(icon("pause" if self.running else "play"))
        self.toggle.setAccessibleName("Tạm dừng" if self.running else "Phát")
        self.prev.setEnabled(self.index>0)
        self.next.setEnabled(self.index+1<len(self.starts))
        self.episode.setText(f"Tập {self.index+1} / {len(self.starts)}")

    def apply_audio(self):
        for channel in self.channels:
            audible = channel is self.active and not channel.error
            channel.audio.setVolume(self.volume.value()/100 if audible else 0.)
            channel.audio.setMuted(self.muted or not audible)
        self.mute.setIcon(icon("mute" if self.muted or not self.volume.value() else
                               "low" if self.volume.value()<50 else "volume"))

    def toggle_mute(self):
        self.muted = not self.muted
        self.apply_audio()
        self.notify("Đã tắt tiếng" if self.muted else f"Âm lượng {self.volume.value()}%")

    def change_volume(self,value):
        self.muted = not value
        self.volume.setToolTip(f"Âm lượng {value}% (↑/↓ hoặc cuộn chuột)")
        self.apply_audio()

    def adjust(self,delta):
        self.volume.setValue(self.volume.value()+delta)
        self.notify(f"Âm lượng {self.volume.value()}%" if self.volume.value() else "Đã tắt tiếng")

    def set_rate(self):
        rate = self.rate.currentData()
        for channel in self.channels:
            if channel.player:
                channel.player.setPlaybackRate(rate)
        self.notify(f"Tốc độ {rate:g}×")

    def fail(self,message):
        self.running = False
        self.sync()
        self.toggle.setAccessibleName("Thử lại")
        if self.active:
            self.audio.setMuted(True)
        info = f"Không phát được tập {self.index+1}: {message}" if self.index>=0 else message
        self.hint.setText(info)
        self.notify(f"Không phát được tập {self.index+1}" if self.index>=0 else "Không mở được video")
        self.hint.setToolTip(info)
        self.reveal()

    def pause_resume(self):
        if self.closed:
            return
        if not self.data:
            if not self.running:
                self.running = True
                self.panel.setEnabled(False)
                self.prepare()
            return
        self.running = not self.running
        if self.running and (self.position>=self.total-50 or self.active.error):
            self.seek(self.starts[self.index] if self.active.error else 0)
        elif self.active.ready:
            self.player.play() if self.running else self.player.pause()
        self.sync()
        self.notify("Phát" if self.running else "Tạm dừng")

    def jump(self,delta):
        target = self.index+delta
        if 0<=target<len(self.starts):
            self.seek(self.starts[target])
            self.notify(self.episode.text())

    def relative(self,offset):
        self.seek(self.position+offset)
        self.notify(f"{offset//1000:+d} giây  ·  {clock(self.position)}")

    def start_scrub(self):
        self.resume = self.running
        self.running = False
        self.hide_timer.stop()
        if self.player:
            self.player.pause()

    def move_scrub(self,value):
        self.label.setText(clock(value*self.slider.scale))
        if not self.scrub_timer.isActive():
            self.scrub_timer.start()

    def scrub(self):
        self.seek(self.slider.sliderPosition()*self.slider.scale)

    def end_scrub(self):
        self.scrub_timer.stop()
        self.running = self.resume
        self.scrub()
        self.reveal()

    def step(self,action):
        if not self.slider.isSliderDown() and action!=QSlider.SliderAction.SliderMove.value:
            self.scrub()

    def update_time(self,ms):
        self.position = max(0,min(ms,self.total))
        if not self.slider.isSliderDown():
            self.label.setText(clock(self.position))
            self.slider.setValue(self.position//self.slider.scale)

    def seek(self,ms):
        if self.closed or not self.data:
            return
        from bisect import bisect_right
        ms = max(0,min(int(ms),self.total-1))
        index = max(0,bisect_right(self.starts,ms)-1)
        offset = ms-self.starts[index]
        # The old decoder stays muted and cannot drive the global clock.
        self.seeking = True
        try:
            old = self.active
            target = next((c for c in self.channels if c.index==index),None)
            if not target:
                target = next((c for c in self.channels if c is not old),old)
            if old and old is not target:
                old.audio.setMuted(True)
                if old.player.isPlaying():
                    old.player.pause()
                old.item.setVisible(False)
            self.active,self.index = target,index
            if not target.error:
                self.warmed(self.prepared_count,self.errors)
            self.hint.setToolTip("")
            if target.index!=index or target.error:
                target.load(index,offset)
            else:
                target.pending = offset
                target.apply()
            target.item.setVisible(True)
            self.apply_audio()
            self.update_time(ms)
            self.sync()
            for other in self.channels:
                if other is target:
                    continue
                if index+1==len(self.starts):
                    other.release()
                elif other.index!=index+1:
                    other.load(index+1,0)
        finally:
            self.seeking = False

    def shutdown(self):
        if self.closed:
            return
        self.closed = True
        self.running = False
        self.cache.close()
        for timer in (self.scrub_timer,self.hide_timer,self.osd_timer,self.stage.click):
            timer.stop()
        for channel in self.channels:
            channel.release()

    def done(self,result):
        self.shutdown()
        super().done(result)

    def closeEvent(self,event):
        self.shutdown()
        super().closeEvent(event)


def play_video(parent,path,*,modal=True):
    dialog = Player(parent=parent,path=path)
    if modal:
        try:
            dialog.exec()
        finally:
            dialog.shutdown()
            dialog.deleteLater()
    else:
        dialog.setAttribute(Qt.WA_DeleteOnClose)
        dialog.show()
        return dialog


def show(path,data):
    app = QApplication.instance() or QApplication([])
    window = Player(data,path=path)
    window.show()
    app.exec()
