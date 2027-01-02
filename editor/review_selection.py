"""Per-run source selection for Review and dubbing. No timeline edits."""
from pathlib import Path

from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QDialog, QHeaderView, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout,
)


def timestamp(ms):
    seconds, millis = divmod(max(0, round(ms)), 1000)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02}:{minutes:02}:{seconds:02}.{millis:03}"


class SourceObjectSelectionDialog(QDialog):
    def __init__(self, parent, title, clips, checked, *, media, activity):
        super().__init__(parent)
        self.setObjectName("sourceSelection")
        self.setWindowTitle("Tùy chỉnh chọn đối tượng")
        screen = self.screen().availableGeometry()
        self.resize(min(820, max(360, screen.width()-40)), min(560, max(300, screen.height()-60)))
        self.setStyleSheet("""
            QDialog#sourceSelection {background:#0e131d;}
            QDialog#sourceSelection QLabel {color:#f1f5f9; font-size:12px; background:transparent;}
            QDialog#sourceSelection QLabel#sourceSelectionTitle {font-weight:700; font-size:20px;}
            QDialog#sourceSelection QLabel#sourceSelectionHint {color:#cbd5e1;}
            QDialog#sourceSelection QTreeWidget {background:#141c2b; alternate-background-color:#233047;
                color:#f1f5f9; border:1px solid #3c5070; border-radius:9px; font-size:12px;}
            QTreeWidget::item {padding:7px 4px;}
            QTreeWidget::indicator {width:14px; height:14px;}
            QTreeWidget::item:selected {background:#29375b; color:#f1f5f9;}
            QHeaderView::section {background:#233047; color:#cbd5e1; border:0; padding:8px 6px; font-size:12px;}
            QDialog#sourceSelection QLineEdit {background:#233047; color:#f1f5f9; border:1px solid #3c5070;
                border-radius:8px; padding:8px; font-size:12px; min-height:32px;}
            QDialog#sourceSelection QPushButton {background:#233047; color:#f1f5f9; border:1px solid #3c5070;
                border-radius:8px; padding:8px 12px; font-size:12px; min-height:30px;}
            QDialog#sourceSelection QPushButton:hover {border-color:#8389ff;}
            QDialog#sourceSelection QPushButton#primary {background:#6366f1; color:#0e131d; font-weight:700; min-height:36px;}
            QDialog#sourceSelection QPushButton#primary:disabled {background:#233047; color:#94a3b8;}
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 16)
        layout.setSpacing(12)
        heading = QLabel(objectName="sourceSelectionTitle")
        heading.setTextFormat(Qt.PlainText)
        heading.setText(title)
        layout.addWidget(heading)
        kind = "clip âm thanh / video" if media else "đối tượng phụ đề"
        hint = QLabel(f"Chọn các {kind} làm nguồn {activity.lower()}. Giữ nguyên vị trí trên timeline. "
                      "Lựa chọn chỉ dùng trong cửa sổ tác vụ này.", objectName="sourceSelectionHint")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        bar = QHBoxLayout()
        self.select_all = QPushButton("Chọn tất cả")
        self.select_none = QPushButton("Bỏ chọn tất cả")
        self.search = QLineEdit()
        self.search.setPlaceholderText("Tìm nội dung hoặc tên tệp…")
        bar.addWidget(self.select_all)
        bar.addWidget(self.select_none)
        bar.addWidget(self.search, 1)
        layout.addLayout(bar)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Đối tượng", "Mốc thời gian", "Tên tệp" if media else "Nội dung"])
        self.tree.setRootIsDecorated(False)
        self.tree.setAlternatingRowColors(True)
        self.tree.setUniformRowHeights(True)
        self.tree.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tree.setTextElideMode(Qt.ElideRight)
        header = self.tree.header()
        header.setFixedHeight(max(36, header.fontMetrics().height() + 12))
        for col in (0, 1):
            header.setSectionResizeMode(col, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.Stretch)
        for index, clip in enumerate(clips, 1):
            value = Path(clip.path).name if media else " ".join(clip.text.split())
            row = QTreeWidgetItem([f"{'Clip' if media else 'Phụ đề'} {index}",
                                  f"{timestamp(clip.start)} – {timestamp(clip.start+clip.duration)}", value])
            row.setData(0, Qt.UserRole, clip.id)
            row.setToolTip(2, clip.path if media else clip.text)
            row.setFlags(row.flags() | Qt.ItemIsUserCheckable)
            row.setCheckState(0, Qt.Checked if clip.id in checked else Qt.Unchecked)
            self.tree.addTopLevelItem(row)
        layout.addWidget(self.tree, 1)
        bottom = QHBoxLayout()
        self.count = QLabel(objectName="sourceSelectionHint")
        bottom.addWidget(self.count, 1)
        cancel = QPushButton("Hủy")
        self.apply = QPushButton("Áp dụng lựa chọn", objectName="primary")
        bottom.addWidget(cancel)
        bottom.addWidget(self.apply)
        layout.addLayout(bottom)
        self.select_all.clicked.connect(lambda: self.set_all(Qt.Checked))
        self.select_none.clicked.connect(lambda: self.set_all(Qt.Unchecked))
        self.search.textChanged.connect(self.filter_rows)
        self.tree.itemChanged.connect(self.update_count)
        self.apply.clicked.connect(self.accept)
        cancel.clicked.connect(self.reject)
        self.selected_ids = set(checked)
        self.update_count()

    def rows(self):
        return (self.tree.topLevelItem(i) for i in range(self.tree.topLevelItemCount()))

    def checked_ids(self):
        return {row.data(0, Qt.UserRole) for row in self.rows() if row.checkState(0) == Qt.Checked}

    def update_count(self):
        count = len(self.checked_ids())
        self.count.setText(f"Đã chọn {count} / {self.tree.topLevelItemCount()} đối tượng")
        self.apply.setEnabled(count > 0)

    def set_all(self, state):
        # Filtering only affects visibility, including when toggling all.
        with QSignalBlocker(self.tree):
            for row in self.rows():
                row.setCheckState(0, state)
        self.update_count()

    def filter_rows(self, query):
        query = query.strip().casefold()
        for row in self.rows():
            row.setHidden(query not in " ".join(row.text(i) for i in range(3)).casefold())

    def accept(self):
        checked = self.checked_ids()
        if checked:
            self.selected_ids = checked
            super().accept()
