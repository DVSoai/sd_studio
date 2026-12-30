"""Qt speech editor. Synthesis stays in the shared SD Studio voice pipeline."""
import base64
import json
import re
import time
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QSize, QUrl
from PySide6.QtGui import QDesktopServices, QPixmap, QIcon, QPainter, QColor, QPen
from PySide6.QtWidgets import (QWidget, QLabel, QPushButton, QDialog, QGridLayout,
    QVBoxLayout, QHBoxLayout, QFrame, QPlainTextEdit, QLineEdit, QComboBox,
    QScrollArea, QFileDialog, QProgressBar, QCheckBox, QSlider,
    QSizePolicy, QMessageBox)

STYLE = """
QWidget#speech,QDialog {background:#0e131e;color:#edf4ff}
QLabel,QCheckBox {background:transparent;color:#eaf2ff;border:none;font-size:12px}
QFrame#panel {background:#151d2b;border:1px solid #30394d;border-radius:14px}
QFrame#hero {background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #2a2544,stop:1 #17313a);border:1px solid #515675;border-radius:15px}
QPushButton {color:#edf4ff;background:#233048;border:1px solid #40516e;border-radius:8px;padding:0 8px;font-size:12px}
QPushButton:hover {background:#344568;border-color:#7989cf}
QPushButton:disabled {color:#768399;background:#192335}
QPushButton#primary:enabled {background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #6568f4,stop:1 #5044df);border:1px solid #8c8eff;font-weight:600}
QPushButton#primary:hover {background:#7773ff}
QPushButton#engine {background:transparent;border:1px solid transparent;padding:0}
QPushButton#engine:checked {background:#202b49;border-color:#435178}
QPlainTextEdit,QLineEdit,QComboBox,QComboBox QAbstractItemView {
 background:#0e131e;color:#eaf2ff;selection-background-color:#3c5088;border:1px solid #43516b;border-radius:9px;padding:0 9px;font-size:12px}
QPlainTextEdit {padding:14px;border-radius:12px;font-size:13px}
QComboBox::drop-down {border:none;width:20px}
QScrollArea {background:#0e131e;border:none}
QProgressBar {background:#2d374b;border:none;border-radius:5px;text-align:center;color:white}
QProgressBar::chunk {background:#5465df;border-radius:5px}
QSlider::groove:horizontal {height:6px;background:#333c50;border-radius:3px}
QSlider::sub-page:horizontal {background:#6566ec;border-radius:3px}
QSlider::handle:horizontal {background:#858afa;border-radius:7px;width:18px;margin:-4px 0}
QProgressBar#job {background:#232744;border-radius:3px}
QProgressBar#job::chunk {background:#63d2da;border-radius:3px}
"""

def layout(widget, horizontal=False, pad=0, gap=8):
    box = QHBoxLayout(widget) if horizontal else QVBoxLayout(widget)
    box.setContentsMargins(*((pad,)*4 if isinstance(pad,int) else pad))
    box.setSpacing(gap)
    return box

def panel(box, horizontal=False, pad=14, gap=8, stretch=0, name="panel"):
    frame = QFrame()
    frame.setObjectName(name)
    box.addWidget(frame, stretch)
    return layout(frame, horizontal, pad, gap)

def row(box, gap=8):
    line = layout(None,True,gap=gap)
    box.addLayout(line)
    return line

def label(box, text, size=12, bold=False, muted=False, wrap=False):
    widget = QLabel(text)
    widget.setTextFormat(Qt.PlainText)
    color = "#97abc5" if muted else "#eff6ff"
    widget.setStyleSheet(f"color:{color};font-size:{size}px;font-weight:{700 if bold else 400}")
    widget.setWordWrap(wrap)
    box.addWidget(widget)
    return widget

def combo(box, height=38):
    field=QComboBox()
    field.setFixedHeight(height)
    field.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed)
    box.addWidget(field,1 if isinstance(box,QHBoxLayout) else 0)
    return field

TUNING=[("Tốc độ",50,150,100,"%"),("Âm lượng",0,100,100,"%"),
        ("Cao độ giọng",-8,8,0," st"),("Độ ấm · bass",-12,12,0," dB"),
        ("Độ sáng · treble",-12,12,0," dB"),("Độ vang",0,100,0,"%"),
        ("Nén dải âm",0,100,0,"%")]

class NormalizeSwitch(QCheckBox):
    def __init__(self):
        super().__init__("Chuẩn hóa âm lượng đầu ra")
        self.setAccessibleName(self.text())
        self.setFixedHeight(30)
        self.setToolTip("Cân mức âm lượng theo chuẩn thoại sau khi tạo giọng.")
        self.setCursor(Qt.PointingHandCursor)

    def hitButton(self, point):
        return self.rect().contains(point)

    def paintEvent(self,event):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(QColor("#eaf2ff" if self.isEnabled() else "#97abc5"))
            p.drawText(self.rect().adjusted(0,0,-56,0),Qt.AlignLeft|Qt.AlignVCenter,self.text())
            enabled=self.isChecked()
            p.setPen(QPen(QColor("#6766ed" if enabled else "#34435e"),1))
            p.setBrush(QColor("#7988f7" if enabled else "#324260"))
            p.drawRoundedRect(self.width()-46,4,44,22,11,11)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#f1f5ff"))
            p.drawEllipse(self.width()-(20 if enabled else 41),8,14,14)
            if self.hasFocus():
                p.setPen(QColor("#98b5ff"))
                p.drawLine(0,27,self.width()-56,27)


def export_milestone(message):
    line=message.casefold()
    match=re.search(r"đã tạo xong đoạn (\d+)/(\d+)",line)
    if match:
        return 22+round(54*min(1,int(match[1])/max(1,int(match[2]))))
    for words,percent in [(("đang tải","đang cài"),5),(("đang nạp","đang kết nối"),12),
                          (("đang tạo giọng","đang clone"),22),(("đã tổng hợp xong",),78),
                          (("cao độ",),83),(("cân chỉnh",),89),(("chuyển đổi",),94)]:
        if any(word in line for word in words):return percent
    return 0


class SpeechWorkbench(QWidget):
    def build_header(self,queue_type,caption,subtitle):
        outer=layout(self,gap=0)
        heading=label(outer,self.kind)
        heading.setFixedHeight(38)
        heading.setStyleSheet("background:#121927;border-bottom:1px solid #243046;padding-left:18px;font-weight:700;font-size:15px")
        self.root=root=layout(None,pad=(22,18,22,16),gap=12)
        outer.addLayout(root,1)
        head=row(root,12)
        art=label(head,"")
        art.setPixmap(QIcon(str(self.host.icons/f"sidebar/{self.kind.lower()}.svg")).pixmap(38,38))
        title=layout(None,gap=3)
        head.addLayout(title)
        label(title,caption,24,True)
        label(title,subtitle,muted=True)
        head.addStretch()
        self.badge=queue_type()
        self.badge.unit="mục"
        self.badge.set_count(0)
        self.badge.clicked.connect(self.open_queue)
        head.addWidget(self.badge)
        body=row(root,14)
        root.setStretch(1,1)
        return body

    def button(self,box,text,callback,icon="",width=0,height=36,primary=False):
        b=QPushButton(text)
        b.setAutoDefault(False)
        b.setFixedHeight(height)
        if width:b.setFixedWidth(width)
        if primary:b.setObjectName("primary")
        if icon:
            b.setIcon(self.host.icon(icon))
            b.setIconSize(QSize(17,17))
        b.clicked.connect(callback)
        box.addWidget(b)
        return b

    def request(self,action,**values):
        payload=json.dumps(dict(values,action=action),ensure_ascii=False).encode()
        self.send(self.channel+" "+base64.b64encode(payload).decode())

    def dialog(self,title,w,h,pad=18,gap=12):
        d=QDialog(self)
        d.setWindowTitle(title)
        d.setStyleSheet(self.styleSheet())
        d.resize(w,h)
        d.setAttribute(Qt.WA_DeleteOnClose)
        return d,layout(d,pad=pad,gap=gap)

    def open_queue(self):
        d,box=self.dialog("Hàng đợi "+self.kind,820,620,(24,20,24,20),14)
        self.queue_box=d
        title=row(box)
        label(title,"Hàng đợi "+self.kind,22,True)
        title.addStretch()
        self.slots=label(title,"",13,True)
        label(box,"Mỗi mục giữ nội dung và thiết lập riêng khi được thêm.",muted=True)
        self.empty=label(box,"Hàng đợi đang trống\nThêm một tác vụ từ trang làm việc để bắt đầu.",muted=True)
        self.empty.setAlignment(Qt.AlignCenter)
        self.cards={}
        self.scroll=QScrollArea()
        self.scroll.setWidgetResizable(True)
        holder=QWidget()
        holder.setObjectName("jobs")
        holder.setStyleSheet("#jobs{background:#0e131e}")
        self.listing=layout(holder,gap=10)
        self.listing.addStretch()
        self.scroll.setWidget(holder)
        box.addWidget(self.scroll,1)
        bar=row(box,14)
        self.clear=self.button(bar,"Xóa hàng đợi",lambda:self.request("clear"),"delete",130)
        bar.addStretch()
        self.stop=self.button(bar,"Dừng",lambda:self.request("stop"),"stop",85)
        self.run=self.button(bar,"Chạy hàng đợi",lambda:self.request("run"),"play",145,primary=True)
        self.button(bar,"Đóng",d.accept,width=62)
        d.finished.connect(lambda:setattr(self,"queue_box",None))
        self.update_queue()
        d.open()

    def details(self,key):
        job=next((x for x in self.jobs["jobs"] if x["id"]==key),None)
        if not job:return
        d=QDialog(self.queue_box)
        d.setWindowTitle(job["name"])
        d.resize(720,430)
        d.setStyleSheet(STYLE)
        d.setAttribute(Qt.WA_DeleteOnClose)
        box=layout(d,pad=11,gap=6)
        info=QPlainTextEdit()
        info.setPlainText(job["detail"]+"\n\n"+(job["log"] or job["message"]))
        info.setReadOnly(True)
        box.addWidget(info,1)
        line=row(box)
        line.addStretch()
        self.button(line,"Đóng",d.accept,width=61)
        d.open()

    def add_card(self,job):
        key=job["id"]
        frame=QFrame()
        frame.setObjectName("panel")
        self.listing.insertWidget(self.listing.count()-1,frame)
        card=layout(frame,pad=(16,13,16,13),gap=8)
        head=row(card)
        title=label(head,job["name"],14,True,wrap=True)
        head.setStretch(0,1)
        state=label(head,"",13,True)
        state.setAlignment(Qt.AlignCenter)
        state.setFixedHeight(28)
        detail=label(card,job["detail"],13,muted=True,wrap=True)
        detail.setTextInteractionFlags(Qt.TextSelectableByMouse)
        detail.setMinimumHeight(54 if self.kind=="TTS" else 37)
        activity=label(card,"",12,muted=True,wrap=True)
        bar=QProgressBar()
        bar.setObjectName("job")
        bar.setTextVisible(False)
        bar.setFixedHeight(6)
        card.addWidget(bar)
        actions=row(card)
        self.button(actions,"Chi tiết",lambda:self.details(key),"guide",96)
        actions.addStretch()
        result=self.button(actions,"Mở kết quả",lambda:QDesktopServices.openUrl(QUrl.fromLocalFile(job["output"])),"open",117)
        start=self.button(actions,"Chạy",lambda:self.request("one",id=key),"play",83)
        remove=self.button(actions,"Bỏ",lambda:self.request("remove",id=key),"delete",68)
        self.cards[key]=(frame,state,activity,bar,result,start,remove)

    def update_queue(self):
        if not self.queue_box:return
        jobs=self.jobs.get("jobs",[])
        self.slots.setText(f'{self.jobs.get("count",0)} / 5 vị trí')
        self.empty.setVisible(not jobs)
        self.clear.setEnabled(bool(jobs) and not self.busy)
        self.stop.setEnabled(self.busy)
        self.run.setEnabled(not self.busy and bool(self.jobs.get("count")))
        for key in self.cards.keys()-{x["id"] for x in jobs}:
            frame=self.cards.pop(key)[0]
            self.listing.removeWidget(frame)
            frame.deleteLater()
        for job in jobs:
            key=job["id"]
            if key not in self.cards:self.add_card(job)
            frame,state,activity,bar,result,start,remove=self.cards[key]
            status=job["state"]
            complete=status=="Hoàn tất"
            running=status=="Đang xử lý"
            bg,fg={"Hoàn tất":("#143b31","#63efbe"),"Lỗi":("#452238","#ff949e"),
                   "Đang xử lý":("#302952","#b5acff"),"Đã dừng":("#433824","#f1ce83")}.get(status,("#232744","#a6b6d1"))
            state.setText(status)
            state.setStyleSheet(f"background:{bg};color:{fg};border-radius:9px;padding:0 13px;font-size:13px;font-weight:600")
            activity.setText(job["message"])
            bar.setRange(0,0 if running else 100)
            if not running:bar.setValue(100 if complete else 0)
            result.setVisible(complete)
            start.setVisible(not complete)
            start.setEnabled(not self.busy)
            remove.setEnabled(not running)


class SpeechPage(SpeechWorkbench):
    kind="TTS"
    channel="speech"
    def __init__(self, host, send, queue_type):
        super().__init__()
        self.host,self.send=host,send
        self.setObjectName("speech")
        self.setAttribute(Qt.WA_StyledBackground)
        self.setStyleSheet(STYLE+'QComboBox::down-arrow {width:12px;height:12px;image:url("'+(host.icons/"chevron-down.svg").as_posix()+'")}')
        self.data={}
        self.selected={}
        self.jobs={}
        self.export_box=self.queue_box=None
        self.srt=self.busy=self.fetching=self.previewing=False
        self.tuning=[v[3] for v in TUNING]
        self.normalize=False
        body=self.build_header(queue_type,"Tạo giọng đọc","Soạn nội dung, chọn giọng và xuất âm thanh.")
        left=panel(body,stretch=3)
        label(left,"Nội dung",15,True)
        label(left,"Mỗi mục trong hàng đợi giữ một bản nội dung riêng.",muted=True)
        modes=row(left)
        self.button(modes,"Nhập SRT",self.import_srt,"captions",108)
        self.button(modes,"Văn bản thường",self.plain,"text",138)
        self.button(modes,"Từ Kho",self.from_library,"open",92)
        modes.addStretch()
        self.hint=label(left,"Đọc từng câu theo mốc SRT, giữ khoảng lặng giữa các câu.",muted=True)
        self.hint.hide()
        self.editor=QPlainTextEdit()
        self.editor.setAccessibleName("Nội dung tạo giọng đọc")
        self.editor.setPlaceholderText("Nhập văn bản cần chuyển thành giọng nói…")
        left.addWidget(self.editor,1)
        self.count=label(left,"0 ký tự",11,muted=True)
        self.count.setAlignment(Qt.AlignRight)
        self.editor.textChanged.connect(lambda:self.count.setText(f"{len(self.editor.toPlainText())} ký tự"))
        right=panel(body,stretch=2)
        label(right,"Thiết lập giọng",15,True)
        label(right,"Áp dụng cho các tác vụ mới được thêm.",muted=True)
        scroll=QScrollArea()
        scroll.setWidgetResizable(True)
        content=QWidget()
        content.setStyleSheet("QWidget#inner {background:#0e131e}")
        content.setObjectName("inner")
        scroll.setWidget(content)
        right.addWidget(scroll,1)
        opts=layout(content,pad=(0,8,0,8),gap=9)
        label(opts,"Engine",12,True)
        tabs=panel(opts,True,0,0,name="tabs")
        tabs.parentWidget().setStyleSheet("#tabs{border:1px solid #43516b;border-radius:9px}")
        self.tabs=[]
        for n,text in enumerate(["Edge TTS","CapCut TTS","Google TTS","Giọng cục bộ"]):
            b=self.button(tabs,text,lambda _,i=n:self.switch(i),height=32)
            b.setObjectName("engine")
            b.setCheckable(True)
            tabs.setStretch(n,1)
            self.tabs.append(b)
        self.note=label(opts,"",muted=True,wrap=True)
        self.note.setTextFormat(Qt.RichText)
        self.note.setOpenExternalLinks(True)
        label(opts,"Giọng đọc",12,True)
        voices=row(opts)
        self.voices=combo(voices)
        self.voices.setEditable(True)
        self.voices.setInsertPolicy(QComboBox.NoInsert)
        self.voices.setMaxVisibleItems(14)
        self.voices.lineEdit().setStyleSheet("background:transparent;border:none;padding:0")
        self.voices.completer().setCaseSensitivity(Qt.CaseInsensitive)
        self.voices.completer().setFilterMode(Qt.MatchContains)
        self.voices.lineEdit().editingFinished.connect(self.finish_search)
        self.voices.activated.connect(self.choose)
        self.more=self.button(voices,"Tải giọng",self.refresh,width=110,height=38)
        self.local_label=label(opts,"Model cục bộ · ngôn ngữ",12,True)
        self.local=combo(opts)
        self.local.activated.connect(lambda:self.switch(3))
        self.language=combo(opts)
        label(opts,"Tài nguyên giọng",12,True)
        self.resources=self.button(opts,"Quản lý model",lambda:send("settings-resources"),height=32)
        self.button(opts,"Tinh chỉnh âm thanh",self.tune,height=32)
        opts.addStretch()
        footer=panel(self.root,True,(12,9,12,9))
        self.status=label(footer,"Đang đọc cấu hình giọng…",muted=True)
        self.status.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        footer.setStretch(0,1)
        self.listen=self.button(footer,"Nghe thử câu mẫu",self.preview,"play",150)
        self.create=self.button(footer,"Tạo tệp",self.open_export,"tts",100,primary=True)
        self.enable()
        self.request("init")

    def enable(self):
        ready=bool(self.data) and not self.busy and not self.fetching
        self.listen.setEnabled(self.previewing or (ready and self.voices.currentIndex()>=0))
        self.listen.setText("Dừng nghe thử" if self.previewing else "Nghe thử câu mẫu")
        self.create.setEnabled(self.listen.isEnabled() and not self.previewing)
        self.more.setEnabled(ready)
        for b in self.tabs+[self.local,self.voices,self.language]:
            b.setEnabled(bool(self.data) and not self.fetching and not self.previewing)

    def message(self,text):
        self.status.setToolTip(text)
        self.status.setText(self.status.fontMetrics().elidedText(text,Qt.ElideRight,max(180,self.status.width())))
        if self.export_box:
            if self.timer.isActive():
                progress=max(self.progress.value(),export_milestone(text))
                self.progress.setValue(progress)
                self.progress.setFormat("%p% · các bước đã hoàn tất")
            self.feedback.setText(text)
            self.feedback.setToolTip(text)

    def receive(self,d):
        if "catalog" in d:
            self.data=d
            self.selected=d["selected"]
            self.tuning[0]=d["speed"]
            for widget,key,current in [(self.local,"models","model"),(self.language,"languages","language")]:
                widget.clear()
                for code,name in d[key]:widget.addItem(name,code)
                widget.setCurrentIndex(max(0,widget.findData(d[current])))
            self.switch({"edge":0,"google":2,"local":3,"windows":3}.get(d["engine"],1))
        if "voices" in d:
            self.data["catalog"][d["source"]]=d["voices"]
            self.switch(self.index)
        if "jobs" in d:
            self.jobs=d
            self.busy=d["busy"]
            self.badge.set_count(d["count"])
            self.update_queue()
        if "finished" in d:
            self.fetching=self.previewing=False
            if self.export_box:
                self.timer.stop()
                if d.get("queued"):
                    self.export_box.accept()
                    self.open_queue()
                else:
                    self.export_busy(False)
                    if d["finished"]:
                        self.progress.setValue(100)
                        self.progress.setFormat("100% · hoàn tất")
                        self.elapsed.setText(f"Hoàn tất sau {int(time.monotonic()-self.started)} giây.")
                        self.cancel.setText("Đóng")
                        self.submit_now.setEnabled(False)
                        self.enqueue.setEnabled(False)
                        self.open_folder.show()
                        for w in (self.folder,self.browse,self.filename,self.fmt):w.setEnabled(False)
        if "text" in d:
            self.srt=d["srt"]
            self.hint.setVisible(self.srt)
            self.editor.setPlainText(d["text"])
            self.editor.setFocus()
        if "message" in d:self.message(d["message"])
        if d.get("missing") and QMessageBox.question(self.export_box or self,"Tài nguyên giọng",d["message"]+" Mở Trung tâm tài nguyên?")==QMessageBox.Yes:
            if self.export_box:self.export_box.reject()
            self.send("settings-resources")
        self.enable()

    def switch(self,index):
        self.index=index
        d=self.data
        for i,b in enumerate(self.tabs):b.setChecked(i==index)
        local=index==3
        source=self.source=["edge",d["capcut"],"google",self.local.currentData()][index]
        clone=source=="profile"
        self.local_label.setVisible(local)
        self.local.setVisible(local)
        self.language.setVisible(source=="chatterbox" and not clone)
        self.resources.setVisible(local)
        self.more.setVisible(index<2 or source in ("vieneu","profile"))
        self.more.setFixedSize(110 if local else 78,38 if local else 32)
        self.more.setText("Đổi giọng" if local else "Tải giọng")
        self.more.setIcon(self.host.icon("voice") if local else QIcon())
        self.more.setStyleSheet("background:#5752df;font-weight:bold" if local else "")
        notes={
            "edge":'Edge TTS cần internet. Văn bản được gửi tới Microsoft để tạo giọng. <a style="color:#72cbee" href="https://edge-tts.com/vi/terms/">Đọc điều khoản dịch vụ Edge TTS.</a>',
            "google":"Google TTS · Văn bản được gửi tới Google Dịch để tạo giọng.",
            "capcut":"CapCut TTS kết nối qua dịch vụ đã cấu hình. Bấm Tải giọng để cập nhật.",
            "capcut-web":"CapCut TTS · Kết nối trực tiếp. CapCut xử lý văn bản để tạo giọng đọc.",
            "vieneu":'Giọng dựng sẵn tiếng Việt / Anh · ONNX CPU · chạy cục bộ. VieNeu-TTS v3 Turbo do Phạm Nguyễn Ngọc Bảo phát triển, giấy phép Apache-2.0. <a style="color:#72cbee" href="https://huggingface.co/pnnbao-ump/VieNeu-TTS-v3-Turbo">Model &amp; ghi công</a> · <a style="color:#72cbee" href="https://github.com/pnnbao97/VieNeu-TTS">Mã nguồn</a>.',
        }
        self.note.setText("Hồ sơ giọng clone · Thiết lập chung → Giọng đọc" if clone else notes.get(source,"Giọng cục bộ · "+self.local.currentText()))
        self.voices.clear()
        for code,name in d["catalog"][source]:self.voices.addItem(name,code)
        self.voices.setCurrentIndex(max(0,self.voices.findData(self.selected.get(source,""))))
        if clone and not self.voices.count():self.voices.lineEdit().setPlaceholderText("Chọn hồ sơ trong Giọng clone")
        else:self.voices.lineEdit().setPlaceholderText("Tìm giọng đọc…")
        source_name="CapCut" if index==1 else "đọc"
        self.message(f"Đã nạp {self.voices.count()} giọng {source_name}." if self.voices.count() else "Bấm Tải giọng để cập nhật danh sách.")
        self.enable()
        if source=="edge" and not d["edgeLoaded"] and d["accepted"] and not self.fetching:
            d["edgeLoaded"]=True
            self.refresh()

    def finish_search(self):
        i=self.voices.findText(self.voices.currentText())
        if i>=0:
            self.voices.setCurrentIndex(i)
        else:
            self.voices.setEditText(self.voices.itemText(self.voices.currentIndex()))

    def choose(self):
        voice=self.voices.currentData()
        self.selected[self.source]=voice
        if voice and self.source!="profile":self.request("select",source=self.source,voice=voice)

    def consent(self):
        if self.source!="edge" or self.data["accepted"]:return True
        d,box=self.dialog("Điều khoản Edge TTS",510,230)
        label(box,"Trước khi dùng Edge TTS",19,True)
        label(box,"Văn bản sẽ được gửi tới Microsoft để tạo âm thanh. Chỉ sử dụng nội dung bạn có quyền sử dụng. Dịch vụ có thể thay đổi hoặc gián đoạn.",wrap=True)
        link=label(box,self.note.text(),wrap=True)
        link.setTextFormat(Qt.RichText)
        link.setOpenExternalLinks(True)
        check=QCheckBox("Tôi đã đọc và đồng ý với điều khoản Edge TTS.")
        box.addWidget(check)
        line=row(box)
        line.addStretch()
        self.button(line,"Hủy",d.reject)
        ok=self.button(line,"Đồng ý và tiếp tục",d.accept,primary=True)
        ok.setEnabled(False)
        check.toggled.connect(ok.setEnabled)
        if not d.exec():return False
        self.request("accept")
        self.data["accepted"]=True
        return True

    def showEvent(self,event):
        super().showEvent(event)
        if getattr(self,"return_from_profiles",False):
            self.return_from_profiles=False
            self.request("init")

    def refresh(self):
        if self.source=="profile":
            self.return_from_profiles=True
            self.send("Giọng clone")
        elif self.source=="vieneu":
            self.voices.showPopup()
        elif self.consent():
            self.fetching=True
            self.enable()
            self.message("Đang tải danh sách giọng…")
            self.request("refresh",source=self.source)

    def from_library(self):
        from video_library import pick_media
        from pathlib import Path
        import sys
        release=Path(sys.executable).parent if getattr(sys,"frozen",False) else Path(__file__).resolve().parents[1]/"bin/Release"
        paths=pick_media(self,release,3,single=True)
        if not paths:return
        if len(paths)!=1 or Path(paths[0]).suffix.lower()!=".srt":
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.information(self,"Nhập SRT","Hãy chọn một tệp SRT trong Kho phụ đề.")
            return
        self.request("import",path=paths[0])

    def import_srt(self):
        path,_=QFileDialog.getOpenFileName(self,"Nhập SRT","","Phụ đề (*.srt)")
        if path:self.request("import",path=path)

    def plain(self):
        if self.srt:self.request("plain",text=self.editor.toPlainText())
        self.editor.setFocus()

    def tune(self):
        d,box=self.dialog("Tinh chỉnh âm thanh",620,338)
        header=row(box)
        label(header,"Âm thanh đầu ra",14,True)
        header.addStretch()
        reset=self.button(header,"Về mặc định",lambda:self.reset_sliders(sliders,normalize),width=94,height=32)
        grid=QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(8)
        grid.setColumnStretch(0,1)
        grid.setColumnStretch(1,1)
        box.addLayout(grid)
        sliders=[]
        for i,(title,low,high,default,unit) in enumerate(TUNING):
            col=layout(None,gap=2)
            grid.addLayout(col,i//2,i%2)
            label(col,title)
            line=row(col)
            slider=QSlider(Qt.Horizontal)
            slider.setAccessibleName(title)
            slider.setRange(low,high)
            slider.setMinimumHeight(18)
            if i>=3:
                slider.setToolTip(("Tăng hoặc giảm âm trầm quanh 120 Hz.",
                                   "Tăng hoặc giảm độ sáng của giọng quanh 5 kHz.",
                                   "Thêm tiếng vang nhẹ. Để 0 để giữ giọng khô tự nhiên.",
                                   "Thu hẹp chênh lệch giữa các đoạn to và nhỏ.")[i-3])
            line.addWidget(slider)
            value=label(line,"")
            value.setFixedWidth(48)
            value.setAlignment(Qt.AlignRight)
            show=lambda x,v=value,u=unit,n=i:v.setText("Tắt" if x==0 and n>=5 else str(x)+u)
            slider.valueChanged.connect(show)
            slider.setValue(self.tuning[i])
            show(slider.value())
            sliders.append(slider)
        normalize=NormalizeSwitch()
        normalize.setChecked(self.normalize)
        grid.addWidget(normalize,3,1,Qt.AlignVCenter)
        label(box,"Điều chỉnh có hiệu lực khi nghe thử và xuất tệp. Bộ lọc âm thanh chạy cục bộ.",muted=True)
        line=row(box)
        line.addStretch()
        self.button(line,"Đóng",d.accept,width=58,height=32)
        def save():
            self.tuning=[s.value() for s in sliders]
            self.normalize=normalize.isChecked()
        d.finished.connect(save)
        self.tuning_dialog=d
        d.open()

    def reset_sliders(self,sliders,normalize):
        for slider,entry in zip(sliders,TUNING):slider.setValue(entry[3])
        normalize.setChecked(False)

    def options(self):
        return dict(source=self.source,voice=self.voices.currentData(),language=self.language.currentData(),
                    tuning=self.tuning,normalize=self.normalize)

    def preview(self):
        if self.previewing:self.request("stop")
        elif self.consent():
            self.previewing=True
            self.enable()
            self.message("Đang tạo câu mẫu…")
            self.request("preview",**self.options())

    def open_export(self):
        if not self.consent():return
        text=self.editor.toPlainText()
        if not text.strip() or len(text.strip())>100000:
            self.message("Nhập từ 1 đến 100.000 ký tự trước khi tạo tệp.")
            return
        d,box=self.dialog("Xuất tệp giọng đọc",560,505)
        self.export_box=d
        hero=panel(box,True,18,name="hero")
        hero.parentWidget().setFixedHeight(116)
        intro=layout(None)
        hero.addLayout(intro,1)
        label(intro,"Sẵn sàng xuất âm thanh",19,True)
        label(intro,f"{self.voices.currentText()} · {len(text)} ký tự",muted=True,wrap=True)
        picture=QPixmap(str(self.host.icons/"audio-ready.png"))
        if picture.isNull():
            picture=QPixmap(str(Path(__file__).resolve().parents[1]/"assets/studio/desktop/features/tts/assets/audio-ready.png"))
        if not picture.isNull():label(hero,"").setPixmap(picture.scaled(92,72,Qt.KeepAspectRatioByExpanding,Qt.SmoothTransformation).copy(0,0,92,72))
        form=panel(box,pad=16,stretch=1)
        label(form,"Thư mục lưu",bold=True)
        path=row(form)
        self.folder=QLineEdit(self.data["folder"])
        self.folder.setFixedHeight(40)
        path.addWidget(self.folder)
        self.browse=self.button(path,"Chọn thư mục",self.browse_folder,"open",128)
        label(form,"Tên tệp và định dạng",bold=True)
        line=row(form)
        self.filename=QLineEdit(self.data["filename"] or "sd_voice")
        self.filename.setFixedHeight(40)
        line.addWidget(self.filename)
        self.fmt=combo(line,40)
        self.fmt.setFixedWidth(100)
        self.fmt.addItems(["WAV","MP3"])
        self.fmt.setCurrentText(self.data["format"])
        label(form,"Thư mục chưa tồn tại sẽ được tạo khi xuất. Tệp được lưu theo định dạng đã chọn.",muted=True,wrap=True)
        self.feedback=label(form,"",muted=True,wrap=True)
        self.feedback.setMinimumHeight(16)
        self.progress=QProgressBar()
        self.progress.setFixedHeight(18)
        self.progress.setStyleSheet("QProgressBar::chunk {background:#6465ef;border-radius:4px}")
        self.progress.setValue(0)
        self.progress.setFormat("0% · chưa bắt đầu")
        form.addWidget(self.progress)
        self.elapsed=label(form,"Thời gian xử lý sẽ hiển thị tại đây.",muted=True)
        self.timer=QTimer(d)
        self.timer.timeout.connect(lambda:self.elapsed.setText(f"Đã xử lý {int(time.monotonic()-self.started)} giây · {self.progress.value()}%"))
        buttons=row(box,12)
        buttons.addStretch()
        self.cancel=self.button(buttons,"Hủy",self.cancel_export)
        self.enqueue=self.button(buttons,"Thêm hàng đợi",lambda:self.submit(True),"add",132)
        self.submit_now=self.button(buttons,"Tạo tệp",lambda:self.submit(False),"tts",100,primary=True)
        self.open_folder=self.button(buttons,"Mở thư mục",lambda:QDesktopServices.openUrl(QUrl.fromLocalFile(self.folder.text())),"open")
        self.open_folder.hide()
        d.finished.connect(self.close_export)
        d.open()

    def close_export(self):
        if self.timer.isActive():self.request("stop")
        self.export_box=None

    def cancel_export(self):
        if self.timer.isActive():self.request("stop")
        else:self.export_box.reject()

    def browse_folder(self):
        path=QFileDialog.getExistingDirectory(self,"Thư mục lưu",self.folder.text())
        if path:self.folder.setText(path)

    def export_busy(self,busy):
        self.cancel.setText("Dừng tạo" if busy else "Hủy")
        for w in [self.folder,self.browse,self.filename,self.fmt,self.enqueue,self.submit_now]:
            w.setEnabled(not busy)
        self.progress.setRange(0,100)
        self.progress.setValue(0)
        if not busy:
            self.progress.setFormat("0% · chưa hoàn tất")
            self.elapsed.setText(f"Đã xử lý {int(time.monotonic()-self.started)} giây")

    def submit(self,queued):
        self.started=time.monotonic()
        self.timer.start(500)
        self.export_busy(True)
        self.message("Đang chuẩn bị giọng đọc…")
        values=dict(folder=self.folder.text().strip(),filename=self.filename.text().strip(),format=self.fmt.currentText())
        self.data.update(values)
        self.request("add" if queued else "export",text=self.editor.toPlainText(),srt=self.srt,**values,**self.options())
