"""Qt client for the host's verified model catalog."""
from pathlib import Path
from PySide6.QtCore import Qt,QUrl,QTimer,QSize
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QDialog,QFrame,QVBoxLayout,QHBoxLayout,QLineEdit,QScrollArea,
    QWidget,QCheckBox,QMessageBox,QProgressBar,QSizePolicy)
from general_settings import row,label,button

GROUPS=[("0","Tài nguyên cần thiết","download"),("6","Đọc cảnh video","film"),
        ("1","Tài nguyên dịch truyện","sidebar/comic-translation"),("2","Nhận dạng giọng nói và phụ đề","mic"),
        ("3","Giọng đọc ngoại tuyến","audio"),("5","Thư viện cần thiết","toolbar-resources")]

def amount(n):
    return f"{n/1024**3:.2f} GB" if n>=1024**3 else f"{n/1024**2:.1f} MB"

class ResourceCenter(QDialog):
    def __init__(self,parent,shell,send,focus=-1):
        super().__init__(parent)
        self.shell,self.send=shell,send
        self.setWindowTitle("Trung tâm tài nguyên")
        self.resize(880,610)
        self.setMinimumSize(755,450)
        self.busy=False
        self.expanded={str(focus):True} if focus>=0 else {}
        self.selected=set()
        self.setStyleSheet("""
        QDialog,QScrollArea,QWidget#list{background:#0e131c;color:#eef4ff;border:none}
        QLabel,QCheckBox{color:#eff5ff;background:transparent;border:none;font:13px 'Segoe UI'}
        QLabel#heading{font:bold 22px 'Segoe UI'}
        QLabel#name{font:bold 14px 'Segoe UI'}
        QLabel#hint{color:#96a9c6}
        QFrame#card,QPushButton#section{background:#151d2c;border:1px solid #27354b;border-radius:11px}
        QPushButton#section{min-height:40px;text-align:left;border-left:4px solid #6666ed;font:bold 14px 'Segoe UI'}
        QPushButton,QLineEdit{min-height:34px;background:#233046;color:#edf5ff;border:1px solid #3b5170;border-radius:8px;padding:0 12px;font:600 13px 'Segoe UI'}
        QLineEdit{min-height:32px;background:#0b1019;font-weight:400}
        QPushButton#primary{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #6869f4,stop:1 #5043e6);border-color:#8781ff}
        QPushButton:hover,QPushButton#section:hover{border-color:#858bff}
        QPushButton:disabled{background:#1b2536;color:#8998ae;border-color:#31425b}
        QScrollBar:vertical{width:5px;background:#101522}
        QScrollBar::handle:vertical{background:#37465e;min-height:32px}
        QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{height:0}
        QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical{background:transparent;border:none}
        QCheckBox::indicator{width:14px;height:14px;border-radius:4px;border:1px solid #425577;background:#0b1019}
        QCheckBox::indicator:checked{background:#5463eb;border-color:#9ba7ff}
        QProgressBar{background:#1e2a40;border:none}
        QProgressBar::chunk{background:#7083ff}
        """)
        if hasattr(shell,"icons"):
            self.setStyleSheet(self.styleSheet()+'QCheckBox::indicator:checked{image:url("'+(shell.icons/"settings/check.svg").as_posix()+'")}')
        box=QVBoxLayout(self)
        box.setContentsMargins(22,20,22,18)
        box.setSpacing(13)
        box.addWidget(label("Trung tâm tài nguyên","heading"))
        card=QFrame()
        card.setObjectName("card")
        top=QVBoxLayout(card)
        top.setContentsMargins(13,9,13,11)
        top.addWidget(label("Thư mục tài nguyên","name"))
        self.path=QLineEdit()
        self.path.setReadOnly(True)
        self.path.setFixedHeight(34)
        top.addWidget(row(self.path,self.action("Mở thư mục","open",self.open_root)))
        box.addWidget(card)
        self.scroll=QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        box.addWidget(self.scroll,1)
        placeholder=QWidget()
        placeholder.setObjectName("list")
        sections=QVBoxLayout(placeholder)
        sections.setContentsMargins(0,0,9,0)
        for _,name,_ in GROUPS:
            header=button("  ▸  "+name,lambda:None)
            header.setObjectName("section")
            header.setEnabled(False)
            sections.addWidget(header)
        sections.addStretch()
        self.scroll.setWidget(placeholder)
        self.bar=QProgressBar()
        self.bar.setFixedHeight(10)
        self.bar.setRange(0,0)
        self.bar.hide()
        box.addWidget(self.bar)
        self.message=label("","hint")
        self.message.setWordWrap(True)
        self.message.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        self.batch=self.action("Tải model đã chọn","download",lambda:self.confirm("install",self.selected))
        self.check=self.action("Kiểm tra lại","review",lambda:self.request("list"))
        self.done_btn=self.action("Đóng","",self.reject)
        footer=row(self.message,self.batch,self.check,self.done_btn)
        footer.layout().setStretch(0,1)
        box.addWidget(footer)

    def action(self,text,icon,fn,primary=False):
        b=button(text,fn,primary)
        if icon:
            b.setIcon(self.shell.icon(icon))
            b.setIconSize(QSize(20,20))
        b.setFixedHeight(36)
        return b

    def open_root(self):
        if self.path.text():
            p=Path(self.path.text())
            try:p.mkdir(parents=True,exist_ok=True)
            except OSError as e:
                self.message.setText(str(e))
                return
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(p)))

    def reject(self):
        if self.busy:
            self.send("resources cancel")
            self.message.setText("Đang dừng…")
        else:super().reject()

    def request(self,command):
        self.last_command=command
        self.busy=command!="list"
        self.checking=not self.busy
        self.scroll.setEnabled(not self.busy)
        self.check.setEnabled(False)
        self.batch.setEnabled(False)
        if not hasattr(self,"entries"):self.path.setPlaceholderText("Đang kiểm tra tài nguyên…")
        self.bar.setVisible(self.busy)
        self.done_btn.setText("Dừng tải" if self.busy else "Đóng")
        self.message.setText("Đang kiểm tra…" if not self.busy else "Đang xử lý…")
        self.send("resources "+command)

    def confirm(self,operation,ids):
        if self.checking or self.busy:return
        entries=[e for e in self.entries if e["id"] in ids]
        if not entries:return
        title="Gỡ cài đặt" if operation=="remove" else "Cài tài nguyên"
        note="\n".join(e["title"] for e in entries)
        if operation=="install":
            note+="\nDung lượng model tối đa "+amount(sum(e["maximum"] for e in entries))
            from worker_runtime import installed_launcher
            if installed_launcher():
                note+="\nThư viện còn thiếu sẽ được tải và xác minh riêng theo chức năng và phần cứng."
        if QMessageBox.question(self,title,title+"?\n"+note,QMessageBox.Yes|QMessageBox.No,QMessageBox.No)==QMessageBox.Yes:
            self.request(operation+" "+",".join(e["id"] for e in entries))

    def update_catalog(self,state):
        self.busy=False
        self.bar.hide()
        self.done_btn.setText("Đóng")
        self.checking=state.get("checking",False)
        self.check.setEnabled(not self.checking)
        self.scroll.setEnabled(True)
        self.path.setText(state["root"])
        self.message.setText(state.get("message",""))
        retry=state.get("spaceRetry")
        if retry and retry==getattr(self,"last_command",None) and self.isVisible():
            from system_limits import prompt_space
            self.last_command=None
            if prompt_space(self,state["root"],state.get("requiredBytes",0)):
                self.request(retry)
                return
        if "entries" not in state:return
        self.entries=state["entries"]
        missing=[e["id"] for e in self.entries if e["maximum"] and not e["ready"]]
        self.selected.intersection_update(missing)
        self.batch.setEnabled(bool(self.selected))
        self.summary=self.message.text() or f"{len(missing)} chưa cài  ·  {amount(sum(e['size'] for e in self.entries))} đã lưu"
        self.update_selection()
        pos=self.scroll.verticalScrollBar().value()
        page=QWidget()
        page.setObjectName("list")
        layout=QVBoxLayout(page)
        layout.setContentsMargins(0,0,9,0)
        layout.setSpacing(8)
        for key,name,icon in GROUPS:
            items=[e for e in self.entries if e["id"].split("-")[0] in (("0","4") if key=="0" else (key,))]
            if not items:continue
            n=sum(e["ready"] for e in items)
            title=f"{name}  ·  {n}/{len(items)} đã cài"
            if self.checking:title=name+"  ·  Đang kiểm tra…"
            header=button("",lambda:None)
            header.setObjectName("section")
            header.setFixedHeight(42)
            header.setCheckable(True)
            layout.addWidget(header)
            rows=QWidget()
            inner=QVBoxLayout(rows)
            inner.setSpacing(7)
            inner.setContentsMargins(9,0,0,0)
            for group in ([items] if key=="0" else [[e] for e in items]):
                inner.addWidget(self.card(group,icon,key=="0"))
            layout.addWidget(rows)
            def toggle(on,h=header,r=rows,t=title,k=key):
                if not self.checking:self.expanded[k]=on
                h.setText(("  ▾  " if on else "  ▸  ")+t)
                r.setVisible(on)
            header.toggled.connect(toggle)
            header.setChecked(self.expanded.get(key,n<len(items)))
            toggle(header.isChecked())
        layout.addStretch()
        self.scroll.setWidget(page)
        QTimer.singleShot(0,self,lambda:self.scroll.verticalScrollBar().setValue(pos))

    def update_selection(self):
        self.batch.setEnabled(bool(self.selected) and not self.checking and not self.busy)
        self.message.setText("Đang kiểm tra tài nguyên…" if self.checking else self.summary+
                             (f"  ·  Đã chọn {len(self.selected)}" if self.selected else ""))

    def card(self,items,icon,bundle):
        w=QFrame()
        w.setObjectName("card")
        w.setMinimumHeight(81 if bundle else 63)
        line=QHBoxLayout(w)
        line.setContentsMargins(12,9,12,9)
        line.setSpacing(10)
        e=items[0]
        install=[x["id"] for x in items if not x["ready"] and x["maximum"]]
        remove=[x["id"] for x in items if x["managed"]]
        if not bundle and install:
            tick=QCheckBox()
            tick.setChecked(e["id"] in self.selected)
            def mark(on):
                (self.selected.add if on else self.selected.discard)(e["id"])
                self.update_selection()
            tick.toggled.connect(mark)
            line.addWidget(tick)
        pic=label("")
        pic.setPixmap(self.shell.icon(icon).pixmap(22,22))
        line.addWidget(pic)
        info=QVBoxLayout()
        title="Bộ mô hình cục bộ" if bundle else e["title"]
        status=("Chưa đầy đủ" if install else "Đã cài") if bundle else e["status"]
        if self.checking:status="Đang kiểm tra…"
        chip=label(status)
        chip.setStyleSheet("background:#292312;color:#ffce61;border-radius:6px;padding:3px 9px;font-size:11px" if bundle and install else "background:#1d2a3f;border-radius:6px;padding:3px 9px;font-size:11px")
        if not self.checking and all(x["ready"] for x in items):
            chip.setStyleSheet("background:#122d28;color:#62dec3;border:1px solid #256455;border-radius:6px;padding:2px 9px;font-size:11px")
        info.setSpacing(4)
        title_row=row(label(title,"name"),chip,None)
        title_row.layout().setSpacing(4)
        info.addWidget(title_row)
        desc="Whisper Small, M2M100, VieNeu TTS và RapidOCR" if bundle else e["note"]
        size=sum(i["size"] for i in items)
        if size:desc+="  ·  Đã lưu "+amount(size)
        if bundle and not self.checking:desc+="  ·  Khoảng "+amount(sum(i["maximum"] for i in items))
        note=label(desc,"hint")
        note.setWordWrap(True)
        note.setToolTip("\n".join(x["title"]+" · "+x["status"]+"\n"+x["path"]+"\n"+x["source"] for x in items))
        info.addWidget(note)
        line.addLayout(info,1)
        if install:line.addWidget(self.action("Cài tài nguyên cần thiết" if bundle else "Tải","download",lambda:self.confirm("install",install),True))
        if not bundle and e["ready"] and e["path"]:
            line.addWidget(self.action("Mở thư mục","open",lambda:QDesktopServices.openUrl(QUrl.fromLocalFile(e["path"]))))
        if remove:line.addWidget(self.action("Gỡ cài đặt","delete",lambda:self.confirm("remove",remove)))
        return w
