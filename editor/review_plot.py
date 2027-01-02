"""Supplemental plot notes for a single Review job."""
import codecs
from pathlib import Path
import unicodedata
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile

from PySide6.QtWidgets import (
    QDialog, QFileDialog, QHBoxLayout, QLabel, QMessageBox,
    QPlainTextEdit, QPushButton, QVBoxLayout,
)
from editor_icons import editor_icon

MAX_PLOT_CONTEXT = 40_000
MAX_XML = 12 * 1024 * 1024
MAX_TXT = 512 * 1024


def _word(path):
    try:
        with ZipFile(path) as doc, doc.open("word/document.xml") as stream:
            xml = stream.read(MAX_XML + 1)
        if len(xml) > MAX_XML:
            raise ValueError("Phần văn bản trong tệp Word quá lớn.")
        if b"<!DOCTYPE" in xml.replace(b"\0", b"").upper():
            raise ValueError("Tệp Word chứa cấu trúc XML không được hỗ trợ.")
        root = ElementTree.fromstring(xml)
    except (BadZipFile, KeyError, RuntimeError, ElementTree.ParseError, LookupError) as exc:
        raise ValueError("Tệp Word bị hỏng hoặc không đọc được. Hãy lưu lại dưới dạng .docx.") from exc
    ns, sep, kind = root.tag.rpartition("}")
    if not sep or kind != "document":
        raise ValueError("Không tìm thấy phần văn bản trong tệp Word.")
    prefix = ns + sep
    paragraph = prefix + "p"
    breaks = {prefix + "br": "\n", prefix + "cr": "\n", prefix + "tab": "\t"}
    lines = []
    for block in root.iter(paragraph):
        # A nested paragraph (e.g. inside a text box) has its own turn in root.iter.
        pending = list(reversed(block))
        parts = []
        while pending:
            child = pending.pop()
            if child.tag == prefix + "t":
                parts.append(child.text or "")
            elif child.tag in breaks:
                parts.append(breaks[child.tag])
            elif child.tag != paragraph:
                pending.extend(reversed(child))
        lines.append("".join(parts))
    return "\n".join(lines)


def read_context(path):
    path = Path(path)
    suffix = path.suffix.casefold()
    if suffix == ".docx":
        text = _word(path)
    elif suffix == ".txt":
        with path.open("rb") as stream:
            raw = stream.read(MAX_TXT + 1)
        if len(raw) > MAX_TXT:
            raise ValueError("Tệp TXT quá lớn. Hãy chọn phần nội dung cần dùng.")
        try:
            if raw.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
                text = raw.decode("utf-16")
            else:
                try:
                    text = raw.decode("utf-8-sig")
                except UnicodeDecodeError:
                    text = raw.decode("cp1258")
        except UnicodeError as exc:
            raise ValueError("Không đọc được mã hóa của tệp TXT. Hãy lưu tệp ở định dạng UTF-8.") from exc
    else:
        raise ValueError("Chọn tệp Word (.docx) hoặc văn bản (.txt).")
    if any(ord(c) < 32 and c not in "\n\r\t\f" for c in text):
        raise ValueError("Tệp có dữ liệu nhị phân. Hãy lưu lại dưới dạng Word (.docx) hoặc TXT UTF-8.")
    text = unicodedata.normalize("NFC", text.replace("\r\n", "\n").replace("\r", "\n")).strip()
    if not text:
        raise ValueError("Tệp không có nội dung văn bản.")
    return text


class ReviewPlotDialog(QDialog):
    def __init__(self, parent, context):
        super().__init__(parent)
        self.context = context
        self.setWindowTitle("Bổ sung mô tả video / cốt truyện")
        self.resize(730, 510)
        self.setObjectName("reviewPlotPanel")
        self.setStyleSheet("""
            QDialog#reviewPlotPanel { background:#0e131d; }
            QDialog#reviewPlotPanel QLabel { background:transparent; color:#f1f5f9; font-size:13px; }
            QDialog#reviewPlotPanel QLabel#plotTitle { font-size:22px; font-weight:700; }
            QPlainTextEdit#hubControl {
                background:#0b1019; color:#f1f5f9; border:1px solid #26354d;
                border-radius:10px; padding:8px 10px; font-size:13px;
                selection-background-color:#434ea6; placeholder-text-color:#8292ad;
            }
            QPlainTextEdit#hubControl:focus { border-color:#788bf2; }
            QDialog#reviewPlotPanel QPushButton {
                padding:0 13px; min-height:34px; border:1px solid #3c5070;
                border-radius:8px; background:#233047; color:#f1f5f9; font-size:13px;
            }
            QDialog#reviewPlotPanel QPushButton:hover { background:#2e3f5e; }
            QDialog#reviewPlotPanel QPushButton#movieSpeechPrimary {
                background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #6366f1,stop:1 #4f46e5);
                border-color:#888afa; font-weight:600; color:white;
            }
            QDialog#reviewPlotPanel QPushButton#movieSpeechPrimary:disabled {
                background:#233047; color:#94a3b8; border-color:#3c5070;
            }
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(10)
        title = QLabel(self.windowTitle())
        title.setObjectName("plotTitle")
        title.setMinimumHeight(30)
        layout.addWidget(title)
        hint = QLabel("Nội dung bạn nhập sẽ được dùng cùng lời thoại nguồn cho lượt review này.")
        hint.setWordWrap(True)
        hint.setMinimumHeight(18)
        layout.addWidget(hint)
        bar = QHBoxLayout()
        load = QPushButton(editor_icon("transcript"), "Đọc tệp Word hoặc TXT…")
        load.setMinimumWidth(201)
        load.clicked.connect(self.import_files)
        bar.addWidget(load)
        bar.addStretch()
        self.count = QLabel()
        bar.addWidget(self.count)
        layout.addLayout(bar)
        self.editor = QPlainTextEdit()
        self.editor.setObjectName("hubControl")
        self.editor.setAccessibleName("Mô tả video / cốt truyện")
        self.editor.setPlaceholderText("Nhập mô tả các bước trong video ẩm thực, chi tiết nhìn thấy hoặc cốt truyện, bối cảnh và nhân vật phim…")
        layout.addWidget(self.editor, 1)
        actions = QHBoxLayout()
        actions.setSpacing(10)
        actions.addStretch()
        cancel = QPushButton("Hủy")
        cancel.clicked.connect(self.reject)
        actions.addWidget(cancel)
        self.apply = QPushButton("Dùng ngữ cảnh này", objectName="movieSpeechPrimary")
        self.apply.setMinimumWidth(153)
        self.apply.clicked.connect(self.accept)
        actions.addWidget(self.apply)
        layout.addLayout(actions)
        self.editor.setPlainText(context)
        self.editor.textChanged.connect(self.update_length)
        self.update_length()

    def update_length(self):
        length = len(self.editor.toPlainText().strip())
        extra = length - MAX_PLOT_CONTEXT
        self.apply.setEnabled(extra <= 0)
        self.count.setText(f"Rút gọn {extra:,} ký tự để áp dụng" if extra > 0 else
                           f"{length:,} / {MAX_PLOT_CONTEXT:,} ký tự")

    def import_files(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "Đọc ngữ cảnh từ tệp", "",
            "Word và văn bản (*.docx *.txt);;Word (*.docx);;TXT (*.txt)")
        if not paths:
            return
        draft = self.editor.toPlainText().strip()
        for path in paths:
            try:
                text = read_context(path)
                draft = draft + "\n\n" + text if draft else text
                if len(draft) > MAX_PLOT_CONTEXT:
                    raise ValueError(f"Ngữ cảnh vượt quá {MAX_PLOT_CONTEXT:,} ký tự. Hãy chọn tệp ngắn hơn hoặc dán phần cần dùng.")
            except (OSError, ValueError) as exc:
                QMessageBox.warning(self, "Không đọc được tệp", f"{Path(path).name}\n{exc}")
                return
        self.editor.setPlainText(draft)

    def accept(self):
        text = self.editor.toPlainText().strip()
        if len(text) <= MAX_PLOT_CONTEXT:
            self.context = text
            super().accept()
