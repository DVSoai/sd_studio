"""Local transcription and manual translation workspaces. No AI or speech jobs."""
from pathlib import Path
import re
import sys

from PySide6.QtCore import Qt, QUrl, QSize, QSignalBlocker
from PySide6.QtGui import QDesktopServices, QPainter, QLinearGradient, QColor, QPainterPath, QPixmap
from PySide6.QtWidgets import (
    QWidget, QFrame, QLabel, QLineEdit, QPushButton, QTextEdit, QComboBox,
    QCheckBox, QTableWidget, QTableWidgetItem, QDialog, QFileDialog, QMessageBox,
    QVBoxLayout, QHBoxLayout, QGridLayout, QScrollArea,
)
from subtitle_tracks import timestamp, publish_srt, confirm_target, file_state
from profile_store import atomic
from video_page import action_icon

LANGUAGES = (
    ("zh","Tiếng Trung (Quan thoại)"), ("en","Tiếng Anh"), ("vi","Tiếng Việt"),
    ("fr","Tiếng Pháp"), ("hi","Tiếng Hindi"), ("ru","Tiếng Nga"),
    ("zh-Hant","Tiếng Trung phồn thể"), ("ja","Tiếng Nhật"), ("th","Tiếng Thái"),
    ("de","Tiếng Đức"), ("it","Tiếng Ý"), ("yue","Tiếng Quảng Đông"),
    ("ko","Tiếng Hàn"), ("id","Tiếng Indonesia"), ("es","Tiếng Tây Ban Nha"), ("pt","Tiếng Bồ Đào Nha"),
)
TRANSCRIPT = "Soạn lời thoại"
MULTILINGUAL = "Biên tập SRT đa ngôn ngữ"
MEDIA = "Video (*.mp4 *.mov *.mkv *.webm *.avi);;Tất cả tệp (*);;Âm thanh (*.wav *.mp3 *.m4a *.aac *.flac)"
STYLE = """
#manualTools, #manualPage, #manualEdit {background:#0e131d;color:#f1f5f9;border:0}
#manualTools QLabel, #manualEdit QLabel {color:#f1f5f9;background:transparent;border:0;font-size:13px}
#manualTools QLabel#muted, #manualEdit QLabel#muted {color:#94a3b8;font-size:12px}
#manualTools QFrame#card {background:#141c2b;border:1px solid #26354d;border-radius:12px}
#manualTools QPushButton, #manualEdit QPushButton {background:#233047;color:#f1f5f9;
    border:1px solid #3c5070;border-radius:8px;padding:0 14px;min-height:34px;font-size:13px}
#manualTools QPushButton#primary, #manualEdit QPushButton#primary {background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #6366f1,stop:1 #4f46e5);
    border-color:#818cf8;font-weight:bold}
#manualTools QPushButton:hover,#manualEdit QPushButton:hover {border-color:#818cf8;background:#2e3f5e}
#manualTools QLineEdit,#manualTools QTextEdit,#manualTools QComboBox,#manualTools QTableWidget,
#manualEdit QTableWidget,#manualEdit QLineEdit {background:#0b101a;color:#f1f5f9;border:1px solid #26354d;
    border-radius:8px;padding:7px 10px;font-size:13px;selection-background-color:#293457}
#manualTools QComboBox QAbstractItemView {background:#141c2b;color:#f1f5f9;selection-background-color:#293457}
#manualTools QComboBox {min-height:20px}
#manualTools QComboBox, #manualTools QLineEdit {padding:4px 10px}
#manualTools QPushButton {min-height:28px}
#manualEdit QTableWidget QLineEdit {padding:0 2px}
#manualEdit QHeaderView, #manualTools QHeaderView {background:#141c2b}
#manualTools QCheckBox {color:#f1f5f9;font-size:13px;spacing:7px}
#manualTools QHeaderView::section,#manualEdit QHeaderView::section {background:#202b42;color:#cbd5e1;border:0;padding:5px}
#manualTools QTableCornerButton::section,#manualEdit QTableCornerButton::section {background:#202b42;border:0}
#manualTools QTableWidget,#manualEdit QTableWidget {gridline-color:#26354d;padding:0}
"""


def time_ms(value):
    match = re.fullmatch(r"(\d{2}):(\d{2}):(\d{2})[,.](\d{3})",value.strip())
    if not match:
        raise ValueError("Mốc thời gian SRT không hợp lệ: "+value)
    h,m,s,ms = map(int,match.groups())
    return ((h*60+m)*60+s)*1000+ms


def source_lines(path):
    # Preserve source row order while editing, including cues shorter than 20 ms.
    result = []
    for block in re.split(r"\n\s*\n", path.read_text("utf-8-sig").strip()):
        lines = block.splitlines()
        if lines and lines[0].strip().isdigit():
            lines.pop(0)
        if len(lines)<2 or "-->" not in lines[0]:
            continue
        start,end = map(time_ms,lines[0].split("-->",1))
        body = "\n".join(lines[1:]).strip()
        if body and end>start:
            result.append((start,end,body))
    if not result:
        raise ValueError("Không tìm thấy phụ đề hợp lệ trong tệp SRT")
    return result


def button(text, fn, icon="", primary=False):
    b = QPushButton(text)
    if icon:
        b.setIcon(action_icon(icon))
        b.setIconSize(QSize(20,20))
    if primary:
        b.setObjectName("primary")
    b.setCursor(Qt.PointingHandCursor)
    b.setAutoDefault(False)
    b.clicked.connect(fn)
    return b


def field(form,name,control):
    col = QVBoxLayout()
    col.setSpacing(6)
    label = QLabel(name)
    label.setBuddy(control)
    col.addWidget(label)
    col.addWidget(control)
    form.addLayout(col)


def read_only(text):
    cell = QTableWidgetItem(text)
    cell.setFlags(Qt.ItemIsEnabled|Qt.ItemIsSelectable)
    return cell


def table(parent,headers,widths):
    t = QTableWidget(0,3,parent)
    t.setHorizontalHeaderLabels(headers)
    t.horizontalHeader().setStretchLastSection(True)
    for i,w in enumerate(widths):
        t.setColumnWidth(i,w)
    t.setWordWrap(True)
    return t


class Hero(QFrame):
    def __init__(self,key,title,description,tag):
        super().__init__()
        self.setFixedHeight(178)
        folder = Path(sys._MEIPASS)/"tab-art" if getattr(sys,"frozen",False) else Path(__file__).resolve().parents[1]/"assets/studio/desktop/assets/tab-art"
        self.art = QPixmap(str(folder/(key+".png")))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(25,20,25,20)
        layout.setSpacing(6)
        for text,size,color,weight in [(tag,10,"#67def5",800),(title,25,"#f4f2ff",800),(description,12,"#c2c4e4",400)]:
            item = QLabel(text)
            item.setStyleSheet(f"color:{color};font-size:{size}px;font-weight:{weight};background:transparent;"+
                               ("letter-spacing:1.5px" if size==10 else ""))
            item.setWordWrap(True)
            if size==12:
                item.setMaximumWidth(500)
            layout.addWidget(item)
        layout.addStretch()

    def paintEvent(self,event):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing|QPainter.SmoothPixmapTransform)
        shape = QPainterPath()
        shape.addRoundedRect(1,1,self.width()-2,self.height()-2,16,16)
        p.setClipPath(shape)
        p.fillPath(shape,QColor("#141c2b"))
        if not self.art.isNull():
            size = self.art.size().scaled(self.size(),Qt.KeepAspectRatioByExpanding)
            p.drawPixmap(0,round((self.height()-size.height())*.58),size.width(),size.height(),self.art)
        shade = QLinearGradient(0,0,self.width(),0)
        for at,alpha in [(0,250),(.47,228),(.76,109),(1,64)]:
            shade.setColorAt(at,QColor(20,28,43,alpha) if at<1 else QColor(34,44,80,64))
        p.fillPath(shape,shade)
        p.setClipping(False)
        p.setPen(QColor("#26354d"))
        p.drawPath(shape)
        p.end()


class ManualPage(QScrollArea):
    def __init__(self,output,transcript=False):
        super().__init__()
        self.output = Path(output)
        self.setObjectName("manualTools")
        self.setStyleSheet(STYLE)
        self.setWidgetResizable(True)
        body = QWidget()
        body.setObjectName("manualPage")
        self.setWidget(body)
        self.layout_box = QVBoxLayout(body)
        self.layout_box.setContentsMargins(*((26,24,26,24) if transcript else (20,14,20,14)))
        self.layout_box.setSpacing(16 if transcript else 9)

    def panel(self,margin,spacing):
        frame = QFrame()
        frame.setObjectName("card")
        self.layout_box.addWidget(frame)
        form = QVBoxLayout(frame)
        form.setContentsMargins(margin,margin,margin,margin)
        form.setSpacing(spacing)
        return form

    def path_row(self,form,title,hint,pattern="",on_pick=None):
        group = QWidget()
        layout = QHBoxLayout(group)
        layout.setContentsMargins(0,0,0,0)
        layout.setSpacing(8)
        text = QLineEdit()
        text.setPlaceholderText(hint)
        layout.addWidget(text,1)
        def pick():
            path = (QFileDialog.getOpenFileName(self,"Chọn tệp",text.text(),pattern)[0] if pattern
                    else QFileDialog.getExistingDirectory(self,"Chọn thư mục",text.text() or str(self.output)))
            if path:
                text.setText(path)
                if on_pick:
                    on_pick()
        layout.addWidget(button("Chọn tệp" if pattern else "Chọn thư mục",pick,"open"))
        field(form,title,group)
        return text


class TranscriptPage(ManualPage):
    def __init__(self,output):
        super().__init__(output,True)
        self.layout_box.addWidget(Hero("transcript",TRANSCRIPT,
            "Mở media để nghe, nhập lời thoại thủ công và lưu thành tệp văn bản.","SD STUDIO"))
        form = self.panel(18,14)
        self.source = self.path_row(form,"Media nguồn","Chọn video hoặc âm thanh",MEDIA)
        form.addWidget(button("Mở media để nghe",self.play,"play"))
        self.text = QTextEdit()
        self.text.setAcceptRichText(False)
        self.text.setMinimumHeight(250)
        self.text.setPlaceholderText("Nhập lời thoại khi nghe media…")
        field(form,"Lời thoại",self.text)
        form.addWidget(button("Lưu lời thoại",self.save,"save",True))
        self.layout_box.addStretch()

    def play(self):
        path = Path(self.source.text().strip())
        if not path.is_file() or path.suffix.lower() not in {
                ".mp4",".mov",".mkv",".webm",".avi",".wav",".mp3",".m4a",".aac",".flac",
                ".opus",".ogg",".wma",".wmv",".m4v",".mpg",".mpeg",".ts",".flv",".mka",".aiff",".ac3"}:
            QMessageBox.information(self,"Chưa có media","Hãy chọn tệp video hoặc âm thanh.")
            return
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.absolute()))):
            QMessageBox.warning(self,"Soạn lời thoại","Không mở được trình phát của máy.")

    def save(self):
        content = self.text.toPlainText()
        if not content.strip():
            QMessageBox.information(self,"Chưa có nội dung","Hãy nhập nội dung trước khi lưu.")
            return
        try:
            self.output.mkdir(parents=True,exist_ok=True)
            name = QFileDialog.getSaveFileName(self,"Lưu văn bản",str(self.output/"loi-thoai.txt"),"Văn bản (*.txt)")[0]
            if not name:
                return
            path = Path(name)
            if path.suffix.lower()!=".txt":
                path = Path(name+".txt")
                if path.exists() and QMessageBox.question(self,"Thay tệp",path.name+"?")!=QMessageBox.Yes:
                    return
            atomic(path,content.encode("utf-8-sig"))
            QMessageBox.information(self,"Đã lưu văn bản",str(path))
        except OSError as exc:
            QMessageBox.warning(self,"Không lưu được lời thoại",str(exc))


class SubtitleEditDialog(QDialog):
    def __init__(self,layers,language,current,parent=None):
        super().__init__(parent)
        self.setObjectName("manualEdit")
        self.setStyleSheet(STYLE)
        self.setWindowTitle("Biên tập phụ đề · "+language)
        self.resize(1040,660)
        col = QVBoxLayout(self)
        col.setContentsMargins(18,18,18,18)
        heading = QLabel(f"{language} · {len(layers)} câu")
        heading.setStyleSheet("font-size:22px;font-weight:bold")
        col.addWidget(heading)
        help_text = QLabel("Nhập nội dung vào cột Bản dịch. Mốc thời gian được giữ từ SRT gốc.")
        help_text.setObjectName("muted")
        col.addWidget(help_text)
        self.table = table(self,["Timecode","Nội dung gốc","Bản dịch"],[175,365])
        self.table.setRowCount(len(layers))
        self.table.verticalHeader().setDefaultSectionSize(62)
        for i,(start,end,text) in enumerate(layers):
            self.table.setItem(i,0,read_only(timestamp(start)+" → "+timestamp(end)))
            self.table.setItem(i,1,read_only(text))
            self.table.setItem(i,2,QTableWidgetItem(current[i] if i<len(current) else ""))
        col.addWidget(self.table,1)
        bar = QHBoxLayout()
        bar.addStretch()
        bar.addWidget(button("Đóng",self.reject))
        bar.addWidget(button("Lưu bản biên tập",self.accept,"save",True))
        col.addLayout(bar)

    def translated_lines(self):
        return [self.table.item(i,2).text().strip() for i in range(self.table.rowCount())]


class SubtitleWorkspace(ManualPage):
    def __init__(self,output):
        super().__init__(output)
        self.layers = []
        self.loaded = None
        self.drafts = {}
        self.layout_box.addWidget(Hero("srt",MULTILINGUAL,
            "Một tệp gốc · Nhiều bản ngôn ngữ · Giữ nguyên mốc thời gian. Biên dịch thủ công trên máy.",
            "SUBTITLE / DỊCH SRT"))
        form = self.panel(16,9)
        form.parentWidget().setMinimumHeight(340)
        self.source = self.path_row(form,"Tệp phụ đề gốc","Chọn file phụ đề gốc .srt",
                                    "Phụ đề SubRip (*.srt)",self.load_source)
        self.source.editingFinished.connect(self.load_source)
        self.source_language = QComboBox()
        for code,name in LANGUAGES:
            self.source_language.addItem(name,code)
        field(form,"Ngôn ngữ gốc",self.source_language)
        self.context = QComboBox()
        self.context.addItems(["Video chung","Phim và giải trí","Tin tức","Giáo dục","Nội dung cá nhân"])
        field(form,"Loại nội dung",self.context)
        row = QHBoxLayout()
        row.addWidget(QLabel("Ngôn ngữ đích"))
        row.addStretch()
        row.addWidget(button("Chọn tất cả",lambda:self.set_all_targets(True)))
        row.addWidget(button("Bỏ chọn",lambda:self.set_all_targets(False)))
        form.addLayout(row)
        grid = QGridLayout()
        grid.setHorizontalSpacing(22)
        grid.setVerticalSpacing(5)
        self.targets = {}
        for i,(code,name) in enumerate(LANGUAGES):
            box = QCheckBox(name)
            box.setChecked(code=="vi")
            box.toggled.connect(self.refresh_table)
            self.targets[code] = box
            grid.addWidget(box,i%6,i//6)
        form.addLayout(grid)
        self.output_folder = self.path_row(form,"Thư mục lưu","Để trống: lưu cùng thư mục file gốc")
        self.table = table(self,["Ngôn ngữ","Trạng thái","Tệp sẽ lưu"],[220,180])
        self.table.setMinimumHeight(160)
        self.table.cellDoubleClicked.connect(self.edit_target)
        self.layout_box.addWidget(self.table,1)
        self.note = QLabel("Chọn SRT, sau đó nhấp đúp vào ngôn ngữ để nhập bản dịch.")
        self.note.setTextFormat(Qt.PlainText)
        self.note.setWordWrap(True)
        self.note.setObjectName("muted")
        self.layout_box.addWidget(self.note)
        actions = QHBoxLayout()
        actions.addWidget(button("Mở thư mục",self.open_output_folder,"open"))
        actions.addStretch()
        actions.addWidget(button("Lưu các bản SRT",self.save_subtitles,"save",True))
        self.layout_box.addLayout(actions)
        self.refresh_table()

    def selected_targets(self):
        return [(key,name) for key,name in LANGUAGES if self.targets[key].isChecked()]

    def set_all_targets(self,selected):
        for box in self.targets.values():
            with QSignalBlocker(box):
                box.setChecked(selected)
        self.refresh_table()

    def load_source(self):
        source = self.source.text().strip()
        try:
            layers = source_lines(Path(source)) if source else []
        except (OSError,ValueError) as exc:
            self.note.setText(f"Không đọc được SRT: {exc}")
            self.loaded = None
            self.layers = []
        else:
            if self.layers and len(layers)!=len(self.layers):
                self.drafts.clear()
            self.layers = layers
            self.loaded = source
            self.note.setText(f"Đã đọc {len(layers)} câu phụ đề. Nhấp đúp vào ngôn ngữ để biên tập."
                              if layers else "Chưa chọn SRT")
        self.refresh_table()

    def refresh_table(self):
        targets = self.selected_targets()
        self.table.setRowCount(len(targets))
        source = self.source.text().strip()
        for row,(code,name) in enumerate(targets):
            count = sum(bool(t.strip()) for t in self.drafts.get(code,[]))
            status = f"{count}/{len(self.layers)} câu" if self.layers else "Chưa chọn SRT"
            filename = f"{Path(source).stem}.{code}.srt" if source else "—"
            for i,value in enumerate([name,status,filename]):
                self.table.setItem(row,i,read_only(value))

    def edit_target(self,row,_column=0):
        if self.loaded!=self.source.text().strip():
            self.load_source()
        if not self.layers:
            QMessageBox.information(self,"Chưa có SRT","Hãy chọn tệp SRT gốc trước.")
            return
        selected = self.selected_targets()
        if not 0<=row<len(selected):
            return
        code,name = selected[row]
        dialog = SubtitleEditDialog(self.layers,name,self.drafts.get(code,[]),self)
        if dialog.exec()==QDialog.Accepted:
            self.drafts[code] = dialog.translated_lines()
            self.refresh_table()
        dialog.deleteLater()

    def output_path(self):
        folder = self.output_folder.text().strip()
        return Path(folder) if folder else Path(self.source.text().strip()).parent

    def open_output_folder(self):
        folder = self.output_path() if self.source.text().strip() else self.output
        try:
            folder.mkdir(exist_ok=True,parents=True)
            if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder.absolute()))):
                self.note.setText("Không mở được thư mục lưu.")
        except OSError as exc:
            self.note.setText(str(exc))

    def save_subtitles(self):
        if self.loaded!=self.source.text().strip():
            self.load_source()
        if not self.layers:
            QMessageBox.information(self,"Chưa có SRT","Hãy chọn và biên tập tệp SRT gốc.")
            return
        targets = self.selected_targets()
        if not targets:
            QMessageBox.information(self,"Chưa chọn ngôn ngữ","Hãy chọn ít nhất một ngôn ngữ đích.")
            return
        ready = []
        for code,name in targets:
            lines = self.drafts.get(code,[])
            if len(lines)==len(self.layers) and all(t.strip() for t in lines):
                ready.append((code,name,lines))
        if not ready:
            QMessageBox.information(self,"Bản dịch chưa hoàn tất",
                                    "Nhấp đúp vào ngôn ngữ và nhập đủ nội dung trước khi lưu SRT.")
            return
        folder = self.output_path()
        source = Path(self.loaded)
        saved = []
        error = ""
        try:
            folder.mkdir(exist_ok=True,parents=True)
            for code,name,lines in ready:
                path = folder/f"{source.stem}.{code}.srt"
                before = file_state(path)
                if not confirm_target(self,path,source):
                    continue
                publish_srt(path,[(a,b,text) for (a,b,_),text in zip(self.layers,lines,strict=True)],expected=before,register=False)
                saved.append((name,path))
        except (OSError,ValueError) as exc:
            error = f"Không lưu được SRT: {exc}"
        if saved:
            from media_picker import remember
            try:
                remember(3,[p for _,p in saved])
            except OSError as exc:
                error += f" Không cập nhật được Kho: {exc}"
        summary = f"Đã lưu {len(saved)} bản SRT: "+", ".join(name for name,_ in saved)+"." if saved else ""
        self.note.setText(" ".join(filter(None,[summary,error])) or "Đã hủy lưu.")
        self.refresh_table()
