from time import monotonic, strftime

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QDialog, QFrame, QHBoxLayout, QLabel, QPlainTextEdit, QProgressBar, QPushButton, QVBoxLayout


class ExportProgress(QDialog):
    def __init__(self, parent, path, settings, cancel):
        super().__init__(parent)
        self.path, self.cancel = path, cancel
        self.finished_export = False
        self.started = monotonic()
        self.last_stage = -1
        self.last_message = ""
        self.last_logged = -10
        self.setWindowModality(Qt.WindowModality.WindowModal)
        self.setObjectName("videoExportProgress")
        self.resize(660, 648)
        self.setWindowTitle("Xuất video · SD Studio")
        self.setStyleSheet("""
            QDialog#videoExportProgress { background:#0f131d; }
            QLabel {background:transparent; border:none; padding:0; color:#ebeff8; font-size:13px;}
            QLabel#minor {font-size:10px; color:#9facbf;}
            QFrame#exportPanel { background:#181b24; border:1px solid #2c3242; border-radius:12px; }
            QFrame#banner { background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #202033,stop:1 #181b24);
                border:1px solid #3f4051; border-radius:16px; }
            QPlainTextEdit {color:#a4b0c7;font-size:10px; background:#0d111b; border:1px solid #303548; border-radius:9px; padding:9px;}
            QProgressBar { background:#252c37; border:0; border-radius:6px; }
            QProgressBar::chunk { border-radius:6px; background:qlineargradient(x1:0,y1:0,x2:1,y2:0,
                stop:0 #9074ef, stop:1 #59d3c1); }
            QPushButton {font-size:13px;font-weight:600;background:#9579ef;color:#151523;border:1px solid #ba9efa;border-radius:9px;padding:0 14px;min-height:39px;}
            QPushButton#location {background:#1d2e2c;color:#adf1df;border-color:#457970;}
            QPushButton:hover {border-color:white;}
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 16)
        layout.setSpacing(12)
        banner = QFrame(objectName="banner")
        header = QHBoxLayout(banner)
        header.setContentsMargins(17, 13, 17, 13)
        logo = QLabel()
        logo.setPixmap(self.windowIcon().pixmap(46, 46))
        header.addWidget(logo)
        titles = QVBoxLayout()
        titles.setSpacing(4)
        brand = QLabel("SD STUDIO  /  VIDEO EXPORT")
        brand.setStyleSheet("font-size:10px; font-weight:700;letter-spacing:1px;color:#b8a5ff;")
        titles.addWidget(brand)
        self.heading = QLabel("Đang xuất video")
        self.heading.setStyleSheet("font-size:22px;font-weight:600;")
        titles.addWidget(self.heading)
        self.detail = QLabel("Đang chuẩn bị dự án.")
        self.detail.setTextFormat(Qt.PlainText)
        self.detail.setStyleSheet("color:#adb5c8;")
        self.detail.setWordWrap(True)
        titles.addWidget(self.detail)
        header.addLayout(titles, 1)
        self.percent = QLabel("0%")
        self.percent.setStyleSheet("font-size:25px;font-weight:600;color:#c0afff;")
        header.addWidget(self.percent)
        banner.setMinimumHeight(98)
        layout.addWidget(banner)
        stages = QHBoxLayout()
        stages.setSpacing(8)
        self.stages = []
        for index, (name, description) in enumerate((("Chuẩn bị", "Layer · media · âm thanh"),
                ("Kết xuất", "Khung hình · hiệu ứng"), ("Hoàn tất", "Đóng gói tệp video"))):
            panel = QFrame(objectName="stage")
            panel.setMinimumHeight(55)
            row = QHBoxLayout(panel)
            row.setContentsMargins(10, 6, 8, 6)
            number = QLabel(f"{index+1:02}", objectName="number")
            number.setFixedSize(25, 25)
            number.setAlignment(Qt.AlignCenter)
            row.addWidget(number)
            info = QVBoxLayout()
            info.setSpacing(1)
            title = QLabel(name)
            title.setStyleSheet("font-weight:600;")
            info.addWidget(title)
            info.addWidget(QLabel(description, objectName="minor"))
            row.addLayout(info, 1)
            self.stages.append(panel)
            stages.addWidget(panel, 1)
        layout.addLayout(stages)
        layout.addStretch(1)
        timing = QHBoxLayout()
        timing.setSpacing(12)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(12)
        self.elapsed = QLabel("00:00")
        self.elapsed.setStyleSheet("color:#a6b3c8;")
        timing.addWidget(self.progress, 1)
        timing.addWidget(self.elapsed)
        layout.addLayout(timing)
        layout.addStretch(1)
        summary_panel = QFrame(objectName="exportPanel")
        summary_panel.setMinimumHeight(99)
        summary_layout = QVBoxLayout(summary_panel)
        summary_layout.setContentsMargins(12, 8, 12, 8)
        summary_layout.setSpacing(4)
        for label, value in (("THIẾT LẬP XUẤT", settings), ("LƯU TẠI", str(path))):
            summary_layout.addWidget(QLabel(label, objectName="minor"))
            summary = QLabel(value)
            summary.setTextFormat(Qt.PlainText)
            summary.setTextInteractionFlags(Qt.TextSelectableByMouse)
            summary.setWordWrap(True)
            summary_layout.addWidget(summary)
        layout.addWidget(summary_panel)
        layout.addStretch(1)
        layout.addWidget(QLabel("NHẬT KÝ QUY TRÌNH", objectName="minor"))
        layout.addStretch(1)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMinimumHeight(100)
        self.log.setMaximumBlockCount(2000)
        layout.addWidget(self.log, 6)
        actions = QHBoxLayout()
        actions.setSpacing(12)
        actions.addStretch()
        self.retry = QPushButton("Xuất lại")
        self.retry.hide()
        actions.addWidget(self.retry)
        self.location = QPushButton("Mở vị trí tệp", objectName="location")
        self.location.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.parent))))
        self.location.hide()
        actions.addWidget(self.location)
        self.action = QPushButton("Hủy xuất")
        self.action.clicked.connect(self.reject)
        actions.addWidget(self.action)
        layout.addLayout(actions)
        self.timer = QTimer(self, interval=250)
        self.timer.timeout.connect(self.tick)
        self.timer.start()
        self.progress.setRange(0, 0)
        self.append_log("Đã nhận cấu hình. Đang kiểm tra và chuẩn bị các layer.")
        self.update_state(0, 0)

    def append_log(self, message):
        self.log.appendPlainText(f"[{strftime('%H:%M:%S')}]  {message}")
        bar = self.log.verticalScrollBar()
        bar.setValue(bar.maximum())

    def tick(self):
        minutes, seconds = divmod(int(monotonic() - self.started), 60)
        self.elapsed.setText(f"{minutes:02}:{seconds:02}")

    def update_state(self, stage, percentage, message=""):
        if self.finished_export:
            return
        if stage == -1:
            self.append_log(message)
            return
        percentage = max(self.progress.value(), 0, min(100, int(percentage)))
        if percentage >= 15 and not self.progress.maximum():
            self.progress.setRange(0, 100)
        if self.progress.maximum():
            self.progress.setValue(percentage)
            self.percent.setText(f"{percentage}%")
        else:
            self.percent.setText("…")
        stage = 0 if percentage < 15 else 1 if percentage < 100 else 3
        if stage != self.last_stage:
            self.last_stage = stage
            self.append_log({0: "Chuẩn bị nguồn layer, kiểm tra video và âm thanh.",
                             1: "Đang kết xuất từng khung hình và ghép các layer.",
                             3: "Đang hoàn thiện và lưu tệp xuất."}[stage])
        for index, label in enumerate(self.stages):
            border = "#4a9b8f" if index < stage else "#a48cff" if index == stage else "#364357"
            bg = "#1c2a2a" if index < stage else "#202437" if index == stage else "#161c27"
            badge = "background:#b79aff;color:#111521" if index == min(stage, 2) else "background:#2a3850;color:#afbdd7"
            label.setStyleSheet(f"QFrame#stage {{border:1px solid {border};background:{bg};border-radius:12px;}}"
                                f"QLabel#number {{border-radius:12px;font-weight:600;{badge};}}")
        if self.cancel.is_set():
            return
        message = message or self.last_message
        if message and (message != self.last_message or percentage >= 100 or percentage - self.last_logged >= 10):
            self.detail.setText(message)
            self.last_message = message
            self.last_logged = percentage
            self.append_log(f"{message} · {percentage}%")

    def complete(self, error):
        self.timer.stop()
        self.tick()
        if error:
            cancelled = self.cancel.is_set() or "hủy" in str(error).lower()
            self.append_log(str(error))
            self.progress.setRange(0, 100)
            self.heading.setText("Đã hủy xuất" if cancelled else "Xuất video thất bại")
            self.percent.setText("Đã hủy" if cancelled else "Lỗi")
            self.detail.setText("Đã hủy xuất video." if cancelled else "Không thể hoàn tất video.")
            self.retry.show()
        else:
            self.update_state(3, 100, "Xuất video hoàn tất")
            self.detail.setText("Video đã xuất xong và sẵn sàng sử dụng.")
            self.append_log(f"Thời gian xử lý {monotonic()-self.started:.1f} giây.")
            self.append_log(f"Đã lưu video thành công: {self.path}")
            self.heading.setText("Đã xuất video")
            self.location.show()
        self.finished_export = True
        self.action.setEnabled(True)
        self.action.setText("Đóng")

    def reject(self):
        if self.finished_export:
            super().reject()
        elif not self.cancel.is_set():
            self.append_log("Đã yêu cầu hủy. Đang dừng tiến trình an toàn.")
            self.cancel.set()
            self.action.setEnabled(False)
            self.detail.setText("Đang dừng tác vụ xuất…")
