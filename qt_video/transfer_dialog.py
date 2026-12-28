"""Qt feedback for a single series download selection."""
from pathlib import Path
from PySide6.QtWidgets import QApplication
import time
import sys
import re

from PySide6.QtCore import Qt, QTimer, QUrl, QSize
from PySide6.QtGui import QDesktopServices, QColor
from PySide6.QtWidgets import (QDialog, QFrame, QHBoxLayout, QVBoxLayout, QLabel,
    QPushButton, QProgressBar, QTableWidget, QTableWidgetItem, QHeaderView, QPlainTextEdit)


THEME = """
QDialog {background:#0e121b}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {background:transparent}
QPushButton {border-radius:9px;min-height:20px;font-size:13px}
QFrame#box {background:#151c2a;border:1px solid #303b54;border-radius:14px}
QLabel {background:transparent;color:#a1b1cb;font:12px 'Segoe UI'}
QLabel#title {color:#f4f6ff;font-size:21px;font-weight:700}
QPushButton {background:#202e44;border:1px solid #384864;padding:7px 13px;color:#eef3ff}
QPushButton#primary {background:#5951ea;border-color:#8588ff;font-weight:600}
QPushButton:hover {background:#364968}
QPushButton:disabled {color:#7e8faa}
QTableWidget,QPlainTextEdit {background:#101725;border:1px solid #303b54;border-radius:11px;padding:5px;color:#e7edfa;font-size:13px}
QHeaderView::section {background:#1b2537;border:0;color:#9daec9;font-size:11px;font-weight:600;padding:10px}
QProgressBar {background:#232941;border:none;min-height:9px;max-height:9px;border-radius:4px}
QProgressBar::chunk {background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #8584ff,stop:0.5 #63aaf0,stop:1 #64d6d3);border-radius:4px}
"""


def panel(layout, height, vertical=False):
    box = QFrame()
    box.setObjectName("box")
    box.setFixedHeight(height)
    layout.addWidget(box)
    row = (QVBoxLayout if vertical else QHBoxLayout)(box)
    row.setContentsMargins(16, 10, 16, 10)
    return row


def counters(layout, labels):
    row = QHBoxLayout()
    row.setSpacing(10)
    layout.addLayout(row)
    values = []
    for label, color in zip(labels, ("#62d9d3", "#ff899d" if labels[1]=="Video lỗi" else "#eef4ff",
                                     "#e4ecfa" if labels[1]=="Video lỗi" else "#ff899d")):
        box = panel(row, 98 if labels[1]=="Video lỗi" else 66, True)
        value = QLabel("0")
        value.setStyleSheet(f"font-size:22px;font-weight:700;color:{color}")
        box.addWidget(value)
        box.addWidget(QLabel(label))
        values.append(value)
    return values


class TransferDialog(QDialog):
    def __init__(self, queue, series, icon, style):
        super().__init__(queue.page)
        self.setStyleSheet(style + THEME)
        self.setWindowTitle("Tiến độ tải video")
        self.resize(820, 650)
        self.icon = icon
        self.selection = series["selection"]
        self.manju = series.get("manju", False)
        self.finished_links = set()
        self.folder = None
        self.states = {}
        self.errors, self.warnings = [], []
        self.started = time.monotonic()
        self.name = series["title"]
        self.direct_links = series.get("directLinks",False)
        self.paths = series.get("paths", [])
        self.received = {}
        self.rates = {}
        self.stopping = False
        tv_labels={}
        if series.get("source")=="Phim truyền hình":
            for url in self.selection:
                match=re.search(r"\?season=(\d+)&episode=(\d+)$",url)
                if match:
                    tv_labels[url]=f"{self.name} - S{int(match[1]):02d}E{int(match[2]):02d}"
        if len(tv_labels)==len(self.selection)==1:
            self.name=next(iter(tv_labels.values()))
        elif len(self.selection)==1 and not self.paths and not self.manju:
            self.name += " - Tập " + str(next(iter(self.selection.values())))
        root = QVBoxLayout(self)
        root.setContentsMargins(22, 20, 22, 18)
        root.setSpacing(14)
        header = panel(root, 96)
        mark = QLabel()
        mark.setFixedSize(52,52)
        mark.setAlignment(Qt.AlignCenter)
        header.setSpacing(14)
        mark.setPixmap(icon("download").pixmap(28, 28))
        mark.setStyleSheet("background:#302752;border-radius:12px;padding:12px")
        header.addWidget(mark,0,Qt.AlignTop)
        column = QVBoxLayout()
        column.setContentsMargins(0,4,0,3)
        header.addLayout(column, 1)
        title = QLabel(self,objectName="title")
        title.setTextFormat(Qt.PlainText)
        title.ensurePolished()
        title.setMaximumWidth(640)
        title.setText(title.fontMetrics().elidedText(self.name, Qt.ElideRight, 600))
        title.setToolTip(self.name)
        column.addWidget(title)
        self.platform = series.get("source","MangoTV")
        self.meta = QLabel(self.platform)
        chips = QHBoxLayout()
        column.addLayout(chips)
        self.meta.setText("www.tvmaze.com" if self.platform=="Phim truyền hình" else "wetv.vip" if self.platform=="WeTV" else self.platform)
        self.quality_label, self.parallel_label = QLabel(), QLabel()
        for chip in (self.meta,self.quality_label,self.parallel_label):
            chip.setStyleSheet("background:#232941;color:#bac5df;border-radius:7px;padding:4px 11px")
            chips.addWidget(chip)
        chips.addStretch()
        row = QHBoxLayout()
        root.addLayout(row)
        self.stage = QLabel("Tiến độ lượt tải\nĐang lấy luồng phát…")
        row.addWidget(self.stage, 1)
        self.percent = QLabel("0%")
        self.percent.setStyleSheet("color:#8bd4ff;font-size:28px;font-weight:700")
        row.addWidget(self.percent)
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setRange(0, 0)
        root.addWidget(self.bar)
        self.notice = QLabel()
        self.notice.setWordWrap(True)
        self.notice.setTextFormat(Qt.PlainText)
        self.notice.setStyleSheet("color:#f3c981")
        self.notice.setMaximumHeight(88)
        self.notice.hide()
        root.addWidget(self.notice)
        self.done, self.active, self.failed = counters(root, ("ĐÃ TẢI", "ĐANG TẢI", "CÓ LỖI"))
        self.table = QTableWidget(len(self.selection), 3)
        root.addWidget(self.table, 1)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(43)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionMode(QTableWidget.NoSelection)
        self.table.setFocusPolicy(Qt.NoFocus)
        self.table.setShowGrid(False)
        self.table.setHorizontalHeaderLabels(["VIDEO / TẬP", "TRẠNG THÁI", "TIẾN ĐỘ"])
        self.table.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.table.horizontalHeader().setFixedHeight(39)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.setColumnWidth(1, 155)
        self.table.setColumnWidth(2, 304)
        self.table.setAlternatingRowColors(True)
        self.table.setStyleSheet("QTableWidget{background:#141b29;alternate-background-color:#101725;padding:0} QTableWidget::item{padding-left:10px;border-bottom:1px solid #232941}")
        self.rows = {}
        for i, url in enumerate(self.selection):
            self.rows[url] = i
            self.table.setItem(i, 0, QTableWidgetItem(self.name if self.direct_links and len(self.selection)==1 else tv_labels.get(url) or ("Video " if self.paths or self.manju else "Tập ")+str(self.selection[url])))
            self.table.setItem(i, 1, QTableWidgetItem("Chờ tải"))
            bar = QProgressBar()
            bar.setValue(0)
            bar.setAlignment(Qt.AlignRight)
            bar.setStyleSheet("QProgressBar{color:#bacbe5}")
            holder = QFrame()
            holder.setStyleSheet("background:transparent")
            line = QHBoxLayout(holder)
            line.setContentsMargins(8, 0, 12, 0)
            line.addWidget(bar, 1)
            bar.setTextVisible(False)
            line.addWidget(QLabel("0%"))
            self.table.setCellWidget(i, 2, holder)
        self.speed = QLabel("Tốc độ —")
        root.addWidget(self.speed)
        row = panel(root, 69)
        self.path = QLabel("THƯ MỤC LƯU")
        row.addWidget(self.path, 1)
        self.open = QPushButton(icon("open"), "Mở thư mục")
        self.open.setEnabled(False)
        self.open.clicked.connect(self.open_folder)
        row.addWidget(self.open)
        row = QHBoxLayout()
        root.addLayout(row)
        self.elapsed = QLabel()
        row.addWidget(self.elapsed, 1)
        row.addWidget(QLabel("Video tải xong được giữ lại."))
        self.bubble = QPushButton(icon("download"), "Đang tải · 0%", queue.page.window())
        self.bubble.setFixedSize(166, 40)
        self.bubble.setToolTip("Mở tiến độ tải video")
        self.bubble.setStyleSheet("QPushButton{background:#222a48;color:#edf5ff;border:1px solid #777ae6;border-radius:19px;font-weight:600} QPushButton:hover{background:#353f71}")
        self.bubble.clicked.connect(self.show)
        self.destroyed.connect(self.bubble.deleteLater)
        self.bubble.hide()
        hide = QPushButton(icon("sidebar-collapse"), "Ẩn")
        hide.setToolTip("Ẩn cửa sổ và tiếp tục tải")
        hide.clicked.connect(self.hide)
        row.addWidget(hide)
        stop = QPushButton(icon("stop"), "Dừng tải")
        stop.setToolTip("Dừng sau các tập đang tải")
        stop.clicked.connect(self.mark_stopping)
        stop.clicked.connect(queue.request_stop)
        stop.clicked.connect(lambda: stop.setEnabled(False))
        stop.clicked.connect(lambda: stop.setText("Đang dừng…"))
        row.addWidget(stop)
        for button in (hide,stop,self.open):
            button.setIconSize(QSize(20,20))
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(500)
        self.tick()
        self.done.setText(f"0 / {len(self.rows)}")

    def position_bubble(self):
        page = self.bubble.parentWidget()
        self.bubble.move(max(0,page.width()-184), max(0,page.height()-62))
        self.bubble.raise_()

    def hideEvent(self, event):
        super().hideEvent(event)
        if self.timer.isActive():
            self.position_bubble()
            self.bubble.show()

    def showEvent(self, event):
        self.bubble.hide()
        super().showEvent(event)

    def mark_stopping(self):
        self.stopping = True
        self.stage.setText("Tiến độ lượt tải\nĐang dừng tải, vui lòng chờ…")
        self.refresh_speed()

    @staticmethod
    def format_bytes(value):
        for unit in ("B","KB","MB","GB"):
            if value < 1024 or unit == "GB":
                return f"{value:.1f} {unit}"
            value /= 1024

    def refresh_speed(self):
        now = time.monotonic()
        rate = sum(bps for bps,stamp in self.rates.values() if now-stamp < 4)
        received = sum(self.received.values())
        if not rate or self.stopping:
            self.speed.setText("Tốc độ —")
            return
        prefix = f"Đã nhận {self.format_bytes(received)}  ·  " if received else ""
        self.speed.setText(prefix+"Tốc độ "+self.format_bytes(rate)+"/s")

    def tick(self):
        self.refresh_speed()
        seconds = int(time.monotonic()-self.started)
        self.elapsed.setText("Đã chạy %02d:%02d" % divmod(seconds, 60))

    def planned(self, result):
        for item in result.get("existing", []):
            url = item["url"]
            if url not in self.rows:
                continue
            if item["status"] == "Hoàn tất":
                self.table.hideRow(self.rows.pop(url))
                self.selection.pop(url)
            else:
                self.record({"ok":True,"items":[item]})
        self.done.setText(f"0 / {len(self.rows)}")
        quality = self.link_quality = result.get("quality","best")
        label="Cao nhất có sẵn" if quality=="best" else "Ưu tiên "+quality.removesuffix("p")+"p"
        count=str(result.get("parallel",1))+" tải đồng thời"
        self.quality_label.setText(label)
        self.parallel_label.setText(count)
        self.folder = result.get("folder")
        if self.folder:
            self.open.setEnabled(True)
            self.path.setText("THƯ MỤC LƯU\n"+self.path.fontMetrics().elidedText(self.folder, Qt.ElideMiddle, 560))
            self.path.setToolTip(self.folder)

    def open_folder(self):
        if self.folder:
            QDesktopServices.openUrl(QUrl.fromLocalFile(self.folder))

    def update_item(self, event):
        url, value = event["url"], event["progress"]
        if url not in self.rows:
            return
        i = self.rows[url]
        speed = 0
        if value in ("Hoàn tất", "Lỗi"):
            status, percent = value, 100 if value=="Hoàn tất" else 0
        else:
            parts = value.split()
            try:
                percent = max(0, min(99, int(float(parts[0].rstrip("%")))))
                match = re.fullmatch(r"(\d+(?:\.\d+)?)\s*([KMGT]?)i?B/s", " ".join(parts[1:]), re.I)
                if match:
                    speed = float(match[1]) * 1024**(" KMGT".index(match[2].upper() or " "))
            except (ValueError, IndexError):
                percent = 0
            if len(parts)==3 and parts[1].isdigit() and parts[2].isdigit():
                self.received[url] = int(parts[1])
                speed = int(parts[2])
            status = "Đang hoàn tất" if percent==99 else "Đang tải"
        if self.states.get(url, ("",))[0] in ("Hoàn tất","Lỗi"):
            return
        if status != "Đang tải":
            self.rates.pop(url, None)
        elif speed:
            self.rates[url] = (speed, time.monotonic())
        self.states[url] = status, percent, speed
        self.table.item(i, 1).setText(status)
        self.table.item(i, 1).setForeground(QColor({"Đang hoàn tất":"#8a8dff","Lỗi":"#ff899d","Hoàn tất":"#65d5dc"}.get(status,"#ecf3ff")))
        cell = self.table.cellWidget(i, 2)
        cell.findChild(QProgressBar).setValue(percent)
        cell.findChild(QLabel).setText(f"{percent}%")
        total = len(self.rows)
        states = list(self.states.values())
        done = sum(s=="Hoàn tất" for s,_,_ in states)
        failed = sum(s=="Lỗi" for s,_,_ in states)
        self.done.setText(f"{done} / {total}")
        self.failed.setText(str(failed))
        self.active.setText(str(len(states)-done-failed))
        self.refresh_speed()
        overall = round(sum(p for _,p,_ in states)/total)
        if done != total: overall = min(99,overall)
        self.bar.setRange(0,100)
        self.bar.setValue(overall)
        self.percent.setText(f"{overall}%")
        self.bubble.setText(f"Đang tải · {overall}%")
        if not self.stopping:
            if any(s=="Đang tải" for s,_,_ in states):
                message = "Đang tải video…"
            elif any(s=="Đang hoàn tất" for s,_,_ in states):
                message = "Đang hoàn tất video…"
            elif done + failed == total:
                message = "Đang tổng kết lượt tải…"
            else:
                message = "Đang chuẩn bị tải video…"
            self.stage.setText("Tiến độ lượt tải\n"+message)

    def record(self, result):
        for item in result.get("items", []):
            self.update_item(dict(url=item["url"], progress=item["status"]))
            if item.get("error"):
                self.errors.append(Path(item["path"]).stem+": "+item["error"])
        if not result.get("items") and not result.get("ok"):
            self.errors.append(result.get("error") or "Không thể tải video.")
        if result.get("warning"):
            self.warnings.extend(result["warning"].splitlines())
            lines = self.warnings[:2]
            if len(self.warnings)>2:
                lines.append(f"Và {len(self.warnings)-2} video khác có lưu ý.")
            self.notice.setText("\n".join(lines))
            self.notice.setToolTip("\n".join(self.warnings))
            self.notice.show()

    def complete(self, stopped, problems):
        self.timer.stop()
        self.hide()
        self.bubble.hide()
        self.bubble.deleteLater()
        self.errors.extend(problems)
        done = sum(s=="Hoàn tất" for s,_,_ in self.states.values())
        failed = sum(s=="Lỗi" for s,_,_ in self.states.values())
        missing = len(self.rows)-done-failed
        if missing:
            self.errors.append(f"{missing} tập chưa tải." if stopped else f"Không hoàn tất {missing} tập đã chọn.")
        if self.manju:
            return None
        return show_result(self.parentWidget(), self.icon, self.styleSheet(), self.name, done, failed,
                           self.errors, self.warnings, stopped, self.folder)


def show_result(parent, icon, style, title, done, failed, errors, warnings, stopped, folder, remaining=0):
    dialog = QDialog(parent)
    dialog.setWindowTitle("Kết quả tải video")
    dialog.setStyleSheet(style)
    dialog.setFixedWidth(480)
    root = QVBoxLayout(dialog)
    root.setContentsMargins(18,18,18,16)
    root.setSpacing(11)
    header = panel(root,100)
    if not done and (failed or errors) and not stopped:
        heading, accent = "Tải video chưa thành công", "#eb688c"
    elif failed or remaining or stopped or errors:
        heading, accent = "Lượt tải còn mục chưa xong", "#edba6b"
    elif warnings:
        heading, accent = "Đã tải xong, có lưu ý", "#edba6b"
    elif not done:
        heading, accent = "Không có video mới", "#edba6b"
    else:
        heading, accent = "Đã tải xong video", "#30daad"
    mark = QLabel()
    mark.setFixedSize(58,58)
    mark.setAlignment(Qt.AlignCenter)
    header.setSpacing(14)
    mark.setPixmap(icon("download").pixmap(25,25))
    mark.setStyleSheet("border:1px solid "+accent+";border-radius:14px;padding:14px")
    header.addWidget(mark)
    labels = QVBoxLayout()
    header.addLayout(labels,1)
    labels.addWidget(QLabel(heading,objectName="title"))
    name = QLabel()
    name.setTextFormat(Qt.PlainText)
    name.setText(name.fontMetrics().elidedText(title,Qt.ElideRight,320))
    labels.addWidget(name)
    values = counters(root,("Video đã tải","Video lỗi","Lưu ý chất lượng"))
    for label, n in zip(values,(done, failed, len(warnings))):
        label.setText(str(n))
        label.setStyleSheet("font-size:26px;font-weight:700;color:"+("#30daad" if label is values[0] else "#ff899d" if n and label is values[1] else "#f0f5ff"))
    if remaining:
        note = QLabel(f"{remaining} mục còn trong hàng đợi. Mở hàng đợi để xem và tải lại.")
        note.setWordWrap(True)
        root.addWidget(note)
    details = QPlainTextEdit()
    details.setPlainText(re.sub(r"https?://\S+", "[liên kết nguồn]", "\n".join(errors+warnings), flags=re.I) or f"Đã lưu {done} video tại {folder}")
    details.setReadOnly(True)
    details.setFixedHeight(124)
    details.hide()
    root.addWidget(details)
    rule = QFrame()
    rule.setFixedHeight(1)
    rule.setStyleSheet("background:#253047")
    root.addWidget(rule)
    footer = QHBoxLayout()
    footer.setSpacing(8)
    root.addLayout(footer)
    toggle = QPushButton("Xem chi tiết")
    toggle.setStyleSheet("border:0;background:transparent;color:#acbdd9;padding:0")
    def expand():
        details.setVisible(details.isHidden())
        toggle.setText("Xem chi tiết" if details.isHidden() else "Ẩn chi tiết")
        dialog.adjustSize()
    toggle.clicked.connect(expand)
    footer.addWidget(toggle)
    toggle.setVisible(bool(errors or warnings))
    footer.addStretch()
    more = QPushButton(icon("download"),"Tải tiếp")
    more.clicked.connect(dialog.reject)
    footer.addWidget(more)
    library = QPushButton(icon("toolbar-video-library"),"Xem kho video",objectName="primary")
    def view():
        if "--workspace" in sys.argv or hasattr(QApplication.instance(),"desktop_command"):
            from studio_workspace import send
            send("Kho")
        else:
            if folder: QDesktopServices.openUrl(QUrl.fromLocalFile(folder))
        dialog.accept()
    library.setEnabled(bool(folder) or "--workspace" in sys.argv or hasattr(QApplication.instance(),"desktop_command"))
    more.setIconSize(QSize(18,18))
    library.setIconSize(QSize(20,20))
    more.setFixedSize(94,40)
    library.setFixedSize(135,40)
    library.clicked.connect(view)
    footer.addWidget(library)
    dialog.setAttribute(Qt.WA_DeleteOnClose)
    dialog.show()
    return dialog
