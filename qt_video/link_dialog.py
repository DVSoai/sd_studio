"""Shared link entry and platform directory for the Qt download workspace."""
from pathlib import Path
from urllib.parse import urlsplit
import re

from PySide6.QtCore import Qt, QUrl, QSize
from PySide6.QtGui import QDesktopServices, QIcon
from PySide6.QtWidgets import (QDialog, QFrame, QVBoxLayout, QHBoxLayout, QWidget,
    QLabel, QPushButton, QScrollArea, QPlainTextEdit, QFileDialog, QMenu)

SITES = {
    "Facebook":"https://www.facebook.com/", "TikTok":"https://www.tiktok.com/",
    "YouTube":"https://www.youtube.com/", "Hongguo":"https://novelquickapp.com/",
    "Huolong":"https://m.manju.v.qq.com/", "MangoTV":"https://www.mgtv.com/",
    "WeTV":"https://wetv.vip/", "iQIYI":"https://www.iq.com/",
    "DramaBox":"https://www.dramaboxdb.com/vi", "Douyin":"https://www.douyin.com/",
    "BiliBili":"https://www.bilibili.com/", "Xiaohongshu":"https://www.xiaohongshu.com/",
}
SUGGESTION = "https://www.tiktok.com/@street_food619"
THEME = """
QDialog, QScrollArea, QWidget#list {background:#0e121b;color:#ecf2fc;border:0}
QLabel {background:transparent;color:#f1f5ff;font:13px 'Segoe UI'}
QLabel#hint {color:#94a7c0}
QLabel#title {font-size:21px;font-weight:700}
QFrame#panel {background:#131b29;border:1px solid #253149;border-radius:12px}
QFrame#site {background:#1c2634;border:1px solid #31415b;border-radius:11px}
QPushButton {background:#223049;border:1px solid #3b5277;border-radius:8px;padding:0 12px;min-height:34px;color:#e7efff;font:13px 'Segoe UI'}
QPushButton:hover {background:#314469;border-color:#8290e6}
QPushButton#primary {background:#5854ed;border-color:#8684fa;font-weight:600}
QPushButton#primary:hover {background:#736ffd}
QPushButton::menu-indicator {subcontrol-position:right center;right:6px}
QPlainTextEdit {padding:9px;border:1px solid #34415c;border-radius:8px;background:#0b101a;color:#eaf1ff;font:13px 'Segoe UI'}
QPlainTextEdit:focus {border-color:#8185fc}
QMenu {background:#161e2c;border:1px solid #2e3c55;color:#e6eeff;padding:4px;border-radius:8px}
QMenu::item {padding:8px 14px 8px 30px}
QMenu::item:selected {background:#283955}
QScrollBar:vertical {background:transparent;width:6px}
QScrollBar::handle:vertical {background:#344562;min-height:30px;border-radius:3px}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {background:transparent}
"""

def parse_links(text):
    links = []
    for raw in re.findall(r'https?://[^\s<>"\x27，。！]+',text,re.I):
        raw=raw.rstrip(',;')
        url=urlsplit(raw)
        if not url.hostname or url.username is not None or url.password is not None or url.port not in (None,80,443):
            raise ValueError("Liên kết không hợp lệ hoặc chứa thông tin đăng nhập.")
        links.append(url._replace(fragment="").geturl())
    if not links:
        raise ValueError("Hãy nhập ít nhất một đường dẫn video.")
    unique=list(dict.fromkeys(links))
    if len(unique)>500:
        raise ValueError("Mỗi lần nhập tối đa 500 liên kết.")
    return unique

def label(text, name="hint"):
    w=QLabel(text)
    w.setObjectName(name)
    w.setWordWrap(True)
    return w

class LinkDialog(QDialog):
    def __init__(self,page,action_icon,platforms):
        super().__init__(page)
        self.page=page
        self.icon=action_icon
        self.icons={name:(page.sources[name].icon() if name in page.sources else
                          QIcon(str(platforms/(name.lower()+".svg")))) for name in SITES}
        self.setStyleSheet(THEME)
        self.resize(702,400)
        self.setMinimumWidth(698)
        self.scan=False
        self.links=[]
        self.source=getattr(page,"link_source","")
        title="Tải qua link"+(" · "+self.source if self.source else "")
        self.setWindowTitle(title)
        layout=QVBoxLayout(self)
        layout.setContentsMargins(22,17,22,18)
        layout.setSpacing(12)
        layout.addWidget(label(title,"title"))
        panel=QFrame()
        panel.setObjectName("panel")
        body=QVBoxLayout(panel)
        body.setContentsMargins(11,8,11,10)
        body.setSpacing(7)
        row=QHBoxLayout()
        row.setSpacing(7)
        body.addLayout(row)
        row.addWidget(label("Đường dẫn video","caption"),1)
        suggest=QPushButton(action_icon("link"),"Gợi ý")
        suggest.setFixedWidth(94)
        menu=QMenu(suggest)
        menu.addAction(self.icons["TikTok"],"Video ẩm thực đường phố Ấn Độ · TikTok",self.suggest)
        suggest.setMenu(menu)
        row.addWidget(suggest)
        read=QPushButton(action_icon("open"),"Nhập danh sách")
        read.clicked.connect(self.import_list)
        row.addWidget(read)
        submit=QPushButton(action_icon("download-action"),"Tải ngay")
        submit.setObjectName("primary")
        submit.clicked.connect(lambda:self.apply(False))
        row.addWidget(submit)
        self.box=QPlainTextEdit()
        self.box.setAccessibleName("Danh sách đường dẫn video")
        self.box.setMinimumHeight(116)
        self.box.setPlainText(getattr(page,"link_text",""))
        self.box.setPlaceholderText("Dán link video, kênh hoặc bộ phim. Mỗi dòng một link.")
        body.addWidget(self.box,1)
        layout.addWidget(panel,1)
        row=QHBoxLayout()
        row.setSpacing(5)
        for name,icon in self.icons.items():
            mark=QLabel()
            mark.setToolTip(name)
            mark.setPixmap(icon.pixmap(21,21))
            row.addWidget(mark)
        row.addWidget(label(self.source or "12 nguồn hỗ trợ"),1)
        scan=QPushButton(action_icon("search"),"Quét kênh / bộ")
        scan.clicked.connect(lambda:self.apply(True))
        row.addWidget(scan)
        sources=QPushButton("Nguồn hỗ trợ")
        sources.clicked.connect(self.directory)
        row.addWidget(sources)
        layout.addLayout(row)
        self.note=label("Hỗ trợ: "+" · ".join(SITES)+"…")
        layout.addWidget(self.note)
        close=QPushButton("Đóng")
        close.clicked.connect(self.reject)
        from link_profiles import manage
        from PySide6.QtWidgets import QInputDialog
        def public_search():
            source,ok=QInputDialog.getItem(self,"Tìm video công khai","Nguồn",["YouTube","TikTok","Facebook","Internet Archive","Wikimedia Commons"],0,False)
            if not ok:return
            text,ok=QInputDialog.getText(self,source,"Từ khóa tìm video công khai")
            if ok and text.strip():
                self.public_source=source
                self.public_query=("ytsearch:" if source=="YouTube" else "")+text.strip()[:200]
                self.accept()
        menu.addSeparator()
        menu.addAction(action_icon("search"),"Tìm video công khai",public_search)
        menu.addAction(action_icon("open"),"Hồ sơ kết nối",lambda:manage(self))
        suggest.setToolTip("Gợi ý kênh, tìm video công khai và quản lý hồ sơ Cookie")
        actions=QHBoxLayout()
        actions.addStretch()
        actions.addWidget(close)
        layout.addLayout(actions)
        self.box.setFocus()
        for button in self.findChildren(QPushButton):
            button.setAutoDefault(False)
        self.finished.connect(self.remember)

    def remember(self,*_):
        self.page.link_text=self.box.toPlainText()
        self.page.link_source=self.source if self.page.link_text==SUGGESTION else ""

    def suggest(self):
        self.source="TikTok"
        self.box.setPlainText(SUGGESTION)
        self.apply(True)

    def import_list(self):
        filename,_=QFileDialog.getOpenFileName(self,"Nhập danh sách URL","","Danh sách (*.txt)")
        if not filename:return
        try:
            path=Path(filename)
            if path.stat().st_size>2097152:
                raise ValueError("Chọn tệp TXT nhỏ hơn 2 MB.")
            self.box.setPlainText(path.read_text(encoding="utf-8-sig"))
            self.note.setText("Đã nhập danh sách link. Bấm Tải ngay để bắt đầu.")
        except (OSError,ValueError) as exc:
            self.note.setText("Không đọc được danh sách: "+str(exc))

    def apply(self,scan):
        try:
            self.links=parse_links(self.box.toPlainText())
            if scan and len(self.links)>1:
                notes=[re.fullmatch(r"https?://(?:www\.)?(?:xiaohongshu|rednote)\.com/(?:explore|discovery/item|search_result)/([0-9a-f]{24})/?(?:\?.*)?",link) for link in self.links]
                if all(notes):
                    self.links=["notes:"+",".join(dict.fromkeys(m[1] for m in notes))]
            if scan and len(self.links)!=1:
                raise ValueError("Mỗi lượt quét dùng một link kênh, playlist hoặc bộ phim.")
        except ValueError as exc:
            self.note.setText(str(exc))
            self.note.setStyleSheet("color:#f3aa92")
            return
        self.scan=scan
        self.accept()

    def directory(self):
        dialog=QDialog(self)
        dialog.setWindowTitle("Nguồn hỗ trợ")
        dialog.resize(620,620)
        layout=QVBoxLayout(dialog)
        layout.setContentsMargins(22,18,22,18)
        layout.setSpacing(12)
        layout.addWidget(label("Nguồn tải qua link (12 nền tảng)","title"))
        layout.addWidget(label("Mở website, sao chép link video, tập phim hoặc kênh rồi dán vào SD Studio."))
        scroll=QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOn)
        contents=QWidget()
        contents.setObjectName("list")
        items=QVBoxLayout(contents)
        items.setContentsMargins(0,0,8,0)
        items.setSpacing(8)
        for name,url in SITES.items():
            card=QFrame()
            card.setObjectName("site")
            card.setFixedHeight(61)
            row=QHBoxLayout(card)
            row.setContentsMargins(13,6,14,6)
            mark=QLabel()
            mark.setPixmap(self.icons[name].pixmap(32,32))
            row.addWidget(mark)
            details=QVBoxLayout()
            details.setSpacing(1)
            details.addWidget(QLabel("<b>"+name+"</b>"))
            site=QLabel(url)
            site.setStyleSheet("color:#8999ff")
            site.setTextInteractionFlags(Qt.TextSelectableByMouse)
            details.addWidget(site)
            row.addLayout(details,1)
            visit=QPushButton(self.icon("link"),"Mở website")
            visit.setFixedWidth(120)
            visit.clicked.connect(lambda _,u=url:QDesktopServices.openUrl(QUrl(u)))
            row.addWidget(visit)
            items.addWidget(card)
        scroll.setWidget(contents)
        layout.addWidget(scroll,1)
        layout.addWidget(label("Video lẻ: chọn Tải ngay. Kênh hoặc danh sách: chọn Quét kênh / bộ. "
            "Các nguồn khác gồm Instagram, X/Twitter, Vimeo, Dailymotion, Kuaishou, Weibo, Youku…\n"
            "Chỉ tải được nội dung nguồn cho phép truy cập."))
        close=QPushButton("Đóng")
        close.clicked.connect(dialog.accept)
        layout.addWidget(close,0,Qt.AlignRight)
        dialog.exec()
        dialog.deleteLater()

