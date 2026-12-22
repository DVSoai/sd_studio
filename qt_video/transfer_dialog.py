"""Qt feedback for a single series download selection."""
from pathlib import Path
import time
import sys

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QDialog, QFrame, QHBoxLayout, QVBoxLayout, QLabel,
    QPushButton, QProgressBar, QTableWidget, QTableWidgetItem, QHeaderView, QPlainTextEdit)


THEME = """
QDialog {background:#0e121b}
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
    layout.addLayout(row)
    values = []
    for label, color in zip(labels, ("#62d9d3", "#ff899d" if labels[1]=="Video lỗi" else "#eef4ff",
                                     "#e4ecfa" if labels[1]=="Video lỗi" else "#ff899d")):
        box = panel(row, 78, True)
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
        self.folder = None
        self.states = {}
        self.errors, self.warnings = [], []
        self.started = time.monotonic()
        self.name = series["title"]
        if len(self.selection)==1:
            self.name += " - Tập " + str(next(iter(self.selection.values())))
        root = QVBoxLayout(self)
        root.setContentsMargins(22, 20, 22, 18)
        root.setSpacing(13)
        header = panel(root, 96)
        mark = QLabel()
        mark.setPixmap(icon("download").pixmap(28, 28))
        mark.setStyleSheet("background:#302752;border-radius:12px;padding:12px")
        header.addWidget(mark)
        column = QVBoxLayout()
        header.addLayout(column, 1)
        title = QLabel(objectName="title")
        title.setTextFormat(Qt.PlainText)
        title.setText(title.fontMetrics().elidedText(self.name, Qt.ElideRight, 600))
        title.setToolTip(self.name)
        column.addWidget(title)
        self.platform = series.get("source","MangoTV")
        self.meta = QLabel(self.platform)
        if self.platform=="WeTV":
            chips = QHBoxLayout()
            column.addLayout(chips)
            self.meta.setText("wetv.vip")
            self.quality_label, self.parallel_label = QLabel(), QLabel()
            for chip in (self.meta,self.quality_label,self.parallel_label):
                chip.setStyleSheet("background:#232941;color:#bac5df;border-radius:7px;padding:5px 11px")
                chips.addWidget(chip)
            chips.addStretch()
        else:
            column.addWidget(self.meta)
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
        self.done, self.active, self.failed = counters(root, ("ĐÃ TẢI", "ĐANG TẢI", "CÓ LỖI"))
        self.table = QTableWidget(len(self.selection), 3)
        root.addWidget(self.table, 1)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(43)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionMode(QTableWidget.NoSelection)
        self.table.setShowGrid(False)
        self.table.setHorizontalHeaderLabels(["VIDEO / TẬP", "TRẠNG THÁI", "TIẾN ĐỘ"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.setColumnWidth(1, 155)
        self.table.setColumnWidth(2, 235)
        self.rows = {}
        for i, url in enumerate(self.selection):
            self.rows[url] = i
            self.table.setItem(i, 0, QTableWidgetItem(series["title"]+" - Tập "+str(self.selection[url])))
            self.table.setItem(i, 1, QTableWidgetItem("Chờ tải"))
            bar = QProgressBar()
            bar.setValue(0)
            bar.setAlignment(Qt.AlignRight)
            bar.setStyleSheet("QProgressBar{color:#bacbe5}")
            holder = QFrame()
            holder.setStyleSheet("background:transparent")
            line = QHBoxLayout(holder)
            line.addWidget(bar)
            bar.setTextVisible(False)
            line.addWidget(QLabel("0%"))
            self.table.setCellWidget(i, 2, holder)
        self.speed = QLabel("Tốc độ —")
        root.addWidget(self.speed)
        row = panel(root, 58)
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
        hide = QPushButton(icon("panel-hide"), "Ẩn")
        hide.clicked.connect(self.hide)
        row.addWidget(hide)
        stop = QPushButton(icon("stop"), "Dừng tải")
        stop.setToolTip("Dừng sau các tập đang tải")
        stop.clicked.connect(queue.request_stop)
        stop.clicked.connect(lambda: stop.setEnabled(False))
        stop.clicked.connect(lambda: stop.setText("Đang dừng…"))
        row.addWidget(stop)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(500)
        self.tick()
        self.done.setText(f"0 / {len(self.rows)}")

    def tick(self):
        seconds = int(time.monotonic()-self.started)
        self.elapsed.setText("Đã chạy %02d:%02d" % divmod(seconds, 60))

    def planned(self, result):
        quality = result.get("quality","best")
        label="Cao nhất có sẵn" if quality=="best" else quality+"p"
        count=str(result.get("parallel",1))+" tải đồng thời"
        if self.platform=="WeTV":
            self.quality_label.setText(label)
            self.parallel_label.setText(count)
        else:
            self.meta.setText("     ·     ".join((self.platform,label,count)))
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
        speed = ""
        if value in ("Hoàn tất", "Lỗi"):
            status, percent = value, 100 if value=="Hoàn tất" else 0
        else:
            parts = value.split()
            try:
                percent = max(0, min(99, int(float(parts[0].rstrip("%")))))
                speed = " ".join(parts[1:])
            except (ValueError, IndexError):
                percent = 0
            status = "Đang kiểm tra" if percent==99 else "Đang tải"
        self.states[url] = status, percent, speed
        self.table.item(i, 1).setText(status)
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
        self.speed.setText("Tốc độ " + ("  ·  ".join(sp for _,_,sp in states if sp) or "—"))
        overall = sum(p for _,p,_ in states)//total
        self.bar.setRange(0,100)
        self.bar.setValue(overall)
        self.percent.setText(f"{overall}%")
        self.stage.setText("Tiến độ lượt tải\n"+status+" · Tập "+str(self.selection[url]))

    def record(self, result):
        for item in result.get("items", []):
            self.update_item(dict(url=item["url"], progress=item["status"]))
            if item.get("error"):
                self.errors.append(Path(item["path"]).stem+": "+item["error"])
        if not result.get("items") and not result.get("ok"):
            self.errors.append(result.get("error") or "Không thể tải video.")
        if result.get("warning"):
            self.warnings.extend(result["warning"].splitlines())

    def complete(self, stopped, problems):
        self.timer.stop()
        self.hide()
        self.errors.extend(problems)
        done = sum(s=="Hoàn tất" for s,_,_ in self.states.values())
        failed = sum(s=="Lỗi" for s,_,_ in self.states.values())
        missing = len(self.rows)-done-failed
        if missing:
            self.errors.append(f"{missing} tập chưa tải." if stopped else f"Không hoàn tất {missing} tập đã chọn.")
        dialog = QDialog(self.parentWidget())
        dialog.setWindowTitle("Kết quả tải video")
        dialog.setStyleSheet(self.styleSheet())
        dialog.setFixedWidth(480)
        root = QVBoxLayout(dialog)
        root.setContentsMargins(20,18,20,18)
        root.setSpacing(16)
        header = panel(root,100)
        ok = done==len(self.rows)
        mark = QLabel()
        mark.setPixmap(self.icon("check" if ok else "download").pixmap(25,25))
        mark.setStyleSheet("border:1px solid "+("#65d5dc" if ok else "#eb688c")+";border-radius:14px;padding:14px")
        header.addWidget(mark)
        labels = QVBoxLayout()
        header.addLayout(labels,1)
        heading = "Đã tải xong video" if ok and self.platform=="WeTV" else "Tải video thành công" if ok else "Đã dừng tải" if stopped else "Tải video chưa thành công"
        labels.addWidget(QLabel(heading,objectName="title"))
        name = QLabel()
        name.setTextFormat(Qt.PlainText)
        name.setText(name.fontMetrics().elidedText(self.name,Qt.ElideRight,320))
        labels.addWidget(name)
        values = counters(root,("Video đã tải","Video lỗi","Lưu ý chất lượng"))
        for label, n in zip(values,(done, failed or int(bool(self.errors) and not stopped), len(self.warnings))):
            label.setText(str(n))
        details = QPlainTextEdit()
        details.setPlainText("\n".join(self.errors+self.warnings) or f"Đã lưu {done} video tại {self.folder}")
        details.setReadOnly(True)
        details.setFixedHeight(124)
        details.hide()
        root.addWidget(details)
        footer = QHBoxLayout()
        root.addLayout(footer)
        toggle = QPushButton("Xem chi tiết")
        toggle.setStyleSheet("border:0;background:transparent;color:#acbdd9;padding:0")
        def expand():
            details.setVisible(details.isHidden())
            toggle.setText("Xem chi tiết" if details.isHidden() else "Ẩn chi tiết")
            dialog.adjustSize()
        toggle.clicked.connect(expand)
        footer.addWidget(toggle)
        toggle.setVisible(self.platform!="WeTV" or bool(self.errors or self.warnings))
        footer.addStretch()
        more = QPushButton(self.icon("download"),"Tải tiếp")
        more.clicked.connect(dialog.accept)
        footer.addWidget(more)
        library = QPushButton(self.icon("library"),"Xem kho video",objectName="primary")
        def view():
            if "--workspace" in sys.argv:
                from studio_workspace import send
                send("Kho")
            else:
                self.open_folder()
            dialog.accept()
        library.clicked.connect(view)
        footer.addWidget(library)
        dialog.setAttribute(Qt.WA_DeleteOnClose)
        dialog.show()
        return dialog
