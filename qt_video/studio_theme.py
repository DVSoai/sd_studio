"""Persistent interface palette. Never change media colours or project fonts."""
import json
import re
from pathlib import Path

from PySide6.QtCore import QEvent, QObject, QPoint, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QFontDatabase, QPainter, QPolygon, QPixmap, QIcon
from PySide6.QtWidgets import (QApplication, QDialog, QFileDialog, QFontComboBox,
    QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton,
    QScrollArea, QVBoxLayout, QWidget, QColorDialog)
from studio_preferences import profile_home

# canvas, surface, raised, hover, border, divider, text, secondary, muted,
# accent, cyan, pink, success, warning, danger
SWATCHES = {
    "SD Studio mặc định":"0e131d 141c2b 233047 2e3f5e 3c5070 26354d f1f5f9 cbd5e1 94a3b8 6366f1 38bdf8 c084fc 34d399 fbbf24 fb7185",
    "Xanh đại dương":"0c1b27 122533 193342 224453 375767 233d4d e2f1f5 b5cdd6 98b5c1 71ddeb 8cccf4 d3a6cb 81d4b1 e4c48c eea0a7",
    "Than chì":"18191c 202125 2a2c31 34373d 474b53 32353b e8e6e3 c4c1bd aaa8a5 f4bb80 94c9d3 d5a5ba a3c99a e8c476 e49b9b",
    "GitHub Dark":"0d1117 161b22 21262d 30363d 484f58 30363d e6edf3 b1bac4 9da7b3 58a6ff 79c0ff d2a8ff 7ee787 e3b341 ff7b72",
    "GitHub Dimmed":"22272e 2d333b 373e47 444c56 545d68 444c56 e1e7ed bec7d1 b0bac5 539bf5 76e3ea dcbdfb 8ddb8c eac55f f69d94",
    "Catppuccin Mocha":"1e1e2e 262637 313244 45475a 585b70 3c3e52 cdd6f4 bac2de a6adc8 cba6f7 94e2d5 f5c2e7 a6e3a1 f9e2af f38ba8",
    "Catppuccin Macchiato":"24273a 2c3045 363a4f 494d64 5b6078 41465d cad3f5 b8c0e0 a5adcb a6da95 8bd5ca f5bde6 a6da95 eed49f ed8796",
    "Catppuccin Frappé":"303446 383d52 414559 51576d 626880 4a5067 c6d0f5 b5bfe2 aeb8d6 eebebe 81c8be f4b8e4 a6e189 e5c890 e78284",
    "Tokyo Night":"1a1b26 202231 292e42 333b55 414e70 303954 c0caf5 a9b1d6 9aa5ce 7aa2f7 7dcfff bb9af7 9ece6a e0af68 f7768e",
    "Tokyo Storm":"24283b 292e42 343b54 3e4866 505e83 3b4562 c0caf5 a9b1d6 a3aed3 73daca 7dcfff bb9af7 9ece6a e0af68 f7768e",
    "Dracula":"282a36 30323f 383a4b 44475a 626781 44475a f8f8f2 d4d4df aeb3cf bd93f9 8be9fd ff79c6 50fa7b f1fa8c ff8585",
    "Rosé Pine":"191724 1f1d2e 26233a 353049 524b68 393249 e0def4 c3bfd8 a8a3bf ebbcba 9ccfd8 c4a7e7 9ccfb7 f6c177 eb6f92",
    "Nord":"2e3440 353d4b 3b4252 434c5e 59677f 485365 eceff4 d8dee9 bbc5d5 88c0d0 8fbcbb b48ead a3be8c ebcb8b df9b9f",
    "One Dark":"282c34 30353f 383e49 424a57 566172 424a57 e0e4eb bdc5d1 aab4c3 61afef 56cbd7 c678dd 98c379 e5c07b e9959e"
}
DEFAULT = next(iter(SWATCHES))
CUSTOM = "Tùy chỉnh"
BASE = dict(name=DEFAULT, bg="#0E131D", accent="#6366F1", font="", files=[])
ALIASES = ("161a22 0e121b 0e141d 0f1521 0b1019 0a101a 0d131e 0f1520 101622 0f141e",
           "1d2531 1d2533 161b24 121927 131b29 151e2e 141c2a 151d2b 141d2d 151c29 151c2b 131b28",
           "202936 252e3e 212e43 1b273a 1b2638 223046 233047 212d43 223047 243148 222e44",
           "2e405d 202c40 2a3655", "3b506e 344866 394b65 354866",
           "243046 243149 25324a 29364c 293750", "e4eafa edf2ff eef4ff f0f4ff eef3ff",
           "b9c9e2", "9aafcd 728aaa 96a9c7 9aabc6", "6768f1 4e45e6 5149e7 5954ec 6366f1")
HEX = re.compile(r"#[0-9a-fA-F]{6}\b")


def valid(value, dark):
    if not isinstance(value,str) or not HEX.fullmatch(value):
        return False
    c = QColor(value)
    luminance = sum(k*(v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4)
                    for k,v in zip((.2126,.7152,.0722), c.getRgbF()))
    return c.lightnessF()<=.25 and luminance<=.08 if dark else luminance>=.16


def mix(a,b,t):
    return QColor(*(round(x+(y-x)*t) for x,y in zip(QColor(a).getRgb()[:3],QColor(b).getRgb()[:3]))).name()


def colors(cfg):
    if cfg["name"] in SWATCHES:
        return ["#"+v for v in SWATCHES[cfg["name"]].split()]
    bg,fg,accent = cfg["bg"],"#f1f3f7",cfg["accent"]
    return [bg]+[mix(bg,fg,t) for t in (.035,.075,.12,.23,.14,1,.82,.7)]+[
        accent,"#8cccd7","#d6abca","#9acfaa","#e6c48e","#eca1ac"]


def default_font():
    return "Nunito" if "Nunito" in QFontDatabase.families() else "Segoe UI"


def register(path):
    path=Path(path)
    if not path.is_absolute() or path.suffix.lower() not in (".ttf",".otf",".ttc") or not path.is_file():
        return []
    return QFontDatabase.applicationFontFamilies(QFontDatabase.addApplicationFont(str(path)))


class Theme(QObject):
    """Recolour original QSS, including newly opened tools. Do not stack replacements."""
    def __init__(self,app,root):
        super().__init__(app)
        self.file=root/"appearance.json"
        self.app=app
        self.initial=QFont(app.font())
        self.active=False
        self.changing=False
        self.fonts=set()
        self.cfg=BASE.copy()
        if not self.file.exists() and (root/"palette-name.txt").is_file():
            def legacy(key):
                try:return (root/("palette-"+key+".txt")).read_text("utf-8-sig").strip()
                except OSError:return ""
            name=legacy("name")
            bg,accent=legacy("background"),legacy("accent")
            if name in SWATCHES:self.cfg["name"]=name
            if valid(bg,True) and valid(accent,False):
                self.cfg.update(bg=bg,accent=accent)
                if [bg.lower(),accent.lower()]!=[colors(self.cfg)[i].lower() for i in (0,9)]:
                    self.cfg["name"]=CUSTOM
            self.cfg["font"]=legacy("font")
            self.apply(self.cfg)
        self.stamp=-1
        self.reload()
        app.installEventFilter(self)

    def reload(self):
        try:
            st=self.file.stat()
            if st.st_mtime_ns==self.stamp or st.st_size>200000:
                return
            data=json.loads(self.file.read_text("utf8"))
            if (not isinstance(data,dict) or data.get("name") not in [*SWATCHES,CUSTOM]
                    or not valid(data.get("bg"),True) or not valid(data.get("accent"),False)
                    or not isinstance(data.get("files"),list) or not isinstance(data.get("font"),str)):
                return
            self.stamp=st.st_mtime_ns
            self.apply(data)
        except (OSError,ValueError,TypeError):
            pass

    def apply(self,cfg):
        self.cfg=cfg.copy()
        for f in cfg["files"][:100]:
            if isinstance(f,str) and f not in self.fonts and register(f):
                self.fonts.add(f)
        family=cfg["font"] or default_font()
        if family not in QFontDatabase.families() or re.search(r"['\";{}\\]",family):
            family=default_font()
        self.family=family
        c=colors(cfg)
        self.table=dict(zip(colors(BASE),c))
        for i,group in enumerate(ALIASES):
            self.table.update({"#"+v:c[i] for v in group.split()})
        self.table.update(dict.fromkeys(("#212749","#1f2948","#2c3257"),mix(c[1],c[9],.21)))
        self.table.update(dict.fromkeys(("#8589fe","#818cf8","#535b9e"),mix(c[9],c[6],.28)))
        if cfg["name"]==DEFAULT:
            self.table.clear()
        self.active=bool(self.table or cfg["font"] or family!="Segoe UI")
        self.changing=True
        try:
            font=QFont(self.initial)
            if self.active:
                font.setFamily(family)
            self.app.setFont(font)
            self.restyle(self.app)
            for w in self.app.allWidgets():
                self.restyle(w)
        finally:
            self.changing=False

    def restyle(self,w):
        raw=w.styleSheet()
        if not raw:
            return
        original,prior=getattr(w,"_sd_theme_css",("",""))
        source=original if raw==prior else raw
        sheet=HEX.sub(lambda m:self.table.get(m[0].lower(),m[0]),source)
        if self.active:
            sheet=re.sub("(?i)('Segoe UI'|\"Segoe UI\"|'Nunito')",lambda m:"'"+self.family+"'",sheet)
        w._sd_theme_css=(source,sheet)
        if sheet!=raw:
            w.setStyleSheet(sheet)

    def eventFilter(self,w,e):
        if self.active and not self.changing and e.type() in (QEvent.Polish,QEvent.StyleChange) and isinstance(w,QWidget):
            self.changing=True
            try:
                self.restyle(w)
            finally:
                self.changing=False
        return False


def install_theme(root=None,watch=False):
    app=QApplication.instance()
    if not hasattr(app,"sd_theme"):
        theme=app.sd_theme=Theme(app,root or profile_home())
        if watch:
            timer=QTimer(theme)
            timer.timeout.connect(theme.reload)
            timer.start(1500)
    return app.sd_theme

SKIN="""
QDialog#system {background:#0e131d}
QDialog#system QWidget {color:#f1f5f9;font:13px 'Segoe UI'}
QDialog#system QFrame#panel {background:#141c2b;border:1px solid #3c5070;border-radius:15px}
QDialog#system QLabel {background:transparent;border:0}
QDialog#system QLabel#title {font-size:26px;font-weight:700}
QDialog#system QLabel#section {font-size:15px;font-weight:600}
QDialog#system QLabel#hint {font-size:12px;color:#cbd5e1}
QDialog#system QLabel#name {font-size:19px;font-weight:700}
QDialog#system QPushButton,QDialog#system QLineEdit,QDialog#system QComboBox {
 background:#233047;border:1px solid #3c5070;border-radius:8px;padding:0 10px}
QDialog#system QComboBox QAbstractItemView {background:#141c2b;selection-background-color:#2e3f5e}
QDialog#system QPushButton:hover {background:#2e3f5e;border-color:#818cf8}
QDialog#system QPushButton#primary {background:#6366f1;font-weight:600}
QDialog#system QPushButton:disabled,QDialog#system QPushButton#primary:disabled {background:#192235;color:#94a3b8;border-color:#26354d}
QDialog#system QPushButton#card {background:#141c2b;border:1px solid #26354d;border-radius:11px;padding:0}
QDialog#system QPushButton#card:hover {border:1px solid #818cf8}
QDialog#system QPushButton#card:checked {background:#1f2948;border:2px solid #6366f1}
QDialog#system QScrollArea,QDialog#system QWidget#inside {background:transparent;border:0}
QScrollBar:vertical {width:6px;background:#0e131d}
QScrollBar::handle:vertical {background:#3c5070;min-height:20px}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {background:transparent;border:none}
"""


def label(text,role="hint"):
    w=QLabel(text)
    w.setObjectName(role)
    w.setTextFormat(Qt.PlainText)
    return w


def button(text,icon,fn,width=0,primary=False,height=36):
    from video_page import action_icon
    b=QPushButton(text)
    if icon:
        b.setIcon(action_icon(icon))
    b.setFixedHeight(height)
    if width:
        b.setFixedWidth(width)
    b.setObjectName("primary" if primary else "action")
    b.setAutoDefault(False)
    b.setCursor(Qt.PointingHandCursor)
    b.clicked.connect(fn)
    return b


def preview(c,width,height,large=False):
    pix=QPixmap(width,height)
    pix.fill(QColor(c[0]))
    p=QPainter(pix)
    p.scale(width/400,height/240)
    p.setRenderHint(QPainter.Antialiasing)
    def rect(x,y,w,h,i):
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(c[i] if isinstance(i,int) else i))
        p.drawRoundedRect(x,y,w,h,3,3)
    def text(x,y,t,size=8):
        p.setPen(QColor(c[6]))
        if large:
            f=QFont()
            f.setPixelSize(size)
            p.setFont(f)
            p.drawText(x,y,t)
        else:
            rect(x,y-4,len(t)*2,2,7)
    rect(0,0,400,23,1)
    rect(8,8,8,8,9)
    text(21,15,"SD Studio",9)
    for i,k in enumerate((13,12,14)):
        rect(356+14*i,9,5,5,k)
    rect(0,24,72,216,1)
    rect(5,38,62,20,mix(c[9],c[1],.75))
    for i,name in enumerate(["Edit Video","TTS","STT","Dịch truyện","Tải video"]):
        rect(12,44+25*i,7,7,9 if not i else 8)
        text(23,51+25*i,name)
    rect(9,211,53,16,2)
    text(82,40,"Trình phát",9)
    rect(327,30,61,16,9)
    text(338,41,"Xuất video")
    rect(82,53,307,95,"#0a0c12")
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(c[8]))
    p.drawPolygon(QPolygon([QPoint(229,88),QPoint(229,113),QPoint(248,100)]))
    rect(82,153,307,16,1)
    rect(92,160,60,2,8)
    rect(217,156,18,10,2)
    rect(82,175,307,55,1)
    for i in range(12):
        rect(100+24*i,177,1,6,4)
    for x,y,w,k in [(106,186,95,9),(207,186,72,9),(284,186,80,9),(106,204,130,10),(240,204,82,10)]:
        rect(x,y,w,12,mix(c[1],c[k],.28))
        rect(x+4,y+4,w-8,1,k)
    rect(212,175,1,55,11)
    p.end()
    return pix


class Card(QPushButton):
    def __init__(self,name,c):
        super().__init__()
        self.name=name
        self.image=preview(c,350,124)
        self.setObjectName("card")
        self.setAccessibleName(name)
        self.setCheckable(True)
        self.setAutoExclusive(True)
        self.setAutoDefault(False)
        self.setFixedHeight(106)
        self.setMinimumWidth(142)
        self.setCursor(Qt.PointingHandCursor)

    def paintEvent(self,event):
        super().paintEvent(event)
        p=QPainter(self)
        p.setRenderHints(QPainter.Antialiasing|QPainter.SmoothPixmapTransform)
        p.drawPixmap(8,8,self.width()-16,63,self.image)
        f=self.font()
        f.setPixelSize(12)
        f.setBold(self.isChecked())
        p.setFont(f)
        p.setPen(self.palette().buttonText().color())
        p.drawText(10,92,self.name)
        if self.isChecked():
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#818cf8"))
            p.drawEllipse(QPoint(self.width()-20,19),9,9)
            p.setPen(QColor("#0e131d"))
            p.drawText(self.width()-25,23,"✓")
        p.end()


class Appearance(QDialog):
    def __init__(self,parent):
        super().__init__(parent)
        self.theme=install_theme()
        self.cfg=self.theme.cfg.copy()
        self.cfg["files"]=list(self.cfg["files"])
        self.setWindowTitle("Giao diện · SD Studio")
        self.setObjectName("system")
        self.setStyleSheet(SKIN)
        size=self.screen().availableGeometry()
        self.resize(min(1160,size.width()-28),min(830,size.height()-60))
        outer=QVBoxLayout(self)
        outer.setContentsMargins(22,18,22,18)
        outer.setSpacing(14)
        h=QHBoxLayout()
        outer.addLayout(h)
        title=QVBoxLayout()
        h.addLayout(title,1)
        title.addWidget(label("Giao diện","title"))
        title.addWidget(label("Chọn bảng màu và font chữ phù hợp với bạn."))
        h.addWidget(label("Đang dùng  ·  "+self.cfg["name"]))
        row=QHBoxLayout()
        outer.addLayout(row,1)
        row.setSpacing(14)
        def pane(weight):
            panel=QFrame()
            panel.setObjectName("panel")
            row.addWidget(panel,weight)
            edge=QVBoxLayout(panel)
            edge.setContentsMargins(3,3,3,3)
            scroll=QScrollArea()
            scroll.setWidgetResizable(True)
            inside=QWidget()
            inside.setObjectName("inside")
            scroll.setWidget(inside)
            edge.addWidget(scroll)
            layout=QVBoxLayout(inside)
            layout.setContentsMargins(12,10,12,12)
            layout.setSpacing(9)
            return layout
        left=pane(3)
        left.addWidget(label("Bảng màu","section"))
        left.addWidget(label("Mỗi bảng màu có màu nền, panel, chữ và trạng thái riêng."))
        grid=QGridLayout()
        grid.setSpacing(10)
        left.addLayout(grid)
        left.addStretch()
        self.cards={}
        for i,name in enumerate([*SWATCHES,CUSTOM]):
            card=Card(name,colors(dict(self.cfg,name=name)))
            self.cards[name]=card
            card.clicked.connect(lambda _,k=name:self.select(k))
            grid.addWidget(card,i//3,i%3)
        right=pane(2)
        right.addWidget(label("Xem trước giao diện","section"))
        self.name=label("","name")
        self.info=label("")
        self.info.setOpenExternalLinks(True)
        right.addWidget(self.name)
        right.addWidget(self.info)
        self.preview=QLabel()
        self.preview.setAlignment(Qt.AlignCenter)
        right.addWidget(self.preview)
        self.swatches=QLabel()
        self.swatches.setFixedHeight(9)
        right.addWidget(self.swatches)
        line=QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet("background:#26354d")
        right.addWidget(line)
        right.addWidget(label("Tùy chỉnh màu","section"))
        self.fields={}
        for key,t in (("bg","Màu nền"),("accent","Màu nhấn")):
            r=QHBoxLayout()
            right.addLayout(r)
            name=label(t)
            name.setFixedWidth(56)
            r.addWidget(name)
            field=QLineEdit()
            field.setFixedHeight(34)
            field.setAccessibleName(t)
            field.textEdited.connect(self.edit)
            r.addWidget(field,1)
            pick=button("Chọn","",lambda _,k=key:self.choose(k),78,height=32)
            pick.setAccessibleName("Chọn "+t.lower())
            r.addWidget(pick)
            self.fields[key]=field,pick
        right.addSpacing(2)
        right.addWidget(label("Font toàn ứng dụng","section"))
        self.fonts=QFontComboBox()
        self.fonts.setFixedHeight(34)
        self.fonts.setCurrentFont(QFont(self.cfg["font"] or default_font()))
        right.addWidget(self.fonts)
        r=QHBoxLayout()
        r.addWidget(button("Thêm font…","add",self.add_fonts))
        r.addWidget(button("Font mặc định","",self.reset_font))
        r.addStretch()
        right.addLayout(r)
        right.addWidget(label("Màu và font sẽ áp dụng cho toàn ứng dụng khi bạn bấm Lưu giao diện."))
        right.addStretch()
        footer=QHBoxLayout()
        outer.addLayout(footer)
        footer.addWidget(button("Về giao diện mặc định","undo",self.reset))
        self.status=label("")
        footer.addWidget(self.status,1)
        footer.addWidget(button("Hủy","",self.reject))
        self.save_btn=button("Lưu giao diện","check",self.accept,134,True,38)
        footer.addWidget(self.save_btn)
        self.select(self.cfg["name"])

    def reset_font(self):
        self.fonts.setCurrentFont(QFont(default_font()))

    def reset(self):
        self.cfg.update(bg=BASE["bg"],accent=BASE["accent"])
        self.select(DEFAULT)
        self.reset_font()
        self.status.setText("Đã chọn mặc định. Bấm Lưu giao diện để áp dụng.")

    def select(self,name):
        self.cfg["name"]=name
        self.cards[name].setChecked(True)
        c=colors(self.cfg)
        for k,v in zip(self.fields,(c[0],c[9])):
            self.fields[k][0].setText(v.upper())
        self.refresh()

    def edit(self):
        values={k:"#"+field.text().strip().removeprefix("#") for k,(field,_) in self.fields.items()}
        self.cards[CUSTOM].setChecked(True)
        if not valid(values["bg"],True) or not valid(values["accent"],False):
            self.save_btn.setEnabled(False)
            self.status.setText("Dùng mã HEX 6 ký tự, nền tối và màu nhấn sáng.")
            return
        self.cfg.update(values,name=CUSTOM)
        self.cards[CUSTOM].image=preview(colors(self.cfg),350,124)
        self.cards[CUSTOM].update()
        self.refresh()

    def refresh(self):
        self.save_btn.setEnabled(True)
        self.status.clear()
        name=self.cfg["name"]
        self.name.setText(name)
        c=colors(self.cfg)
        for k,v in zip(self.fields,(c[0],c[9])):
            pix=QPixmap(14,14)
            pix.fill(QColor(v))
            self.fields[k][1].setIcon(QIcon(pix))
        self.info.setTextFormat(Qt.RichText)
        url=next((url for key,url in (("GitHub","primer/github-vscode-theme"),("Tokyo","folke/tokyonight.nvim"),
                 ("Catppuccin","catppuccin/palette"),("One Dark","navarasu/onedark.nvim"),("Nord","nordtheme/nord"),
                 ("Dracula","dracula/dracula-theme"),("Rosé","rose-pine/rose-pine-palette")) if name.startswith(key)),None)
        self.info.setText(f'<a href="https://github.com/{url}">Nguồn GitHub</a>' if url else
                          "Bảng màu gốc của SD Studio." if name==DEFAULT else name+" · "+c[9].upper())
        w=min(406,max(245,int((self.width()-58)*.4)-34))
        self.preview.setPixmap(preview(c,w,round(w*.60),True))
        strip=QPixmap(w,9)
        strip.fill(Qt.transparent)
        p=QPainter(strip)
        for j,i in enumerate((0,2,6,9,12,14)):
            p.fillRect(j*w//6,1,w//6-4,7,QColor(c[i]))
        p.end()
        self.swatches.setPixmap(strip)

    def choose(self,k):
        field=self.fields[k][0]
        color=QColorDialog.getColor(QColor(field.text()),self,"Chọn màu")
        if color.isValid():
            field.setText(color.name().upper())
            self.edit()

    def add_fonts(self):
        files,_=QFileDialog.getOpenFileNames(self,"Thêm font chữ","","Font (*.ttf *.otf *.ttc)")
        for path in files:
            if path in self.cfg["files"]:
                continue
            if len(self.cfg["files"])>=100:
                QMessageBox.warning(self,"Font chữ","Đã thêm tối đa 100 tệp font.")
                return
            names=register(path)
            if names:
                self.theme.fonts.add(path)
                self.cfg["files"].append(path)
                self.fonts.setCurrentFont(QFont(names[0]))
            else:
                QMessageBox.warning(self,"Không đọc được font",path)

    def accept(self):
        from profile_store import atomic
        if not self.save_btn.isEnabled():
            return
        family=self.fonts.currentFont().family()
        self.cfg["font"]="" if family==default_font() else family
        try:
            self.theme.file.parent.mkdir(parents=True,exist_ok=True)
            atomic(self.theme.file,json.dumps(self.cfg,ensure_ascii=False).encode())
        except OSError as e:
            QMessageBox.warning(self,"Không lưu được giao diện",str(e))
            return
        self.theme.apply(self.cfg)
        super().accept()
