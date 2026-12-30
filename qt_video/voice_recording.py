"""Voice sample recorder. Keep PCM in memory until the user accepts the take."""
from array import array
from collections import deque
import math
import time
import wave

from PySide6.QtCore import Qt, QTimer, Slot
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtMultimedia import QAudioFormat, QAudioSource, QMediaDevices
from PySide6.QtWidgets import (QComboBox, QDialog, QHBoxLayout, QLabel, QProgressBar,
                               QPushButton, QVBoxLayout, QWidget)

MIN_SECONDS = 3
MAX_SECONDS = 10
FMT = QAudioFormat.SampleFormat


def audio_error(source):
    # QtAudio.Error and the old QAudio.Error are different enums on PySide 6.10+.
    code=source.error()
    return getattr(code, "value", code) != 0


class MonoCapture:
    """Convert interleaved native Windows frames to signed mono PCM, without splitting frames."""
    def __init__(self, fmt):
        self.rate = fmt.sampleRate()
        self.channels = fmt.channelCount()
        self.typecode = {FMT.UInt8:"B", FMT.Int16:"h", FMT.Int32:"i", FMT.Float:"f"}.get(fmt.sampleFormat())
        if not self.typecode or self.rate <= 0 or self.channels < 1:
            raise ValueError("Định dạng micro này chưa được hỗ trợ. Hãy chọn tệp âm thanh mẫu.")
        self.stride = self.channels * array(self.typecode).itemsize
        self.tail = b""
        self.samples = array("h")
        self.levels = deque(maxlen=96)

    @property
    def seconds(self):
        return len(self.samples) / self.rate

    def feed(self, data):
        raw = self.tail + bytes(data)
        end = len(raw) // self.stride * self.stride
        self.tail = raw[end:]
        remaining = MAX_SECONDS * self.rate - len(self.samples)
        if not end or remaining <= 0:
            return
        incoming = array(self.typecode, raw[:min(end, self.stride * remaining)])
        if self.channels == 1 and self.typecode == "h":
            block = incoming
        else:
            block = array("h")
            for pos in range(0, len(incoming), self.channels):
                value = sum(incoming[pos:pos+self.channels]) / self.channels
                if self.typecode == "B":
                    value = (value-128)*256
                elif self.typecode == "i":
                    value /= 65536
                elif self.typecode == "f":
                    value = value*32767 if math.isfinite(value) else 0
                block.append(max(-32768, min(32767, int(value))))
        self.samples.extend(block)
        self.levels.append(max(abs(min(block)), abs(max(block))) / 32768)

    def save(self, path):
        if self.seconds < MIN_SECONDS:
            raise ValueError("Cần ghi đủ ít nhất 3 giây trước khi dùng mẫu.")
        with wave.open(str(path), "wb") as out:
            out.setparams((1, 2, self.rate, 0, "NONE", ""))
            out.writeframes(self.samples.tobytes())


class MicWaveform(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(72)
        self.setMaximumHeight(88)
        self.levels = ()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#10131d"))
        p.drawRoundedRect(self.rect(), 9, 9)
        mid = self.height() // 2
        p.setPen(QPen(QColor("#343d52"), 1))
        p.drawLine(12, mid, self.width()-12, mid)
        p.setPen(Qt.NoPen)
        step = max(3., (self.width()-26)/max(1, len(self.levels)))
        width = max(2, min(5, int(step*.58)))
        for i, level in enumerate(self.levels):
            if level <= .0001:
                continue
            height = max(1.5, math.sqrt(level)*self.height()*.46)
            p.setBrush(QColor("#b99cff" if level>.08 else "#9072dc" if level>.008 else "#66558f"))
            p.drawRoundedRect(int(13+i*step), int(mid-height), width, int(2*height), 2, 2)
        p.end()


class RecordDialog(QDialog):
    def __init__(self, parent, path, icon, inputs=None):
        super().__init__(parent)
        self.path = path
        self.device_id = None
        self.capture = self.source = self.stream = None
        self.elapsed = 0.
        self.setWindowTitle("Ghi mẫu giọng của bạn")
        self.setMinimumSize(520,478)
        self.setStyleSheet("""
        QDialog {background:#10141e;color:#eef1fa}
        QLabel {color:#edf0f8;background:transparent;font-size:12px}
        QComboBox {background:#101723;color:#edf0f8;border:1px solid #354361;border-radius:8px;padding:0 8px}
        QComboBox:focus {border-color:#8f85fe}
        QComboBox QAbstractItemView {background:#151d2b;color:white;selection-background-color:#474383}
        QProgressBar {border:none;background:#1b2433;border-radius:2px}
        QProgressBar::chunk {background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #6465ef,stop:1 #28bcdd)}
        QPushButton {background:#222e43;color:#eef1fa;border:1px solid #40516e;border-radius:8px;min-height:30px;padding:0 14px}
        QPushButton#primary {background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #6366f1,stop:1 #5248e6);font-weight:600;border-color:#8887fe}
        QPushButton:disabled,QPushButton#primary:disabled {background:#192333;color:#92a1ba;border-color:#344055}
        QPushButton:hover {border-color:#9891ff}
        """)
        box = QVBoxLayout(self)
        box.setContentsMargins(18,16,18,16)
        box.setSpacing(10)
        def label(text):
            w = QLabel(text)
            w.setTextFormat(Qt.PlainText)
            box.addWidget(w)
            return w
        def meter(limit):
            bar = QProgressBar()
            bar.setRange(0,limit)
            bar.setValue(0)
            bar.setTextVisible(False)
            bar.setFixedHeight(5)
            box.addWidget(bar)
            return bar
        label("Thu âm giọng của bạn").setStyleSheet("font-size:16px;font-weight:800")
        label("Thu khoảng 3–10 giây. Từ giây thứ 3 có thể dùng mẫu ngay, ghi âm tự dừng ở khoảng 10 giây. Nói tự nhiên, giữ khoảng cách ổn định và hạn chế tiếng ồn. Bản ghi chỉ được xử lý và lưu trên thiết bị này.\n\n“Xin chào, đây là giọng nói của tôi. Tôi đang thu một mẫu ngắn để tạo hồ sơ giọng đọc riêng.”").setWordWrap(True)
        self.devices = QComboBox()
        self.devices.setFixedHeight(32)
        self.devices.setFocus()
        self.devices.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        box.addWidget(self.devices)
        self.waveform = MicWaveform()
        box.addWidget(self.waveform)
        self.status = label("")
        self.status.setWordWrap(True)
        self.meter_label = label("Mức âm thanh hiện tại · 0%")
        self.level = meter(100)
        self.hint = label("Có thể dùng từ 3 giây · ghi tiếp nếu muốn, tự dừng khoảng 10 giây.")
        self.hint.setWordWrap(True)
        self.clock = label("00:00.0")
        self.clock.setAlignment(Qt.AlignCenter)
        self.clock.setStyleSheet("font-size:20px;font-weight:800;color:#f0ecff")
        self.progress = meter(10000)
        buttons = QHBoxLayout()
        box.addLayout(buttons)
        self.record = QPushButton("Bắt đầu ghi")
        self.record.setObjectName("primary")
        self.record.setFixedSize(98,34)
        self.record.clicked.connect(self.toggle)
        buttons.addWidget(self.record)
        buttons.addStretch()
        cancel = QPushButton("Hủy")
        cancel.clicked.connect(self.reject)
        buttons.addWidget(cancel)
        self.use = QPushButton(icon("check"), "Dùng bản ghi")
        self.use.setObjectName("primary")
        self.use.setFixedSize(132,38)
        self.use.setEnabled(False)
        self.use.clicked.connect(self.accept)
        buttons.addWidget(self.use)
        self.refresh = QTimer(self, interval=40)
        self.refresh.timeout.connect(self.tick)
        self.limit = QTimer(self, singleShot=True)
        self.limit.setTimerType(Qt.PreciseTimer)
        self.limit.timeout.connect(lambda: self.stop(auto=True))
        self.inputs = inputs if inputs is not None else QMediaDevices(self)
        self.devices.currentIndexChanged.connect(self.changed)
        self.inputs.audioInputsChanged.connect(self.populate)
        self.populate()

    def populate(self):
        sources = self.inputs.audioInputs()
        selected = self.devices.currentData()
        wanted = selected.id() if selected else self.inputs.defaultAudioInput().id()
        if self.source:
            if any(d.id()==wanted for d in sources):
                return
            self.stop()
            self.hint.setText("Micro đã ngắt kết nối. Chọn lại thiết bị thu.")
        self.devices.blockSignals(True)
        self.devices.clear()
        for i,d in enumerate(sources):
            self.devices.addItem(d.description(),d)
            if d.id()==wanted:
                self.devices.setCurrentIndex(i)
        self.devices.blockSignals(False)
        self.changed()

    def changed(self):
        device = self.devices.currentData()
        if not device:
            self.status.setText("Không tìm thấy micro. Kết nối micro và kiểm tra quyền truy cập trong Windows.")
            self.record.setEnabled(False)
            return
        self.status.setText("Micro sẵn sàng · "+device.description())
        self.record.setEnabled(True)
        if self.device_id != device.id():
            self.capture = None
            self.device_id = device.id()
            self.elapsed = 0.
            self.use.setEnabled(False)
            self.record.setText("Bắt đầu ghi")
            self.display(0.)

    def toggle(self):
        if self.source:
            self.stop()
            return
        device = self.devices.currentData()
        if not device:
            return
        try:
            fmt = device.preferredFormat()
            if not self.elapsed or not self.capture or self.capture.rate != fmt.sampleRate() or self.capture.channels != fmt.channelCount() or self.capture.stride != fmt.bytesPerFrame():
                self.capture = MonoCapture(fmt)
                self.elapsed = 0.
            self.capture.tail = b""
            self.source = QAudioSource(device,fmt,self)
            self.devices.setEnabled(False)
            self.stream = self.source.start()
            if self.stream is None or audio_error(self.source):
                raise RuntimeError("Không mở được micro. Kiểm tra quyền truy cập micro của Windows.")
            self.stream.readyRead.connect(self.drain, Qt.QueuedConnection)
        except (RuntimeError, TypeError, ValueError) as exc:
            self.release()
            self.status.setText("Kết nối micro thất bại")
            self.hint.setText(str(exc))
            return
        self.started = time.monotonic()
        self.limit.start(max(1, round(1000*(MAX_SECONDS-self.elapsed))))
        self.refresh.start()
        self.use.setEnabled(False)
        self.record.setText("Dừng ghi")
        self.hint.setText("Kết nối thành công · bắt đầu nói, đồng hồ và sóng âm đã bật.")

    @Slot()
    def drain(self):
        if self.stream is not None:
            for _ in range(32):
                data = self.stream.read(8192)
                if not data:
                    break
                self.capture.feed(data)

    def display(self, elapsed):
        levels = tuple(self.capture.levels) if self.capture else ()
        self.waveform.levels = levels
        self.waveform.update()
        percent = round(100*levels[-1]) if levels else 0
        self.level.setValue(percent)
        self.meter_label.setText(("Mức âm thanh cuối" if self.capture and not self.source else "Mức âm thanh hiện tại")+f" · {percent}%")
        self.clock.setText(f"00:{min(10.,elapsed):04.1f}")
        self.progress.setValue(min(10000, round(1000*elapsed)))
        self.use.setEnabled(bool(self.capture and self.capture.seconds>=MIN_SECONDS))
        return percent

    def tick(self):
        if not self.source:
            return
        if audio_error(self.source):
            self.stop(error=True)
            return
        self.drain()
        elapsed = self.elapsed + time.monotonic()-self.started
        percent = self.display(elapsed)
        meter = ("đang chờ tiếng nói · mẫu không cần âm lượng lớn" if percent<2 else
                 "tín hiệu quá lớn · hãy đứng xa micro hơn" if percent>92 else f"tín hiệu {percent}% · mức thu tốt")
        self.status.setText("● Đã kết nối · "+self.devices.currentText()+" · "+meter)
        state = ("Đã đủ 3 giây · có thể dùng mẫu hoặc tiếp tục ghi" if self.use.isEnabled() else
                 "Đã kết nối · đang chờ âm thanh" if percent<2 else "Đang thu")
        self.hint.setText(f"{state} · {elapsed:.1f}/10.0 giây")

    def release(self):
        self.limit.stop()
        self.refresh.stop()
        self.stream = None
        if self.source:
            self.source.stop()
            self.source.deleteLater()
            self.source = None
        self.devices.setEnabled(True)

    def stop(self, auto=False, error=False):
        if not self.source:
            return
        try:
            if not error:
                self.drain()
        finally:
            self.release()
        self.elapsed = min(MAX_SECONDS, self.elapsed + time.monotonic()-self.started)
        self.display(self.elapsed)
        seconds = self.capture.seconds
        full = auto or self.elapsed >= MAX_SECONDS
        self.record.setText("Ghi lại" if full else "Ghi tiếp")
        if full:
            self.elapsed = 0.
        self.status.setText("Đã thu từ micro · "+self.devices.currentText())
        if error or seconds == 0:
            self.status.setText("Kết nối micro thất bại")
            self.hint.setText("Micro không trả về âm thanh. Kiểm tra quyền truy cập và thử lại.")
        elif seconds < MIN_SECONDS:
            self.hint.setText(f"Đã ghi {seconds:.1f}/3.0 giây âm thanh · cần đủ 3 giây. Hãy ghi tiếp.")
        else:
            self.hint.setText(f"Đã thu {seconds:.1f} giây · mẫu sẵn sàng dùng." + (" · đã tự dừng ở giới hạn 10 giây" if full else ""))

    def accept(self):
        self.stop()
        if not self.capture:
            return
        try:
            self.capture.save(self.path)
        except (OSError,ValueError,wave.Error) as exc:
            self.hint.setText(str(exc))
            return
        super().accept()

    def done(self, result):
        self.release()
        self.capture = None
        super().done(result)
