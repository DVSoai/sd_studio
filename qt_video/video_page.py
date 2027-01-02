"""Independent Qt video catalog using the Python worker."""
from urllib.parse import urlsplit, parse_qs
import math
import re
from transfer_dialog import TransferDialog, show_result, THEME as TRANSFER_THEME
from PySide6.QtCore import QRectF
from PySide6.QtGui import QPen, QDesktopServices, QShortcut, QKeySequence
import json
import time
import subprocess
import sys
import tempfile
from pathlib import Path
import shiboken6
import os
from catalog_pages import History, SOURCES, apply_count, badge as episode_badge, count_key, count_hint

from PySide6.QtCore import Qt, QThread, Signal, QUrl, QSize, QTimer, QPoint
from PySide6.QtCore import QPropertyAnimation, QVariantAnimation, QEasingCurve, QSignalBlocker
from PySide6.QtGui import QBrush
from transfer_metrics import TransferSpeeds, measure
from PySide6.QtGui import QPixmap, QIcon, QPainter, QPainterPath, QLinearGradient, QColor
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkRequest
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QApplication, QDialog, QFrame, QGridLayout, QHBoxLayout,
    QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPushButton, QCheckBox,
    QScrollArea, QVBoxLayout, QWidget, QFileDialog, QTextEdit, QProgressBar, QComboBox,
    QTableWidget, QTableWidgetItem, QHeaderView, QSpinBox, QPlainTextEdit)

ROOT = Path(sys._MEIPASS) if getattr(sys, "frozen", False) else Path(__file__).resolve().parent.parent
ICON_DIR = ROOT / "platform-icons" if (ROOT / "platform-icons").is_dir() else ROOT / "assets" / "platform-icons"
ACTION_DIR = ROOT / "action-icons" if (ROOT / "action-icons").is_dir() else ROOT / "assets" / "studio" / "desktop" / "assets" / "icons"
HONGGUO_MARK = ROOT / "hongguo.webp" if getattr(sys, "frozen", False) else ROOT / "assets" / "studio" / "desktop" / "features" / "download" / "assets" / "platforms" / "hongguo.webp"
STYLE = """QWidget{background:#161a22;color:#e4eafa;font:12px 'Segoe UI'}
QLabel{background:transparent}
#videoPage,#videoPage QScrollArea,#catalogBody,#catalogViewport{background:#0e121b}
#videoPage #videoTitleBar,#videoPage #videoSourceBar{background:#121a27;border-bottom:1px solid #223049}
#videoPage #videoFilterBar{background:#0e121b;border:1px solid #233049}
#videoPage #videoFilterButton,#videoPage #toolbarAction,#videoPage #videoTopicButton{background:#212e43;border:1px solid #384e70;font-size:13px;padding:0 9px}
#videoPage #videoFilterButton:hover,#videoPage #toolbarAction:hover,#videoPage #videoTopicButton:hover{background:#304262;border-color:#7791c2}
#videoPage #videoFilterButton:checked,#videoPage #linkButton{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #6866ef,stop:1 #5047eb);color:white;font-weight:700;border:1px solid #8185fc;padding:0 10px}
#videoPage #linkButton:hover{background:#726cfc}
#videoPage #videoTopicButton:disabled{color:#8497b1}
#videoPage #videoPagerButton,#videoPage #videoPageLabel{font-size:13px;padding:0;background:#192234;border:1px solid #2a3c59}
#videoPage #videoPagerButton:hover{background:#273651;border-color:#7088ba}
#videoPage #videoPagerButton:disabled{color:#91a5c2}
#videoTitleBar{background:#1d2531;border-bottom:1px solid #303b4c}
#videoSourceBar{background:#1d2531;border-bottom:1px solid #303b4c}
#videoFilterBar{background:#161b24;border:1px solid #303b4c;border-radius:11px}
#videoSourceButton{background:transparent;border:1px solid transparent;border-radius:9px;padding:3px;min-height:0}
#videoSourceButton:hover{background:#29364a}
#videoPage #videoSourceButton:checked{background:#2b2e56;border-color:#837ad2}
#videoFilterButton{min-height:19px;padding:5px 11px;border-radius:8px}
#videoTopicButton{text-align:left;min-height:17px;padding:5px 10px}
#videoPagerButton{background:#202936;border:1px solid #35445c;border-radius:8px;min-height:18px;padding:5px 11px}
#videoPagerButton:disabled{background:transparent;border-color:transparent;color:#8b9fbc}
#videoPageLabel{background:#202936;border:1px solid #35445c;border-radius:8px;color:#b6c9e7;padding:6px 12px}
QPushButton{background:#252e3e;border:1px solid #39475f;border-radius:9px;padding:7px 10px;min-height:21px}
QPushButton:hover{background:#32425d} QPushButton:checked{background:#35496b;border-color:#98b4df}
QPushButton:disabled{color:#74829b} QLineEdit{background:#1d2533;border:1px solid #455572;border-radius:8px;padding:7px}
QScrollArea{border:0} QScrollBar:vertical{background:#19202b;width:8px}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical{background:transparent;border:none}
QScrollBar::handle:vertical{background:#596b87;border-radius:4px;min-height:30px}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{height:0;background:transparent}
QProgressBar{background:#252d47;border:0;border-radius:3px;max-height:6px;min-height:6px}
QProgressBar::chunk{background:#65d5dc;border-radius:3px}"""


def action_icon(name):
    renderer = QSvgRenderer(str(ACTION_DIR / (name + ".svg")))
    if not renderer.isValid():
        return QIcon()
    pixmap = QPixmap(24, 24)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    renderer.render(painter)
    painter.end()
    return QIcon(pixmap)


def hongguo_category_icon(index):
    """Use the original Hongguo category mark and its original hue shifts."""
    image = QIcon(str(HONGGUO_MARK)).pixmap(64, 64).toImage()
    shift = (85, 230, 155)[index]
    for y in range(image.height()):
        for x in range(image.width()):
            color = image.pixelColor(x, y)
            hue, saturation, value, alpha = color.getHsv()
            if hue >= 0 and saturation > 15 and alpha:
                color.setHsv((hue + shift) % 360, saturation, value, alpha)
                image.setPixelColor(x, y, color)
    return QIcon(QPixmap.fromImage(image))


class Query(QThread):
    progress = Signal(dict)
    done = Signal(int, dict)
    def __init__(self, serial, exe, payload):
        super().__init__()
        self.serial, self.exe, self.payload = serial, exe, payload
        self.process = None
        self.cancelled = False
        self.guest = payload.get("action")=="mango-page" and bool(payload.get("query"))
        self.stop_file = None

    def cancel(self):
        self.cancelled = True
        if self.guest:
            if self.stop_file:
                try:self.stop_file.touch()
                except OSError:pass
            return
        if self.process and self.process.poll() is None:
            self.process.terminate()
    def run(self):
        try:
            if self.cancelled:
                return
            with tempfile.TemporaryDirectory(prefix="sd-video-",ignore_cleanup_errors=True) as folder:
                env = None
                if self.guest:
                    self.stop_file = Path(folder)/"cancel"
                    env = dict(os.environ,SD_MANGO_CANCEL=str(self.stop_file),SD_MANGO_TEMP=folder)
                    if self.cancelled:
                        return
                request, response = Path(folder) / "request.json", Path(folder) / "response.json"
                request.write_text(json.dumps(self.payload, ensure_ascii=False), encoding="utf-8")
                self.process = subprocess.Popen([str(self.exe), "--qt-video-query", str(request), str(response)],env=env,
                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=0x08000000)
                if self.cancelled:
                    self.process.terminate()
                if self.payload["action"] in ("download-next","manju-link"):
                    telemetry = Path(str(response)+".progress")
                    offset = 0
                    while True:
                        try:
                            _, stderr = self.process.communicate(timeout=0.18)
                            finished = True
                        except subprocess.TimeoutExpired:
                            finished = False
                        try:
                            with telemetry.open("rb") as stream:
                                stream.seek(offset)
                                for line in stream:
                                    if not line.endswith(b"\n"):
                                        break
                                    offset += len(line)
                                    self.progress.emit(json.loads(line))
                        except (OSError, ValueError):
                            pass
                        if finished:
                            break
                elif self.guest:
                    limit = time.monotonic()+100
                    timed_out = False
                    while True:
                        try:
                            _,stderr = self.process.communicate(timeout=.3)
                            break
                        except subprocess.TimeoutExpired:
                            now = time.monotonic()
                            if now >= limit and not timed_out:
                                timed_out = True
                                self.stop_file.touch()
                            if timed_out or self.cancelled:
                                try:
                                    _,stderr = self.process.communicate(timeout=12)
                                except subprocess.TimeoutExpired:
                                    # Only this query's private process tree, never a user's browser.
                                    if os.name=="nt" and self.process.poll() is None:
                                        subprocess.run(["taskkill","/PID",str(self.process.pid),"/T","/F"],
                                                       creationflags=0x08000000,capture_output=True,timeout=6)
                                    if self.process.poll() is None:self.process.kill()
                                    _,stderr = self.process.communicate()
                                break
                    if timed_out:
                        raise ValueError("MangoTV không phản hồi trong thời gian chờ. Hãy thử lại.")
                else:
                    _, stderr = self.process.communicate(timeout=220 if self.payload["action"]=="link-page" else 100)
                if self.cancelled:
                    return
                if not response.exists():
                    raise RuntimeError(stderr.decode("utf-8", "replace") or "Không nhận được dữ liệu.")
                result = json.loads(response.read_text(encoding="utf-8-sig"))
        except Exception as error:
            if self.process and self.process.poll() is None:
                self.process.kill()
                self.process.communicate()
            result = {"ok": False, "error": str(error)}
        if self.cancelled:
            return
        self.done.emit(self.serial, result)


class QueueButton(QPushButton):
    unit = "bộ"
    def __init__(self):
        super().__init__()
        self.setFixedSize(133, 40)
        self.setCursor(Qt.PointingHandCursor)
        self.phase = 0.0
        self.wave_timer = QTimer(self)
        self.wave_timer.timeout.connect(self.animate_wave)
        self.wave_timer.start(250)
        self.set_count(0)

    def animate_wave(self):
        if self.isVisible():
            self.phase = (self.phase + 0.35) % math.tau
            self.update()

    def set_count(self, count):
        self.count = count
        self.setAccessibleName(f"Hàng đợi · {count} / 5 {self.unit}")
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QColor("#7796ca" if self.hasFocus() or self.underMouse() else "#37506e"))
        painter.setBrush(QColor("#202e45" if self.isDown() else "#141d2c"))
        painter.drawRoundedRect(QRectF(.5, .5, 132, 39), 11, 11)
        jar = QPainterPath()
        jar.addRoundedRect(QRectF(12, 7, 22, 28), 6, 6)
        level = 34 - 26 * min(self.count, 5) / 5
        wave = QPainterPath()
        wave.moveTo(10, 37)
        wave.lineTo(10, level)
        for x in range(10, 37):
            wave.lineTo(x, level + 1.5 * math.sin(x * .27 + self.phase))
        wave.lineTo(36, 36)
        wave.closeSubpath()
        fill = QLinearGradient(12, level, 34, 36)
        fill.setColorAt(0, QColor("#75e4ed"))
        fill.setColorAt(1, QColor("#6376e8"))
        painter.fillPath(jar.intersected(wave), fill)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor("#8fabc9"), 1.3))
        painter.drawPath(jar)
        painter.drawLine(18, 4, 28, 4)
        font = self.font()
        for y, size, color, label in [(17, 12, "#f1f5ff", "Hàng đợi"),
                                      (33, 11, "#9bbcd6", f"{self.count} / 5 {self.unit}")]:
            font.setPixelSize(size)
            font.setBold(size == 12)
            painter.setFont(font)
            painter.setPen(QColor(color))
            painter.drawText(44, y, label)


class ScanIcon(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(76, 76)
        self.icon = action_icon("search")

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.translate(38, 38)
        painter.setPen(QColor("#364a6c"))
        painter.setBrush(QColor("#19233a"))
        for radius in (30, 21):
            painter.drawEllipse(QPoint(), radius, radius)
        for _ in range(16):
            painter.drawLine(0, 34, 0, 37)
            painter.rotate(22.5)
        phase = int(time.monotonic() * 185) % 360
        for r, angle, color in [(29, phase, "#738afa"), (21, -phase, "#38bafa")]:
            painter.setPen(QPen(QColor(color), 2.3, Qt.SolidLine, Qt.RoundCap))
            painter.drawArc(-r, -r, r*2, r*2, angle*16, 96*16)
        self.icon.paint(painter, -10, -10, 20, 20)


class ScanProgress(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedHeight(10)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        track = QPainterPath()
        track.addRoundedRect(QRectF(self.rect()), 3, 3)
        painter.fillPath(track, QColor("#233047"))
        painter.setClipPath(track)
        width = self.width()
        x = time.monotonic() % 1.6 / 1.6 * width
        for left in (x - width, x):
            gradient = QLinearGradient(left, 0, left + width / 2, 0)
            for stop, color in ((0, "#8488ff"), (.5, "#6065ee"), (1, "#39baff")):
                gradient.setColorAt(stop, QColor(color))
            painter.setBrush(gradient)
            painter.setPen(Qt.NoPen)
            painter.drawRoundedRect(QRectF(left, 0, width / 2, 10), 3, 3)


class SourceLoading(QDialog):
    stopped = Signal()
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Đang tham chiếu nguồn · SD Studio")
        self.setWindowModality(Qt.WindowModality.WindowModal)
        self.setFixedSize(520, 204)
        self.setStyleSheet(STYLE + "QDialog{background:#0e121b}")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 14, 14, 14)
        panel = QFrame()
        panel.setObjectName("scanPanel")
        panel.setStyleSheet("#scanPanel{background:#141d2c;border:1px solid #263751;border-radius:13px}")
        outer.addWidget(panel)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(10)
        top = QHBoxLayout()
        self.symbol = ScanIcon()
        top.setSpacing(16)
        top.addWidget(self.symbol)
        self.animation = QTimer(self)
        self.animation.timeout.connect(self.symbol.update)
        texts = QVBoxLayout()
        self.title = QLabel("Đang tham chiếu nguồn")
        self.title.setStyleSheet("font-size:21px;font-weight:700;border:0")
        texts.addWidget(self.title)
        self.message = QLabel("Đang lấy danh sách video…")
        self.message.setStyleSheet("color:#c4d4ef;border:0;font-size:13px")
        self.message.setWordWrap(True)
        texts.addWidget(self.message)
        top.addLayout(texts, 1)
        layout.addLayout(top)
        self.progress = ScanProgress()
        self.animation.timeout.connect(self.progress.update)
        layout.addWidget(self.progress)
        row = QHBoxLayout()
        self.elapsed = QLabel("Đã chạy 00:00")
        self.elapsed.setStyleSheet("color:#36caff;font-weight:700;border:0")
        row.addWidget(self.elapsed)
        row.addStretch()
        done = QLabel("Tự đóng khi hoàn tất")
        done.setStyleSheet("color:#9cafce;border:0")
        row.addWidget(done)
        layout.addLayout(row)
        self.clock = QTimer(self)
        self.clock.timeout.connect(self.update_elapsed)
        self.started = 0
    def show_centered(self, message, source=None):
        source = source or self.parentWidget().source
        if source in ("MangoTV","WeTV","iQIYI","DramaBox","Anime","Phim truyền hình"): source="nguồn"
        self.title.setText("Đang tham chiếu " + source)
        self.setWindowTitle("Đang tham chiếu " + source)
        self.message.setText(message)
        self.started = time.monotonic()
        self.update_elapsed()
        self.clock.start(1000)
        self.animation.start(33)
        self.winId()
        page = self.parentWidget()
        center = page.screen().availableGeometry().center()
        if hasattr(page, "host_window"):
            owner = page.host_window
            self.windowHandle().setTransientParent(owner)
            center = owner.frameGeometry().center()
        self.move(center - QPoint(self.frameGeometry().width() // 2, self.frameGeometry().height() // 2))
        self.show()
        self.move(self.pos() + center - self.frameGeometry().center())
        self.raise_()
    def update_elapsed(self):
        seconds = int(time.monotonic() - self.started)
        self.elapsed.setText("Đã chạy %02d:%02d" % divmod(seconds, 60))
    def hideEvent(self, event):
        self.animation.stop()
        self.clock.stop()
        super().hideEvent(event)
    def reject(self):
        self.stopped.emit()
        super().reject()


class Card(QWidget):
    selected = Signal(dict)
    queued = Signal(dict)
    favored = Signal(dict)
    image_cache = {}
    def __init__(self, series, manager, width, favorite=False, generic=False, queued=False):
        super().__init__()
        self.series = series
        self.setFixedWidth(width)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)
        self.poster = QWidget()
        expanded=series.get("badge") and not series.get("link_card") and series.get("source") not in ("Douyin","BiliBili","Xiaohongshu","Huolong","Hongguo")
        self.poster.setFixedSize(width, round(width * (1.52 if expanded else 1.46)))
        self.poster.setObjectName("catalogPoster")
        self.poster.setStyleSheet("background:#242c3a;border-radius:10px")
        self.cover = QLabel("Đang tải ảnh…", self.poster)
        self.cover.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.cover.setGeometry(self.poster.rect())
        self.cover.setStyleSheet("background:transparent;border-radius:10px")
        self.episode_count = QLabel(episode_badge(series), self.poster)
        description=count_hint(series)
        if description:self.setToolTip(description)
        self.episode_count.setToolTip(description)
        if not series.get("cover"):self.cover.setText("Chưa có ảnh")
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAccessibleName(series.get("title",""))
        self.episode_count.setGeometry(8, self.poster.height() - 26, width - 16, 19)
        if self.episode_count.fontMetrics().horizontalAdvance(self.episode_count.text())+8 > width-16:
            label=self.episode_count.text()
            self.episode_count.setToolTip((label+" "+description).strip())
            self.episode_count.setText(label.rsplit(" · ",1)[-1])
        self.episode_count.setStyleSheet("background:transparent;color:white;font-weight:700")
        self.episode_count.raise_()
        self.heart = QPushButton("♥" if favorite else "♡", self.poster)
        self.heart.setToolTip("Bỏ theo dõi" if favorite else "Theo dõi phim")
        self.heart.setGeometry(width - 35, 5, 30, 30)
        self.heart.setStyleSheet("QPushButton{background:#151b29;border:1px solid #7b91b4;"
                                 "border-radius:15px;color:%s;font-size:20px;padding:0}" %
                                 ("#ff91b5" if favorite else "#ffffff"))
        self.heart.clicked.connect(lambda: self.favored.emit(self.series))
        self.heart.raise_()
        self.queue_mark = QLabel(self.poster)
        self.queue_mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.queue_mark.setGeometry(width - 63, 8, 21, 21)
        self.queue_mark.setStyleSheet("background:#a0b5e4;border-radius:5px")
        self.queue_mark.setPixmap(action_icon("check").pixmap(18, 18))
        if series.get("link_card") or series.get("source") in ("Douyin","BiliBili","Xiaohongshu"):
            self.queue_mark.move(width-30,8)
        self.queue_mark.setVisible(queued)
        self.queue_mark.raise_()
        self.actions = QWidget(self.poster)
        action_width = min(146,width-12) if series.get("badge") else width-16
        action_height=92 if series.get("badge") else 84
        self.actions.setGeometry((width-action_width)//2,(self.poster.height()-action_height)//2,action_width,action_height)
        self.actions.setStyleSheet("background:transparent")
        action_layout = QVBoxLayout(self.actions)
        action_layout.setContentsMargins(0, 0, 0, 0)
        action_layout.setSpacing(4)
        open_button = QPushButton("Tải")
        open_button.setIcon(action_icon("download"))
        open_button.setStyleSheet("QPushButton{background:#7151cb;border:1px solid #a389e8;"
                                  "border-radius:19px;font-weight:700;min-height:26px;padding:5px 8px}"
                                  "QPushButton:hover{background:#8663e4}")
        open_button.clicked.connect(lambda: self.selected.emit(self.series))
        action_layout.addWidget(open_button)
        queue_button = QPushButton("Bỏ hàng đợi" if queued else "Thêm hàng đợi")
        queue_button.setIcon(action_icon("cancel" if queued else "add"))
        queue_button.setStyleSheet("QPushButton{background:#151b29;border:1px solid #8ca0c0;"
                                   "border-radius:9px;min-height:24px;padding:4px 6px;font-weight:600}"
                                   "QPushButton:hover{background:#25344c}")
        queue_button.clicked.connect(lambda: self.queued.emit(self.series))
        if series.get("badge"):
            open_button.setFixedHeight(44)
            open_button.setIcon(action_icon("download-action"))
            queue_button.setFixedHeight(44)
            if not queued: queue_button.setIcon(QIcon())
        action_layout.addWidget(queue_button)
        self.actions.hide()
        layout.addWidget(self.poster)
        title = QLabel(series.get("title") or "")
        title.setWordWrap(True)
        title.setFixedHeight(36)
        title.setStyleSheet("font-weight:600")
        if series.get("badge"):
            title.setStyleSheet("font-size:13px;font-weight:700;color:white;padding:0")
            title.setContentsMargins(0,2,0,0)
            title.setAlignment(Qt.AlignLeft|Qt.AlignTop)
            title.setToolTip(title.text())
            self.episode_count.setStyleSheet("background:transparent;color:white;font-size:13px;font-weight:700")
            self.heart.move(width-38,7)
        if series.get("source")!="Douyin":
            title.setTextFormat(Qt.PlainText)
            title.ensurePolished()
            metrics=title.fontMetrics()
            text=" ".join(title.text().split())
            cut=0
            while cut<len(text) and metrics.horizontalAdvance(text[:cut+1])<=width-3:
                cut+=1
            if cut<len(text):
                boundary=text.rfind(" ",0,cut+1)
                if boundary>cut//2:cut=boundary
                title.setWordWrap(False)
                title.setText(text[:cut].strip()+"\n"+metrics.elidedText(text[cut:].strip(),Qt.ElideRight,width-4))
        layout.addWidget(title)
        url = QUrl(series.get("cover") or "")
        cached = self.image_cache.get(url.toString())
        if cached is not None:
            self.set_cover(cached)
        elif url.scheme() in ("http", "https"):
            reply = manager.get(QNetworkRequest(url))
            reply.finished.connect(lambda r=reply: self.show_cover(r))
    def show_cover(self, reply):
        if not shiboken6.isValid(self.cover):
            reply.deleteLater()
            return
        image = QPixmap()
        if image.loadFromData(bytes(reply.readAll())):
            if len(self.image_cache)>=160:self.image_cache.pop(next(iter(self.image_cache)))
            self.image_cache[reply.url().toString()] = image
            self.set_cover(image)
        else:
            self.cover.setText("Không tải được ảnh")
        reply.deleteLater()
    def set_cover(self, image):
        size = self.cover.size()
        canvas = QPixmap(size)
        canvas.fill(Qt.GlobalColor.transparent)
        painter = QPainter(canvas)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        clip = QPainterPath()
        clip.addRoundedRect(0, 0, size.width(), size.height(), 10, 10)
        painter.setClipPath(clip)
        scaled = image.scaled(size, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                              Qt.TransformationMode.SmoothTransformation)
        painter.drawPixmap((size.width() - scaled.width()) // 2,
                           (size.height() - scaled.height()) // 2, scaled)
        shade = QLinearGradient(0, size.height() * .68, 0, size.height())
        shade.setColorAt(0, QColor(0, 0, 0, 0))
        shade.setColorAt(1, QColor(0, 0, 0, 180))
        painter.fillRect(canvas.rect(), shade)
        painter.end()
        self.cover.setPixmap(canvas)
    def focusInEvent(self,event):
        self.poster.setStyleSheet("#catalogPoster{background:#242c3a;border:2px solid #98abff;border-radius:10px}")
        self.actions.show()
        self.actions.raise_()
        super().focusInEvent(event)

    def focusOutEvent(self,event):
        self.poster.setStyleSheet("background:#242c3a;border-radius:10px")
        if not self.underMouse():self.actions.hide()
        super().focusOutEvent(event)

    def enterEvent(self, event):
        self.actions.show()
        self.actions.raise_()
        super().enterEvent(event)
    def leaveEvent(self, event):
        self.actions.hide()
        super().leaveEvent(event)


class Episodes(QDialog):
    def __init__(self, series, episodes, parent, quick=False):
        super().__init__(parent)
        self.setWindowTitle("Chọn tập tải" if quick else "Chọn tập phim")
        self.setStyleSheet(STYLE)
        wetv = series.get("source") in ("WeTV","iQIYI","DramaBox","Anime","Phim truyền hình")
        self.native_picker = series.get("source") in ("DramaBox", "Hongguo", "Manju", "Mạn kịch")
        if self.native_picker:
            self.setMinimumSize(575,435)
            wetv = True
        self.resize(840, 630 if wetv else 650)
        self.episodes = episodes
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 17, 20, 17)
        layout.setSpacing(11)
        hero = QFrame()
        hero.setStyleSheet("QFrame{background:#1d2531;border:1px solid #39485f;border-radius:12px}")
        if wetv:
            hero.setObjectName("wetvHero")
            hero.setStyleSheet("QFrame#wetvHero{background:#151c2a;border:1px solid #303b54;border-radius:12px} QLabel{background:transparent;border:0}")
            if not self.native_picker:
                hero.setFixedHeight(127 if series.get("story") else 116)
        hero_row = QHBoxLayout(hero)
        pad = 14 if self.native_picker else 13
        hero_row.setContentsMargins(pad, 12, pad, 12)
        poster = QLabel()
        poster.setFixedSize(QSize(64,90) if self.native_picker else QSize(63,88))
        poster.setStyleSheet("background:#283244;border:0;border-radius:5px")
        poster.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hero_row.addWidget(poster,0,Qt.AlignTop)
        if self.native_picker:
            poster.hide()
        def show_poster(picture):
            pix = picture.scaled(poster.size(), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
            poster.setPixmap(pix.copy((pix.width()-poster.width())//2, (pix.height()-poster.height())//2,
                                      poster.width(),poster.height()))
            poster.show()
        cover_url = QUrl(series.get("cover") or "")
        cached = Card.image_cache.get(cover_url.toString())
        if cached:
            show_poster(cached)
        elif cover_url.scheme() in ("http", "https"):
            reply = parent.network.get(QNetworkRequest(cover_url))
            def cover_ready():
                if shiboken6.isValid(poster):
                    picture = QPixmap()
                    if picture.loadFromData(bytes(reply.readAll())):
                        show_poster(picture)
                reply.deleteLater()
            reply.finished.connect(cover_ready)
        titles = QVBoxLayout()
        heading = QLabel(series.get("title") or "")
        heading.setWordWrap(True)
        heading.setTextFormat(Qt.PlainText)
        heading.setToolTip(series.get("originalTitle") or "")
        if self.native_picker:
            titles.setSpacing(5)
            heading.setStyleSheet("font-size:20px;font-weight:700;border:0")
        else:
            heading.setStyleSheet("font-size:23px;font-weight:700;border:0")
        titles.addWidget(heading)
        if self.native_picker and series.get("story"):
            intro = QPlainTextEdit()
            intro.setPlainText(series["story"])
            intro.setReadOnly(True)
            intro.setFrameShape(QFrame.NoFrame)
            intro.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            intro.document().setDocumentMargin(0)
            intro.setFixedHeight(66)
            intro.setStyleSheet("QPlainTextEdit{color:#9bb8df;background:transparent;border:0;padding:0}")
            titles.addWidget(intro)
        elif series.get("story"):
            story = QLabel(series["story"])
            story.setTextFormat(Qt.PlainText)
            story.setStyleSheet("color:#9bb8df;border:0")
            story.setWordWrap(True)
            story.setMaximumHeight(56)
            story.setToolTip(story.text())
            if wetv:
                description = QScrollArea()
                description.setWidgetResizable(True)
                description.setStyleSheet("background:transparent;border:0")
                description.setFixedHeight(64)
                description.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
                story.setMaximumHeight(16777215)
                story.setMinimumHeight(story.heightForWidth(665))
                description.setWidget(story)
                titles.addWidget(description)
            else:
                titles.addWidget(story)
        if not self.native_picker and series.get("originalTitle"):
            original_title = QLabel(series["originalTitle"])
            original_title.setStyleSheet("color:#9bb8df;border:0")
            titles.addWidget(original_title)
        if not self.native_picker:
            titles.addStretch()
        hero_row.addLayout(titles, 1)
        layout.addWidget(hero)
        section = QHBoxLayout()
        label = QLabel("Danh sách tập")
        label.setStyleSheet("font-weight:700;font-size:14px")
        section.addWidget(label)
        section.addStretch()
        section.addWidget(QLabel("%d tập" % len(episodes)))
        layout.addLayout(section)
        self.tv = series.get("source")=="Phim truyền hình"
        if self.tv or self.native_picker:
            self.setStyleSheet(STYLE+"""
                QDialog {background:#0e131c}
                QLabel {background:transparent;font-size:13px}
                QComboBox {background:#0b1019;border:1px solid #27344a;padding-left:9px;border-radius:6px}
                QPushButton {background:#212e43;padding:6px 12px;font-size:13px}
                QLineEdit {background:#0b1019;border-color:#283550;font-size:13px}
                QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {background:#151c2a}
            """)
            hero_row.setSpacing(14)
        self.season = None
        self.matching = list(range(len(episodes)))
        if self.tv:
            seasons = sorted({e["season"] for e in episodes})
            if len(seasons)>1:
                line = QHBoxLayout()
                line.addWidget(QLabel("Phần phim"))
                self.season=QComboBox()
                self.season.setAccessibleName("Lọc phần phim")
                self.season.setFixedSize(110,34)
                self.season.addItem("Tất cả phần",0)
                for n in seasons:
                    self.season.addItem(f"Phần {n}",n)
                line.addWidget(self.season)
                line.addStretch()
                layout.addLayout(line)
                self.season.currentIndexChanged.connect(self.filter_season)
        row = QHBoxLayout()
        all_button, none_button, range_button = QPushButton("Chọn tất cả"), QPushButton("Bỏ chọn"), QPushButton("Chọn khoảng")
        self.range = QLineEdit()
        self.range.setPlaceholderText("Ví dụ 1–10, 15, 20–25")
        self.range.setAccessibleName("Số tập hoặc khoảng tập")
        self.range.returnPressed.connect(self.check_range)
        for widget in (all_button, none_button, self.range, range_button): row.addWidget(widget)
        self.range.setMinimumWidth(220)
        row.setStretchFactor(self.range, 1)
        if wetv or series.get("source")=="MangoTV":
            help_button = QPushButton("?")
            help_button.setAccessibleName("Hướng dẫn chọn tập")
            help_button.setFixedWidth(34)
            help_button.clicked.connect(lambda: QMessageBox.information(self, "Hướng dẫn chọn tập",
                "Nhập 1–3, 5 rồi bấm Chọn khoảng hoặc Enter. Các tập phải nằm trong danh sách đang hiển thị. Bấm Tải thêm tập để xem tiếp. Mỗi lần áp dụng sẽ thay thế lựa chọn hiện tại." if self.native_picker else "Nhập 1-3, 5 rồi bấm Chọn khoảng. Tập đã có trong hàng đợi sẽ được bỏ qua."))
            row.addWidget(help_button)
        layout.addLayout(row)
        mango = series.get("source") in ("MangoTV","WeTV","iQIYI","DramaBox","Anime","Phim truyền hình")
        headers = ["Tập","Tiêu đề","Thời lượng"] + (["Trạng thái"] if mango else [])
        self.table = QTableWidget(0, len(headers))
        self.table.setAccessibleName("Danh sách tập phim")
        if mango:
            self.table.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.table.setHorizontalHeaderLabels(headers)
        if mango:self.table.setColumnWidth(3,104)
        self.table.verticalHeader().hide()
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self.table.setWordWrap(False)
        self.table.setStyleSheet("QTableWidget{background:#1a222e;alternate-background-color:#26303f;"
                                 "border:1px solid #40516b;border-radius:8px}"
                                 "QHeaderView::section{background:#26303e;color:#c0d1ec;border:0;"
                                 "padding:8px;font-weight:600}")
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.table.horizontalHeader().resizeSection(0, 96)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        self.table.horizontalHeader().resizeSection(2, 105)
        self.table.horizontalHeaderItem(2).setTextAlignment(Qt.AlignCenter)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        if wetv:
            self.table.setStyleSheet("QTableWidget{background:#101725;alternate-background-color:#151c2a;border:1px solid #283550;border-radius:8px} QHeaderView::section{background:#151c2a;color:#b6c5dc;border:0;padding:8px;font-weight:600}")
        selected = set(series.get("numbers") or [])
        select_all = "numbers" in series and not selected
        existing = set(series.get("existing", []))
        self.visible_rows = len(episodes) if mango and not self.tv and not self.native_picker else min(50, len(episodes))
        self.append_checked = (self.native_picker and not quick and not selected
                               and not any(ep.get("address") in existing for ep in episodes))
        if self.native_picker and quick and not selected:
            select_all = False
            selected = {1,2,3,5}.intersection(e["number"] for e in episodes[:50])
            self.range.setText("1-3, 5" if selected=={1,2,3,5} else ", ".join(map(str,sorted(selected))))
        self._series = series
        self._status_column = mango
        self._existing = existing
        self._pending_numbers = {e["number"] for e in episodes if e["number"] in selected
                                 and e.get("address") not in existing}
        self._append_rows(self.visible_rows if self.native_picker else len(episodes), select_all)
        layout.addWidget(self.table, 1)
        all_button.clicked.connect(lambda: self.check_all(True))
        none_button.clicked.connect(lambda: self.check_all(False))
        range_button.clicked.connect(self.check_range)
        footer = QHBoxLayout()
        self.count = QLabel()
        footer.addWidget(self.count, 1)
        self.more = QPushButton("Tải thêm tập")
        self.paged_series = not mango or self.native_picker
        self.flash_rows = []
        self.flash = QVariantAnimation(self)
        self.flash.setDuration(1500)
        self.flash.setStartValue(78)
        self.flash.setEndValue(0)
        self.flash.setEasingCurve(QEasingCurve.InOutQuad)
        self.flash.valueChanged.connect(self.highlight)
        self.flash.finished.connect(self.clear_highlight)
        self.scroll_new = QPropertyAnimation(self.table.verticalScrollBar(), b"value", self)
        self.scroll_new.setDuration(360)
        self.scroll_new.setEasingCurve(QEasingCurve.OutCubic)
        self.new_note = QTimer(self,singleShot=True,interval=2600)
        self.new_note.timeout.connect(self.update_count)
        self.more.setStyleSheet("QPushButton{background:#196979;border:1px solid #69deeb;border-radius:16px;font-weight:bold}")
        self.more.clicked.connect(self.more_rows)
        if self.native_picker:
            from PySide6.QtWidgets import QGraphicsDropShadowEffect
            glow = QGraphicsDropShadowEffect(self.more)
            glow.setBlurRadius(22)
            glow.setOffset(0,2)
            glow.setColor(QColor(69,212,223,130))
            self.more.setGraphicsEffect(glow)
            self.more.setCursor(Qt.PointingHandCursor)
            self.more.setFixedSize(113,40)
            self.count.setWordWrap(True)
            self.count.setStyleSheet("color:#94a3b8;font-size:12px")
            self.table.cellClicked.connect(self.toggle_episode)
            self.table.setVerticalScrollMode(QTableWidget.ScrollPerPixel)
            self.table.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            self.table.setSelectionBehavior(QTableWidget.SelectRows)
            self.table.setSelectionMode(QTableWidget.SingleSelection)
            self.table.verticalHeader().setDefaultSectionSize(36)
        if mango or self.native_picker:
            refresh = QPushButton("Làm mới tập")
            def reload_list():
                updated = dict(series,numbers=self.selected_numbers())
                updated.pop("statuses",None)
                self.reject()
                QTimer.singleShot(0,parent,lambda:parent.show_episodes(updated,quick,refresh=True))
            refresh.clicked.connect(reload_list)
            footer.addWidget(refresh)
        footer.addWidget(self.more)
        close = QPushButton("Đóng")
        close.clicked.connect(self.reject)
        footer.addWidget(close)
        add = QPushButton("Tải ngay" if quick else "Thêm vào hàng đợi")
        add.setIcon(action_icon("download" if quick else "add"))
        add.setStyleSheet("QPushButton{background:#6850c7;border:1px solid #a087e9;"
                          "border-radius:19px;font-weight:700;min-height:28px;padding:5px 16px}")
        add.clicked.connect(self.accept)
        footer.addWidget(add)
        layout.addLayout(footer)
        if wetv and quick:
            add.setFixedSize(154,46)
            add.setStyleSheet("QPushButton{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #6966ee,stop:1 #5047eb);color:white;border:1px solid #8385fb;padding:0;min-height:0;border-radius:22px;font-size:15px;font-weight:700} QPushButton:disabled{background:#202840;color:#8795b0}")
        if self.tv or self.native_picker:
            self.table.setStyleSheet(self.table.styleSheet()+" QTableWidget{font-size:13px} QHeaderView::section{padding:6px}")
            self.table.horizontalHeader().resizeSection(0,100 if self.native_picker else 106)
            self.table.horizontalHeader().resizeSection(2,105 if self.native_picker else 96)
            if self.native_picker and mango:
                self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
            elif mango:
                self.table.setColumnWidth(3,92)
            for btn in (refresh,close,self.more):
                btn.setFixedHeight(38)
            if quick:
                add.setStyleSheet(add.styleSheet().replace("min-height:0;","min-height:44px;max-height:44px;"))
            else:
                add.setFixedWidth(174)
                add.setStyleSheet("QPushButton{background:#564fec;border:1px solid #8385fb;border-radius:18px;padding:0;min-height:36px;font-weight:700} QPushButton:disabled{background:#202840;color:#8795b0}")
        if self.native_picker:
            for button in self.findChildren(QPushButton):
                button.setAutoDefault(False)
        self.confirm = add
        self.table.itemChanged.connect(self.update_count)
        self.update_count()

    def _append_rows(self, end, select_all=False):
        series = self._series
        first = self.table.rowCount()
        self.table.setRowCount(end)
        for index in range(first, end):
            episode = self.episodes[index]
            seconds = int(episode.get("durationSeconds") or 0) if self.native_picker else round(episode.get("durationSeconds") or 0)
            number = QTableWidgetItem("Tập %s" % episode.get("number"))
            if self.tv:
                number.setText("P%d · T%d" % (episode["season"],episode["episode"]))
                number.setToolTip("Phần %d · Tập %d" % (episode["season"],episode["episode"]))
            number.setFlags(number.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            chosen = (self.append_checked if self.native_picker else select_all) or episode["number"] in self._pending_numbers
            self._pending_numbers.discard(episode["number"])
            number.setData(Qt.UserRole,episode["number"])
            if self.tv and "numbers" not in series:
                chosen = index<self.visible_rows
            if episode.get("address") in self._existing:
                number.setFlags(Qt.NoItemFlags)
                number.setToolTip("Đã có trong hàng đợi hoặc đã tải")
                chosen = True
            number.setCheckState(Qt.Checked if chosen else Qt.Unchecked)
            if not self.native_picker:
                self.table.setRowHidden(index, index >= self.visible_rows)
            self.table.setItem(index, 0, number)
            title = episode.get("title") or f"{series.get('title','')} · Tập {episode['number']}"
            cell = QTableWidgetItem(title)
            original = episode.get("original_title") or episode.get("originalTitle")
            cell.setToolTip(title + ("\n"+original if original and original!=title else ""))
            self.table.setItem(index, 1, cell)
            duration = QTableWidgetItem("%02d:%02d" % divmod(seconds, 60) if seconds else "—")
            duration.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(index, 2, duration)
            if self._status_column:
                status = series.get("statuses",{}).get(episode["address"], "Chưa tải")
                if series.get("source")=="DramaBox" and status=="Chưa tải":
                    if episode.get("blocked"):status="Chặn vùng"
                    elif episode.get("noStream"):status="Thiếu luồng"
                    elif episode.get("vip"):status="VIP"
                cell = QTableWidgetItem(status)
                cell.setForeground(QColor("#6ed8bc" if status=="Hoàn tất" else "#f2be7c"))
                cell.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(index,3,cell)
            if not self.native_picker:
                self.table.setRowHeight(index, 35)

    def toggle_episode(self,row,column):
        item = self.table.item(row,0)
        if column and item and item.flags() & Qt.ItemIsEnabled:
            item.setCheckState(Qt.Unchecked if item.checkState()==Qt.Checked else Qt.Checked)

    def filter_season(self):
        season=self.season.currentData()
        self.matching=[i for i,e in enumerate(self.episodes) if not season or e["season"]==season]
        self.visible_rows=min(50,len(self.matching))
        visible=set(self.matching[:self.visible_rows])
        self.table.blockSignals(True)
        for i in range(len(self.episodes)):
            self.table.setRowHidden(i,i not in visible)
            if i not in self.matching and self.table.item(i,0).flags() & Qt.ItemIsEnabled:
                self.table.item(i,0).setCheckState(Qt.Unchecked)
        self.table.blockSignals(False)
        self.table.scrollToTop()
        self.update_count()

    def highlight(self,alpha):
        brush = QBrush(QColor(69,212,223,int(alpha))) if alpha else None
        with QSignalBlocker(self.table):
            for i in self.flash_rows:
                for col in range(self.table.columnCount()):
                    cell = self.table.item(i,col)
                    if cell is not None:
                        cell.setData(Qt.BackgroundRole,brush)

    def clear_highlight(self):
        self.highlight(0)
        self.flash_rows.clear()

    def scroll_to_new(self):
        bar = self.table.verticalScrollBar()
        self.scroll_new.stop()
        if bar.maximum()<=bar.value():
            self.table.scrollToBottom()
            return
        self.scroll_new.setStartValue(bar.value())
        self.scroll_new.setEndValue(bar.maximum())
        self.scroll_new.start()

    def more_rows(self):
        total = len(self.matching)
        if self.visible_rows >= total:
            if self.paged_series:
                QMessageBox.information(self,"Đã tải hết tập",
                    f"Đã hiển thị toàn bộ {total}/{total} tập của bộ phim này.\nKhông còn tập nào để tải thêm.")
            return
        end = min(self.visible_rows + 50, total)
        added = self.matching[self.visible_rows:end]
        with QSignalBlocker(self.table):
            if self.native_picker:
                self._append_rows(end)
            else:
                for i in added:
                    self.table.showRow(i)
        self.visible_rows = end
        self.update_count()
        if self.paged_series:
            self.flash.stop()
            self.clear_highlight()
            self.flash_rows = added
            self.highlight(78)
            self.flash.start()
            QTimer.singleShot(0,self,self.scroll_to_new)
            self.count.setText(self.count.text()+f" (+{len(added)} tập mới)")
            self.new_note.start()

    def selected_numbers(self):
        visible = [self.episodes[i]["number"] for i in range(self.table.rowCount())
                if self.table.item(i, 0).flags() & Qt.ItemIsEnabled
                if self.table.item(i, 0).checkState() == Qt.CheckState.Checked]
        return sorted(set(visible) | self._pending_numbers) if self.native_picker else visible

    def check_all(self, checked):
        if not checked:
            self._pending_numbers.clear()
        self.table.blockSignals(True)
        for i in (self.matching[:self.visible_rows] if checked else range(self.table.rowCount())):
            if not self.table.item(i, 0).flags() & Qt.ItemIsEnabled: continue
            self.table.item(i, 0).setCheckState(Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked)
        self.table.blockSignals(False)
        self.update_count()
    def check_range(self):
        try:
            numbers = set()
            for token in self.range.text().replace(" ", "").replace("–","-").split(","):
                if not token or token.count("-")>1: raise ValueError()
                if "-" in token:
                    first, last = map(int, token.split("-", 1))
                    if first < 1 or last < first or last - first > 10000: raise ValueError()
                    numbers.update(range(first, last + 1))
                else: numbers.add(int(token))
            if not numbers or min(numbers) < 1: raise ValueError()
            if self.native_picker and (max(numbers)>10000 or
                    numbers.difference(self.episodes[i]["number"] for i in self.matching[:self.visible_rows])):
                raise ValueError()
            if self.tv and self.season and self.season.currentData():
                numbers_in_season={self.episodes[i]["episode"]:self.episodes[i]["number"] for i in self.matching}
                if numbers.difference(numbers_in_season): raise ValueError()
                numbers={numbers_in_season[n] for n in numbers}
            if numbers.difference(e["number"] for e in self.episodes): raise ValueError()
            if self.tv:
                while any(self.episodes[i]["number"] in numbers for i in self.matching[self.visible_rows:]):
                    self.more_rows()
            self.table.blockSignals(True)
            self._pending_numbers.clear()
            for i in range(self.table.rowCount()):
                episode = self.episodes[i]
                if not self.table.item(i, 0).flags() & Qt.ItemIsEnabled: continue
                self.table.item(i, 0).setCheckState(Qt.CheckState.Checked if episode.get("number") in numbers else Qt.CheckState.Unchecked)
            self.table.blockSignals(False)
            self.update_count()
        except ValueError:
            if self.native_picker:
                self.new_note.stop()
                self.count.setText("Khoảng tập chưa hợp lệ hoặc chưa được tải. Bấm Tải thêm để xem các tập tiếp theo.")
            else:
                QMessageBox.warning(self, "Khoảng tập", "Nhập số tập theo dạng 1-3, 5.")
    def update_count(self):
        count = len(self.selected_numbers())
        total = len(self.matching)
        self.more.setVisible(total>50 if self.paged_series else self.visible_rows<total)
        if self.paged_series:
            self.more.setToolTip(f"Tải thêm tập tiếp theo ({self.visible_rows}/{total})" if self.visible_rows<total
                                 else f"Đã hiển thị toàn bộ {total}/{total} tập")
        self.confirm.setEnabled(count > 0)
        note = "Đã hiển thị toàn bộ" if self.paged_series and self.visible_rows==total and total>50 else "Hiển thị"
        self.count.setText(f"Đã chọn {count} tập · {note} {self.visible_rows}/{total} tập")


class QueueDialog(QDialog):
    def __init__(self, page):
        super().__init__(page)
        self.page = page
        self.setWindowTitle("Hàng đợi tải video · SD Studio")
        self.setStyleSheet(STYLE)
        self.resize(820, 670)
        self.transfer = None
        self.progress_rows,self.live_progress={},{}
        self.group_speeds = {}
        self.last_paint = {}
        self.dirty_groups = set()
        self.repaint_timer = QTimer(self, interval=250, singleShot=True)
        self.repaint_timer.timeout.connect(self.flush_progress)
        self.bubble=QPushButton(action_icon("download"),"Đang tải hàng đợi",page.window())
        self.bubble.setFixedSize(184,40)
        self.bubble.setStyleSheet("background:#222a48;color:#edf5ff;border:1px solid #777ae6;border-radius:18px")
        self.bubble.hide()
        self.bubble.clicked.connect(self.show)
        self.destroyed.connect(self.bubble.deleteLater)
        self.monitor=QTimer(self,interval=500)
        self.monitor.timeout.connect(self.update_bubble)
        self.running = False
        self.stop_requested = False
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 22, 24, 18)
        root.setSpacing(10)
        header = QHBoxLayout()
        title = QLabel("Hàng đợi tải video")
        title.setStyleSheet("font-size:22px;font-weight:700")
        header.addWidget(title)
        header.addStretch()
        self.count = QLabel("0 / 5 vị trí")
        self.count.setStyleSheet("color:#81ccff;font-weight:700")
        header.addWidget(self.count)
        root.addLayout(header)
        self.queue_hint = QLabel("Dùng chung mọi nền tảng · Một bộ nhiều tập chỉ chiếm một vị trí")
        self.idle_hint = self.queue_hint.text()
        self.queue_hint.setStyleSheet("color:#9bb1ca")
        root.addWidget(self.queue_hint)
        self.message = QLabel("")
        self.message.setStyleSheet("color:#9bbcd6")
        self.message.setWordWrap(True)
        root.addWidget(self.message)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.content = QWidget()
        self.items = QVBoxLayout(self.content)
        self.items.setContentsMargins(0, 0, 0, 0)
        self.items.setSpacing(10)
        self.items.addStretch()
        self.scroll.setWidget(self.content)
        root.addWidget(self.scroll, 1)
        footer = QHBoxLayout()
        clear = QPushButton("Xóa hàng đợi")
        clear.setIcon(action_icon("delete"))
        clear.clicked.connect(self.clear_all)
        footer.addWidget(clear)
        self.configure = configure = QPushButton("Cấu hình tải")
        configure.setIcon(action_icon("settings"))
        configure.clicked.connect(self.configure_download)
        footer.addWidget(configure)
        footer.addStretch()
        self.stop = QPushButton("Dừng")
        self.stop.clicked.connect(self.request_stop)
        footer.addWidget(self.stop)
        self.start = QPushButton("Tải hàng đợi")
        self.start.setIcon(action_icon("download-dark"))
        for control in (clear, configure, self.start):
            control.setIconSize(QSize(19,19))
        self.start.setStyleSheet("QPushButton{background:#9aafdb;color:#182034;font-weight:700;border-radius:14px}")
        self.start.clicked.connect(self.start_all)
        footer.addWidget(self.start)
        close = QPushButton("Ẩn")
        close.clicked.connect(self.hide)
        footer.addWidget(close)
        root.addLayout(footer)

    def update_bubble(self):
        if self.running and not self.transfer:
            for row in set(self.progress_rows.values()):
                if row.metric_key not in self.dirty_groups:
                    self.paint_progress(row)
        if not self.running or self.transfer or self.isVisible():
            self.bubble.hide()
            return
        rows=set(self.progress_rows.values())
        if self.download_group:rows={row for row in rows if row.jobs[0].get("groupKey")==self.download_group}
        total=sum(len(row.jobs) for row in rows)
        pct=round(sum(max(0,row.bar.value())*len(row.jobs) for row in rows)/max(total,1))
        self.bubble.setText(f"Hàng đợi · {pct}%" if total else "Đang đọc danh sách…")
        host=self.bubble.parentWidget()
        self.bubble.move(max(0,host.width()-204),max(0,host.height()-66))
        self.bubble.show()
        self.bubble.raise_()

    def transfer_progress(self,event):
        if self.transfer:
            self.transfer.update_item(event)
        self.update_progress(event)

    def update_progress(self,event):
        url = event["url"]
        row = self.progress_rows.get(url)
        key = row.metric_key if row else url
        tracker = self.group_speeds.setdefault(key,TransferSpeeds())
        status,pct,speed,_ = measure(event, tracker)
        now = time.monotonic()
        self.live_progress[url] = (pct,speed,now,"Đang xử lý" if event["progress"]=="start" else status)
        if not row:
            return
        if status!="Đang tải" or now-self.last_paint.get(key,-1)>=.25:
            self.dirty_groups.discard(key)
            self.paint_progress(row)
            self.last_paint[key] = now
        else:
            self.dirty_groups.add(key)
            if not self.repaint_timer.isActive():
                self.repaint_timer.start()

    def flush_progress(self):
        for row in set(self.progress_rows.values()):
            if row.metric_key in self.dirty_groups:
                self.paint_progress(row)
                self.last_paint[row.metric_key] = time.monotonic()
        self.dirty_groups.clear()

    def paint_progress(self,row):
        total=speed=done=errors=paused=0
        active=[]
        processing=False
        tracker = self.group_speeds.get(row.metric_key)
        for j in row.jobs:
            url=j["url"]
            pct,_,_,state=self.live_progress.get(url,(0,0,0,j["status"]))
            done+=state=="Hoàn tất"
            errors+=state=="Lỗi"
            paused+=state=="Đã dừng"
            total+=100 if state=="Hoàn tất" else pct
            if state in ("Đang tải","Đang xử lý","Đang hoàn tất"):
                processing |= state!="Đang tải"
                if tracker and state=="Đang tải":
                    speed+=tracker.rate(url)
                title=j.get("title") or Path(j.get("path") or "").stem or "Video"
                stage="Đang xử lý video" if state!="Đang tải" else state
                active.append(f"{title} · {stage} · {pct:.0f}%")
        if active and not speed and tracker:
            speed=tracker.recent_rate()
        count=len(row.jobs)
        percent=round(total/max(1,count))
        if done<count:
            percent=min(99,percent)
        unknown=bool(active and not total)
        row.bar.setRange(0,0 if unknown else 100)
        if not unknown:
            row.bar.setValue(percent)
        row.percent.setText("—" if unknown else f"{percent}%")
        row.rate.setText("Tốc độ "+(TransferDialog.format_bytes(speed)+"/s" if speed else "—"))
        detail=f"{done} / {count} tập, video hoàn tất"
        if errors:
            detail+=f" · {errors} lỗi, có thể tải lại"
        if paused:
            detail+=f" · {paused} đã dừng"
        if active:
            detail+=f" · {len(active)} tập đang xử lý"
            label="Đang xử lý" if processing else "Đang tải"
        else:
            label=("Hoàn tất" if done==count else "Có tập lỗi" if errors else "Đã dừng" if paused
                   else "Chờ đến lượt" if self.running else "Chờ tải")
        row.state.setText(label)
        row.info.setText(detail)
        row.activity.setText("\n".join(active[:3]))
        row.activity.setToolTip("\n".join(active))
        row.activity.setVisible(bool(active))

    def set_items(self, result):
        self.progress_rows={}
        if not self.running:self.live_progress={}
        while self.items.count():
            item = self.items.takeAt(0)
            if item.widget():
                item.widget().hide()
                item.widget().deleteLater()
        jobs = result.get("jobs", [])
        series = result.get("series", [])
        grouped = {}
        for job in jobs:
            key = job.get("groupKey") or job.get("url") or job.get("path")
            grouped.setdefault(key, []).append(job)
        active = sum(any(job.get("status") != "Hoàn tất" for job in group) for group in grouped.values())
        self.count.setText("%d / 5 vị trí" % (active + len(series)))
        for entry in series:
            row = self.make_row(entry.get("source") or "Hongguo", entry.get("title") or "",
                                "Toàn bộ tập · Chờ đọc danh sách" if not entry.get("numbers") else "%d tập được chọn" % len(entry["numbers"]),
                                "Chờ tải")
            play = QPushButton("Tải")
            play.setIcon(action_icon("download"))
            play.setIconSize(QSize(19,19))
            play.clicked.connect(lambda _, s=entry: self.start_series(s))
            row.action_row.addWidget(play)
            choose = QPushButton("Chọn tập")
            choose.clicked.connect(lambda _, s=entry: self.page.show_episodes(s, False))
            row.action_row.addWidget(choose)
            remove = QPushButton("Bỏ")
            remove.setIcon(action_icon("delete"))
            remove.setIconSize(QSize(19,19))
            remove.clicked.connect(lambda _, s=entry: self.action({"action": "queue-remove", "source": s.get("source") or "Hongguo", "id": s.get("id")}))
            row.action_row.addWidget(remove)
            row.setEnabled(not self.running)
            self.items.addWidget(row)
        for key, group in grouped.items():
            first = group[0]
            total = len(group)
            done = sum(job.get("status") == "Hoàn tất" for job in group)
            loading = sum(job.get("status") == "Đang tải" for job in group)
            failures = [job.get("error") for job in group if job.get("status") == "Lỗi"]
            paused = any(job.get("status") == "Đã dừng" for job in group)
            state = ("Đang xử lý" if loading else "Hoàn tất" if done == total else
                     "Có tập lỗi" if failures else "Đã dừng" if paused else "Chờ tải")
            detail = f"{done} / {total} tập, video hoàn tất"
            if failures: detail += f" · {len(failures)} lỗi, có thể tải lại"
            if paused: detail += f" · {sum(j.get('status')=='Đã dừng' for j in group)} đã dừng"
            if loading: detail += f" · {loading} tập đang xử lý"
            row = self.make_row(first.get("source") or "Video", first.get("groupTitle") or Path(first.get("path") or "").stem,
                                detail, state, 100 if done==total else min(99,round(done * 100 / max(1, total))))
            row.jobs=group
            row.metric_key=key
            for j in group:self.progress_rows[j["url"]]=row
            if self.running:self.paint_progress(row)
            if paused or any(j.get("status") == "Đang chờ" for j in group):
                resume = QPushButton("Tiếp tục" if paused else "Tải")
                resume.setIcon(action_icon("download"))
                resume.setIconSize(QSize(19,19))
                resume.clicked.connect(lambda _, k=key: self.run_group(k))
                row.action_row.addWidget(resume)
            if failures:
                paths = tuple(j["path"] for j in group if j.get("status") == "Lỗi")
                detail=QPushButton("Chi tiết lỗi")
                errors="\n\n".join(Path(j["path"]).name+"\n"+(j.get("error") or "Không tải được tập.") for j in group if j.get("status")=="Lỗi")
                detail.clicked.connect(lambda _,text=errors:QMessageBox.warning(self,"Chi tiết lỗi",text))
                row.action_row.addWidget(detail)
                retry = QPushButton("Thử lại")
                retry.setIcon(action_icon("refresh"))
                retry.setIconSize(QSize(19,19))
                retry.setToolTip(f"Chỉ tải lại {len(paths)} tập lỗi của bộ này")
                retry.clicked.connect(lambda _, k=key, failed=paths: self.run_group(k, failed))
                row.action_row.addWidget(retry)
            source, _, sid = key.partition(":")
            if ((source == "Hongguo" and sid.isdigit() and 8 <= len(sid) <= 24) or
                    (source in ("MangoTV","Phim truyền hình") and sid.isdigit() or source in ("WeTV","iQIYI","DramaBox") and sid.isalnum() or source=="Anime" and re.fullmatch(r"[\w-]+-\d+",sid)) or
                    (source == "Huolong" and sid.isalnum() and len(sid) == 15)):
                entry = dict(source=source, id=sid, title=first.get("groupTitle"),
                             statuses={j["url"]:j["status"] for j in group},
                             existing=[j["url"] for j in group],
                             address=("https://hongguoduanju.com/detail?series_id=" + sid if source == "Hongguo"
                                      else "https://www.tvmaze.com/shows/"+sid if source=="Phim truyền hình" else "https://hianime.fm/"+sid+("?mode=dub" if first["url"].endswith("mode=dub") else "") if source=="Anime" else "https://www.dramaboxdb.com/vi/movie/"+sid+"/watch" if source=="DramaBox" else "https://www.iq.com/album/"+sid if source=="iQIYI" else first["url"].rsplit("/",1)[0] if source=="WeTV" else first["url"] if source=="MangoTV" else "https://m.manju.v.qq.com/z/kairos/share/index.html?cid=" + sid))
                choose = QPushButton("Chọn thêm tập")
                choose.clicked.connect(lambda _, item=entry: self.page.show_episodes(item, False))
                row.action_row.addWidget(choose)
            remove = QPushButton("Bỏ")
            remove.setIcon(action_icon("delete"))
            remove.setIconSize(QSize(19,19))
            remove.clicked.connect(lambda _, k=key: self.action({"action": "queue-remove-group", "groupKey": k}))
            row.action_row.addWidget(remove)
            row.setEnabled(not self.running)
            self.items.addWidget(row)
        self.items.addStretch()
        self.stop.setEnabled(self.running and not self.stop_requested)
        ready = any(j.get("status") in ("Đang chờ", "Đã dừng") for j in jobs)
        self.start.setEnabled(not self.running and bool(series or ready))

    def make_row(self, source, title, detail, state, progress_value=0):
        card = QFrame()
        card.setObjectName("queueCard")
        card.setMinimumHeight(145)
        card.setStyleSheet("QFrame#queueCard{background:#1e2633;border:1px solid #354461;border-radius:14px}")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 13, 16, 13)
        layout.setSpacing(7)
        top = QHBoxLayout()
        source_label = QLabel(source)
        source_label.setStyleSheet("color:#77c4ff;font-weight:700;border:0")
        top.addWidget(source_label)
        top.addStretch()
        status = QLabel(state)
        status.setStyleSheet("color:#9db7e2;background:#252943;border-radius:9px;padding:5px 10px")
        top.addWidget(status)
        layout.addLayout(top)
        name = QLabel(title)
        name.setStyleSheet("font-weight:700;border:0")
        name.setWordWrap(True)
        layout.addWidget(name)
        info = QLabel(detail)
        info.setStyleSheet("color:#a4b8d4;border:0")
        card.action_row = QHBoxLayout()
        card.action_row.addWidget(info, 1)
        info.setWordWrap(True)
        layout.addLayout(card.action_row)
        card.activity=QLabel()
        card.activity.setTextFormat(Qt.PlainText)
        card.activity.setStyleSheet("color:#9bbcd6;font-size:11px;border:0")
        card.activity.setWordWrap(True)
        card.activity.hide()
        layout.addWidget(card.activity)
        progress = QProgressBar()
        progress.setTextVisible(False)
        progress.setRange(0, 100)
        progress.setValue(progress_value)
        layout.addWidget(progress)
        stats = QHBoxLayout()
        rate = QLabel("Tốc độ —")
        rate.setStyleSheet("color:#9bbcd6;font-size:11px")
        stats.addWidget(rate)
        stats.addStretch()
        percent = QLabel("%d%%" % progress_value)
        percent.setStyleSheet("color:#9bbcd6;font-size:11px")
        stats.addWidget(percent)
        layout.addLayout(stats)
        card.bar,card.percent,card.rate,card.state,card.info=progress,percent,rate,status,info
        return card

    def configure_download(self):
        self.page.show_download_settings()

    def action(self, payload):
        if self.running:
            self.message.setText("Đang tải; hãy dừng sau tập hiện tại trước khi sửa hàng đợi.")
            return
        self.page.request(payload, self.action_done)

    def action_done(self, result):
        if not result.get("ok"):
            QMessageBox.warning(self, "Hàng đợi", result.get("error", "Không sửa được hàng đợi."))
        self.page.refresh_queue()

    def start_series(self, series):
        self.start_download({"action": "queue-plan", "source": series.get("source") or "Hongguo", "id": series.get("id")})

    def start_all(self):
        self.start_download({"action": "queue-plan"})

    def run_group(self, group, failed=()):
        self.start_download(None, group, failed)

    def start_download(self, plan, group="", failed=()):
        if self.running:
            return
        self.running = True
        self.configure.setEnabled(False)
        if not self.transfer:
            self.queue_hint.setText("Đang xử lý hàng đợi · Tiến độ cập nhật theo từng tập")
            self.monitor.start()
        self.live_progress={}
        self.repaint_timer.stop()
        self.dirty_groups.clear()
        self.last_paint.clear()
        self.group_speeds.clear()
        self.batch_items, self.batch_warnings = [], []
        self.summary_pending = False
        self.plan_errors = []
        self.retry_paths = iter(failed)
        self.retry_total = len(failed)
        self.retry_count = self.retry_errors = 0
        self.download_group = group
        if plan and plan.get("id"):
            self.download_group = (plan.get("source") or "Hongguo") + ":" + str(plan["id"])
        self.stop_requested = False
        self.stop.setEnabled(True)
        self.start.setEnabled(False)
        self.content.setEnabled(False)
        if plan is None:
            self.download_next()
            return
        self.message.setText("Đang đọc danh sách tập và lập hàng đợi…")
        self.page.request(plan, self.planned)

    def planned(self, result):
        if not result.get("ok"):
            self.plan_errors.append(result.get("error", "Không chuẩn bị được tập tải."))
            self.finish("")
            return
        self.plan_errors = result.get("errors", [])
        if self.transfer:
            self.transfer.planned(result)
            if self.plan_errors or not self.transfer.selection:
                self.finish("Không thể lập danh sách tập." if self.plan_errors else "")
                return
        self.page.refresh_queue()
        self.download_next()

    def download_next(self):
        if self.stop_requested:
            self.finish("Đã dừng sau tập hiện tại.")
            return
        if self.transfer and self.transfer.manju:
            transfer = self.transfer
            url = next(u for u in transfer.selection if u not in transfer.finished_links)
            def received(reply):
                transfer.finished_links.add(url)
                status = "Hoàn tất" if reply.get("ok") else "Lỗi"
                item = dict(url=url,status=status,path=reply.get("path") or f"Video {transfer.selection[url]}",
                            error=reply.get("error"))
                self.downloaded(dict(items=[item],ok=reply.get("ok"),warning=reply.get("warning"),
                    remaining=len(transfer.selection)-len(transfer.finished_links)))
            self.page.request(dict(action="manju-link",url=url,quality=transfer.link_quality),received,self.transfer_progress)
            return
        payload = {"action": "download-next", "groupKey": self.download_group}
        if self.retry_total:
            payload["retryPath"] = next(self.retry_paths)
            self.message.setText(f"Đang tải lại tập lỗi {self.retry_count + 1} / {self.retry_total}")
        else:
            payload["batch"] = True
            self.message.clear()
        if self.transfer:
            payload["directLinks"]=self.transfer.direct_links
            payload["episodeUrls"] = "\n".join(self.transfer.selection)
            if self.transfer.paths:
                payload["outputPaths"] = "\n".join(self.transfer.paths)
            self.page.request(payload, self.downloaded, self.transfer_progress)
        else:
            self.page.request(payload, self.downloaded, self.update_progress)

    def downloaded(self, result):
        if self.transfer:
            self.transfer.record(result)
        else:
            self.batch_items.extend(result.get("items", []))
            self.batch_warnings.extend((result.get("warning") or "").splitlines())
            if result.get("error"):
                self.plan_errors.append(result["error"])
        if self.retry_total:
            self.retry_count += 1
            if not result.get("ok") or result.get("skipped"):
                self.retry_errors += 1
                self.plan_errors = [result.get("error") or result.get("message") or "Không tải được tập."]
            if self.retry_count < self.retry_total:
                self.page.refresh_queue()
                self.download_next()
            else:
                self.finish(f"Đã tải lại {self.retry_total - self.retry_errors} / {self.retry_total} tập lỗi.")
            return
        self.message.setText(result.get("message") or result.get("error") or "")
        if result.get("remaining", 0) > 0 and not self.stop_requested:
            self.page.refresh_queue()
            self.download_next()
        elif self.stop_requested and result.get("remaining", 0):
            self.finish("Đã dừng sau tập hiện tại.")
        else:
            self.finish(self.message.text() if self.message.text() not in self.plan_errors else "")

    def request_stop(self):
        self.stop_requested = True
        self.stop.setEnabled(False)
        self.message.setText("Đang dừng sau tập hiện tại…")

    def finish(self, message, snapshot=None):
        if not self.transfer and snapshot is None and (self.batch_items or self.plan_errors or self.stop_requested):
            if not self.summary_pending:
                self.summary_pending = True
                self.page.request({"action":"queue"},lambda result:self.finish(message,result))
            return
        self.running = False
        self.configure.setEnabled(True)
        self.monitor.stop()
        self.queue_hint.setText(self.idle_hint)
        self.repaint_timer.stop()
        self.flush_progress()
        self.bubble.hide()
        if self.transfer:
            if not self.transfer.folder and not self.plan_errors:
                self.plan_errors.append(message)
            self.result_dialog = self.transfer.complete(self.stop_requested, self.plan_errors)
            if self.transfer.manju:
                done = sum(state[0]=="Hoàn tất" for state in self.transfer.states.values())
                failed = len(self.transfer.finished_links)-done
                message = f"Đã tải {done} video vào Kho video · {failed} lỗi."
                if not done and self.transfer.errors:
                    message = self.transfer.errors[0]
                if self.stop_requested:
                    message = "Đã dừng. " + message
                self.page.status.setText(message)
                self.page.status.setTextFormat(Qt.PlainText)
                self.page.status.setWordWrap(True)
                self.page.status.show()
                self.page.request(dict(action="manju-summary",done=done,failed=failed),lambda _:None)
            self.transfer.deleteLater()
            self.transfer = None
        elif snapshot is not None:
            pending = {j["groupKey"] for j in snapshot.get("jobs",[]) if j["status"] != "Hoàn tất"}
            pending.update((s.get("source") or "Hongguo")+":"+str(s["id"]) for s in snapshot.get("series",[]))
            if self.download_group:
                pending.intersection_update([self.download_group])
            done = sum(item["status"] == "Hoàn tất" for item in self.batch_items)
            folder = str(Path(self.batch_items[0]["path"]).parent) if self.batch_items else None
            self.hide()
            self.result_dialog = show_result(self.page, action_icon, STYLE + TRANSFER_THEME, "Lượt tải hàng đợi",
                done, len(self.batch_items)-done, self.plan_errors, self.batch_warnings, self.stop_requested, folder, len(pending))
        self.content.setEnabled(True)
        self.stop.setEnabled(False)
        self.start.setEnabled(True)
        self.message.setText("\n".join([message, *self.plan_errors]))
        self.page.refresh_queue()

    def clear_all(self):
        if self.running:
            return
        if QMessageBox.question(self, "Xóa hàng đợi", "Xóa mọi mục trong hàng đợi? Tệp đã tải vẫn được giữ lại.") == QMessageBox.StandardButton.Yes:
            self.action({"action": "queue-clear"})


class VideoPage(QWidget):
    def __init__(self, exe):
        super().__init__()
        self.setObjectName("videoPage")
        self.exe = Path(exe).resolve()
        self.setStyleSheet(STYLE)
        self.network = QNetworkAccessManager(self)
        self.serial, self.workers = 0, []
        self.catalog_serial = 0
        self.history = History()
        self.pending_window = None
        self.confirmed = {}
        self.focus_after_load = False
        self.catalog_worker = None
        self.loaded_once = False
        self.source, self.category, self.genre, self.topic, self.page = "Hongguo", 0, "", "", 1
        self.mango_statuses = {}
        self.anime_mode = "sub"
        self.query, self.translate_query = "", False
        self.search_dialog = None
        self.series, self.topics, self.has_next = [], [], False
        self.cover_urls = {}
        self.favorite_ids = set()
        self.queued_ids = set()
        self.planned_ids = set()
        self.reveal_queue = False
        self.queue_serial = 0
        self.queue_dialog = None
        self.topic_popup = None
        self.bi_scan=False
        self.clip_pages={}
        self.catalog_total=0
        self.source_states={}
        self.empty_search=False
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        title_bar = QFrame()
        title_bar.setFixedHeight(52)
        title_bar.setObjectName("videoTitleBar")
        headline = QHBoxLayout(title_bar)
        headline.setContentsMargins(16, 5, 16, 5)
        self.heading = QLabel()
        self.set_heading()
        self.heading.setStyleSheet("font-size:15px;font-weight:700")
        headline.addWidget(self.heading)
        headline.addStretch()
        self.link_button = QPushButton("Tải qua link")
        self.link_button.setObjectName("linkButton")
        self.link_button.setAccessibleName("Tải video qua link")
        self.link_button.setFixedSize(154, 34)
        self.link_button.clicked.connect(self.show_links)
        self.link_button.setIcon(action_icon("link"))
        headline.addWidget(self.link_button)
        root.addWidget(title_bar)
        source_bar = QFrame()
        source_bar.setObjectName("videoSourceBar")
        toolbar = QHBoxLayout(source_bar)
        source_bar.setFixedHeight(52)
        toolbar.setContentsMargins(8, 5, 8, 5)
        toolbar.setSpacing(5)
        self.sources = {}
        for source in ("Hongguo", "Huolong", "MangoTV", "WeTV", "iQIYI", "DramaBox",
                       "Anime", "Phim truyền hình", "Douyin", "BiliBili", "Xiaohongshu"):
            button = QPushButton()
            button.setToolTip(source)
            button.setAccessibleName(source)
            button.setFixedSize(40, 38)
            button.setObjectName("videoSourceButton")
            category_marks = {"DramaBox":"dramabox","Anime":"anime","Phim truyền hình":"genre-tv"}
            source_icon = action_icon(category_marks[source]) if source in category_marks else QIcon(str(ICON_DIR / (source + ".png")))
            source_icon.addPixmap(source_icon.pixmap(96, 96), QIcon.Mode.Disabled)
            button.setIcon(source_icon)
            button.setIconSize(QSize(23, 23))
            button.setCheckable(True)
            button.setChecked(source == self.source)
            button.setEnabled(source in ("Hongguo", "Huolong", "MangoTV", "WeTV", "iQIYI", "DramaBox", "Anime", "Phim truyền hình", "Douyin", "BiliBili", "Xiaohongshu",
                                         "Internet Archive", "Wikimedia Commons"))
            button.clicked.connect(lambda _, name=source: self.select_source(name))
            toolbar.addWidget(button)
            self.sources[source] = button
        toolbar.addStretch()
        queue = self.queue_button = QueueButton()
        queue.clicked.connect(self.show_queue)
        toolbar.addWidget(queue)
        followed = QPushButton("Theo dõi phim")
        heart = QPixmap(32, 32)
        heart.fill(Qt.transparent)
        pen = QPainter(heart)
        pen.setRenderHint(QPainter.Antialiasing)
        pen.setPen(QPen(QColor("#ef7596"), 2.5))
        path = QPainterPath()
        path.moveTo(16, 26)
        path.cubicTo(-8, 10, 8, 0, 16, 10)
        path.cubicTo(24, 0, 40, 10, 16, 26)
        pen.drawPath(path)
        pen.end()
        followed.setIcon(QIcon(heart))
        followed.clicked.connect(self.show_favorites)
        toolbar.addWidget(followed)
        self.updates_button=QPushButton(action_icon("bell"),"")
        self.updates_button.setFixedSize(36,36)
        self.updates_button.setToolTip("Thông báo tập mới")
        self.updates_button.setAccessibleName("Thông báo tập mới")
        self.updates_button.clicked.connect(lambda:self.request({"action":"follow-updates"},self.show_updates))
        self.updates_button.hide()
        self.find_button = find = QPushButton("Tìm kiếm")
        find.setIcon(action_icon("search"))
        find.setAccessibleName("Mở tìm kiếm và bộ lọc của nền tảng đang chọn")
        find.clicked.connect(self.search_now)
        toolbar.addSpacing(6)
        toolbar.addWidget(find)
        log = QPushButton("Nhật ký")
        log.clicked.connect(self.show_log)
        log.setIcon(action_icon("guide"))
        for tool, width in [(followed,141), (find,101), (log,97)]:
            tool.setObjectName("toolbarAction")
            tool.setFixedSize(width, 37)
            tool.setIconSize(QSize(18, 18))
            tool.setStyleSheet("font-weight:600" if tool != log else "border-radius:9px")
        toolbar.addWidget(log)
        from PySide6.QtWidgets import QSizePolicy
        source_bar.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed)
        self.source_tools = ((followed,141),(find,101),(log,97))
        self.compact_catalog = False
        for tool,_ in self.source_tools:
            tool.setToolTip(tool.text())
            if not tool.accessibleName():tool.setAccessibleName(tool.text())
        strip = QHBoxLayout()
        strip.setContentsMargins(14, 10, 14, 0)
        strip.addWidget(source_bar)
        root.addLayout(strip)
        body = QVBoxLayout()
        body.setContentsMargins(14, 7, 14, 7)
        body.setSpacing(9)
        root.addLayout(body, 1)
        filter_bar = QFrame()
        filter_bar.setObjectName("videoFilterBar")
        filter_bar.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed)
        self.filters = QHBoxLayout(filter_bar)
        self.filters.setContentsMargins(12, 5, 12, 5)
        self.filters.setSpacing(7)
        body.addWidget(filter_bar)
        self.dy_count = QLabel()
        self.dy_again = QPushButton("Quét kênh khác")
        self.dy_again.setIcon(action_icon("search"))
        self.dy_again.clicked.connect(self.show_links)
        self.dy_again.hide()
        counts = QHBoxLayout()
        counts.addWidget(self.dy_count,1)
        counts.addWidget(self.dy_again)
        body.addLayout(counts)
        self.dy_heading = QPushButton()
        self.dy_heading.setFixedHeight(30)
        self.dy_heading.setStyleSheet("text-align:left;border:1px solid #27354c;background:#131b2a;border-radius:7px;padding:0 10px;font-weight:600")
        self.dy_heading.setToolTip("Tìm video Douyin (Ctrl+F)")
        self.dy_heading.setShortcut("Ctrl+F")
        self.dy_heading.clicked.connect(self.dy_search)
        self.dy_count.hide()
        self.dy_heading.hide()
        body.addWidget(self.dy_heading)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.viewport().setObjectName("catalogViewport")
        self.container = QWidget()
        self.container.setObjectName("catalogBody")
        self.grid = QGridLayout(self.container)
        self.grid.setContentsMargins(2, 3, 2, 3)
        self.grid.setSpacing(10)
        self.grid.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.scroll.setWidget(self.container)
        body.addWidget(self.scroll, 1)
        self.layout_timer = QTimer(self)
        self.layout_timer.setSingleShot(True)
        self.layout_timer.timeout.connect(self.refresh_cards)
        pager = QHBoxLayout()
        pager.setSpacing(4)
        pager.addStretch()
        self.prev = QPushButton("Trang trước")
        self.prev.setIcon(action_icon("tab-scroll-left"))
        self.prev.setFixedSize(112,32)
        self.prev.setObjectName("videoPagerButton")
        self.prev.clicked.connect(lambda: self.change_page(-1))
        pager.addWidget(self.prev)
        self.page_label = QLabel("Trang 1 · 0 phim")
        self.page_label.setObjectName("videoPageLabel")
        self.page_label.setMinimumWidth(122)
        self.page_label.setMargin(0)
        self.page_label.setContentsMargins(12,0,12,0)
        self.page_label.setFixedHeight(32)
        self.page_label.setAlignment(Qt.AlignCenter)
        pager.addWidget(self.page_label)
        self.next = QPushButton("Trang sau")
        self.next.setLayoutDirection(Qt.LeftToRight)
        self.next.setIcon(action_icon("tab-scroll-right"))
        self.next.setFixedSize(102,32)
        self.next.setObjectName("videoPagerButton")
        self.next.clicked.connect(lambda: self.change_page(1))
        pager.addWidget(self.next)
        pager.addStretch()
        self.source_page = QPushButton("Trang nguồn")
        self.source_page.setIcon(action_icon("open"))
        self.source_page.setFixedSize(128,36)
        self.source_page.clicked.connect(lambda:QDesktopServices.openUrl(
            QUrl("https://www.tvmaze.com" if self.source=="Phim truyền hình" else "https://hianime.fm/" if self.source=="Anime" else "https://www.dramaboxdb.com/vi" if self.source=="DramaBox" else "https://www.iq.com/film-library?chnid="+str((2,2,1,4)[self.category]) if self.source=="iQIYI" else "https://wetv.vip/en/explore" if self.source in ("WeTV","iQIYI","DramaBox","Anime","Phim truyền hình") else "https://www.mgtv.com/lib/"+str((2,2,3,50)[self.category]))))
        self.source_page.hide()
        pager.addWidget(self.source_page)
        body.addLayout(pager)
        self.status = QLabel()
        self.status.setStyleSheet("color:#a4b8dc")
        self.status.setWordWrap(True)
        self.status.hide()
        body.addWidget(self.status)
        self.loading_dialog = SourceLoading(self)
        self.loading_dialog.stopped.connect(self.cancel_catalog_load)
        self.episode_loading = SourceLoading(self)
        self.episode_loading.setWindowTitle("Đang tải danh sách tập")
        self.episode_loading.stopped.connect(self.cancel_episode_load)
        self.episode_worker = None
        self.rebuild_filters()
        self.catalog_pending = False

    def showEvent(self, event):
        super().showEvent(event)
        if not self.loaded_once:
            self.loaded_once = True
            QTimer.singleShot(0, lambda: self.load() if not self.catalog_serial else None)
        elif self.catalog_pending:
            self.loading_dialog.show_centered("Đang lấy danh sách video…")

    def hideEvent(self, event):
        self.loading_dialog.hide()
        super().hideEvent(event)

    def request(self, payload, callback, progress=None):
        self.serial += 1
        serial = self.serial
        worker = Query(serial, self.exe, payload)
        self.workers.append(worker)
        if progress:
            worker.progress.connect(progress)
        worker.done.connect(lambda number, result: callback(result))
        worker.finished.connect(lambda: self.workers.remove(worker) if worker in self.workers else None)
        worker.start()
        return worker

    def set_heading(self, label=None):
        self.heading.setText('Tải video &nbsp; <span style="color:#b6bdff;font-size:14px;font-weight:600">· &nbsp;' + (label or self.source) + '</span>')

    dy_topics = ("Trang chủ","Bài giảng","Trò chơi","Anime hoạt hình","Âm nhạc","Phim ảnh",
                 "Ẩm thực","Kiến thức","Kịch ngắn","Đời sống Vlog","Thể thao","Du lịch",
                 "Gia đình","Động vật","Nông thôn","Ô tô","Làm đẹp thời trang")

    def dy_filters(self):
        bar = self.filters.parentWidget()
        self.dy_again.setVisible(bool(self.dy_url))
        self.set_heading()
        if self.dy_url:
            self.set_heading("Tải qua link")
            bar.hide()
            return
        bar.setFixedHeight(52)
        bar.show()
        self.filters.addWidget(QLabel("Chủ đề"))
        strip = QScrollArea()
        strip.setFixedHeight(38)
        strip.setFrameShape(QFrame.NoFrame)
        strip.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        strip.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0,0,0,0)
        layout.setSpacing(6)
        for i, label in enumerate(self.dy_topics):
            chip = QPushButton(label)
            chip.setObjectName("videoFilterButton")
            chip.setCheckable(True)
            chip.setChecked(i==self.category and not self.dy_url)
            chip.setFixedSize(chip.fontMetrics().horizontalAdvance(label)+34,32)
            chip.clicked.connect(lambda _, index=i: self.dy_scan(index))
            layout.addWidget(chip)
        row.adjustSize()
        strip.setWidget(row)
        left, right = QPushButton("‹"), QPushButton("›")
        for button, step in ((left,-1),(right,1)):
            button.setFixedSize(32,32)
            button.clicked.connect(lambda _, s=step: strip.horizontalScrollBar().setValue(
                strip.horizontalScrollBar().value()+s*max(180,strip.width()-90)))
        self.filters.addWidget(left)
        self.filters.addWidget(strip,1)
        self.filters.addWidget(right)
        def update_arrows(low, high):
            left.setVisible(high>0)
            right.setVisible(high>0)
            strip.ensureWidgetVisible(layout.itemAt(self.category).widget(),20,0)
        strip.horizontalScrollBar().rangeChanged.connect(update_arrows)
        update_arrows(0,strip.horizontalScrollBar().maximum())

    def dy_scan(self, index=0, url=""):
        self.page, self.category, self.dy_url, self.query = 1,index,url,""
        self.dy_items, self.dy_more = [],False
        self.rebuild_filters()
        self.load()

    def dy_search(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Tìm video · Douyin")
        dialog.resize(680,200)
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(22,16,22,16)
        heading = QLabel("Tìm video Douyin")
        heading.setStyleSheet("font-size:22px;font-weight:700")
        layout.addWidget(heading)
        edit = QLineEdit(self.query)
        edit.setPlaceholderText("Nhập từ khóa hoặc dán liên kết Douyin…")
        edit.setClearButtonEnabled(True)
        action = QPushButton("Tìm video")
        action.setIcon(action_icon("search"))
        action.setDefault(True)
        row = QHBoxLayout()
        row.addWidget(edit,1)
        row.addWidget(action)
        layout.addLayout(row)
        layout.addWidget(QLabel("Từ khóa tìm trong danh sách video đã quét. Liên kết dùng để quét video hoặc trang cá nhân."))
        close = QPushButton("Đóng")
        close.clicked.connect(dialog.reject)
        layout.addWidget(close,0,Qt.AlignRight)
        action.clicked.connect(dialog.accept)
        if dialog.exec()!=QDialog.Accepted or self.source!="Douyin":
            return
        text = edit.text().strip()
        if re.search(r"https?://",text,re.I):
            self.dy_scan(url=text)
        else:
            self.query, self.page = text,1
            self.dy_filter_items()

    def dy_filter_items(self):
        import unicodedata
        def fold(text):
            return "".join(c for c in unicodedata.normalize("NFD",text.casefold().replace("đ","d"))
                           if not unicodedata.combining(c))
        tokens = fold(self.query).split()
        self.series = []
        for item in self.dy_items:
            haystack = fold(" ".join(item.get(k) or "" for k in ("title","original","author","id","address")))
            if all(t in haystack for t in tokens):
                self.series.append(item)
        self.status.hide()
        self.refresh_cards()

    def dy_cards(self):
        total = len(self.series)
        pages = max(1,(total+15)//16)
        self.dy_count.setText(f"{total} video phù hợp / {len(self.dy_items)} video đã quét"
                              if self.query else f"{total} video Douyin")
        if self.dy_url and not self.query:
            self.dy_count.setText(f"Kết quả quét kênh · {total} video")
        self.dy_heading.setText("Kết quả tìm kiếm · Douyin" if self.query else
             "Video Douyin · "+("Liên kết" if self.dy_url else self.dy_topics[self.category]))
        self.dy_heading.setShortcut("Ctrl+F")
        visible_count = len(self.series[(self.page-1)*16:self.page*16]) if self.dy_url else total
        self.page_label.setText(f"Trang {self.page} / {pages} · {visible_count} video")
        self.prev.setEnabled(self.page>1)
        self.next.setEnabled(self.page<pages or (self.dy_more and not self.query))
        size = self.scroll.viewport().size()
        width = max(72,min(200,(size.width()-88)//8,int((size.height()-94)/2/1.46)))
        self.grid.setContentsMargins(max(2,(size.width()-8*width-84)//2),0,2,0)
        for i,item in enumerate(self.series[(self.page-1)*16:self.page*16]):
            card = Card(item,self.network,width,False,True,item["id"] in self.queued_ids)
            card.heart.hide()
            card.selected.connect(self.download_generic)
            card.queued.connect(self.clip_queue)
            self.grid.addWidget(card,i//8,i%8)
        self.scroll.verticalScrollBar().setValue(0)

    def bili_filters(self):
        labels = ("Tất cả","Hoạt hình","Phim ảnh","Trò chơi","Âm nhạc","Đời sống","Ẩm thực","Kiến thức","Công nghệ","Giải trí")
        marks = ("kind_all","anime","mango-film","kind_game","kind_music","kind_life",
                 "kind_food","kind_knowledge","kind_tech","kind_featured")
        if self.source=="Xiaohongshu":
            labels=("Tất cả","Phim ảnh","Thời trang","Làm đẹp","Ẩm thực","Du lịch","Đời sống","Trò chơi","Thể thao","Tình cảm")
            marks=("kind_all","mango-film","kind_highlights","kind_featured","kind_food","kind_travel","kind_life","kind_game","kind_trending","dramabox")
        panel = self.filters.parentWidget()
        panel.setFixedHeight(52)
        panel.show()
        self.find_button.setText("" if self.compact_catalog else "Nhập link" if self.bi_scan else "Tìm kiếm")
        if self.bi_scan:
            self.set_heading("Tải qua link")
            self.bi_count=QLabel("Đang quét…")
            self.filters.addWidget(self.bi_count,1)
            if self.source=="Links" and self.public_source in ("Facebook","TikTok"):
                from urllib.parse import quote
                base="https://www.facebook.com/search/videos/?q=" if self.public_source=="Facebook" else "https://www.tiktok.com/search/video?q="
                web=QPushButton(action_icon("open"),"Tìm trên "+self.public_source)
                web.clicked.connect(lambda _,url=base+quote(self.query,safe=""):QDesktopServices.openUrl(QUrl(url)))
                self.filters.addWidget(web)
            again=QPushButton(action_icon("search"),"Quét kênh khác")
            again.clicked.connect(self.show_links)
            self.filters.addWidget(again)
            return
        self.set_heading()
        self.filters.addWidget(QLabel("Thể loại"))
        strip=QScrollArea()
        strip.setFrameShape(QFrame.NoFrame)
        strip.setFixedHeight(36)
        strip.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        strip.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        row=QWidget()
        layout=QHBoxLayout(row)
        layout.setContentsMargins(0,0,0,0)
        layout.setSpacing(6)
        for i,(label,mark) in enumerate(zip(labels,marks)):
            button=QPushButton(action_icon(mark),label)
            button.setObjectName("videoFilterButton")
            button.setIconSize(QSize(23,23))
            button.setCheckable(True)
            button.setChecked(self.category==i)
            button.ensurePolished()
            button.setFixedSize(button.fontMetrics().horizontalAdvance(label)+57,34)
            button.clicked.connect(lambda _,index=i:self.bili_open("",index))
            layout.addWidget(button)
        row.adjustSize()
        strip.setWidget(row)
        left,right=QPushButton("‹"),QPushButton("›")
        for button,delta in ((left,-1),(right,1)):
            button.setFixedSize(30,32)
            button.clicked.connect(lambda _,d=delta:strip.horizontalScrollBar().setValue(strip.horizontalScrollBar().value()+d*320))
        self.filters.addWidget(left)
        self.filters.addWidget(strip,1)
        self.filters.addWidget(right)
        def arrows(low,high):
            left.setVisible(high>0)
            right.setVisible(high>0)
            strip.ensureWidgetVisible(layout.itemAt(self.category).widget(),10,0)
        strip.horizontalScrollBar().rangeChanged.connect(arrows)
        arrows(0,0)
        if self.query:
            term=QLabel()
            term.setTextFormat(Qt.PlainText)
            term.setText(term.fontMetrics().elidedText(f'Tìm “{self.query}”',Qt.ElideRight,180))
            term.setToolTip(self.query)
            self.filters.addWidget(term)
            reset=QPushButton(action_icon("refresh"),"Xóa bộ lọc")
            reset.clicked.connect(lambda:self.bili_open(""))
            self.filters.addWidget(reset)

    def bili_open(self,query,index=0,scan=False):
        self.clip_pages={}
        self.bi_scan=scan
        self.category,self.page,self.query=index,1,query
        self.rebuild_filters()
        self.load()

    def bili_resolve(self,url):
        if self.catalog_worker and self.catalog_worker.isRunning():
            self.catalog_worker.cancel()
        self.catalog_serial+=1
        serial=self.catalog_serial
        self.loading_dialog.show_centered("Đang lấy thông tin video…","BiliBili")
        def resolved(result):
            if serial!=self.catalog_serial:return
            self.loading_dialog.hide()
            if result.get("series"):
                self.download_generic(result["series"][0])
            else:
                QMessageBox.warning(self,"BiliBili",result.get("error") or "Không tìm thấy video.")
        self.catalog_worker=self.request(dict(action="bili-page",query=url),resolved)

    def clip_queue(self,item):
        if item["id"] in self.queued_ids:
            self.request({"action":"queue-remove-group","groupKey":"Video:"+item["address"]},
                         lambda r:self.refresh_queue() if r.get("ok") else QMessageBox.warning(self,self.source,r.get("error","")))
        else:
            self.download_generic(item,False)

    def select_source(self, source, load=True):
        if self.source in (*SOURCES,"BiliBili","Xiaohongshu") and not self.bi_scan and not self.catalog_pending:
            self.source_states[self.source]=(self.category,self.genre,self.topic,self.page,self.query,
                                              self.topics,self.series,self.has_next,self.empty_search,self.catalog_total,self.translate_query,self.history.active,time.monotonic())
        self.empty_search=False
        self.catalog_total=0
        self.series,self.has_next=[],False
        self.page_label.setToolTip("")
        self.catalog_serial+=1
        self.catalog_pending=False
        self.pending_window=None
        if self.catalog_worker and self.catalog_worker.isRunning():
            self.catalog_worker.cancel()
        self.loading_dialog.hide()
        self.clip_pages={}
        self.public_source=""
        self.bi_scan=source=="Links"
        self.dy_url, self.dy_items, self.dy_more = "",[],False
        self.find_button.setText("" if self.compact_catalog else "Tìm kiếm")
        self.find_button.setVisible(source not in ("Douyin","Xiaohongshu"))
        self.dy_heading.setVisible(source=="Douyin")
        self.dy_count.setVisible(source=="Douyin")
        self.dy_again.hide()
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded if source=="Douyin" else Qt.ScrollBarAlwaysOff)
        self.source_page.setVisible(source in ("MangoTV","WeTV","iQIYI","DramaBox","Anime","Phim truyền hình"))
        self.grid.setHorizontalSpacing(12 if source in ("Douyin","MangoTV","WeTV","iQIYI","DramaBox","Anime","Phim truyền hình") else 10)
        self.grid.setContentsMargins(2,0 if source in ("MangoTV","WeTV","iQIYI","DramaBox","Anime","Phim truyền hình") else 3,2,0 if source in ("MangoTV","WeTV","iQIYI","DramaBox","Anime","Phim truyền hình") else 3)
        self.page_label.setMinimumWidth(90 if source in ("MangoTV","WeTV","iQIYI","DramaBox","Anime","Phim truyền hình") else 122)
        self.page_label.setStyleSheet("background:transparent;border:0;padding:0;font-size:13px" if source in ("MangoTV","WeTV","iQIYI","DramaBox","Anime","Phim truyền hình") else "")
        self.next.setLayoutDirection(Qt.LeftToRight)
        self.grid.setAlignment(Qt.AlignTop|Qt.AlignLeft)
        for btn,width in ((self.prev,120),(self.next,110)):
            btn.setFixedSize(width if source in ("MangoTV","WeTV","iQIYI","DramaBox","Anime","Phim truyền hình") else width-8,36 if source in ("MangoTV","WeTV","iQIYI","DramaBox","Anime","Phim truyền hình") else 32)
        self.source, self.category, self.genre, self.topic, self.page = source, 0, "", "", 1
        self.query = ""
        self.topics = []
        restored=self.source_states.get(source) if load else None
        if restored and time.monotonic()-restored[-1]>=600:restored=None
        if restored:
            (self.category,self.genre,self.topic,self.page,self.query,self.topics,
             self.series,self.has_next,self.empty_search,self.catalog_total,self.translate_query,self.history.active,_)=restored
        self.favorite_ids.clear()
        for name, button in self.sources.items(): button.setChecked(name == source)
        self.set_heading()
        self.rebuild_filters()
        if restored and (self.series or self.empty_search):
            self.status.hide()
            self.refresh_queue()
            self.refresh_cards()
            if source in ("Hongguo","Huolong","MangoTV","WeTV","iQIYI","DramaBox","Anime","Phim truyền hình"):
                self.request(dict(action="favorites",source=source),
                             lambda r:self.favorites_loaded(r) if source==self.source else None)
        elif load:
            self.load()

    def rebuild_filters(self):
        while self.filters.count():
            item = self.filters.takeAt(0)
            if item.widget():
                item.widget().hide()
                item.widget().deleteLater()
        if self.source in ("BiliBili","Xiaohongshu","Links"):return self.bili_filters()
        if self.source=="Douyin":return self.dy_filters()
        labels = ["Mạn kịch", "Phim người thật", "Phim AI"] if self.source == "Hongguo" else (
            ["Tất cả", "Huyền huyễn", "Đô thị", "Cổ trang", "Tình cảm", "Huyền nghi"]
            if self.source == "Huolong" else ["Tất cả", "Phim bộ", "Phim lẻ", "Anime"] if self.source in ("MangoTV","WeTV","iQIYI","DramaBox","Anime","Phim truyền hình") else [])
        if self.source=="DramaBox":
            labels = ["Tất cả","Phim đáng xem","Đang hot","Tuyển chọn","Lồng tiếng Việt"]
        current = self.category if self.source in ("Hongguo","MangoTV","WeTV","iQIYI","DramaBox","Anime","Phim truyền hình") else int(self.genre or "0")
        self.filters.parentWidget().setFixedHeight(54 if self.source != "Huolong" else 46)
        self.filters.parentWidget().setVisible(bool(labels))
        if self.source=="Anime":
            current=3
        elif self.source=="Phim truyền hình":
            current=1
        if labels:
            section = QLabel("Thể loại")
            section.setStyleSheet("color:#a9bdd9;padding-right:6px")
            self.filters.addWidget(section)
        for index, label in enumerate(labels):
            button = QPushButton(label)
            button.setObjectName("videoFilterButton")
            button.setFixedHeight(34 if self.source != "Huolong" else 30)
            if self.source == "Hongguo":
                button.setIcon(hongguo_category_icon(index))
                button.setIconSize(QSize(23, 23))
                button.ensurePolished()
                bold = button.font()
                bold.setBold(True)
                from PySide6.QtGui import QFontMetrics
                button.setMinimumWidth(max((107,149,101)[index], QFontMetrics(bold).horizontalAdvance(label)+53))
            elif self.source == "Huolong":
                key = "all" if index == 0 else str(index)
                button.setIcon(QIcon(str(ICON_DIR / ("HuoGenre-" + key + ".png"))))
                button.setIconSize(QSize(20, 20))
                button.setMinimumWidth((86,129,85,93,108,114)[index])
            elif self.source == "DramaBox":
                button.setIcon(action_icon(("kind_all","kind_featured","kind_trending","kind_highlights","kind_dubbed")[index]))
                button.setIconSize(QSize(24,24))
                button.setMinimumWidth((90,147,111,129,148)[index])
            elif self.source in ("MangoTV","WeTV","iQIYI","Anime","Phim truyền hình"):
                key = ("mango-all", "genre-tv", "mango-film", "genre-animation")[index]
                button.setIcon(action_icon(key))
                button.setIconSize(QSize(22,22))
                button.setFixedWidth((90,102,98,93)[index])
            button.setCheckable(True)
            button.setChecked(index == current)
            if self.compact_catalog and not button.icon().isNull():
                button.setToolTip(label)
                button.setAccessibleName(label)
                button.setText("")
                button.setFixedWidth(42)
                button.setStyleSheet("padding:0")
            button.setEnabled(self.source not in ("Anime","Phim truyền hình"))
            button.clicked.connect(lambda _, i=index: self.select_filter(i))
            self.filters.addWidget(button)
        if self.query and self.source=="Huolong":
            term = QLabel()
            term.setTextFormat(Qt.PlainText)
            term.setText(term.fontMetrics().elidedText(f'Tìm “{self.query}”', Qt.ElideRight, 210))
            term.setToolTip(self.query)
            term.setMinimumWidth(0)
            term.setStyleSheet("padding-left:10px;color:#9aafcc")
            self.filters.addWidget(term, 1)
        else:
            self.filters.addStretch()
        if self.source=="Anime":
            audio=QComboBox()
            audio.addItems(["Anime · Sub","Anime · Dub"])
            audio.setFixedSize(110,34)
            audio.setCurrentIndex(int(self.anime_mode=="dub"))
            audio.setStyleSheet("QComboBox{background:#0e131c;padding-left:9px;color:white;border:1px solid #384e70;border-radius:8px}QComboBox:focus{border-color:#9594ff}")
            audio.currentIndexChanged.connect(self.set_anime_mode)
            self.filters.addWidget(audio)
        if (self.query or self.topic) and self.source in ("Hongguo","Huolong","Anime","Phim truyền hình") and not self.empty_search:
            reset = QPushButton(action_icon("refresh"), "Xóa bộ lọc")
            reset.setObjectName("videoFilterButton")
            reset.setFixedHeight(30)
            reset.clicked.connect(self.clear_search)
            self.filters.addWidget(reset)
        if self.source in ("Hongguo","MangoTV","WeTV","iQIYI","DramaBox","Anime","Phim truyền hình"):
            if self.source in ("MangoTV","WeTV","iQIYI","DramaBox","Anime","Phim truyền hình"):
                self.filters.addWidget(QLabel("Chủ đề  "))
            label = next((topic["label"] for topic in self.topics if topic["slug"] == self.topic), "Tất cả chủ đề" if self.topics or self.source=="Hongguo" else "Đang nạp chủ đề…")
            button = QPushButton(label)
            button.setObjectName("videoTopicButton")
            button.setAccessibleName("Chủ đề phim Hồng quả" if self.source=="Hongguo" else "Chủ đề phim")
            button.setFixedSize(173 if self.source in ("WeTV","iQIYI","DramaBox","Anime","Phim truyền hình") else 181 if self.topics else 144, 30)
            if self.source in ("Anime","Phim truyền hình"):
                button.setFixedWidth(250)
                button.setText("Nguồn chưa hỗ trợ bộ lọc chủ đề")
            button.setEnabled(any(t["slug"] for t in self.topics))
            button.clicked.connect(self.show_topics)
            self.filters.addWidget(button)
            self.topic_button = button

    def set_anime_mode(self,index):
        self.anime_mode="dub" if index else "sub"

    def clear_search(self):
        if self.category:self.topics=[]
        self.category,self.topic,self.genre=0,"",""
        if self.source=="BiliBili":return self.bili_open("")
        self.query = ""
        self.page = 1
        self.rebuild_filters()
        self.load()

    def select_filter(self, index):
        self.query = ""
        if self.source in ("Hongguo","MangoTV","WeTV","iQIYI","DramaBox","Anime","Phim truyền hình"):
            self.category, self.topic = index, ""
            if self.source in ("MangoTV","WeTV","iQIYI","DramaBox","Anime","Phim truyền hình"): self.topics=[]
        else: self.genre = str(index) if index else ""
        self.page = 1
        self.rebuild_filters()
        self.load()

    def show_topics(self):
        if self.topic_popup and shiboken6.isValid(self.topic_popup) and self.topic_popup.isVisible():
            self.topic_popup.close()
            return
        popup = QFrame(self, Qt.WindowType.Popup)
        popup.setObjectName("videoTopicPopup")
        popup.setStyleSheet(STYLE + "QFrame#videoTopicPopup{background:#141c2b;"
                            "border:1px solid #42516b;border-radius:11px}"
                            "QFrame#videoTopicPopup QLineEdit{background:#0d131f;border:1px solid #485a78;"
                            "padding:0px 10px;border-radius:8px}"
                            "QFrame#videoTopicPopup QLineEdit:focus{border-color:#9296ed}")
        self.topic_popup = popup
        layout = QVBoxLayout(popup)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(8)
        header = QHBoxLayout()
        title = QLabel("Chủ đề phim")
        title.setStyleSheet("font-size:14px;font-weight:700")
        header.addWidget(title)
        header.addStretch()
        count = QLabel("%d chủ đề" % sum(bool(t["slug"]) for t in self.topics))
        count.setStyleSheet("color:#9cb4d3")
        header.addWidget(count)
        layout.addLayout(header)
        finder = QLineEdit()
        finder.setPlaceholderText("Tìm chủ đề…")
        layout.addWidget(finder)
        options = QListWidget()
        options.setStyleSheet("QListWidget{background:transparent;border:0;outline:0;padding:4px}"
                              "QListWidget::item{height:34px;border-bottom:1px solid #263047;padding:0 12px;border-radius:6px}"
                              "QListWidget::item:selected{background:#262c55;color:white}"
                              "QListWidget::item:hover{background:#293754}"
                              "QScrollBar:vertical{width:4px;background:#111827}"
                              "QScrollBar::handle:vertical{background:#334563;min-height:30px}")
        finder.setAccessibleName("Tìm chủ đề")
        finder.setClearButtonEnabled(True)
        options.setAccessibleName("Danh sách chủ đề")
        options.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        options.setMouseTracking(True)
        finder.setFixedHeight(32)
        empty=QLabel("Không tìm thấy chủ đề.")
        empty.setAlignment(Qt.AlignCenter)
        layout.addWidget(empty,1)
        def render():
            from catalog_search import folded
            key=folded(finder.text())
            options.clear()
            current=None
            for topic in self.topics:
                if key not in folded(topic["label"]):continue
                item=QListWidgetItem(topic["label"],options)
                item.setData(Qt.UserRole,topic["slug"])
                if self.topic==topic["slug"]:
                    item.setIcon(action_icon("check"))
                    current=item
            count.setText(f"{options.count()}/{len(self.topics)} mục" if key else
                          f"{sum(bool(t['slug']) for t in self.topics)} chủ đề")
            options.setVisible(bool(options.count()))
            empty.setVisible(not options.count())
            current=current or options.item(0)
            if current:
                options.setCurrentItem(current)
                options.scrollToItem(current)
        layout.addWidget(options,1)
        def select(item):
            if item is None or not popup.isVisible():return
            self.query=""
            self.topic,self.page=item.data(Qt.UserRole),1
            popup.close()
            self.rebuild_filters()
            self.load()
        finder.textChanged.connect(render)
        finder.returnPressed.connect(lambda:select(options.currentItem()))
        QShortcut(QKeySequence("Down"),finder,activated=options.setFocus,context=Qt.WidgetShortcut)
        QShortcut(QKeySequence("Esc"),popup,activated=popup.close)
        options.itemClicked.connect(select)
        options.itemActivated.connect(select)
        render()
        button=self.topic_button
        anchor=button.mapToGlobal(QPoint())
        bounds=button.screen().availableGeometry()
        below=bounds.bottom()-anchor.y()-button.height()-3
        above=anchor.y()-bounds.top()-4
        w=min(bounds.width(),max(300,button.width()))
        h=min(375,91+36*len(self.topics),max(above,below))
        x=max(bounds.left(),min(anchor.x()+button.width()-w,bounds.right()-w+1))
        y=anchor.y()+button.height()+4 if below>=h else anchor.y()-h-4
        popup.setGeometry(x,y,w,h)
        popup.setAttribute(Qt.WA_DeleteOnClose)
        popup.show()
        finder.setFocus()

    def search_now(self):
        if self.source in ("BiliBili","Xiaohongshu","Links") and self.bi_scan:return self.show_links()
        dialog = QDialog(self)
        movie = self.source == "Hongguo"
        expanded=self.source in ("MangoTV","WeTV","iQIYI","DramaBox","Anime","Phim truyền hình")
        caption = "Tìm phim" if movie else "Tìm video"
        dialog.setWindowTitle(caption + (" · Mở rộng · " if expanded else " · ") + self.source)
        dialog.setStyleSheet(STYLE + """
            QDialog {background:#0e121b}
            QPushButton {background:#212e43;border:1px solid #394e6e;font-size:13px;padding:0}
            QPushButton:hover {background:#304262}
            QPushButton#searchSubmit {background:#5954ec;color:white;font-weight:700;border-color:#888cff}
            QLineEdit {background:#141c2a;border:1px solid #3b4c67;border-radius:9px;padding:0 11px;font-size:13px}
            QLineEdit:focus {border-color:#829ada}
        """)
        dialog.resize(680, 165)
        if movie:
            dialog.setMinimumWidth(680)
            dialog.setWindowModality(Qt.ApplicationModal)
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(22, 19 if movie else 18, 22, 18)
        layout.setSpacing(13)
        heading = QLabel("Tìm phim trên "+self.source if self.source in ("MangoTV","WeTV","iQIYI","DramaBox","Anime","Phim truyền hình") else caption + " " + self.source)
        heading.setStyleSheet("font-size:22px;font-weight:700")
        heading.setFixedHeight(28)
        layout.addWidget(heading)
        row = QHBoxLayout()
        row.setSpacing(13)
        name = QLineEdit(self.query)
        if movie:name.setAccessibleName("Tên phim, mã bộ hoặc link chia sẻ")
        name.setFixedHeight(38)
        name.setClearButtonEnabled(True)
        name.setPlaceholderText(f"Nhập tên phim trên {self.source}…" if expanded else
            "Nhập tên phim, mã bộ hoặc dán link chia sẻ…" if movie else
            "Nhập tên phim gốc, mã bộ hoặc dán link chia sẻ Huolong…" if self.source=="Huolong" else
            "Dán link video để tải ngay · link kênh BiliBili để quét…" if self.source=="BiliBili" else
            "Nhập tên video, mã bộ hoặc link nguồn…")
        row.addWidget(name, 1)
        translate = None
        if self.source in ("Hongguo", "Huolong", "MangoTV", "WeTV", "iQIYI","DramaBox","BiliBili"):
            translate = QPushButton("Dịch sang tiếng Trung")
            translate.setIcon(action_icon("translate"))
            translate.setAccessibleName("Dịch từ khóa tìm kiếm sang tiếng Trung")
            translate.setFixedSize(183, 36)
            translate.setAutoDefault(False)
            translate.setToolTip("Điền bản dịch vào ô tìm kiếm để bạn kiểm tra trước khi tìm")
            row.addWidget(translate)
        submit = QPushButton("Tìm phim" if movie else "Tìm video" if self.source in ("MangoTV","WeTV","iQIYI","DramaBox","Anime","Phim truyền hình") else "Tìm / Quét")
        submit.setIcon(action_icon("search"))
        submit.setObjectName("searchSubmit")
        submit.setFixedSize(112 if movie else 121, 36)
        submit.setDefault(True)
        submit.clicked.connect(dialog.accept)
        row.addWidget(submit)
        if self.source in ("MangoTV","WeTV","iQIYI","DramaBox","Anime","Phim truyền hình"):
            hint = QLabel(f"Tìm trực tiếp trên {self.source}. Nhập tên gốc hoặc tên Việt đã hiển thị. Tìm kiếm sẽ đưa thể loại và chủ đề về Tất cả.")
            hint.setWordWrap(True)
            hint.setStyleSheet("color:#9bb8df")
            layout.addWidget(hint)
        layout.addLayout(row)
        if translate is not None:
            status=QLabel()
            status.setTextFormat(Qt.PlainText)
            status.setWordWrap(True)
            status.hide()
            layout.addWidget(status)
            translate.clicked.connect(lambda:self.translate_search_text(name,translate,submit,status))
            def stop_translation(*_):
                status.hide()
                worker=getattr(name,"translation_worker",None)
                name.translation_worker=None
                if worker and shiboken6.isValid(worker) and worker.isRunning():
                    worker.cancel()
            dialog.finished.connect(stop_translation)
        if self.source=="BiliBili":name.selectAll()
        if expanded:
            dialog.resize(680,232 if self.source in ("Anime","Phim truyền hình") else 216)
            name.setClearButtonEnabled(True)
            name.selectAll()
        close = QPushButton("Đóng")
        close.setFixedSize(61, 36)
        close.setAutoDefault(False)
        close.clicked.connect(dialog.reject)
        layout.addWidget(close, 0, Qt.AlignRight)
        name.setFocus()
        accepted = dialog.exec() == QDialog.Accepted
        query = name.text().strip()
        dialog.deleteLater()
        if accepted:
            self.apply_search(query)

    def apply_search(self,query):
        if self.source=="Douyin":
            self.query,self.page=query,1
            self.dy_filter_items()
            return
        if self.source=="BiliBili":
            if re.match(r"^(?:BV[\w]{10}|av\d+)(?:\?p=\d+)?$|^https?://(?:(?:www\.|m\.)?bilibili\.com/video/|b23\.tv/)",query):
                self.bili_resolve(query)
            else:
                self.bili_open(query,scan=bool(re.match(r"https?://space\.bilibili\.com/",query)))
            return
        if self.open_direct_search(query):
            return
        self.query = query
        self.page = 1
        if self.source in ("Huolong", "Hongguo"):
            self.rebuild_filters()
        if self.source in ("MangoTV","WeTV","iQIYI","DramaBox","Anime","Phim truyền hình"):
            if self.category:self.topics=[]
            self.category,self.topic=0,""
            self.rebuild_filters()
        self.page = 1
        self.load()

    @staticmethod
    def manju_link(url):
        try:
            parsed = urlsplit(url)
            host = (parsed.hostname or "").rstrip(".").lower()
            return host == "hainanyuyue.com" or host.endswith(".hainanyuyue.com")
        except ValueError:
            return False

    def open_direct_search(self, query):
        if self.manju_link(query):
            params = parse_qs(urlsplit(query).query)
            sid = next((v for key in ("series_id","book_id") for v in params.get(key,[]) if re.fullmatch(r"[0-9]{8,24}",v)),None)
            if not sid:
                self.request({"action":"links-validate","text":query},lambda r:self.links_validated(query,r))
                return True
            if self.source != "Hongguo":self.select_source("Hongguo",load=False)
            query = sid
        patterns = {
            "Hongguo": r"(?:^|series_id=|/player/)(\d{8,24})(?:$|[/?&#\s])",
            "Huolong": r"(?:^|cid=|/cover/)([a-zA-Z0-9]{15})(?:$|[/?&#\s])",
        }
        source = self.source
        if source not in patterns:
            return False
        match = re.search(patterns[source], query)
        if not match:
            return False
        sid = match.group(1)
        self.catalog_serial += 1
        serial = self.catalog_serial
        if self.catalog_worker:
            self.catalog_worker.cancel()
        self.catalog_pending = True
        self.loading_dialog.show_centered("Đang lấy danh sách tập…")
        def found(result):
            if serial != self.catalog_serial or self.source != source:
                return
            self.catalog_pending = False
            self.loading_dialog.hide()
            item = next((row for row in result.get("series", []) if str(row["id"]) == sid), None)
            if not item:
                self.status.setText(result.get("error") or "Không tìm thấy bộ phim theo mã này.")
                self.status.show()
                return
            self.show_episodes(dict(item, source=source, from_search=True), False)
        self.catalog_worker = self.request({"action":source.lower()+"-page", "query":sid, "page":1}, found)
        return True

    def translate_search_text(self, field, button, submit, status):
        if not button.isEnabled():return
        query=field.text().strip()
        def message(text):
            status.setText(text)
            status.show()
        if not query:
            return message("Nhập từ khóa cần dịch trước.")
        if re.search(r"https?://",query,re.I) or re.fullmatch(r"\d{15,22}",query):
            return message("Liên kết và mã video không cần dịch.")
        if len(query)>500:
            return message("Vui lòng nhập từ khóa tối đa 500 ký tự.")
        button.setEnabled(False)
        submit.setEnabled(False)
        message("Đang dịch sang tiếng Trung…")
        def received(result):
            if not shiboken6.isValid(field) or not field.window().isVisible():return
            field.translation_worker=None
            button.setEnabled(True)
            submit.setEnabled(True)
            if field.text().strip()!=query:
                return message("Từ khóa đã thay đổi, giữ nội dung bạn đang nhập.")
            value=result.get("query") if result.get("ok") else None
            if not isinstance(value,str) or not value.strip():
                return message("Chưa dịch được, giữ nguyên từ khóa để bạn thử lại hoặc tìm kiếm.")
            field.setText(value.strip())
            field.setFocus()
            field.selectAll()
            message("Đã dịch sang tiếng Trung. Bấm tìm kiếm để tiếp tục.")
        field.translation_worker=self.request({"action":"translate-search","query":query},received)

    def change_page(self, step):
        if self.source=="Douyin":
            if step<0 or self.page*16<len(self.series):
                self.page = max(1,self.page+step)
                self.refresh_cards()
            elif self.dy_more and not self.query:
                self.load()
            return
        self.page = max(1, self.page + step)
        self.load()

    def load(self):
        if self.catalog_worker and self.catalog_worker.isRunning():
            self.catalog_worker.cancel()
        self.catalog_serial += 1
        self.pending_window = None
        catalog_serial = self.catalog_serial
        self.status.hide()
        self.layout_timer.stop()
        self.catalog_pending = False
        self.catalog_total=0
        self.series, self.has_next = [], False
        self.empty_search=False
        self.refresh_cards()
        self.refresh_queue()
        self.prev.setEnabled(False)
        self.next.setEnabled(False)
        if self.source not in ("Hongguo", "Huolong", "MangoTV", "WeTV", "iQIYI","DramaBox","Anime","Phim truyền hình") and self.source not in ("Douyin","BiliBili","Xiaohongshu","Links") and not self.query:
            self.series = []
            self.refresh_cards()
            self.status.show()
            self.status.setText("Bấm Tìm kiếm để nhập từ khóa hoặc liên kết công khai.")
            self.loading_dialog.hide()
            return
        payload = ({"action": "tv-page" if self.source=="Phim truyền hình" else "anime-page" if self.source=="Anime" else "dramabox-page" if self.source=="DramaBox" else "iqiyi-page" if self.source=="iQIYI" else "wetv-page" if self.source=="WeTV" else "mango-page" if self.source=="MangoTV" else "hongguo-page", "query": self.query, "category": self.category, "topic": self.topic,
                    "page": self.page} if self.source in ("Hongguo","MangoTV","WeTV","iQIYI","DramaBox","Anime","Phim truyền hình") else
                   {"action": "huolong-page", "genre": self.genre, "query": self.query,
                    "translate": self.translate_query, "page": self.page} if self.source == "Huolong" else
                   {"action": "source-page", "source": self.source, "query": self.query, "page": self.page})
        if self.source in ("Xiaohongshu","BiliBili","Links") and self.page in self.clip_pages:
            self.loaded(self.clip_pages[self.page])
            return
        if self.source=="Xiaohongshu":
            payload=dict(action="xhs-page",query=self.query,category=self.category,skip=(self.page-1)*16)
        if self.source=="BiliBili":
            payload=dict(action="bili-page",query=self.query,category=self.category,page=self.page,scan=self.bi_scan)
        if self.source=="Links":
            if self.public_source in ("TikTok","Facebook","Internet Archive","Wikimedia Commons"):
                payload=dict(action="source-page",source=self.public_source,query=self.query,page=self.page)
            else:payload=dict(action="link-page",query=self.query)
        if self.source=="Douyin":
            payload = {"action":"douyin-page","category":self.category,"query":self.dy_url,"skip":len(self.dy_items)}
        stream = None
        if self.source in SOURCES:
            window = self.history.select(payload,self.anime_mode if self.source=="Anime" else "")
            self.pending_window = window
            stream = window.read(payload)
        self.catalog_pending = True
        started = time.monotonic()

        def advance(response=None):
            if catalog_serial != self.catalog_serial:
                return
            try:
                if stream is not None:
                    request = stream.send(response)
                elif response is None:
                    request = payload
                else:
                    self.loaded(response)
                    return
            except StopIteration as done:
                result = done.value
                self.page = result.get("displayPage",payload["page"])
                self.loaded(result)
                return
            if self.isVisible() and response is None:
                self.loading_dialog.show_centered("Đang lấy danh sách video…")
            self.catalog_worker = self.request(request,received)

        def received(result):
            delay = max(0,400-int((time.monotonic()-started)*1000))
            QTimer.singleShot(delay,self,lambda: advance(result))
        advance()

    def restore_catalog(self):
        window = self.pending_window
        if window and window.pages:
            self.page = window.current
            self.loaded(window.pages[self.page-1])
        elif window:
            self.page = 1
            self.refresh_cards()
        self.pending_window = None

    def cancel_catalog_load(self):
        self.catalog_pending = False
        self.catalog_serial += 1
        if self.catalog_worker:
            self.catalog_worker.cancel()
        self.loading_dialog.hide()
        self.restore_catalog()
        self.status.show()
        self.status.setText("Đã dừng tải danh mục.")

    def loaded(self, result):
        self.catalog_pending = False
        self.loading_dialog.hide()
        if not result.get("ok"):
            self.restore_catalog()
            if self.source=="Douyin" and self.dy_items:self.dy_filter_items()
            if self.source=="Links" and self.bi_scan:self.bi_count.setText("Không có kết quả công khai")
            self.status.show()
            self.status.setText(result.get("error", "Không lấy được danh mục."))
            return
        self.pending_window = None
        if self.source=="Douyin":
            previous = len(self.dy_items)
            by_id = {x["id"]:x for x in self.dy_items+result.get("series",[])}
            self.dy_items = list(by_id.values())
            self.dy_more = bool(result.get("hasNext")) and len(self.dy_items)>previous
            if previous and len(self.dy_items)>self.page*16:
                self.page+=1
            self.dy_filter_items()
            return
        if self.source=="Xiaohongshu":
            self.clip_pages[self.page]=result
        elif self.source in ("BiliBili","Links") and self.bi_scan:
            batch=result.get("series",[])
            for start in range(0,len(batch),16):
                self.clip_pages[self.page+start//16]=dict(result,series=batch[start:start+16],
                    hasNext=start+16<len(batch) or result.get("hasNext",False))
            result=self.clip_pages.get(self.page,result)
        self.catalog_total=int(result.get("total") or 0) if self.category and not self.query and self.source in ("MangoTV","iQIYI") else 0
        self.series = result.get("series", [])
        self.empty_search=bool((self.query or self.topic) and not self.series and self.source!="Links")
        if self.source in ("BiliBili","Xiaohongshu","Links") and self.bi_scan:
            missing=result.get("missing",0)
            self.clip_count=sum(len(p.get("series", [])) for p in self.clip_pages.values())
            self.bi_count.setText(f"Kết quả quét kênh · {self.clip_count} video"+(f" · {missing} link không đọc được" if missing else ""))
        for item in self.series:
            key = (self.source, item.get("id"))
            if item.get("cover"):
                self.cover_urls[key] = item["cover"]
            elif key in self.cover_urls:
                item["cover"] = self.cover_urls[key]
        self.has_next = bool(result.get("hasNext"))
        if result.get("topics"):
            self.topics = result["topics"]
            self.rebuild_filters()
        self.refresh_cards()
        if self.source in ("WeTV","MangoTV","iQIYI","DramaBox") and not self.topics:
            self.topic_button.setText("Chưa có chủ đề từ nguồn")
            self.topic_button.setToolTip(result.get("genreError",""))
        excluded=result.get("regionExcluded",0)
        self.status.setVisible(False)
        self.page_label.setToolTip(f"Giới hạn khu vực · Đã ẩn {excluded} bộ Hỏa Long" if excluded else "")
        if result.get("retryPage") or result.get("partialError"):
            self.status.setText(result.get("partialError") or "Chưa có phim mới trong các trang vừa đọc. Hãy thử lại.")
            self.status.show()
        if excluded and not self.series:
            self.status.setText(f"Giới hạn khu vực · Đã ẩn {excluded} bộ Hỏa Long không phát được tại khu vực hiện tại.")
            self.status.show()
        if self.source in ("Hongguo", "Huolong", "MangoTV", "WeTV", "iQIYI","DramaBox","Anime","Phim truyền hình"):
            source = self.source
            self.request({"action": "favorites", "source": source},
                         lambda response: self.favorites_loaded(response) if source == self.source else None)


    def queued_loaded(self, result):
        if result.get("ok"):
            self.mango_statuses={j["url"]:j["status"] for j in result.get("jobs",[]) if j.get("source") in ("MangoTV","WeTV","iQIYI","DramaBox","Anime","Phim truyền hình")}
            self.queue_button.set_count(result["positionCount"])
            queued = {str(item.get("id")) for item in result.get("series", [])
                      if (item.get("source") or "Hongguo") == self.source}
            prefix = self.source + ":"
            self.planned_ids = set()
            self.planned_ids.update(j["groupKey"][len(prefix):] for j in result.get("jobs", [])
                          if j.get("status") != "Hoàn tất" and (j.get("groupKey") or "").startswith(prefix))
            if self.source in ("Douyin","BiliBili","Xiaohongshu"):
                queued.update(j["url"].rstrip("/").split("/")[-1] for j in result.get("jobs",[])
                              if j.get("source")==self.source and j.get("status")!="Hoàn tất")
            if self.source=="Links":
                queued.update(j["url"] for j in result.get("jobs",[]) if j.get("status")!="Hoàn tất")
            queued.update(self.planned_ids)
            if queued != self.queued_ids:
                self.queued_ids = queued
                self.refresh_cards()

    def favorites_loaded(self, result):
        if result.get("ok"):
            self.favorite_ids = {item.get("id") for item in result.get("series", [])}
            self.refresh_cards()

    def show_empty_results(self):
        from catalog_search import chinese_hint
        box=QFrame()
        box.setObjectName("downloadEmptySearch")
        layout=QVBoxLayout(box)
        layout.setSpacing(12)
        layout.addStretch()
        mark=QLabel()
        mark.setPixmap(action_icon("search").pixmap(36,36))
        layout.addWidget(mark,0,Qt.AlignCenter)
        heading=QLabel("Không tìm thấy video")
        heading.setStyleSheet("font-size:20px;font-weight:700")
        layout.addWidget(heading,0,Qt.AlignCenter)
        text="Thử từ khóa khác hoặc quay lại danh mục ban đầu."
        if self.source in ("Hongguo","Huolong","MangoTV","WeTV","iQIYI","BiliBili") and chinese_hint(self.query):
            text+="\nCó thể bạn chưa dịch văn bản tìm kiếm sang tiếng Trung."
        hint=QLabel(text)
        hint.setStyleSheet("color:#a4b8dc")
        hint.setAlignment(Qt.AlignCenter)
        hint.setWordWrap(True)
        layout.addWidget(hint)
        reset=QPushButton(action_icon("refresh"),"Xóa bộ lọc")
        reset.setAccessibleName("Xóa bộ lọc và trở về danh mục video")
        reset.setMinimumSize(180,42)
        reset.setStyleSheet("background:#5754eb;font-weight:700")
        reset.clicked.connect(self.clear_search)
        layout.addWidget(reset,0,Qt.AlignCenter)
        layout.addStretch()
        self.grid.setAlignment(Qt.AlignCenter)
        self.grid.addWidget(box,0,0,Qt.AlignCenter)

    def refresh_cards(self):
        shown = self.series
        focus = self.container.focusWidget()
        focused = next((i for i in range(self.grid.count()) if self.grid.itemAt(i).widget() is focus and focus and focus.hasFocus()),None)
        while self.grid.count():
            item = self.grid.takeAt(0)
            if item.widget():
                item.widget().hide()
                item.widget().deleteLater()
        self.grid.setAlignment(Qt.AlignTop|Qt.AlignLeft)
        if self.source=="Douyin":return self.dy_cards()
        if self.empty_search and not self.series:self.show_empty_results()
        unit = "phim" if self.source == "Hongguo" else "bộ" if self.source in ("MangoTV","WeTV","iQIYI","DramaBox","Anime","Phim truyền hình") else "mục"
        if not self.series:
            self.page_label.setText(f"Trang {self.page} · 0 {unit}")
            self.prev.setEnabled(self.page > 1)
            self.next.setEnabled(self.has_next and self.source=="Huolong")
            return
        viewport = self.scroll.viewport().size()
        ratio = 1/1.52 if self.source in ("MangoTV","WeTV","iQIYI","DramaBox","Anime","Phim truyền hình") else 0.6893203883495146
        best = (0, -16)
        columns = 8
        for candidate in range(1, 17):
            rows = (16 + candidate - 1) // candidate
            cell_width = max(1, (viewport.width() - 1) // candidate)
            cell_height = max(1, (viewport.height() - 1) // rows)
            poster_height = min(cell_height - (47 if self.source in ("MangoTV","WeTV","iQIYI","DramaBox","Anime","Phim truyền hình") else 52), int((cell_width - 12) / ratio))
            score = (poster_height, -(candidate * rows - 16))
            if score > best:
                best, columns = score, candidate
        width = max(50, int(best[0] * ratio))
        if self.source in ("MangoTV","WeTV","iQIYI","DramaBox","Anime","Phim truyền hình"):
            # Keep two rows, their titles and the footer within the viewport.
            rows=(16+columns-1)//columns
            width=min(200,(viewport.width()-4-12*(columns-1))//columns,
                      int(((viewport.height()-10*(rows-1))//rows-41)/1.52))
            width=max(50,width)
        if self.source in ("BiliBili","Xiaohongshu","Links"):
            columns=8
            width=max(60,min(200,(viewport.width()-88)//8,int((viewport.height()-94)/2/1.46)))
            self.grid.setHorizontalSpacing(12)
            self.grid.setContentsMargins(max(2,(viewport.width()-8*width-84)//2),0,2,0)
        if self.source in ("Hongguo","Huolong","MangoTV","WeTV","iQIYI","DramaBox","Anime","Phim truyền hình"):
            compact=self.source in ("Hongguo","Huolong")
            height=1.46 if compact else 1.52
            rows=(16+columns-1)//columns
            width=max(50,min(width,(viewport.width()-12*columns)//columns,
                             int(((viewport.height()-10*(rows-1)-2)//rows-41)/height)))
            # At high DPI a 50 px card cannot even fit the action buttons.
            # Keep both actions and the count readable, scroll down for later rows.
            if width<122 and viewport.height()<485:
                columns=max(1,min(8,(viewport.width()-16)//134))
                width=min(160,max(122,(viewport.width()-16)//columns-12))
                rows=(16+columns-1)//columns
            self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
            self.grid.setHorizontalSpacing(12)
            left=max(2,(viewport.width()-columns*width-(columns-1)*12)//2-(0 if compact else 3))
            top=max(0,(viewport.height()-rows*(round(width*height)+41)-(rows-1)*10)//2) if compact else 0
            self.grid.setContentsMargins(left,top,1,0)
        for index, series in enumerate(shown):
            if self.source in SOURCES:
                key = count_key(dict(series,address=series.get("address","")+"?mode=dub")) if self.source=="Anime" and self.anime_mode=="dub" else count_key(series)
                stamp,count = self.confirmed.get(key,(0,0))
                if time.monotonic()-stamp < 300 and count:
                    apply_count(series,count)
            if self.source=="Links":series=dict(series,link_card=True)
            card = Card(series, self.network, width, series.get("id") in self.favorite_ids,
                        self.source not in ("Hongguo", "Huolong", "MangoTV", "WeTV", "iQIYI","DramaBox","Anime","Phim truyền hình"),
                        str(series.get("id")) in self.queued_ids)
            if self.source in ("Hongguo", "Huolong", "MangoTV", "WeTV", "iQIYI","DramaBox","Anime","Phim truyền hình"):
                card.installEventFilter(self)
                card.selected.connect(self.show_episodes)
                card.queued.connect(self.toggle_queue)
                card.favored.connect(self.toggle_favorite)
            else:
                card.heart.hide()
                card.selected.connect(self.download_generic)
                card.queued.connect(self.clip_queue if self.source in ("BiliBili","Xiaohongshu","Links") else lambda item: self.download_generic(item, False))
            self.grid.addWidget(card, index // columns, index % columns)
        if self.source in ("BiliBili","Xiaohongshu","Links") and self.bi_scan:
            last=max(self.clip_pages,default=self.page)
            pages="…" if self.clip_pages.get(last,{}).get("hasNext") else str(last)
            self.page_label.setText(f"Trang {self.page} / {pages} · {len(shown)} video")
        else:
            suffix=f" / {self.catalog_total:,} bộ trong kho" if self.catalog_total else ""
            self.page_label.setText(f"Trang {self.page} · {len(shown)} {unit}{suffix}")
        self.prev.setEnabled(self.page > 1)
        self.next.setEnabled(self.has_next)
        if self.source not in SOURCES or focused is None:
            self.scroll.verticalScrollBar().setValue(0)
        if shown and self.source in SOURCES and (self.focus_after_load or focused is not None):
            self.grid.itemAt(min(focused or 0,len(shown)-1)).widget().setFocus()
            self.focus_after_load=False

    def eventFilter(self, obj, event):
        from PySide6.QtCore import QEvent
        if isinstance(obj,Card) and event.type()==QEvent.KeyPress and not event.modifiers():
            key=event.key()
            index=self.grid.indexOf(obj)
            if index < 0:return False
            if key in (Qt.Key_Return,Qt.Key_Enter,Qt.Key_Space):
                if not event.isAutoRepeat():obj.selected.emit(obj.series)
                return True
            if key in (Qt.Key_PageDown,Qt.Key_PageUp):
                button=self.next if key==Qt.Key_PageDown else self.prev
                if button.isEnabled() and not self.catalog_pending:
                    self.focus_after_load=True
                    button.click()
                return True
            step=self.grid.columnCount()
            if self.grid.count()>1:
                step=next((i for i in range(1,self.grid.count()) if self.grid.getItemPosition(i)[0]),self.grid.count())
            dest={Qt.Key_Left:index-1,Qt.Key_Right:index+1,Qt.Key_Up:index-step,
                  Qt.Key_Down:index+step,Qt.Key_Home:0,Qt.Key_End:self.grid.count()-1}.get(key)
            if dest is not None:
                if 0<=dest<self.grid.count():
                    target=self.grid.itemAt(dest).widget()
                    target.setFocus(Qt.TabFocusReason)
                    self.scroll.ensureWidgetVisible(target)
                return True
        return super().eventFilter(obj,event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.queue_dialog and self.queue_dialog.transfer:
            self.queue_dialog.transfer.position_bubble()
        compact = event.size().width()<1040
        if compact != self.compact_catalog:
            self.compact_catalog=compact
            for button in self.sources.values():
                button.setFixedWidth(31 if compact else 40)
            for button,width in self.source_tools:
                button.setFixedWidth(36 if compact else width)
                button.setText("" if compact else button.toolTip())
                button.setStyleSheet("padding:0" if compact else "font-weight:600")
            if self.source in SOURCES:
                self.rebuild_filters()
        if self.series:
            self.layout_timer.start(100)

    def show_episodes(self, series, quick=True, refresh=False):
        series = dict(series)
        series["source"] = (series.get("source") or "Hongguo") if "source" in series else self.source
        if series["source"]=="Anime" and "existing" not in series and not series.get("numbers"):
            series["address"]=series["address"].split("?")[0]+("?mode=dub" if self.anime_mode=="dub" else "")
        self.status.setText("Đang lấy danh sách tập…")
        self.episode_loading.show_centered("Đang đọc danh sách tập " + (series.get("title") or "") + "…", series["source"])
        self.episode_worker = self.request({"action": "episodes", "refresh":refresh, "source": series["source"], "id": series.get("id"),
                      "address": series.get("address"), "title": series.get("title")},
                     lambda result: self.episodes_loaded(series, result, quick))

    def cancel_episode_load(self):
        if self.episode_worker:
            self.episode_worker.cancel()
            self.episode_worker = None
        self.episode_loading.hide()
        self.status.show()
        self.status.setText("Đã dừng đọc danh sách tập.")

    def download_generic(self, series, direct=True):
        if direct and self.queue_dialog and self.queue_dialog.running:
            self.show_active_download()
            return
        if series.get("link_card"):
            return self.plan_links([series["address"]],series,direct)
        if series.get("source") in ("Douyin","BiliBili","Xiaohongshu"):
            self.request({"action":"links-add","text":series["address"],"title":series["title"],"duration":series.get("duration",0)},
                         lambda r:self.links_added(r, series, direct))
            return
        output, _ = QFileDialog.getSaveFileName(self, "Lưu video", "video.mp4", "Video MP4 (*.mp4)")
        if output:
            self.request({"action": "links-add", "text": series.get("address"), "output": output}, lambda r: self.links_added(r, series, direct))

    def episodes_loaded(self, series, result, quick):
        self.episode_worker = None
        self.episode_loading.hide()
        if not result.get("ok"):
            QMessageBox.warning(self, "Danh sách tập", result.get("error", "Không lấy được danh sách tập."))
            return
        if series.get("source") in ("MangoTV","WeTV","iQIYI","DramaBox","Anime","Phim truyền hình") and "statuses" not in series:
            series["statuses"] = self.mango_statuses.copy()
            series["existing"] = list(self.mango_statuses)
        if series.get("source") in ("MangoTV","WeTV","iQIYI","DramaBox","Anime","Phim truyền hình") and not series.get("cover"):
            series["cover"]=self.cover_urls.get((series["source"],series.get("id")),"")
        count = len(result.get("episodes", []))
        if count and series.get("id") and series["source"] in SOURCES and not result.get("publicWeb"):
            key = count_key(series)
            self.confirmed[key] = (time.monotonic(),count)
            apply_count(series,count)
            if self.source == series["source"]:
                self.refresh_cards()
        self.status.setText("Đã lấy %d tập" % count)
        if series.pop("from_search", False) and series.get("source") not in ("DramaBox","Hongguo","Manju","Mạn kịch"):
            series["numbers"] = [row["number"] for row in result["episodes"][:50]]
        dialog = Episodes(series, result.get("episodes", []), self, quick)
        accepted=dialog.exec()==QDialog.DialogCode.Accepted
        numbers=dialog.selected_numbers() if accepted else []
        dialog.deleteLater()
        if accepted:
            if not numbers:
                QMessageBox.warning(self, "Chọn tập", "Hãy chọn ít nhất một tập.")
            else:
                if quick:
                    if self.queue_dialog and self.queue_dialog.running:
                        self.show_active_download()
                        return
                    chosen = set(numbers)
                    series = dict(series, selection={e["address"]:e["number"] for e in result["episodes"]
                                                     if e["number"] in chosen})
                self.enqueue(series, numbers, quick)

    def toggle_queue(self, series):
        if str(series.get("id")) in self.planned_ids:
            self.show_queue()
            return
        if str(series.get("id")) in self.queued_ids:
            self.request({"action": "queue-remove", "source": self.source, "id": series.get("id")},
                         self.queue_toggled)
        else:
            self.show_episodes(series, False)

    def queue_toggled(self, result):
        if not result.get("ok"):
            QMessageBox.warning(self, "Hàng đợi", result.get("error", "Không sửa được hàng đợi."))
            return
        self.status.setText("Đã bỏ khỏi hàng đợi.")
        self.refresh_queue()
        if self.queue_dialog and self.queue_dialog.isVisible():
            self.show_queue()

    def enqueue(self, series, numbers, quick=False):
        self.request({"action": "queue-add", "source": series.get("source") or self.source, "id": series.get("id"),
            "title": series.get("title"), "cover": series.get("cover"), "address": series.get("address"),
            "numbers": numbers, "direct": quick}, lambda result: self.enqueue_done(result, series if quick else None))

    def enqueue_done(self, result, quick_series=None):
        if not result.get("ok"):
            QMessageBox.warning(self, "Hàng đợi", result.get("error", "Không thể thêm hàng đợi."))
            return
        self.status.setText(result.get("message", "Đã thêm vào hàng đợi."))
        self.refresh_queue()
        if quick_series:
            self.begin_direct(quick_series)
            return
        if self.queue_dialog and self.queue_dialog.isVisible():
            self.show_queue()

    def toggle_favorite(self, series):
        source = series.get("source") or self.source
        self.request({"action": "favorite-toggle", "source": source,"original":series.get("original",""),
                      "id": series.get("id"), "title": series.get("title"),
                      "cover": series.get("cover"), "address": series.get("address"),
                      "episodes": series.get("episodes", 0)},
                     lambda result: self.favorite_toggled(result, source))

    def favorite_toggled(self, result, source):
        if not result.get("ok"):
            QMessageBox.warning(self, "Theo dõi phim", result.get("error", "Không lưu được phim."))
            return
        self.status.show()
        self.status.setText("Đã thêm vào theo dõi." if result.get("added") else "Đã bỏ theo dõi.")
        if source == self.source:
            self.request({"action": "favorites", "source": source}, self.favorites_loaded)

    def show_updates(self,result):
        from PySide6.QtWidgets import QTabWidget
        if not result.get("ok"):return QMessageBox.warning(self,"Thông báo tập mới",result.get("error",""))
        d=QDialog(self)
        d.setWindowTitle("Theo dõi phim · Tập mới")
        d.setStyleSheet(STYLE)
        d.resize(760,530)
        layout=QVBoxLayout(d)
        layout.addWidget(QLabel("<h2>Phim của bạn có gì mới?</h2>"))
        tabs=QTabWidget()
        layout.addWidget(tabs,1)
        views=[QListWidget(),QListWidget()]
        for view in views:tabs.addTab(view,"")
        def render(reply):
            if not shiboken6.isValid(d):return
            if not reply.get("ok"):return QMessageBox.warning(d,"Thông báo tập mới",reply.get("error",""))
            for view in views:view.clear()
            for event in reply["updates"]:
                it=QListWidgetItem(f"{event['title']} · +{event['added']} tập · {event['source']}",views[int(event["seen"])])
                it.setData(Qt.UserRole,event)
            for i,label in enumerate(("Chưa xem","Đã xem")):
                tabs.setTabText(i,f"{label} ({views[i].count()})")
                views[i].setCurrentRow(0)
            self.updates_button.setToolTip(f"Thông báo tập mới · {views[0].count()} chưa xem")
        def watch():
            item=tabs.currentWidget().currentItem()
            if not item:return
            entry=item.data(Qt.UserRole)
            def done(reply):
                if not shiboken6.isValid(d) or not d.isVisible():return
                render(reply)
                if reply.get("ok"):
                    d.accept()
                    self.show_episodes(entry,refresh=True)
            self.request(dict(action="follow-seen",key=entry["key"]),done)
        render(result)
        bar=QHBoxLayout()
        layout.addLayout(bar)
        for label,fn in [("Để sau",d.reject),("Đã xem tất cả",lambda:self.request(dict(action="follow-seen"),render)),("Xem phim",watch)]:
            b=QPushButton(label)
            b.clicked.connect(fn)
            bar.addWidget(b)
        d.exec()
        d.deleteLater()

    def show_favorites(self):
        from followed_view import Watchlist
        dialog=Watchlist(self)
        dialog.exec()
        dialog.deleteLater()

    def show_queue(self):
        self.refresh_queue(True)

    def refresh_queue(self, reveal=False):
        self.queue_serial += 1
        serial = self.queue_serial
        self.reveal_queue = reveal or self.reveal_queue

        def received(result):
            if serial != self.queue_serial:
                return
            show, self.reveal_queue = self.reveal_queue, False
            if show:
                self.queue_loaded(result)
            elif result.get("ok"):
                self.queued_loaded(result)
                if self.queue_dialog:
                    self.queue_dialog.set_items(result)

        self.request({"action": "queue"}, received)

    def show_log(self):
        self.request({"action": "log"}, self.log_loaded)

    def show_download_settings(self):
        self.request({"action": "download-settings"}, self.download_settings_loaded)

    def download_settings_loaded(self, result):
        if not result.get("ok"):
            QMessageBox.warning(self, "Cấu hình tải", result.get("error", "Không đọc được cấu hình."))
            return
        dialog = QDialog(self.queue_dialog or self)
        dialog.setWindowTitle("Cấu hình tải video")
        hongguo = self.source == "Hongguo"
        dialog.setFixedSize(474, 314 if hongguo else 303)
        dialog.setStyleSheet(STYLE + """
            QDialog,QLabel,QCheckBox {background:#0e121b;color:#eef2ff;font-size:13px}
            QComboBox,QSpinBox {background:#0b0f18;border:1px solid #263650;
                border-radius:9px;padding:0 9px;font-size:13px}
            QComboBox:focus,QSpinBox:focus {border-color:#8b9cfc}
            QComboBox QAbstractItemView {background:#172033;selection-background-color:#334562}
            QPushButton {background:#212e43;border:1px solid #405575;padding:0;font-size:13px}
            QPushButton:hover {background:#344664}
            #saveVideo {background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #6966f2,stop:1 #5047eb);
                color:white;border:1px solid #8886ff;font-weight:bold}
            #saveVideo:hover {background:#716ffa}
        """)
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(22, 16, 22, 18)
        layout.setSpacing(6)
        title = QLabel("Cấu hình tải video")
        title.setStyleSheet("font-size:22px;font-weight:700")
        layout.addWidget(title)
        quality = QComboBox()
        for entry in result["qualities"]:
            quality.addItem(entry["label"], entry["id"])
        quality.setCurrentIndex(max(0, quality.findData(result["quality"])))
        parallel = QSpinBox()
        parallel.setRange(1, 10)
        parallel.setSuffix(" video")
        parallel.setValue(result.get("parallel", 3))
        limit = QSpinBox()
        limit.setRange(1, 500)
        limit.setValue(result.get("scanLimit", 100))
        fields = [("Chất lượng", quality), ("Video đồng thời", parallel)]
        if hongguo:
            web = QCheckBox("Dùng nguồn video công khai trên web")
            web.setChecked(result.get("hongguoWeb", False))
            fields[:0] = [("Nền tảng", QLabel("Hồng quả")), ("Bộ tải", web)]
        else:
            fields.append(("Số video tối đa mỗi lần quét", limit))
        for text, field in fields:
            row = QHBoxLayout()
            row.setSpacing(0)
            label = QLabel(text)
            label.setFixedWidth(98 if hongguo else 168)
            label.setBuddy(field)
            if not isinstance(field, QCheckBox):
                field.setAccessibleName(text)
            field.setFixedHeight(21 if isinstance(field, (QCheckBox, QLabel)) else 35)
            row.addWidget(label)
            row.addWidget(field, 1)
            layout.addLayout(row)
        translate = QCheckBox("Dịch tiêu đề Khám phá sang tiếng Việt")
        translate.setChecked(result.get("translateTitles", True))
        layout.addWidget(translate)
        note = QLabel("SD Studio ưu tiên bộ tải tập từ nền tảng. Nguồn web có thể chỉ trả bản xem trước."
                      if hongguo else "Chất lượng phụ thuộc nguồn. Cấu hình áp dụng cho lượt tải tiếp theo.")
        note.setWordWrap(True)
        note.setStyleSheet("color:#9aafce;font-size:12px")
        layout.addWidget(note)
        actions = QHBoxLayout()
        actions.addStretch()
        close = QPushButton("Đóng")
        close.setFixedSize(61, 36)
        close.clicked.connect(dialog.reject)
        actions.addWidget(close)
        save = QPushButton("Lưu")
        save.setFixedSize(79, 36)
        save.setObjectName("saveVideo")
        save.setIcon(action_icon("save"))
        save.setDefault(True)
        save.clicked.connect(dialog.accept)
        actions.addWidget(save)
        layout.addLayout(actions)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.request({"action": "download-settings-save", "quality": quality.currentData(),
                          "parallel": parallel.value(), "scanLimit": limit.value(),
                          "translateTitles": translate.isChecked(),
                          **({"hongguoWeb": web.isChecked()} if hongguo else {})}, self.download_settings_saved)
        dialog.deleteLater()

    def download_settings_saved(self, result):
        if result.get("ok"):
            self.status.show()
            self.status.setText("Đã lưu cấu hình tải video.")
            self.refresh_queue()
            self.history = History()
            self.source_states.clear()
        else:
            QMessageBox.warning(self, "Cấu hình tải", result.get("error", "Không lưu được cấu hình."))

    def log_loaded(self, result):
        if not result.get("ok"):
            QMessageBox.warning(self, "Nhật ký tải video", result.get("error", "Không đọc được nhật ký."))
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("Nhật ký tải video")
        dialog.setStyleSheet(STYLE + """
            QDialog {background:#0e121b}
            QPlainTextEdit {background:#212d40;border:1px solid #8296bd;border-radius:9px;
                padding:7px 10px;color:#e0eaff;font-size:13px}
            QPushButton {background:#212e43;border:1px solid #394e6e;padding:0;font-size:13px}
            QPushButton:hover {background:#304262}
        """)
        dialog.resize(780, 480)
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(11, 11, 11, 11)
        layout.setSpacing(6)
        lines = QPlainTextEdit()
        lines.setReadOnly(True)
        lines.setPlainText("\n".join(result.get("lines", [])))
        layout.addWidget(lines, 1)
        close = QPushButton("Đóng")
        close.setFixedHeight(36)
        close.setStyleSheet("min-height:34px")
        close.clicked.connect(dialog.accept)
        layout.addWidget(close)
        dialog.exec()
        dialog.deleteLater()

    def show_links(self):
        from link_dialog import LinkDialog
        icons = ICON_DIR if (ICON_DIR/"youtube.svg").exists() else ROOT/"assets/studio/desktop/features/download/assets/platforms"
        dialog = LinkDialog(self, action_icon, icons)
        accepted = dialog.exec()
        dialog.deleteLater()
        if not accepted:
            return
        if getattr(dialog,"public_query",""):
            self.select_source("Links",load=False)
            self.public_source=dialog.public_source
            return self.bili_open(dialog.public_query,scan=True)
        if dialog.scan:
            return self.scan_link(dialog.links[0])
        text = "\n".join(dialog.links)
        self.request({"action":"links-validate","text":text},lambda r:self.links_validated(text,r))

    def scan_link(self,url):
        host = (urlsplit(url).hostname or "").lower().rstrip(".")
        def site(*domains):
            return any(host==d or host.endswith("."+d) for d in domains)
        if site("douyin.com","iesdouyin.com"):
            self.select_source("Douyin",load=False)
            return self.dy_scan(url=url)
        if site("novelquickapp.com","hongguoduanju.com","hainanyuyue.com","v.qq.com","hongguoshipin.com","changdunovel.com","hongguoshiju.com","hongguo.com"):
            source="Huolong" if site("v.qq.com") else "Hongguo"
            self.select_source(source,load=False)
            self.series=[]
            self.refresh_cards()
            if not self.open_direct_search(url.replace("book_id=","series_id=")):
                QMessageBox.warning(self,source,"Không tìm thấy mã bộ phim trong liên kết.")
            return
        if site("wetv.vip","iq.com"):
            if not self.open_album(url):
                QMessageBox.warning(self,"Quét bộ phim","Dán link /play/ của bộ WeTV hoặc link /album/ của iQIYI.")
            return
        for domain,source in (("mgtv.com","MangoTV"),("dramaboxdb.com","DramaBox")):
            if site(domain):
                self.select_source(source,load=False)
                self.query=url
                self.load()
                return
        source = ("BiliBili" if site("bilibili.com","b23.tv") else
                  "Xiaohongshu" if url.startswith("notes:") or site("xiaohongshu.com","rednote.com","xhslink.com") else "Links")
        self.select_source(source,load=False)
        self.find_button.show()
        self.bili_open(url,scan=True)

    def open_album(self,url):
        parsed=urlsplit(url)
        if parsed.hostname in ("wetv.vip","www.wetv.vip"):
            match=re.match(r"^/(?:[a-z]{2}/)?play/([a-z0-9]{8,24})(?:[-_/]|$)",parsed.path)
            sid=match[1] if match else ""
            source,root="WeTV","https://wetv.vip/en/play/"
        elif parsed.hostname in ("iq.com","www.iq.com"):
            match=re.fullmatch(r"/album/(?:.*-)?([a-z0-9]{6,24})/?",parsed.path)
            sid=match[1] if match else parse_qs(parsed.query).get("r_series",[""])[0]
            source,root="iQIYI","https://www.iq.com/album/"
        else:
            return False
        if not re.fullmatch("[a-z0-9]{6,24}",sid):
            return False
        self.show_episodes(dict(source=source,id=sid,address=root+sid,title=source+" · "+sid,cover="",story="",episodes=0),True)
        return True

    def links_validated(self, input_text, result):
        if self.queue_dialog and self.queue_dialog.running:
            self.show_active_download()
            return
        if not result.get("ok"):
            QMessageBox.warning(self, "Tải qua link", result.get("error", "Liên kết không hợp lệ."))
            return
        links = result.get("links", [])
        if result.get("regionExcluded"):
            QMessageBox.warning(self,"Giới hạn khu vực",
                f"Đã bỏ qua {result['regionExcluded']} liên kết Hỏa Long bị giới hạn khu vực.")
            input_text = "\n".join(links)
        if result.get("omitted"):
            if QMessageBox.question(self, "Giới hạn quét",
                    f"Chỉ chọn {len(links)} video đầu theo cấu hình. Tiếp tục?") != QMessageBox.Yes:
                return
            input_text = "\n".join(links)
        if len(links)==1:
            parsed=urlsplit(links[0])
            if ("/album/" in parsed.path or (parsed.path.rstrip("/").split("/")[-2:-1]==["play"] and "wetv.vip" in (parsed.hostname or ""))) and self.open_album(links[0]):
                return
            if parsed.hostname in ("wetv.vip","www.wetv.vip"):
                match=re.fullmatch(r"/(?:[a-z]{2}/)?play/([a-z0-9]{8,24})(?:[-_][^/]*)?/([a-z0-9]{8,24})(?:[-_][^/]*)?/?",parsed.path)
                if match:links=["https://wetv.vip/en/play/"+match[1]+"/"+match[2]]
        if len(links)==1 and re.search(r"(^|\.)(xiaohongshu|rednote|xhslink)\.com$",urlsplit(links[0]).hostname or ""):
            if "/user/profile/" in links[0]:
                self.scan_link(links[0])
                return
            self.loading_dialog.show_centered("Đang lấy thông tin video…","Xiaohongshu")
            def resolved(r):
                self.loading_dialog.hide()
                items=r.get("series",[])
                if len(items)==1:self.download_generic(items[0],True)
                elif items: self.scan_link(links[0])
                else: QMessageBox.warning(self,"Xiaohongshu",r.get("error") or "Không tìm thấy video.")
            self.request(dict(action="xhs-page",query=links[0]),resolved)
            return
        if len(links)==1 and re.match(r"https?://(?:(?:www\.|m\.|space\.)?bilibili\.com|b23\.tv)/",links[0]):
            if "space.bilibili.com/" in links[0]:
                self.scan_link(links[0])
            else:
                self.bili_resolve(links[0])
            return
        if len(links)==1 and re.search(r"(^|\.)(ies)?douyin\.com$",urlsplit(links[0]).hostname or ""):
            if "/user/" in links[0] and "modal_id=" not in links[0]:
                self.scan_link(links[0])
                return
            self.loading_dialog.show_centered("Đang lấy thông tin video…","Douyin")
            def resolved(reply):
                self.loading_dialog.hide()
                rows = reply.get("series") or []
                if len(rows)==1:
                    self.download_generic(rows[0])
                elif rows:
                    self.scan_link(links[0])
                else:
                    QMessageBox.warning(self,"Douyin",reply.get("error") or "Không tìm thấy video.")
            self.catalog_serial+=1
            serial=self.catalog_serial
            self.catalog_worker=self.request({"action":"douyin-page","query":links[0]},
                lambda r:resolved(r) if serial==self.catalog_serial else None)
            return
        if len(links)==1 and re.match(r"https://(?:www\.)?tvmaze\.com/shows/\d+(?:[/?#]|$)",links[0]):
            def open_tv(reply):
                if reply.get("series"):
                    self.show_episodes(reply["series"][0],True)
                else:
                    QMessageBox.warning(self,"Phim truyền hình",reply.get("error") or "Không tìm thấy bộ phim.")
            self.request(dict(action="tv-page",query=links[0],page=1),open_tv)
            return
        if len(links)==1 and re.match(r"https://hianime\.(?:at|fm)/(?:watch/)?[\w-]+-\d+",links[0]):
            def open_anime(reply):
                if reply.get("series"):
                    self.show_episodes(reply["series"][0],True)
                else:
                    QMessageBox.warning(self,"Anime",reply.get("error") or "Không tìm thấy bộ phim.")
            self.request(dict(action="anime-page",query=links[0],page=1),open_anime)
            return
        if len(links)==1 and re.fullmatch(r"https?://(?:(?:www|m)\.)?dramaboxdb\.com/(?:[a-z]{2}/)?movie/[0-9]+(?:/.*)?",links[0]):
            def open_movie(reply):
                if reply.get("series"):
                    self.show_episodes(reply["series"][0],True)
                else:
                    QMessageBox.warning(self,"DramaBox",reply.get("error") or "Không tìm thấy bộ phim.")
            self.request(dict(action="dramabox-page",query=links[0],page=1,category=0),open_movie)
            return
        normalized = []
        for link in links:
            ep = re.fullmatch(r"https?://(?:(?:www|m)\.)?dramaboxdb\.com/(?:[a-z]{2}/)?ep/(\d+)(?:_[^/]*)?/(\d+)(?:_[^/]*)?(?:\?.*)?",link)
            normalized.append(f"https://www.dramaboxdb.com/vi/ep/{ep[1]}_watch/{ep[2]}_Episode-1" if ep else link)
        if normalized != links:
            links = list(dict.fromkeys(normalized))
            input_text = "\n".join(links)
        if links and all(self.manju_link(url) for url in links):
            if any(not url.startswith("https://") for url in links):
                self.status.setText("Nhập link chia sẻ HTTPS của Mạn kịch.")
                self.status.show()
                return
            self.begin_direct(dict(title="Tải video Mạn kịch", source="Mạn kịch", manju=True,
                selection={url:i for i,url in enumerate(links,1)}),dict(result,parallel=1))
            return
        self.plan_links(links)

    def plan_links(self,links,series=None,direct=True):
        if direct and (getattr(self,"planning",False) or (self.queue_dialog and self.queue_dialog.running)):
            if self.queue_dialog and self.queue_dialog.running:
                self.show_active_download()
            return
        info=dict(series or {},directLinks=direct)
        info.setdefault("source",urlsplit(links[0]).hostname if len(links)==1 else "Tải qua link")
        def planned(result):
            if direct:
                self.planning=False
            if result.get("ok") and not result.get("added"):
                QMessageBox.information(self,"Tải qua link","Các video đã chọn đã có trong Kho video.")
                return
            platforms=result.get("platforms") or []
            if platforms:
                info["source"]=platforms[0] if len(platforms)==1 else f"{len(platforms)} nền tảng"
                info.setdefault("title",f"Tải {result['added']} video")
            self.links_added(result,info,direct)
        if direct:
            self.planning=True
        self.request(dict(action="links-plan",text="\n".join(links),title=info.get("title",""),duration=info.get("duration",0),enqueue=not direct),planned)

    def links_added(self, result, series=None, direct=True):
        if not result.get("ok"):
            QMessageBox.warning(self, "Tải qua link", result.get("error", "Không thêm được video."))
            return
        self.refresh_queue()
        if not direct:
            self.status.setText("Đã thêm %d video vào hàng đợi." % result["added"])
            return
        items = result["items"]
        self.begin_direct(dict(title=(series or {}).get("title") or "Tải qua link",
            source=(series or {}).get("source") or ("Video" if not series else self.source),
            directLinks=(series or {}).get("directLinks",False),
            selection={x["url"]:i+1 for i,x in enumerate(items)}, paths=[x["path"] for x in items]), result)

    def show_active_download(self):
        window = self.queue_dialog.transfer or self.queue_dialog
        window.show()
        window.raise_()

    def begin_direct(self, series, links=None):
        if not self.queue_dialog:
            self.queue_dialog = QueueDialog(self)
        queue = self.queue_dialog
        if queue.running:
            self.show_active_download()
            return
        queue.transfer = TransferDialog(queue, series, action_icon, STYLE)
        queue.transfer.show()
        if links:
            queue.transfer.planned(links)
            queue.start_download(None)
        else:
            queue.start_series(series)

    def queue_loaded(self, result):
        if not result.get("ok"):
            QMessageBox.warning(self, "Hàng đợi", result.get("error", "Không đọc được hàng đợi."))
            return
        self.queued_loaded(result)
        if not self.queue_dialog:
            self.queue_dialog = QueueDialog(self)
        self.queue_dialog.set_items(result)
        self.show_active_download()


def main():
    app = QApplication(sys.argv)
    app_icon = ROOT / "app-icon.ico"
    if not app_icon.is_file(): app_icon = ROOT / "assets" / "app-icon.ico"
    if app_icon.is_file(): app.setWindowIcon(QIcon(str(app_icon)))
    exe = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "bin" / "Release" / "SD Studio.exe"
    window = VideoPage(exe)
    if len(sys.argv) > 3 and sys.argv[2] in ("--embed", "--workspace"):
        if sys.argv[2] == "--workspace":
            from studio_workspace import Workspace
            window = Workspace(window, ACTION_DIR, exe)
        from qt_host import QtVideoHost
        host = QtVideoHost(window, int(sys.argv[3]))
        if hasattr(window, "video") and hasattr(window, "host_window"):
            window.video.host_window = window.host_window
    else:
        window.setWindowTitle("Tải video Qt · SD Studio")
        window.resize(1390, 800)
        window.show()
    sys.exit(app.exec())


if __name__ == "__main__": main()
