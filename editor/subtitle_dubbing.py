"""Subtitle and voice repair, shared by Edit Video and Fast Edit."""
from bisect import bisect_right
from time import monotonic
import math
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from PySide6.QtCore import Qt, QUrl, QTimer, QThread, Signal, QEvent
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput
from PySide6.QtWidgets import (QDialog, QPushButton, QHBoxLayout, QVBoxLayout, QLabel,
    QFrame, QSlider, QLineEdit, QScrollArea, QWidget, QComboBox, QMessageBox, QSpinBox,
    QPlainTextEdit, QProgressBar, QSizePolicy)
from redub_session import Session, is_voice, is_caption

STYLE = """
QDialog#sdDub {background:#0b1120;color:#f5f7ff}
QDialog#sdDub QLabel {color:#e8edff;background:transparent;border:0;font-size:12px}
QDialog#sdDub QLabel#title {font-size:17px;font-weight:600}
QDialog#sdDub QLabel#hint {color:#9cacc7}
QDialog#sdDub QLabel#words {font-size:14px}
QDialog#sdDub QPushButton {background:#18243e;color:#dbe7ff;border:1px solid #304061;border-radius:8px;padding:6px 12px;font-size:12px;min-height:16px}
QDialog#sdDub QPushButton:hover {border-color:#93a2ff;background:#233155}
QDialog#sdDub QPushButton:checked,QDialog#sdDub QPushButton#primary {color:white;background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #6569f5,stop:1 #7038e9);border-color:#9895ff}
QDialog#sdDub QPushButton#primary:disabled,QDialog#sdDub QPushButton:disabled {background:#141b2c;color:#67758d;border-color:#202b42}
QDialog#sdDub QPushButton[redubAction=true] {min-height:22px}
QDialog#sdDub QPushButton#filter {border-radius:1px;min-width:56px}
QDialog#sdDub QFrame#card {background:#131c30;border:1px solid #222f49;border-radius:12px}
QDialog#sdDub QFrame#card[active=true] {background:#182442;border:2px solid #8b95ff}
QDialog#sdDub QFrame#body {background:#0d1425;border:1px solid #263450;border-radius:9px}
QDialog#sdDub QLineEdit,QDialog#sdDub QComboBox,QDialog#sdDub QPlainTextEdit,QDialog#sdDub QSpinBox,QDialog#sdDub QListWidget {background:#0a1020;color:#eef4ff;border:2px solid #31415f;padding:6px;border-radius:9px;min-height:20px;selection-background-color:#5555dc}
QDialog#sdDub QScrollArea,QDialog#sdDub QWidget#list {border:0;background:#0e131e}
QDialog#sdDub QSlider::groove:horizontal {height:6px;background:#1f2b47;border-radius:3px}
QDialog#sdDub QSlider::handle:horizontal {background:#eef3ff;border:2px solid #7867ee;border-radius:7px;width:14px;margin:-4px 0}
QDialog#sdDub QSlider::sub-page:horizontal {background:#7265ed}
"""


def stamp(ms):
    s = ms//1000
    return (f"{s//3600:02}:" if s>=3600 else "")+f"{s//60%60:02}:{s%60:02}.{ms%1000//10:02}"


def button(text, slot, primary=False):
    b = QPushButton(text)
    b.setAutoDefault(False)
    if primary:
        b.setObjectName("primary")
    b.clicked.connect(lambda checked=False: slot())
    return b


def line(layout,*widgets):
    row = QHBoxLayout()
    for item in widgets:
        if item is None:
            row.addStretch()
        else:
            row.addWidget(item)
    layout.addLayout(row)
    return row


def frame(parent,title,width,height):
    parent.setObjectName("sdDub")
    parent.setWindowTitle(title)
    root = Path(getattr(sys,"_MEIPASS",Path(__file__).resolve().parents[1]))
    arrow = root/("action-icons" if hasattr(sys,"_MEIPASS") else "assets/studio/desktop/assets/icons")/"chevron-down.svg"
    extra = ("QDialog#sdDub QComboBox::drop-down {border:0;width:26px}"
             "QDialog#sdDub QComboBox::down-arrow {width:14px;height:14px;image:url('"+arrow.as_posix()+"')}") if arrow.is_file() else ""
    parent.setStyleSheet(STYLE+extra)
    parent.resize(width,height)
    layout = QVBoxLayout(parent)
    layout.setContentsMargins(18,16,18,16)
    layout.setSpacing(10)
    return layout


class Work(QThread):
    message = Signal(str)
    def __init__(self,parent,action):
        super().__init__(parent)
        self.action = action
        self.error = None

    def run(self):
        try:
            self.result = self.action(self.message.emit)
        except Exception as exc:
            self.error = str(exc) or type(exc).__name__


class Seek(QSlider):
    def scrub(self,e):
        self.setSliderPosition(round(self.maximum()*max(0,min(1,e.position().x()/max(1,self.width())))))
        e.accept()

    def mousePressEvent(self,e):
        if e.button()==Qt.LeftButton:
            self.setSliderDown(True)
            self.scrub(e)
        else:
            super().mousePressEvent(e)

    def mouseMoveEvent(self,e):
        if self.isSliderDown():
            self.scrub(e)
        else:
            super().mouseMoveEvent(e)

    def mouseReleaseEvent(self,e):
        if self.isSliderDown() and e.button()==Qt.LeftButton:
            self.scrub(e)
            self.setSliderDown(False)
        else:
            super().mouseReleaseEvent(e)


class CueEdit(QDialog):
    def __init__(self,parent,i):
        super().__init__(parent)
        from capcut_voice_catalog import direct_voices
        from dubbing_local_voice import choices, ENGINES
        session = parent.session
        a,b,text = session.rows[i]
        title = f"Chỉnh sửa câu #{i+1} · {session.name}"
        layout = frame(self,title,680,420)
        self.setMinimumSize(620,380)
        layout.addWidget(QLabel(title,objectName="title"))
        self.listen = button("▶  Nghe câu này",lambda:parent.play_at(a,b))
        line(layout,QLabel(f"Mốc thời gian: {stamp(a)} – {stamp(b)} ({(b-a)/1000:.2f} giây)"),None,self.listen)
        original = session.original(i)
        if original:
            layout.addWidget(QLabel("Phụ đề gốc",objectName="hint"))
            src = QLabel(original,objectName="hint",wordWrap=True,textFormat=Qt.PlainText)
            src.setMaximumHeight(60)
            src.setToolTip(original)
            layout.addWidget(src)
        self.content = QPlainTextEdit(text)
        self.content.setPlaceholderText("Nhập nội dung phụ đề mới…")
        layout.addWidget(self.content,1)
        count = QLabel(objectName="hint")
        self.pick = QComboBox()
        self.pick.setMinimumWidth(236)
        self.pick.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        engine,voice,lang,speed = session.voices.get(i, session.default)
        self.pick.addItem(f"{engine} · {voice or 'Mặc định'}",(engine,voice,lang))
        for v in direct_voices():
            self.pick.addItem("CapCut · "+v["label"],("capcut-direct",v["id"],v["locale"]))
        for v in ("vi-VN-HoaiMyNeural","vi-VN-NamMinhNeural","en-US-JennyNeural","zh-CN-XiaoxiaoNeural"):
            self.pick.addItem("Edge · "+v,("edge",v,v[:5]))
        for v in ("vi","en","zh-CN"):
            self.pick.addItem("Google · "+v,("google",v,v))
        for engine,name in ENGINES.items():
            for v in choices(engine):
                self.pick.addItem(name+" · "+v["name"],(engine,v["id"],v["language"]))
        from voice_profiles import profiles
        for path,name,_,_ in profiles():
            for model in ("vieneu","chatterbox"):
                for locale in dict.fromkeys(v["language"] for v in choices(model)):
                    self.pick.addItem(f"Giọng clone · {name} · {model} · {locale.upper()}",
                                      (model,"profile:"+path.parent.name,locale))
        self.speed = QSpinBox(minimum=50,maximum=150,singleStep=5,value=speed,suffix="%")
        line(layout,QLabel("Giọng đọc"),self.pick,QLabel("Tốc độ"),self.speed,None,count)
        self.save = button("Áp dụng",self.accept,True)
        history = session.history
        first = history[0]["texts"][i] if history else session.saved[i][2]
        line(layout,button("↺ Về câu gốc",lambda:self.content.setPlainText(first)),None,
             button("Hủy",self.reject),self.save)
        def update():
            value = self.content.toPlainText().strip()
            count.setText(f"{len(value)} ký tự · {len(value.split())} từ")
            self.save.setEnabled(bool(value))
        self.content.textChanged.connect(update)
        update()


class DubbingDialog(QDialog):
    def __init__(self,owner,tracks,initial=0):
        super().__init__(owner)
        self.owner = owner
        self.tracks = tracks
        self.scratch = TemporaryDirectory(prefix="sd-dub-",ignore_cleanup_errors=True)
        self.work = None
        self.player = QMediaPlayer(self)
        self.audio = QAudioOutput(self)
        self.player.setAudioOutput(self.audio)
        self.player.positionChanged.connect(self.position)
        self.player.errorOccurred.connect(lambda *_:self.status.setText(self.player.errorString()))
        self.stop_at = None
        self.cards = {}
        self.hear = {}
        self.preview = None
        self.queued = None
        self.player.playbackStateChanged.connect(self.update_listen)
        self.last_play = None
        self.recent = set()
        self.session = Session(owner,tracks[initial])
        layout = frame(self,"Chỉnh sửa phụ đề & Lồng tiếng · SD Studio",1100,740)
        self.setMinimumSize(960,660)
        self.track = QComboBox()
        for t in tracks:
            if t:
                n = sum(c.kind=="text" and c.track==t.id for c in owner.project.clips)
                self.track.addItem(f"{t.name} ({n} câu)")
        self.track.setCurrentIndex(initial)
        self.track.setVisible(len(tracks)>1)
        self.track.activated.connect(self.switch)
        self.proof = button("✨  Sửa bằng AI",self.open_ai,True)
        self.proof.setToolTip("Rà soát toàn bộ phụ đề bằng nguồn AI có API Key")
        self.pulse = QTimer(self,interval=420)
        self.pulse.timeout.connect(self.tick_pulse)
        self.pulse_step = 0
        self.history_btn = button("◷ Lịch sử",self.history)
        self.history_btn.setToolTip("Xem lịch sử thay đổi & hoàn tác về bản gốc hoặc bản sửa trước")
        line(layout,QLabel("Chỉnh sửa phụ đề & Lồng tiếng · "+self.session.title,objectName="title"),
             None,self.track,self.proof,self.history_btn)
        layout.addWidget(QLabel("Bấm mốc thời gian để nghe, tua nhanh đến đoạn cần sửa, và tạo lại âm lồng riêng cho từng câu.",objectName="hint"))
        scrub = QFrame(objectName="card")
        bar = QHBoxLayout(scrub)
        bar.setContentsMargins(14,10,14,10)
        self.slider = Seek(Qt.Horizontal)
        self.slider.sliderPressed.connect(self.player.pause)
        self.slider.sliderMoved.connect(self.position)
        self.slider.sliderReleased.connect(lambda:self.seek(self.slider.sliderPosition()))
        self.time = QLabel()
        self.jump = QLineEdit(placeholderText="00:03:12")
        self.jump.setFixedWidth(116)
        self.jump.returnPressed.connect(self.go)
        self.jump.setStyleSheet("min-height:24px")
        self.jump.setFixedHeight(40)
        for w in (self.slider,self.time,self.jump,button("Nhảy tới",self.go)):
            bar.addWidget(w)
        layout.addWidget(scrub)
        self.loading = QProgressBar(textVisible=False)
        self.loading.setRange(0,0)
        self.loading.setFixedHeight(5)
        self.loading.setStyleSheet("QProgressBar{background:#172038;border:0} QProgressBar::chunk{background:#7766ec}")
        self.loading.hide()
        layout.addWidget(self.loading)
        self.search = QLineEdit(placeholderText="Tìm câu thoại…")
        self.search.setStyleSheet("min-height:24px")
        self.search.setFixedHeight(40)
        self.search.setMaximumWidth(233)
        self.search.setMinimumWidth(120)
        self.time.setMinimumWidth(106)
        self.search.textChanged.connect(lambda:self.show_page(0))
        self.all = button("",lambda:self.filter(False))
        self.edited = button("",lambda:self.filter(True))
        self.all.setObjectName("filter")
        self.edited.setObjectName("filter")
        self.all.setCheckable(True)
        self.edited.setCheckable(True)
        self.redubbed = button("",lambda:self.filter("redubbed"))
        self.redubbed.setObjectName("filter")
        self.redubbed.setCheckable(True)
        self.prev = button("‹ Trước",lambda:self.show_page(self.page-1))
        self.next = button("Sau ›",lambda:self.show_page(self.page+1))
        self.counter = QLabel()
        line(layout,self.search,self.all,self.edited,self.redubbed,None,self.prev,self.counter,self.next).setStretch(0,2)
        self.scroll = QScrollArea(widgetResizable=True)
        self._wheel_after = 0
        self.scroll.viewport().installEventFilter(self)
        self.counter.installEventFilter(self)
        layout.addWidget(self.scroll,1)
        layout.addWidget(QFrame(frameShape=QFrame.HLine))
        self.status = QLabel(objectName="hint",wordWrap=True)
        self.status.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        self.save = button("Lưu phụ đề",self.commit)
        self.save.setMinimumSize(96,36)
        self.batch = button("",lambda:self.generate(set(self.session.pending)),True)
        self.batch.setMinimumSize(186,36)
        self.batch.setProperty("redubAction",True)
        close = button("Đóng",self.reject)
        close.setMinimumSize(66,36)
        for action in (close,self.save,self.batch):
            action.setFixedHeight(36)
        line(layout,self.status,close,self.save,self.batch).setStretch(0,1)
        self.reset()

    def eventFilter(self,obj,event):
        if event.type()==QEvent.Wheel and not self.work and event.angleDelta().y():
            step = -1 if event.angleDelta().y()>0 else 1
            bar = self.scroll.verticalScrollBar()
            edge = bar.value()<=bar.minimum()+2 if step<0 else bar.value()>=bar.maximum()-2
            if obj is self.counter or edge:
                if monotonic() >= self._wheel_after and (self.prev if step<0 else self.next).isEnabled():
                    self._wheel_after = monotonic()+(.22 if obj is self.counter else .32)
                    self.show_page(self.page+step)
                    if step<0 and obj is not self.counter:
                        QTimer.singleShot(0,self,lambda:bar.setValue(bar.maximum()))
                return True
        return super().eventFilter(obj,event)

    def reset(self):
        self.player.stop()
        self.player.setSource(QUrl())
        self.stop_pulse()
        self.recent.clear()
        self.slider.setMaximum(self.session.duration)
        self.status.setText(f"Sẵn sàng · {len(self.session.rows)} câu phụ đề trong lớp «{self.session.name}».")
        self.search.clear()
        self.filter(False)
        self.position(0)
        selected = None if self.session.fast else getattr(self.owner,"selected",None)
        pos = self.owner.seek.value() if self.session.fast else getattr(self.owner,"position",0)
        if self.session.fast:
            opts = self.session.record["options"]
            pos = max(0,round((pos-1000*opts.get("start",0))/opts.get("speed",1)))
        focus = max((i for i,(a,b,_) in enumerate(self.session.rows) if a<=pos),default=0)
        if selected:
            focus = next((i for i,c in enumerate(self.session.texts) if c.id==selected),focus)
        self.seek(self.session.rows[focus][0],focus)
        self.jump.clear()

    def discard(self):
        return (self.session.rows == self.session.saved and self.session.pending == set(self.session.bucket.get("pending",[]))) or QMessageBox.question(self,"Chưa lưu","Bỏ các câu vừa sửa chưa lưu?")==QMessageBox.Yes

    def switch(self,index):
        if self.discard():
            self.session = Session(self.owner,self.tracks[index])
            self.reset()
        else:
            self.track.setCurrentIndex(next(i for i,t in enumerate(self.tracks) if t.id==self.session.track_id))

    def filter(self,edited):
        self.only = edited
        self.all.setChecked(not edited)
        self.edited.setChecked(edited is True)
        self.redubbed.setChecked(edited=="redubbed")
        self.show_page(0)

    def show_page(self,page):
        s = self.session
        query = self.search.text().strip().casefold()
        items = [i for i,(_,_,text) in enumerate(s.rows)
                 if (not self.only or i in (s.redubbed if self.only=="redubbed" else s.pending)) and
                 (not query or query in text.casefold() or query in s.original(i).casefold())]
        self.filtered = items
        changes = len(s.history)-1
        self.history_btn.setText("◷ Lịch sử"+(f" ({changes})" if changes else ""))
        total = len(items)
        last = max(0,(total-1)//25)
        self.page = min(last,max(0,page))
        start = self.page*25
        self.counter.setText(f"Trang {self.page+1}/{last+1}  ({start+1}–{min(total,start+25)} / {total})" if total else "0 câu khớp")
        self.prev.setEnabled(self.page>0)
        self.next.setEnabled(self.page<last)
        self.all.setText(f"Tất cả ({len(s.rows)})")
        self.edited.setText(f"Đã sửa ({len(s.pending)})")
        self.redubbed.setText(f"Đã tạo lại âm lồng ({len(s.redubbed)})")
        self.batch.setText(f"↻ Tạo lại câu đã sửa ({len(s.pending)})")
        self.batch.setEnabled(bool(s.pending) and not self.work)
        pane = QWidget(objectName="list")
        col = QVBoxLayout(pane)
        col.setContentsMargins(0,0,4,0)
        col.setSpacing(8)
        self.cards.clear()
        self.hear.clear()
        for i in items[start:start+25]:
            a,b,text = s.rows[i]
            card = self.cards[i] = QFrame(objectName="card")
            card.setMinimumHeight(95)
            card.setMaximumHeight(152)
            row = QHBoxLayout(card)
            row.setContentsMargins(13,10,13,10)
            left = QVBoxLayout()
            hear = self.hear[i] = button("▶  "+stamp(a),lambda a=a,b=b:self.play_at(a,b))
            hear.setToolTip(f"Nghe câu #{i+1} ({stamp(a)} – {stamp(b)})")
            hear.setFixedWidth(128)
            hear.setStyleSheet("font-family:Consolas")
            left.addWidget(hear)
            if i in s.pending or i in s.redubbed:
                badge = QLabel("● Đã sửa" if i in s.pending else
                               ("✓ Vừa tạo lại" if i in self.recent else "✓ Đã tạo lại"))
                badge.setStyleSheet("color:"+("#fbc870" if i in s.pending else "#5eeac6"))
                left.addWidget(badge)
            left.addStretch()
            row.addLayout(left)
            body = QFrame(objectName="body")
            inner = QHBoxLayout(body)
            words = QVBoxLayout()
            for value,name in ((s.original(i),"hint"),(text,"words")):
                if value:
                    label = QLabel(value,objectName=name,wordWrap=True,textFormat=Qt.PlainText)
                    label.setToolTip(value)
                    words.addWidget(label)
            if s.reasons.get(i):
                why = QLabel("✨ AI sửa: "+s.reasons[i],objectName="hint",wordWrap=True,textFormat=Qt.PlainText)
                why.setToolTip(s.reasons[i])
                words.addWidget(why)
            inner.addLayout(words,1)
            inner.addWidget(button("✎ Sửa",lambda i=i:self.edit(i)))
            row.addWidget(body,1)
            col.addWidget(card,1)
        if len(self.cards)<5:
            for card in self.cards.values():
                card.setMinimumHeight(150)
        col.addStretch()
        self.scroll.setWidget(pane)
        self.position(self.slider.value())

    def update_listen(self,*_):
        playing = self.player.isPlaying()
        for i,btn in self.hear.items():
            start = self.session.rows[i][0]
            btn.setText(("❚❚  " if playing and start==self.last_play else "▶  ")+stamp(start))
        if self.preview:
            self.preview.listen.setText("❚❚  Dừng nghe" if playing else "▶  Nghe câu này")

    def seek(self,ms,index=None):
        if self.work:
            return
        self.player.pause()
        self.stop_at = None
        ms = max(0,min(ms,self.session.duration))
        self.jump.setText(stamp(ms))
        if index is None:
            index = max(0,bisect_right(self.session.starts,ms)-1)
        if index in self.filtered:
            page = self.filtered.index(index)//25
            if page != self.page:
                self.show_page(page)
            self.scroll.ensureWidgetVisible(self.cards[index],0,50)
        self.position(ms)

    def position(self,ms):
        if self.stop_at is not None and ms>=self.stop_at:
            ms,self.stop_at = self.stop_at,None
            self.player.pause()
        if not self.slider.isSliderDown():
            self.slider.setValue(ms)
        self.time.setText(stamp(ms)+" / "+stamp(self.session.duration))
        for i,card in self.cards.items():
            a,b,_ = self.session.rows[i]
            value = a<=ms<b
            if card.property("active") != value:
                card.setProperty("active",value)
                card.style().unpolish(card)
                card.style().polish(card)

    def go(self):
        try:
            parts = self.jump.text().strip().replace(",",".").split(":")
            if not 1<=len(parts)<=3:
                raise ValueError
            pos = 0
            for part in parts[:-1]:
                pos = pos*60+int(part)
            pos = pos*60+float(parts[-1])
            if not math.isfinite(pos):
                raise ValueError
            self.seek(round(pos*1000))
        except (ValueError,OverflowError):
            self.status.setText("Nhập số giây hoặc mốc giờ:phút:giây.")

    def play_at(self,a,b=None):
        if self.work:
            return
        if self.player.isPlaying() and a==self.last_play and b==self.stop_at:
            self.player.pause()
            return
        preview = self.preview
        def ready(path):
            if preview and preview is not self.preview:
                return
            self.last_play = a
            url = QUrl.fromLocalFile(str(path))
            if self.player.source()!=url:
                self.player.setSource(url)
            self.stop_at = b
            self.player.setPosition(a)
            self.player.play()
        if self.session.base:
            ready(self.session.base)
        else:
            self.run(lambda log:self.session.prepare(Path(self.scratch.name)),ready)

    def run(self,action,callback):
        if self.work:
            return
        self.loading.show()
        self.slider.setEnabled(False)
        self.proof.setEnabled(False)
        self.history_btn.setEnabled(False)
        self.track.setEnabled(False)
        self.scroll.setEnabled(False)
        self.batch.setEnabled(False)
        self.save.setEnabled(False)
        self.status.setText("Đang xử lý âm lồng…")
        self.work = Work(self,action)
        self.callback = callback
        self.work.message.connect(self.status.setText)
        self.work.finished.connect(self.finished_work)
        self.work.start()

    def finished_work(self):
        worker,self.work = self.work,None
        self.loading.hide()
        self.slider.setEnabled(True)
        self.proof.setEnabled(True)
        self.history_btn.setEnabled(True)
        self.track.setEnabled(True)
        self.scroll.setEnabled(True)
        self.batch.setEnabled(bool(self.session.pending))
        self.save.setEnabled(True)
        self.status.setText("Sẵn sàng")
        try:
            if worker.error:
                raise ValueError(worker.error)
            self.callback(worker.result)
        except Exception as exc:
            self.status.setText(str(exc)[:220])
            QMessageBox.warning(self,"Âm lồng",str(exc)[:800])
        finally:
            worker.deleteLater()
            self.callback = None
            if self.queued is not None:
                ids,self.queued = self.queued,None
                self.generate(ids)

    def stop_pulse(self):
        self.pulse.stop()
        self.batch.setStyleSheet("")

    def tick_pulse(self):
        self.pulse_step += 1
        if self.pulse_step >= 28 or not self.session.pending:
            self.stop_pulse()
        else:
            self.batch.setStyleSheet("QPushButton#primary{border:2px solid #7fffea;background:#455bde}"
                                     if self.pulse_step%2 else "")

    def mark_pending(self):
        self.stop_pulse()
        if self.session.pending:
            self.pulse_step = 0
            self.pulse.start()
            self.status.setText(f"● Đã sửa {len(self.session.pending)} câu · Bấm «↻ Tạo lại câu đã sửa» để cập nhật âm lồng.")

    def open_ai(self):
        if self.work:
            return
        from proofread_api import providers
        from ai_subtitle_proofread import ProofreadDialog
        if not self.session.rows:
            QMessageBox.information(self,"Chưa có phụ đề","Hiện chưa có câu phụ đề nào để rà soát.")
            return
        sources = providers()
        if not sources:
            QMessageBox.information(self,"Cần cấu hình API Key",
                "Sửa bằng AI cần ít nhất một nguồn đã kết nối bằng API Key để đọc toàn bộ phụ đề.\n\n"
                "Hãy vào Thiết lập chung → Cấu hình AI để nhập API Key rồi thử lại.")
            return
        self.player.pause()
        dlg = ProofreadDialog(self,self.session,sources)
        try:
            if dlg.exec() == QDialog.Accepted:
                self.apply_proposals(dlg.chosen)
                QMessageBox.information(self,"Đã áp dụng thay đổi từ AI",
                    f"Đã đánh dấu ● Đã sửa cho {len(dlg.chosen)} câu.\n\n"
                    f"Giọng đọc chưa được tạo lại. Bấm «↻ Tạo lại câu đã sửa ({len(self.session.pending)})» ở góc dưới phải.")
        finally:
            dlg.deleteLater()

    def apply_proposals(self, chosen):
        s = self.session
        for i, (_,text,reason) in chosen.items():
            s.rows[i] = (*s.rows[i][:2],text)
            s.pending.add(i)
            s.redubbed.discard(i)
            self.recent.discard(i)
            s.reasons[i] = reason
        self.show_page(self.page)
        self.mark_pending()

    def edit(self,i):
        self.player.pause()
        self.preview = dlg = CueEdit(self,i)
        result = dlg.exec()
        self.preview = None
        self.player.pause()
        dlg.deleteLater()
        if result:
            s = self.session
            text = dlg.content.toPlainText().strip()
            if s.rows[i][2] != text:
                s.reasons.pop(i,None)
            s.rows[i] = (*s.rows[i][:2],text)
            s.voices[i] = (*dlg.pick.currentData(),dlg.speed.value())
            saved_voice = s.bucket.get("voices",{}).get(str(i),s.default)
            if (text != s.saved[i][2].strip() or i in s.bucket.get("pending",[])
                    or tuple(s.voices[i]) != tuple(saved_voice)):
                s.pending.add(i)
                s.redubbed.discard(i)
                self.recent.discard(i)
            else:
                s.pending.discard(i)
                if i in s.bucket.get("redubbed",[]):
                    s.redubbed.add(i)
            pos = self.scroll.verticalScrollBar().value()
            self.show_page(self.page)
            self.scroll.verticalScrollBar().setValue(pos)
            self.mark_pending()

    def generate(self,indices):
        self.stop_pulse()
        if self.work:
            # A preview may still be mixing the source when the user submits.
            self.queued = set(indices)
            return
        self.player.stop()
        self.player.setSource(QUrl())
        self.run(lambda log:self.session.generate(Path(self.scratch.name),indices,log),
                 lambda wav:self.commit(indices,wav))

    def commit(self,indices=(),wav=None,restore=None,clear=False):
        try:
            self.player.stop()
            self.session.commit(indices,wav,restore,clear)
        except Exception as exc:
            QMessageBox.warning(self,"Không thể lưu",str(exc))
            return
        self.stop_pulse()
        self.recent = set(indices)
        self.show_page(self.page)
        if clear:
            self.status.setText("✓ Đã xóa lịch sử thay đổi cũ, giữ bản hiện tại làm mốc gốc.")
        elif restore is not None:
            self.status.setText("✓ Đã khôi phục phụ đề và âm lồng.")
        elif wav and len(indices)==1:
            i = next(iter(indices))
            self.status.setText(f"✓ Đã tạo lại âm lồng câu #{i+1} ({stamp(self.session.rows[i][0])}) — bấm ▶ để nghe thử!")
        else:
            self.status.setText(f"✓ Đã tạo lại âm lồng {len(indices)} câu." if wav else "Đã cập nhật phụ đề.")
        if getattr(self,"inline",False):
            self.accept()

    def history(self):
        if self.work:return
        self.player.pause()
        s = self.session
        dlg = QDialog(self)
        layout = frame(dlg,"Lịch sử thay đổi phụ đề & Lồng tiếng",760,540)
        layout.addWidget(QLabel("Lịch sử thay đổi phụ đề & Lồng tiếng",objectName="title"))
        dlg.setMinimumSize(680,480)
        layout.addWidget(QLabel("Chọn một mốc để khôi phục nội dung phụ đề và tệp âm lồng tương ứng.",objectName="hint"))
        def restore(i):
            if self.discard():
                dlg.accept()
                self.commit(restore=i)
        def clear():
            if QMessageBox.question(dlg,"Xóa lịch sử","Xóa các mốc lịch sử và giữ lại bản hiện tại?")==QMessageBox.Yes:
                dlg.accept()
                self.commit(clear=True)
        line(layout,button("↺ Hoàn tác về bản gốc",lambda:restore(0),True),None)
        entries = QScrollArea(widgetResizable=True)
        layout.addWidget(entries,1)
        pane = QWidget(objectName="list")
        cards = QVBoxLayout(pane)
        cards.setContentsMargins(0,0,6,0)
        for i in reversed(range(len(s.history))):
            state = s.history[i]
            current = i==len(s.history)-1
            box = QFrame(objectName="card")
            box.setProperty("active",current)
            col = QVBoxLayout(box)
            kind = state.get("kind")
            badge = "● Bản gốc" if i==0 else ("↻ Tạo lại âm lồng" if kind=="redub" or state["label"].startswith("Tạo lại") else "✎ Sửa phụ đề")
            tag = QLabel(badge)
            tag.setStyleSheet("color:#a3adff;font-weight:600")
            pick = button("↺ Khôi phục bản này",lambda i=i:restore(i))
            pick.setEnabled(not current)
            line(col,tag,QLabel("Đang dùng" if current else ""),None,QLabel(state["date"],objectName="hint"),pick)
            col.addWidget(QLabel(state["label"],textFormat=Qt.PlainText))
            if state.get("details"):
                col.addWidget(QLabel("\n".join(state["details"]),wordWrap=True,textFormat=Qt.PlainText,objectName="hint"))
            cards.addWidget(box)
        cards.addStretch()
        entries.setWidget(pane)
        remove = button("Xóa lịch sử",clear)
        remove.setEnabled(len(s.history)>1)
        line(layout,QLabel(f"Tổng cộng {len(s.history)} mốc lịch sử (bao gồm bản gốc ban đầu)."),None,remove,button("Đóng",dlg.reject))
        dlg.exec()
        dlg.deleteLater()

    def reject(self):
        if not self.work and self.discard():
            super().reject()


def open_dubbing(owner,fast=False,inline=False):
    if fast:
        if owner.busy:
            return
        owner.player.pause()
        r = owner.record()
        from fast_artifacts import files
        directory = (r.get("artifact") or {}).get("directory")
        tracks = []
        if directory:
            folder = Path(directory)
            audio, captions = files(r["options"])
            if (folder/audio).is_file() and ((folder/captions).is_file() or
                    (r["options"]["mode"]=="voiceover" and (folder/"spoken.srt").is_file())):
                tracks = [None]
        initial = 0
    else:
        if owner.voice_job or owner.pending or owner.subtitle_job:
            owner.status.setText("Hãy chờ tác vụ hiện tại hoàn tất.")
            return
        owner.pause()
        p = owner.project
        tracks = [t for t in p.tracks if any(c.track==t.id and c.kind=="text" and not
                  (c.logo or c.waveform or c.watermark) for c in p.clips)]
        if not any(is_voice(c,p.find_track(c.track)) for c in p.clips):
            tracks = []
        focus = owner.clip()
        target = focus.track if focus and focus.kind=="text" else owner.track_id
        initial = next((i for i,t in enumerate(tracks) if t.id==target),0)
    if not tracks:
        QMessageBox.information(owner,"Phụ đề & Lồng tiếng","Chức năng này chỉ hoạt động sau khi có phụ đề và giọng đọc.\n"+
              ("Hãy chạy xử lý để tạo phụ đề và giọng đọc trước khi mở." if fast else
               "Hãy tạo phụ đề và giọng đọc (Lồng tiếng hoặc Review phim) trước khi mở."))
        return
    try:
        dlg = DubbingDialog(owner,tracks,initial)
    except Exception as exc:
        QMessageBox.warning(owner,"Phụ đề & Lồng tiếng",str(exc))
        return
    if inline:
        if owner.clip() not in dlg.session.texts:
            dlg.deleteLater()
            return
        i = dlg.session.texts.index(owner.clip())
        dlg.inline = True
        QTimer.singleShot(0,lambda:dlg.generate({i}))
    try:
        dlg.exec()
    finally:
        dlg.player.stop()
        dlg.player.setSource(QUrl())
        dlg.scratch.cleanup()
        dlg.deleteLater()

def camera(button):
    pix = QPixmap()
    pix.loadFromData(b'<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24"><path fill="none" stroke="#85caff" stroke-width="2" stroke-linejoin="round" d="M3 7h4l2-3h6l2 3h4q1 0 1 2v10H2V9q0-2 1-2z"/><circle cx="12" cy="13" r="4" stroke="#85caff" stroke-width="2" fill="none"/></svg>',"SVG")
    button.setIcon(QIcon(pix))
    button.setToolTip("Chụp ảnh")
    button.setAccessibleName("Chụp ảnh")
    return button


class DragStrip(QWidget):
    def __init__(self):
        super().__init__()
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0,0,0,0)
        outer.setSpacing(3)
        self.scroll = QScrollArea(widgetResizable=True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setMinimumWidth(60)
        self.scroll.setStyleSheet("QScrollArea,QWidget#stripBody{background:#131b29;border:0}")
        self.body = QWidget(objectName="stripBody")
        self.row = QHBoxLayout(self.body)
        self.row.setContentsMargins(0,0,0,0)
        self.row.setSpacing(5)
        self.scroll.setWidget(self.body)
        self.bar = self.scroll.horizontalScrollBar()
        self.left = button("‹",lambda:self.move_by(-180))
        self.right = button("›",lambda:self.move_by(180))
        for w in (self.left,self.right):
            w.setFixedWidth(28)
            w.hide()
        outer.addWidget(self.left)
        outer.addWidget(self.scroll,1)
        outer.addWidget(self.right)
        self.bar.rangeChanged.connect(self.sync)
        self.bar.valueChanged.connect(self.sync)
        self.setFixedHeight(36)
        self.origin = None

    def sync(self,*_):
        overflow = self.body.minimumSizeHint().width()>self.width()
        self.left.setVisible(overflow)
        self.right.setVisible(overflow)
        self.left.setEnabled(self.bar.value()>0)
        self.right.setEnabled(self.bar.value()<self.bar.maximum())

    def resizeEvent(self,e):
        super().resizeEvent(e)
        self.sync()

    def move_by(self,delta):
        self.bar.setValue(self.bar.value()+delta)

    def bind(self):
        for w in [self.body,*self.body.findChildren(QPushButton),self.scroll.viewport()]:
            w.installEventFilter(self)

    def eventFilter(self,w,e):
        if e.type()==QEvent.Wheel:
            self.move_by(-(e.angleDelta().x() or e.angleDelta().y()))
            return True
        if e.type()==QEvent.MouseButtonPress and e.button()==Qt.LeftButton:
            self.origin = e.globalPosition().x(),self.bar.value()
            self.dragging = False
        elif e.type()==QEvent.MouseMove and self.origin:
            delta = self.origin[0]-e.globalPosition().x()
            if self.dragging or abs(delta)>5:
                self.dragging = True
                self.bar.setValue(round(self.origin[1]+delta))
                return True
        elif e.type()==QEvent.MouseButtonRelease and self.origin:
            self.origin = None
            if self.dragging:
                if isinstance(w,QPushButton):
                    w.setDown(False)
                return True
        return super().eventFilter(w,e)
