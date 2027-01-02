"""Review AI proposals in memory. Only the Apply action updates the dubbing session."""
from queue import Queue, Empty
from threading import Event, Thread
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFrame, QHBoxLayout,
    QLabel, QPlainTextEdit, QProgressBar, QPushButton, QScrollArea, QSizePolicy,
    QSplitter, QVBoxLayout, QWidget)
from proofread_api import proofread, script_rows

CHIPS = [
    ("Rà soát toàn bộ lỗi", "Rà soát toàn bộ phụ đề, sửa lỗi chính tả, câu dịch tối nghĩa hoặc lủng củng, giữ nguyên các câu đã tự nhiên."),
    ("Thống nhất tên && xưng hô", "Kiểm tra và thống nhất tên riêng nhân vật cùng cách xưng hô xuyên suốt cả bộ phim."),
    ("Chỉnh mượt để lồng tiếng", "Chỉnh các câu thoại còn cứng thành tiếng Việt tự nhiên, ngắn gọn để khớp thời lượng lồng tiếng."),
]
STYLE = """
QDialog#proof {background:#0b1120;color:#f1f5f9;font-family:'Segoe UI'}
#proof QFrame#panel {background:#0e1629;border:1px solid #1e2c48;border-radius:12px}
#proof QFrame#top,#proof QFrame#change {background:#121b30;border:1px solid #223254;border-radius:12px}
#proof QLabel,#proof QCheckBox {background:transparent;color:#e2e8f0;border:none;font-size:12px}
#proof QLabel#title {font-size:17px;font-weight:700;color:#f8fafc}
#proof QLabel#head {font-size:13px;font-weight:bold}
#proof QLabel#hint {color:#94a3b8}
#proof QLabel#reason {color:#fcd98c}
#proof QLabel#new {color:#6ee7b7}
#proof QLabel#user,#proof QLabel#bot {background:#17243b;border:1px solid #293c5b;border-radius:11px;padding:10px;font-size:13px}
#proof QLabel#user {background:#322e69;border-color:#504690}
#proof QScrollArea,#proof QWidget#list {background:#0e1629;border:0}
#proof QComboBox,#proof QPlainTextEdit {background:#0a1120;color:#f1f5f9;border:1px solid #33486b;border-radius:8px;padding:7px;font-size:13px}
#proof QComboBox QAbstractItemView {background:#121b30;color:white;selection-background-color:#373478}
#proof QPushButton {background:#18243d;border:1px solid #31415f;color:#dbeafe;border-radius:8px;padding:6px 9px;font-size:12px}
#proof QPushButton:hover {border-color:#9694ff}
#proof QPushButton#chip {padding:6px 7px;font-size:11px}
#proof QPushButton#run,#proof QPushButton:checked {background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #5256dc,stop:1 #7c35d9);color:white;border-color:#9489ff;font-weight:600}
#proof QPushButton:disabled {background:#141d30;color:#71809b;border-color:#243049}
#proof QProgressBar {background:#17233b;border:0}
#proof QProgressBar::chunk {background:#7165ff}
"""


def label(text, kind="hint"):
    w = QLabel(text, objectName=kind, wordWrap=True, textFormat=Qt.PlainText)
    w.setTextInteractionFlags(Qt.TextSelectableByMouse)
    return w


def button(text, callback, name="chip"):
    w = QPushButton(text, objectName=name)
    w.setAutoDefault(False)
    w.clicked.connect(lambda: callback())
    return w


def line(parent, *items):
    row = QHBoxLayout()
    parent.addLayout(row)
    for item in items:
        if item is None:
            row.addStretch()
        else:
            row.addWidget(item)
    return row


def pane(name, orientation, margins):
    frame = QFrame(objectName=name)
    layout = orientation(frame)
    layout.setContentsMargins(*margins)
    layout.setSpacing(8)
    return frame, layout


def list_body(scroll):
    body = QWidget(objectName="list")
    layout = QVBoxLayout(body)
    layout.setContentsMargins(2, 4, 6, 4)
    layout.setSpacing(8)
    layout.addStretch()
    scroll.setWidget(body)
    return layout


class Prompt(QPlainTextEdit):
    submit = Signal()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Enter, Qt.Key_Return) and not event.modifiers() & Qt.ShiftModifier:
            self.submit.emit()
            event.accept()
        else:
            super().keyPressEvent(event)


def request_worker(out, stop, *args):
    try:
        result = proofread(*args, stop.is_set, lambda msg: out.put(("progress", msg)))
        if result is not None:
            out.put(("result", result))
    except ValueError as exc:
        out.put(("error", str(exc)[:350]))
    except Exception:
        out.put(("error", "Không thể đọc phản hồi. Hãy kiểm tra kết nối và cấu hình API."))


class ProofreadDialog(QDialog):
    def __init__(self, parent, session, providers):
        super().__init__(parent)
        self.setWindowTitle("Trợ lý AI sửa phụ đề · SD Studio")
        self.setObjectName("proof")
        self.setStyleSheet(STYLE)
        self.setMinimumSize(980, 640)
        self.resize(1100, 720)
        self.rows = script_rows(session)
        self.providers = providers
        self.proposed, self.checked, self.chosen = {}, set(), {}
        self.applied = {i: (session.saved[i][2], self.rows[i]["text"], reason)
                        for i, reason in session.reasons.items() if i in session.pending}
        self.history, self.undo_stack = [], []
        self.stop_event = None
        self.timer = QTimer(self, interval=120)
        self.timer.timeout.connect(self.poll)
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 14)
        root.setSpacing(10)
        top, bar = pane("top", QHBoxLayout, (14, 10, 14, 10))
        root.addWidget(top)
        header = QVBoxLayout()
        header.setSpacing(2)
        bar.addLayout(header, 1)
        header.addWidget(label("✨ Trợ lý AI sửa phụ đề · "+session.title, "title"))
        header.addWidget(label(f"Đã nạp toàn bộ {len(self.rows)} câu phụ đề (chỉ dùng nguồn API Key). Nhập prompt để AI sửa đúng đoạn cần chỉnh."))
        bar.addWidget(QLabel("API Key:"))
        self.combo = QComboBox()
        self.combo.setMinimumWidth(240)
        self.combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        for p in providers:
            self.combo.addItem(f"{p.name} · {p.model}")
        bar.addWidget(self.combo)
        self.progress = QProgressBar(textVisible=False)
        self.progress.setRange(0, 0)
        self.progress.setFixedHeight(4)
        self.progress.hide()
        root.addWidget(self.progress)
        split = QSplitter(Qt.Horizontal)
        split.setChildrenCollapsible(False)
        root.addWidget(split, 1)
        left, chat = pane("panel", QVBoxLayout, (12,10,12,10))
        right, review = pane("panel", QVBoxLayout, (12,10,12,10))
        split.addWidget(left)
        split.addWidget(right)
        chat.addWidget(label("💬 Khung chat với AI", "head"))
        self.chat = QScrollArea(widgetResizable=True)
        self.messages = list_body(self.chat)
        chat.addWidget(self.chat, 1)
        self.prompt = Prompt(placeholderText="Nhập yêu cầu…  Enter để gửi, Shift+Enter để xuống dòng")
        self.prompt.setFixedHeight(64)
        self.prompt.setToolTip("Gửi toàn bộ văn bản phụ đề tới API đang chọn khi bấm Gửi.")
        self.prompt.submit.connect(self.send)
        line(chat, *(button(t, lambda v=v:self.fill(v)) for t,v in CHIPS))
        self.send_btn = button("Gửi", self.send, "run")
        self.send_btn.setFixedSize(86,64)
        line(chat, self.prompt, self.send_btn).setStretch(0,1)
        self.check = button("Chọn hết", lambda:self.select(True))
        self.uncheck = button("Bỏ chọn", lambda:self.select(False))
        self.clear = button("Xóa DS", self.clear_list)
        self.undo = button("↺ Hoàn tác", self.undo_clear)
        self.undo.setToolTip("Khôi phục danh sách đề xuất vừa xóa")
        actions = line(review, label("📝 Theo dõi câu AI sửa", "head"), self.check, self.uncheck, self.clear, self.undo)
        actions.setSpacing(5)
        actions.setStretch(0,1)
        self.pending_tab = button("", lambda:self.render(False))
        self.applied_tab = button("", lambda:self.render(True))
        for tab in (self.pending_tab,self.applied_tab):
            tab.setCheckable(True)
        line(review,self.pending_tab,self.applied_tab,None)
        self.banner = label("", "reason")
        self.banner.hide()
        review.addWidget(self.banner)
        self.scroll = QScrollArea(widgetResizable=True)
        review.addWidget(self.scroll, 1)
        split.setSizes([590,470])
        self.status = label(f"Sẵn sàng · Đã nạp {len(self.rows)} câu phụ đề")
        self.status.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        self.apply = button("",self.apply_checked,"run")
        self.apply.setStyleSheet("min-height:22px")
        line(root,self.status,button("Đóng",self.reject,"ghost"),self.apply).setStretch(0,1)
        self.bubble(f"Xin chào! Tôi đã đọc sẵn toàn bộ {len(self.rows)} câu phụ đề của dự án.\nHãy nhập yêu cầu sửa ở khung bên dưới. Bạn có thể chỉ định mốc thời gian, tên nhân vật, cách xưng hô hoặc yêu cầu rà soát cả bộ. Mỗi câu sửa sẽ có lý do để bạn duyệt.")
        self.render(False)

    def fill(self, text):
        self.prompt.setPlainText(text)
        self.prompt.setFocus()

    def bubble(self, text, who="bot"):
        row = QHBoxLayout()
        if who == "user":
            row.addSpacing(36)
        row.addWidget(label(text, who), 1)
        if who == "bot":
            row.addSpacing(36)
        self.messages.insertLayout(self.messages.count()-1, row)
        bar = self.chat.verticalScrollBar()
        QTimer.singleShot(0,self,lambda:bar.setValue(bar.maximum()))

    def send(self):
        if self.stop_event:
            self.finish_request()
            self.status.setText("Đã dừng. Kết quả chưa nhận sẽ bị bỏ qua.")
            return
        self.question = self.prompt.toPlainText().strip()
        if not self.question or not self.providers:
            return
        provider = self.providers[self.combo.currentIndex()]
        rows = [dict(r, text=self.proposed[r["id"]][1]) if r["id"] in self.proposed else r.copy()
                for r in self.rows]
        self.bubble(self.question, "user")
        self.prompt.clear()
        self.stop_event, self.out = Event(), Queue()
        self.send_btn.setText("Dừng")
        self.combo.setEnabled(False)
        self.prompt.setEnabled(False)
        self.progress.show()
        self.banner.show()
        self.spin = 0
        self.status.setText(f"Đang gửi toàn bộ {len(rows)} câu tới {provider.name} ({provider.model})…")
        self.update_actions()
        self.timer.start()
        Thread(target=request_worker, args=(self.out,self.stop_event,provider,rows,
               list(self.history),self.question),daemon=True).start()

    def poll(self):
        self.spin += 1
        self.banner.setText("⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"[self.spin%10]+"  AI đang xử lý…\n"+self.question[:110])
        while self.stop_event:
            try:
                kind, value = self.out.get_nowait()
            except Empty:
                return
            if kind == "progress":
                self.status.setText(value)
                continue
            self.finish_request()
            if kind == "error":
                self.status.setText(value)
                self.bubble(value)
                return
            reply, edits = value
            self.history.extend([dict(role="user",content=self.question),dict(role="assistant",content=reply)])
            for i, (text, reason) in edits.items():
                old = self.rows[i]["text"]
                if old == text:
                    self.proposed.pop(i,None)
                    self.checked.discard(i)
                else:
                    self.proposed[i] = old, text, reason
                    self.checked.add(i)
            if edits:
                reply += f"\n\n→ Đã cập nhật {len(edits)} câu vào mục «Đang sửa / Chờ duyệt» bên phải."
            self.bubble(reply)
            self.status.setText(f"✓ AI phản hồi xong · {len(self.proposed)} câu chờ duyệt · {len(self.applied)} câu đã sửa.")
            self.render(not edits and self.applied_tab.isChecked())

    def finish_request(self):
        if self.stop_event:
            self.stop_event.set()
        self.stop_event = None
        self.timer.stop()
        self.progress.hide()
        self.banner.hide()
        self.combo.setEnabled(True)
        self.prompt.setEnabled(True)
        self.prompt.setFocus()
        self.send_btn.setText("Gửi")
        self.update_actions()

    def reject(self):
        self.finish_request()
        super().reject()

    def render(self, applied):
        self.pending_tab.setChecked(not applied)
        self.applied_tab.setChecked(applied)
        self.pending_tab.setText(f"Đang sửa / Chờ duyệt ({len(self.proposed)})")
        self.applied_tab.setText(f"Đã sửa ({len(self.applied)})")
        layout = list_body(self.scroll)
        data = self.applied if applied else self.proposed
        if not data:
            hint = label("Chưa có câu nào được áp dụng.\nChọn các câu ở mục «Đang sửa / Chờ duyệt» rồi bấm «Áp dụng»."
                         if applied else "Chưa có câu nào đang chờ duyệt.\nNhập yêu cầu ở khung chat bên trái để AI rà soát và sửa phụ đề.")
            hint.setAlignment(Qt.AlignCenter)
            hint.setContentsMargins(16,60,16,0)
            layout.insertWidget(0,hint)
        for i in sorted(data):
            old, text, reason = data[i]
            frame, box = pane("change", QVBoxLayout, (10,8,10,8))
            title = f"Câu #{i+1}"
            if applied:
                line(box,QLabel(title),QLabel("✓ Đã sửa"),None,QLabel(self.rows[i]["t"]))
            else:
                tick = QCheckBox(title)
                tick.setChecked(i in self.checked)
                tick.toggled.connect(lambda checked,i=i:self.toggle(i,checked))
                line(box,tick,None,QLabel(self.rows[i]["t"]))
            box.addWidget(label("Lý do: "+reason,"reason"))
            box.addWidget(label("Gốc: "+old))
            box.addWidget(label("Sửa: "+text,"new"))
            layout.insertWidget(layout.count()-1,frame)
        self.update_actions()

    def toggle(self,i,checked):
        (self.checked.add if checked else self.checked.discard)(i)
        self.update_actions()

    def update_actions(self):
        enabled = not self.stop_event and self.pending_tab.isChecked()
        for w in (self.check,self.uncheck,self.clear):
            w.setEnabled(enabled and bool(self.proposed))
        self.undo.setEnabled(enabled and bool(self.undo_stack))
        self.apply.setText(f"✓ Áp dụng ({len(self.checked)})")
        self.apply.setEnabled(bool(self.checked) and not self.stop_event)

    def select(self, all_rows):
        self.checked = set(self.proposed) if all_rows else set()
        self.render(False)

    def clear_list(self):
        self.undo_stack.append((self.proposed,self.checked))
        self.undo_stack = self.undo_stack[-10:]
        self.proposed, self.checked = {}, set()
        self.render(False)

    def undo_clear(self):
        if self.undo_stack:
            older, ticks = self.undo_stack.pop()
            self.checked.update(ticks - self.proposed.keys())
            self.proposed = {**older, **self.proposed}
            self.render(False)

    def apply_checked(self):
        if self.checked and not self.stop_event:
            self.chosen = {i:self.proposed[i] for i in sorted(self.checked)}
            self.accept()
