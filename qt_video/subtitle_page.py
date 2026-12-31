"""Standalone subtitle workspace. Media files are read-only references."""
import base64
import json
import os
import tempfile
from dataclasses import asdict, replace
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QUrl, QElapsedTimer, QSignalBlocker, QSaveFile, QIODevice
from PySide6.QtGui import QColor, QDesktopServices, QFont
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer, QVideoSink
from PySide6.QtWidgets import (QWidget,QLabel,QPushButton,QVBoxLayout,QHBoxLayout,QFrame,
    QSlider,QCheckBox,QTabWidget,QTableWidget,QTableWidgetItem,QAbstractItemView,QLineEdit,
    QPlainTextEdit,QComboBox,QSplitter,QFormLayout,QSpinBox,QFontComboBox,QColorDialog,
    QHeaderView,QMessageBox,QFileDialog,QInputDialog,QDialog,QScrollArea,QSizePolicy,QApplication)
from subtitle_document import Cue, stamp, parse_time, read_srt, caption_text, MAX_MS
from subtitle_tracks import target_path, file_state, confirm_target
from subtitle_canvas import Timeline, Preview

STYLE = """
QWidget {font:12px 'Segoe UI'; color:#e3edff}
QWidget#subtitlesPage {background:#0e131d}
QFrame#card {background:#151c2b;border:1px solid #25324a;border-radius:13px}
QFrame#reference {background:#1b2535;border:1px solid #324058;border-radius:9px}
QLabel {background:transparent;border:none}
QPushButton {padding:0 12px;background:#222f44;border:1px solid #405470;border-radius:8px}
QPushButton:hover {background:#304363;border-color:#809aff}
QPushButton#primary {background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #6867ef,stop:1 #4f45df);border-color:#8384ff;color:white;font-weight:600}
QPushButton:disabled,QLineEdit:disabled,QPlainTextEdit:disabled {color:#8190a8;background:#1b2535;border-color:#2b384d}
QLineEdit,QPlainTextEdit,QComboBox,QSpinBox,QTableWidget {background:#0b1019;border:1px solid #2c3b54;border-radius:7px;padding:3px 8px}
QComboBox,QSpinBox {min-height:24px}
QComboBox QAbstractItemView {background:#151e2d;selection-background-color:#344573}
QTableWidget {padding:0;selection-background-color:#303c64;selection-color:white}
QHeaderView::section {background:#344158;color:#e3ebfb;border:1px solid #25354a;padding:1px}
QTabWidget::pane, QWidget#inspector {border:none;background:#39465b}
QTabBar::tab {padding:8px 12px;background:#1c2638;border:1px solid #384760;border-top-left-radius:8px;border-top-right-radius:8px}
QTabBar::tab:selected {background:#252e52;border-color:#8688fd}
QSplitter::handle {background:#243248}
QSlider::groove:horizontal {height:4px;background:#29364e}
QSlider::sub-page:horizontal {background:#6763ea}
QSlider::handle:horizontal {margin:-5px 0;width:13px;border:2px solid #665df7;border-radius:7px;background:white}
QScrollBar:horizontal {height:8px;background:#0b1019}
QScrollBar:vertical {width:8px;background:#0b1019}
QScrollBar::handle {background:#43516a;border-radius:3px;min-width:18px;min-height:18px}
QScrollBar::add-line,QScrollBar::sub-line {width:0;height:0}
QScrollBar::add-page,QScrollBar::sub-page {background:transparent;border:none}
QDialog {background:#141d2b}
"""


def box(parent=None,horizontal=False,pad=0,gap=8):
    layout = (QHBoxLayout if horizontal else QVBoxLayout)(parent)
    layout.setContentsMargins(pad,pad,pad,pad)
    layout.setSpacing(gap)
    return layout


def row(parent,gap=8):
    layout = box(None,True,0,gap)
    parent.addLayout(layout)
    return layout


def card(parent,horizontal=False):
    panel = QFrame(objectName="card")
    parent.addWidget(panel)
    layout = box(panel,horizontal)
    layout.setContentsMargins(12,11,12,11)
    return layout


def button(layout,text,func,primary=False):
    b = QPushButton(text)
    b.setFixedHeight(32)
    b.setCursor(Qt.PointingHandCursor)
    if primary:
        b.setObjectName("primary")
    b.clicked.connect(lambda:func())
    layout.addWidget(b)
    return b


def badge(layout,text,size=12):
    label = QLabel(text)
    label.setTextFormat(Qt.PlainText)
    if size>12:
        label.setStyleSheet(f"font-size:{size}px;font-weight:700")
    layout.addWidget(label)
    return label


class SubtitlePage(QWidget):
    def __init__(self,host,send,draft=None):
        super().__init__()
        self.setObjectName("subtitlesPage")
        self.setAttribute(Qt.WA_StyledBackground)
        self.host,self.send = host,send
        self.use_library = draft is None
        self.draft = draft or Path(os.environ.get("LOCALAPPDATA",Path.home()))/"SD Studio"/"Subtitles"/"draft.json"
        self.setStyleSheet(STYLE)
        self.rows,self.back,self.forward = [],[],[]
        self.selected = -1
        self.pos = 0
        self.file = self.media = ''
        self.stage = self.job = self.voices = None
        self.save_timer = QTimer(self,singleShot=True,interval=450)
        self.save_timer.timeout.connect(self.save)
        self.text_timer = QTimer(self,singleShot=True,interval=450)
        self.text_timer.timeout.connect(self.commit_text)
        self.player = QMediaPlayer(self)
        self.audio = QAudioOutput(self)
        self.sink = QVideoSink(self)
        self.player.setAudioOutput(self.audio)
        self.player.setVideoSink(self.sink)
        self.tick = QTimer(self,interval=25)
        self.watch = QElapsedTimer()
        self.tick.timeout.connect(self.advance)
        root = box(self,gap=0)
        heading = badge(root,"Phụ đề",15)
        heading.setFixedHeight(38)
        heading.setStyleSheet("padding-left:18px;font-size:15px;font-weight:700;background:#121927;border-bottom:1px solid #243046")
        self.body = QWidget()
        root.addWidget(self.body,1)
        main = box(self.body,gap=10)
        main.setContentsMargins(18,14,18,0)
        top = card(main,True)
        badge(top,"Biên tập phụ đề",20)
        top.addStretch()
        button(top,"Tạo mới",self.new)
        button(top,"Nhập SRT",self.load)
        button(top,"Dán kịch bản",self.paste)
        self.lang = QComboBox()
        self.lang.setAccessibleName("Ngôn ngữ nhận dạng")
        self.lang.setMinimumWidth(138)
        top.addWidget(self.lang)
        self.auto = button(top,"Tự tạo phụ đề",self.recognize)
        self.splitter = QSplitter(Qt.Horizontal)
        self.splitter.setHandleWidth(2)
        self.splitter.setChildrenCollapsible(False)
        main.addWidget(self.splitter,1)
        self.build_player()
        self.build_editor()
        self.splitter.setSizes([610,460])
        controls = card(main)
        self.timeline_panel = controls.parentWidget()
        self.timeline_panel.setSizePolicy(QSizePolicy.Preferred,QSizePolicy.Preferred)
        self.line = Timeline()
        self.timeline_panel.setMaximumHeight(169)
        self.line.setMaximumHeight(105)
        self.line.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Expanding)
        tools = row(controls,6)
        badge(tools,"Timeline")
        button(tools,"+ Thêm đoạn",self.add,True)
        self.split_btn = button(tools,"Tách",self.split)
        self.delete_btn = button(tools,"Xóa đoạn",self.remove)
        button(tools,"Dời tất cả",self.shift)
        self.undo = button(tools,"Hoàn tác",lambda:self.history(self.back,self.forward))
        self.redo = button(tools,"Làm lại",lambda:self.history(self.forward,self.back))
        self.undo.setShortcut('Ctrl+Z')
        self.redo.setShortcut('Ctrl+Shift+Z')
        tools.addStretch()
        snap = QCheckBox("Bám 100 ms")
        snap.setChecked(True)
        snap.setToolTip("Giữ Alt khi kéo để tạm bỏ bám mốc.")
        snap.toggled.connect(lambda v:setattr(self.line,'snap',v))
        tools.addWidget(snap)
        badge(tools,"Thu phóng")
        zoom = QSlider(Qt.Horizontal)
        zoom.setRange(12,480)
        zoom.setValue(80)
        zoom.setFixedWidth(94)
        zoom.valueChanged.connect(self.line.zoom)
        tools.addWidget(zoom)
        controls.addWidget(self.line)
        self.line.setStyleSheet("QScrollBar::add-page,QScrollBar::sub-page{background:#0b1019} QScrollBar::add-line,QScrollBar::sub-line{background:none;border:none}")
        self.line.setFrameShape(QFrame.NoFrame)
        self.line.seek.connect(self.seek)
        self.line.select.connect(lambda i:self.select(i,False))
        self.line.trim.connect(self.retime)
        foot = row(root)
        foot.setContentsMargins(18,3,18,3)
        self.status = badge(foot,'')
        self.status.setMinimumHeight(32)
        self.status.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        foot.setStretch(0,1)
        self.folder = button(foot,'Mở thư mục',lambda:QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(self.file).parent))))
        self.stop = button(foot,'Dừng',lambda:self.request('stop'))
        self.folder.hide()
        self.stop.hide()
        self.restore()
        self.sync(self.selected)
        if self.selected>=0:
            self.seek(self.rows[self.selected].start)
        self.request('init')
        QApplication.instance().aboutToQuit.connect(self.shutdown)

    def resizeEvent(self,event):
        super().resizeEvent(event)
        self.line.setMaximumHeight(max(105,min(198,self.height()-670)))
        self.text.setMaximumHeight(48 if self.height()<700 else 66)
        self.timeline_panel.setMaximumHeight(self.line.maximumHeight()+60)

    def build_player(self):
        left = card(self.splitter)
        header = QFrame(objectName="reference")
        left.addWidget(header)
        h = box(header,True,8,10)
        self.source_icon = badge(h,'')
        self.source_icon.setFixedWidth(30)
        self.source_icon.setAlignment(Qt.AlignCenter)
        labels = box(gap=1)
        h.addLayout(labels,1)
        header.setFixedHeight(55)
        self.filename = badge(labels,'Chưa mở media',14)
        self.filename.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        self.details = badge(labels,'Chọn video hoặc âm thanh tham chiếu')
        self.details.setStyleSheet("color:#99acc6")
        self.details.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        self.detach = button(h,'Bỏ tệp',lambda:self.set_media(''))
        self.browse = button(h,'Mở media',self.open_media)
        self.view = Preview()
        left.addWidget(self.view,1)
        self.sink.videoFrameChanged.connect(self.view.video)
        r = row(left)
        self.play = button(r,"Phát",self.toggle)
        self.play.setFixedWidth(80)
        self.play.setObjectName("primary")
        self.clock = badge(r,'')
        self.clock.setStyleSheet("font-family:Consolas")
        r.addStretch()
        badge(left,"Media tham chiếu chỉ dùng để canh mốc phụ đề. Khi xuất, SD Studio chỉ lưu tệp phụ đề và tệp WAV nếu bạn chọn tạo giọng đọc.").setWordWrap(True)
        self.player.positionChanged.connect(self.position)
        self.player.durationChanged.connect(self.duration)
        self.player.hasVideoChanged.connect(self.reference)
        self.player.hasAudioChanged.connect(self.reference)
        self.player.playbackStateChanged.connect(self.play_label)
        self.player.errorOccurred.connect(lambda code,msg:self.note(msg))

    def build_editor(self):
        right = card(self.splitter)
        self.tabs = QTabWidget()
        right.addWidget(self.tabs,1)
        edit = QWidget(objectName='inspector')
        self.tabs.addTab(edit,"Đoạn phụ đề")
        v = box(edit,pad=8,gap=7)
        v.setContentsMargins(8,10,8,6)
        self.table = QTableWidget(0,3)
        self.table.setHorizontalHeaderLabels(["Bắt đầu","Kết thúc","Nội dung"])
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setFixedHeight(20)
        self.table.horizontalHeader().setMinimumSectionSize(80)
        self.table.horizontalHeader().setStyleSheet("QHeaderView::section{font-weight:600}")
        self.table.setMinimumHeight(48)
        self.table.setShowGrid(False)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2,QHeaderView.Stretch)
        self.table.currentCellChanged.connect(lambda i,*_:self.select(i))
        v.addWidget(self.table,1)
        t = row(v,6)
        self.inputs = []
        for key in ['Vào','Ra']:
            badge(t,key)
            field = QLineEdit()
            field.setAccessibleName('Mốc '+key)
            field.setFixedHeight(32)
            field.returnPressed.connect(self.apply)
            t.addWidget(field,1)
            self.inputs.append(field)
        self.apply_btn = button(t,'Áp dụng',self.apply)
        self.text = QPlainTextEdit()
        self.text.setMinimumHeight(42)
        self.text.setMaximumHeight(66)
        self.text.setPlaceholderText('Nội dung đoạn đang chọn')
        self.text.setUndoRedoEnabled(False)
        self.text.textChanged.connect(self.typing)
        v.addWidget(self.text)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self.tabs.addTab(scroll,"Kiểu chữ")
        content = QWidget(objectName='inspector')
        scroll.setWidget(content)
        form = QFormLayout(content)
        self.font_box = QFontComboBox()
        self.font_box.setCurrentFont(QFont("Arial"))
        form.addRow("Phông chữ",self.font_box)
        self.size_box = QSpinBox()
        self.outline = QSpinBox()
        self.margin = QSpinBox()
        for widget,lo,hi,value in [(self.size_box,20,180,64),(self.outline,0,18,4),(self.margin,0,300,58)]:
            widget.setSuffix(' px')
            widget.setRange(lo,hi)
            widget.setValue(value)
            widget.valueChanged.connect(self.changed)
        form.addRow("Cỡ chữ",self.size_box)
        colors = box(horizontal=True)
        self.colors = {'fill':'#ffffff','stroke':'#151820'}
        self.swatches = {k:button(colors,label,lambda k=k:self.pick(k)) for k,label in [('fill','Màu chữ'),('stroke','Màu viền')]}
        form.addRow("Màu",colors)
        form.addRow("Độ dày viền",self.outline)
        self.align = QComboBox()
        self.align.addItems('Dưới trái|Dưới giữa|Dưới phải|Giữa trái|Chính giữa|Giữa phải|Trên trái|Trên giữa|Trên phải'.split('|'))
        self.align.setCurrentIndex(1)
        form.addRow("Vị trí",self.align)
        form.addRow("Cách mép trên/dưới",self.margin)
        self.bold = QCheckBox('In đậm')
        self.bold.setChecked(True)
        form.addRow("Định dạng",self.bold)
        form.addRow(QLabel('Chọn định dạng ASS khi xuất để giữ kiểu chữ.'))
        self.font_box.currentFontChanged.connect(self.changed)
        self.align.currentIndexChanged.connect(self.changed)
        self.bold.toggled.connect(self.changed)
        actions = row(right)
        button(actions,"Xuất phụ đề",self.export)
        button(actions,"Xuất kèm giọng đọc",self.voice_dialog,True)

    def note(self,msg):
        self.status.setText(msg)
        self.status.setToolTip(msg)

    def styling(self):
        return dict(font=self.font_box.currentFont().family(),size=self.size_box.value(),
                    bold=self.bold.isChecked(),alignment=self.align.currentIndex()+1,
                    margin=self.margin.value(),outline=self.outline.value(),**self.colors)

    def pick(self,key):
        color = QColorDialog.getColor(QColor(self.colors[key]),self)
        if color.isValid():
            self.colors[key] = color.name()
            self.changed()

    def changed(self):
        for key,b in self.swatches.items():
            b.setStyleSheet(f"border-bottom:4px solid {self.colors[key]}")
        self.view.style_data = self.styling()
        self.view.update()
        self.save_timer.start()

    def save(self):
        try:
            self.draft.parent.mkdir(parents=True,exist_ok=True)
            data = dict(rows=[asdict(c) for c in self.rows],style=self.styling(),media=self.media,
                        file=self.file,selected=self.selected)
            out = QSaveFile(str(self.draft))
            payload = json.dumps(data,ensure_ascii=False).encode()
            if not out.open(QIODevice.WriteOnly) or out.write(payload)!=len(payload) or not out.commit():
                self.note('Không lưu được bản nháp.')
        except OSError as e:
            self.note(str(e))

    def restore(self):
        data = {}
        if self.draft.is_file():
            try:
                data = json.loads(self.draft.read_text(encoding='utf8'))
                self.rows = [Cue(**c) for c in data['rows']]
                self.file = data['file']
                self.selected = data['selected']
                s = data['style']
                self.font_box.setCurrentFont(QFont(s['font']))
                self.size_box.setValue(s['size'])
                self.align.setCurrentIndex(s['alignment']-1)
                self.margin.setValue(s['margin'])
                self.bold.setChecked(s['bold'])
                self.outline.setValue(s['outline'])
                self.colors = dict(fill=s['fill'],stroke=s['stroke'])
            except (ValueError,KeyError,TypeError,OSError) as e:
                self.note('Không đọc được bản nháp. '+str(e))
                data = {}
        self.set_media(data.get('media',''))
        self.changed()

    def typing(self):
        if self.selected>=0:
            if not self.text_timer.isActive():
                self.remember()
            i = self.selected
            self.rows[i] = replace(self.rows[i],text=self.text.toPlainText())
            self.table.item(i,2).setText(self.rows[i].text)
            self.line.viewport().update()
            self.show_caption()
            self.text_timer.start()
            self.save_timer.start()

    def commit_text(self):
        self.text_timer.stop()

    def remember(self):
        self.back.append((self.rows.copy(),self.selected))
        del self.back[:-100]
        self.forward.clear()
        self.undo.setEnabled(True)
        self.redo.setEnabled(False)

    def history(self,source,target):
        if source:
            self.commit_text()
            target.append((self.rows.copy(),self.selected))
            self.rows,index = source.pop()
            self.sync(index)

    def change(self,rows,index):
        self.commit_text()
        self.remember()
        self.rows = rows
        self.sync(index)

    def sync(self,index):
        with QSignalBlocker(self.table):
            self.table.setRowCount(len(self.rows))
            for i,c in enumerate(self.rows):
                for j,value in enumerate([stamp(c.start),stamp(c.end),c.text]):
                    self.table.setItem(i,j,QTableWidgetItem(value))
        self.line.arrange(self.rows)
        self.reference()
        self.undo.setEnabled(bool(self.back))
        self.redo.setEnabled(bool(self.forward))
        self.select(min(index,len(self.rows)-1),False)
        self.position(self.pos)
        self.save_timer.start()

    def select(self,i,jump=True):
        self.commit_text()
        self.selected = self.line.selected = i
        cue = self.rows[i] if i>=0 else Cue(0,20,'')
        for w in [self.split_btn,self.delete_btn,self.text,self.apply_btn,*self.inputs]:
            w.setEnabled(i>=0)
        for w,t in zip(self.inputs,[cue.start,cue.end]):
            w.setText(stamp(t if i>=0 else 0))
        with QSignalBlocker(self.text), QSignalBlocker(self.table):
            self.text.setPlainText(cue.text)
            self.table.setCurrentCell(i,0)
        if jump and i>=0:
            self.seek(cue.start)
            bar = self.line.verticalScrollBar()
            bar.setValue(self.line.lanes[i]*34)
        self.line.viewport().update()

    def add(self):
        a = min(self.pos,MAX_MS-20)
        self.change(self.rows+[Cue(a,min(a+2200,MAX_MS),'')],len(self.rows))
        self.tabs.setCurrentIndex(0)
        self.text.setFocus()

    def remove(self):
        i = self.selected
        if i>=0:
            self.change(self.rows[:i]+self.rows[i+1:],i)

    def retime(self,i,a,b):
        rows = self.rows.copy()
        rows[i] = replace(rows[i],start=a,end=b)
        if rows!=self.rows:
            self.change(rows,i)

    def apply(self):
        try:
            self.retime(self.selected,*(parse_time(w.text()) for w in self.inputs))
        except ValueError as e:
            self.note(str(e))

    def split(self):
        i = self.selected
        c = self.rows[i]
        if not c.start+20<=self.pos<=c.end-20:
            return self.note('Đặt con trỏ bên trong đoạn cần tách.')
        self.change(self.rows[:i]+[replace(c,end=self.pos),replace(c,start=self.pos)]+self.rows[i+1:],i+1)

    def shift(self):
        if not self.rows:
            return
        value,ok = QInputDialog.getDouble(self,'Dời toàn bộ phụ đề','Số giây dịch chuyển (âm để dời sớm)',0,-359999,359999,3)
        if ok and value:
            delta = round(value*1000)
            try:
                self.change([Cue(c.start+delta,c.end+delta,c.text) for c in self.rows],self.selected)
            except ValueError as e:
                self.note(str(e))

    def paste(self):
        value,ok = QInputDialog.getMultiLineText(self,'Dán kịch bản','Mỗi dòng sẽ thành một đoạn phụ đề.')
        if ok:
            lines = [s.strip() for s in value.splitlines() if s.strip()]
            try:
                if lines:
                    self.change(self.rows+[Cue(self.pos+i*2500,self.pos+i*2500+2500,s) for i,s in enumerate(lines)],len(self.rows))
            except ValueError as e:
                self.note(str(e))

    def confirm(self):
        return not self.rows or QMessageBox.question(self,'Thay phụ đề','Thay các đoạn phụ đề hiện tại?')==QMessageBox.Yes

    def new(self):
        if self.confirm():
            self.file = ''
            self.folder.hide()
            self.set_media('')
            self.change([],-1)
            self.note('')

    def load(self):
        name,_ = QFileDialog.getOpenFileName(self,'Nhập SRT','','Phụ đề (*.srt)')
        if name and self.confirm():
            try:
                rows = read_srt(Path(name).read_text(encoding='utf-8-sig'))
                self.file = name
                self.change(rows,0)
                self.seek(rows[0].start)
                self.note(f'Đã nhập {len(rows)} đoạn.')
            except (OSError,ValueError) as e:
                self.note(str(e))

    def open_media(self):
        name,_ = QFileDialog.getOpenFileName(self,"Mở media",self.media,
            "Video và âm thanh (*.mp4 *.mov *.mkv *.avi *.webm *.wav *.mp3 *.flac *.ogg *.m4a *.aac *.opus);;Tất cả (*)")
        if name:
            self.set_media(name)

    def set_media(self,name):
        self.pause()
        self.media = name if name and Path(name).is_file() else ''
        if name and not self.media:
            self.note('Không tìm thấy media tham chiếu.')
        self.browse.setText('Đổi tệp' if self.media else 'Mở media')
        self.details.setToolTip(self.media)
        self.auto.setEnabled(bool(self.media))
        self.detach.setVisible(bool(self.media))
        self.view.frame = None
        self.player.setSource(QUrl.fromLocalFile(self.media) if self.media else QUrl())
        self.duration(0)
        self.position(0)
        self.save_timer.start()

    def reference(self):
        audio = self.media and self.player.hasAudio() and not self.player.hasVideo()
        kind = 'Âm thanh' if audio else 'Video'
        image = self.host.icon(('audio' if audio else 'film') if self.media else 'open','#c9c3dc')
        self.source_icon.setPixmap(image.pixmap(26,26))
        self.view.audio_icon = image.pixmap(48,48) if audio else None
        self.view.update()
        if self.media:
            name = Path(self.media).name
            self.filename.setText(name)
            self.filename.setToolTip(self.media)
            self.details.setText(kind+' tham chiếu · '+stamp(self.line.duration) if self.line.duration else 'Đang đọc media…')
            self.line.media = kind+' tham chiếu · '+name
        else:
            self.filename.setToolTip('')
            self.filename.setText('Chỉ phụ đề' if self.rows else 'Chưa mở media')
            self.details.setText('Phát theo timeline' if self.rows else 'Chọn video hoặc âm thanh tham chiếu')
            self.line.media = ''
        self.line.bounds()

    def duration(self,ms):
        self.line.duration = ms
        self.reference()
        self.position(self.pos)

    def length(self):
        return max(self.line.duration, max((c.end for c in self.rows),default=0))

    def show_caption(self):
        self.view.content = '\n'.join(c.text for c in self.rows if c.start<=self.pos<c.end)
        self.view.update()

    def position(self,ms):
        self.pos = self.line.position = min(MAX_MS,max(0,ms))
        self.clock.setText(stamp(self.pos)+'  /  '+stamp(self.length()))
        self.play.setEnabled(bool(self.media or self.rows))
        self.show_caption()
        bar = self.line.horizontalScrollBar()
        px = ms*self.line.scale-bar.value()
        if px<0 or px>self.line.viewport().width():
            bar.setValue(round(ms*self.line.scale)-30)
        self.line.viewport().update()

    def seek(self,ms):
        if self.media:
            self.player.setPosition(ms)
        if self.tick.isActive():
            self.origin = ms
            self.watch.restart()
        self.position(ms)

    def play_label(self):
        self.play.setText('Tạm dừng' if self.tick.isActive() or self.player.isPlaying() else 'Phát')

    def pause(self):
        self.tick.stop()
        self.player.pause()
        self.play_label()

    def toggle(self):
        if self.tick.isActive() or self.player.isPlaying():
            return self.pause()
        if self.pos >= (self.line.duration or self.length()):
            self.seek(0)
        if self.media:
            self.player.play()
        else:
            self.origin = self.pos
            self.watch.start()
            self.tick.start()
        self.play_label()

    def advance(self):
        self.position(min(self.length(),self.origin+self.watch.elapsed()))
        if self.pos>=self.length():
            self.pause()

    def hideEvent(self,e):
        self.pause()
        self.save()
        super().hideEvent(e)

    def shutdown(self):
        self.pause()
        self.save()
        if self.job:
            self.request('stop')

    def request(self,action,**params):
        packet = json.dumps(dict(action=action,**params),ensure_ascii=False).encode()
        self.send('caption '+base64.b64encode(packet).decode())

    def begin(self,action,folder=None):
        self.pause()
        self.save()
        self.stage = tempfile.TemporaryDirectory(dir=folder)
        self.job = action
        self.body.setDisabled(True)
        self.stop.show()
        self.folder.hide()
        return Path(self.stage.name)

    def finish(self):
        if self.stage:
            self.stage.cleanup()
        self.stage = self.job = None
        self.stop.hide()
        self.body.setEnabled(True)

    def recognize(self):
        if self.media and self.confirm():
            try:
                root = self.begin('recognize')
                self.note("Đang nhận dạng và canh thời gian từng từ…")
                self.request('recognize',media=self.media,language=self.lang.currentData() or '',output=str(root/'auto.srt'))
            except OSError as e:
                self.finish()
                self.note(str(e))

    def receive(self,d):
        if 'languages' in d:
            self.lang.clear()
            for key,label in d['languages']:
                self.lang.addItem(label,key)
            self.lang.setCurrentIndex(max(0,self.lang.findData(d['language'])))
        if 'capcut' in d:
            if self.voices is None and d.get("clone") and getattr(self,"dialog",None):
                self.engine.setCurrentIndex(2)
            self.voices = d
            if getattr(self,'dialog',None):
                self.populate()
                self.reload.setEnabled(True)
        if 'message' in d:
            self.note(d['message'])
        if 'error' in d:
            self.note(d['error'])
            if getattr(self,'dialog',None):
                self.voice_note.setText(d['error'])
                self.reload.setEnabled(True)
            else:
                self.finish()
        if d.get('done') and self.stage:
            try:
                if self.job=='recognize':
                    text = (Path(self.stage.name)/'auto.srt').read_text(encoding='utf8')
                    if not text.strip():
                        return self.note('Không phát hiện lời thoại.')
                    rows = read_srt(text)
                    self.change(rows,0)
                    self.seek(rows[0].start)
                    self.note(f'Đã tạo {len(rows)} đoạn phụ đề.')
                else:
                    self.publish(True)
            except (OSError,ValueError) as e:
                self.note(str(e))
            finally:
                self.finish()

    def populate(self):
        engine = self.engine.currentData()
        self.reload.setVisible(engine=='capcut')
        self.voice.setEnabled(engine!='configured')
        self.voice.clear()
        if engine=='configured':
            self.voice.addItem("Theo Thiết lập chung","")
        elif self.voices:
            for key,name in self.voices[engine]:
                self.voice.addItem(name,key)
        self.choose.setEnabled(self.voice.count()>0)
        if engine == 'configured':
            self.voice.setItemText(0,(self.voices or {}).get("configured") or "Theo Thiết lập chung")
            self.voice_note.setText("Giọng được lấy từ Thiết lập chung → Giọng đọc.")
        else:
            self.voice_note.setText('' if self.voice.count() else 'Đang chờ danh sách giọng…')

    def voice_dialog(self):
        if not any(c.text.strip() for c in self.rows):
            return self.note("Hãy thêm ít nhất một đoạn có nội dung trước khi xuất.")
        dlg = self.dialog = QDialog(self)
        dlg.setWindowTitle('Tạo giọng đọc từ phụ đề')
        dlg.setMinimumWidth(420)
        v = box(dlg,pad=16)
        badge(v,'Xuất phụ đề và tệp WAV cùng tên, trong cùng thư mục.')
        form = QFormLayout()
        v.addLayout(form)
        self.engine = QComboBox()
        for label,key in [('CapCut TTS','capcut'),('Google TTS','google'),('Theo Thiết lập chung · TTS','configured')]:
            self.engine.addItem(label,key)
        form.addRow('Nguồn giọng',self.engine)
        voices = box(horizontal=True)
        self.voice = QComboBox()
        self.voice.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        voices.addWidget(self.voice,1)
        self.reload = button(voices,'Tải giọng',self.reload_voices)
        form.addRow('Giọng đọc',voices)
        self.speed = QSpinBox()
        self.engine.setAccessibleName("Nguồn giọng")
        self.voice.setAccessibleName("Giọng đọc")
        self.speed.setAccessibleName("Tốc độ")
        self.speed.setRange(50,200)
        self.speed.setValue(100)
        self.speed.setSuffix(" %")
        form.addRow('Tốc độ',self.speed)
        self.voice_note = badge(v,'')
        self.voice_note.setWordWrap(True)
        actions = row(v)
        actions.addStretch()
        self.choose = button(actions,'Chọn nơi lưu',dlg.accept,True)
        button(actions,'Hủy',dlg.reject)
        self.engine.currentIndexChanged.connect(self.populate)
        self.voices = None
        self.populate()
        self.request('voices')
        QTimer.singleShot(0,dlg.raise_)
        QTimer.singleShot(0,dlg.activateWindow)
        ok = dlg.exec()
        self.dialog = None
        if ok:
            self.export(dict(engine=self.engine.currentData(),voice=self.voice.currentData(),speed=self.speed.value()))
        dlg.deleteLater()

    def reload_voices(self):
        self.reload.setEnabled(False)
        self.voice_note.setText('Đang tải giọng…')
        self.request('refresh')

    def export(self,voice=None):
        if not any(c.text.strip() for c in self.rows):
            return self.note('Hãy thêm ít nhất một đoạn có nội dung trước khi xuất.')
        self.commit_text()
        filters = 'Phụ đề SubRip (*.srt);;Phụ đề có kiểu chữ ASS (*.ass)'
        try:
            if self.file:
                default = Path(self.file)
            else:
                folder = self.draft.parent
                if self.use_library:
                    from video_library import home, state_folder
                    folder = home(state_folder())/"Subtitles"
                folder.mkdir(parents=True,exist_ok=True)
                default = folder/((Path(self.media).stem or 'Phu de')+'.srt')
            path,kind = QFileDialog.getSaveFileName(
                self,'Lưu phụ đề',str(default),filters,filters.split(';;')[int(default.suffix.lower()=='.ass')],
                options=QFileDialog.Option.DontConfirmOverwrite)
            if not path:
                return
            dest = target_path(path,'.ass' if '(*.ass)' in kind else '.srt')
            reference = Path(self.media) if self.media else None
            if confirm_target(self,dest,reference) and (not voice or confirm_target(self,dest.with_suffix('.wav'),reference)):
                self.stage_export(dest,voice)
        except (OSError,ValueError) as e:
            self.note(str(e))
            self.finish()
            QMessageBox.warning(self,"Không xuất được phụ đề",str(e))

    def stage_export(self,dest,voice=None):
        targets = [dest,dest.with_suffix('.wav')] if voice else [dest]
        if dest.suffix.lower() not in (".srt",".ass"):
            raise ValueError("Định dạng xuất phụ đề được hỗ trợ là SRT hoặc ASS.")
        self.expected = {p:file_state(p) for p in targets}
        if self.media and any(p.resolve()==Path(self.media).resolve() or
                              (p.exists() and Path(self.media).exists() and p.samefile(self.media)) for p in targets):
            raise ValueError("Không thể ghi đè media tham chiếu.")
        self.destination = dest
        root = self.begin('voice' if voice else 'export',dest.parent)
        srt = root/'source.srt'
        srt.write_text(caption_text(self.rows),encoding='utf-8-sig')
        if dest.suffix.lower()=='.ass':
            (root/'source.ass').write_text(caption_text(self.rows,self.styling()),encoding='utf-8-sig')
        if voice:
            self.note("Đang tạo giọng đọc theo timeline…")
            self.request('voice',path=str(srt),output=str(root/'source.wav'),**voice)
        else:
            self.publish(False)
            self.finish()

    def publish(self,voice):
        root = Path(self.stage.name)
        targets = [self.destination]
        if voice:
            targets.append(self.destination.with_suffix('.wav'))
        for p in targets:
            if file_state(p) != self.expected[p]:
                raise ValueError(f"{p.name} đã thay đổi trong lúc xử lý. Hãy chọn lại nơi lưu.")
        backups,done = [],[]
        try:
            for p in targets:
                f = root/('source'+p.suffix.lower())
                if not f.stat().st_size:
                    raise ValueError('Tệp kết quả trống.')
                if p.exists():
                    if not p.is_file():
                        raise ValueError('Đích lưu không phải tệp.')
                    backup = root/('backup'+p.suffix)
                    p.replace(backup)
                    backups.append((backup,p))
                f.replace(p)
                done.append(p)
        except Exception:
            for p in done:
                p.unlink(missing_ok=True)
            for backup,p in backups:
                backup.replace(p)
            raise
        self.file = str(self.destination)
        self.note('Đã lưu '+' và '.join(p.name for p in targets))
        self.status.setToolTip(str(self.destination.parent))
        if self.use_library:
            try:
                from media_picker import remember
                remember(3,[self.destination])
                if voice:
                    remember(1,[targets[1]])
            except OSError as exc:
                self.note(f"Đã lưu tệp, chưa cập nhật Kho. {exc}")
        self.folder.show()
        self.save_timer.start()
