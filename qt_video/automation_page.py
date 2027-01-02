"""Qt Auto workspace. Only the Python worker executes workflows."""
import json
import os
import shutil
from copy import deepcopy
from pathlib import Path
from datetime import datetime, timedelta
from PySide6.QtCore import Qt,QTimer,QProcess,QProcessEnvironment,QUrl,QSize,QSaveFile,QIODevice,QLockFile
from PySide6.QtGui import QDesktopServices,QShortcut,QKeySequence
from PySide6.QtWidgets import (QApplication,QFrame,QWidget,QScrollArea,QLineEdit,QComboBox,QDialog,QMenu,
    QPlainTextEdit,QCheckBox,QSpinBox,QTableWidget,QTableWidgetItem,QHeaderView,QAbstractItemView,
    QSizePolicy,QBoxLayout,QStackedWidget,QMessageBox,QFileDialog,QInputDialog,QSplitter,QLabel,QPushButton)
from subtitle_page import box,row,card,badge,button,STYLE
import sys
if not getattr(sys,"frozen",False):
    for parent in Path(__file__).resolve().parents:
        if (parent/"editor/auto_graph.py").is_file():
            sys.path.insert(0,str(parent/"editor"))
            break
from auto_graph import GROUPS,IO,FILES,PUBLISH,NAMES,RECIPES,CATEGORIES,uid,node,graph,ordered,legacy,next_time
from auto_graph import executable_graph,plan_time,mark_schedule,schedule_key
from auto_canvas import Canvas,block_height
from auto_glyphs import PaletteButton,glyph
from auto_dialogs import choose_episodes, helper

ICONS={"video":"film","library":"library","srt":"captions","stt":"captions","tts":"voice",
       "dub":"mic","start":"play","schedule":"calendar","done":"check","review-ai":"film",
       "audio":"voice","text":"text","folder":"open","translate":"translate","translate-local":"translate",
       "episodes":"download-action","download-episodes":"download","download-urls":"download",
       "current-project":"film","project":"film","library-save":"save","library-last":"library",
       "open-edit":"video-edit","edit":"film","render":"export","save":"save","condition":"settings-auto","note":"text",
       "convert":"refresh","translate-srt":"translate","youtube":"youtube","facebook":"facebook","tiktok":"tiktok","publish-api":"export"}
PALETTE={"KÍCH HOẠT":GROUPS["KÍCH HOẠT"],"SD STUDIO · NGUỒN":GROUPS["SD STUDIO · NGUỒN"],
         "SD STUDIO · XỬ LÝ":GROUPS["SD STUDIO · XỬ LÝ"],"KHO VIDEO":"library-save library-last",
         "NGUỒN VÀO":"video folder srt audio project","TẢI XUỐNG":"download-urls download-episodes",
         "XỬ LÝ":"convert save translate-srt render","XUẤT BẢN":GROUPS["XUẤT BẢN"],"ĐIỀU KHIỂN":GROUPS["ĐIỀU KHIỂN"]}
from auto_content import setup,resolve
from auto225 import DANGER,EMPTY,column,Compose,Hashtags,Connections,RunModal,connect_button,ask
NAV={0:"Quy trình",6:"Soạn bài",7:"Hashtag",2:"Lịch chạy",3:"Lịch sử"}
MUTED="color:#98abc6"
THEME=STYLE+"""
QFrame#autoRoot,QDialog {background:#0e121b}
QPushButton#autoTab {background:transparent;border:1px solid transparent}
QPushButton#autoTab:checked,QPushButton#autoTab:hover {background:#21274b;border-color:#565dae;font-weight:600}
QPushButton#palette {text-align:left;padding:0 7px}
QLineEdit {min-height:26px}
QScrollArea {background:transparent;border:none}
QDateTimeEdit,QDoubleSpinBox {min-height:30px;background:#0b111c;color:#e2e9f8;border:1px solid #2b3950;border-radius:6px;padding-left:7px}
QDateTimeEdit:disabled,QDoubleSpinBox:disabled {color:#8998b3;background:#182236}
QScrollArea > QWidget > QWidget {background:transparent}
QMenu {background:#172035;border:1px solid #364761;padding:6px}
QMenu::item {padding:7px 16px}
QMenu::item:selected {background:#374575}
QFrame#autoRoot {background:#0e121b}
QWidget#autoInspector QPushButton {padding:0 7px}
QWidget#autoInspector QLabel {color:#cfd9e9}
QFrame#autoTray {background:#151c2b;border:1px solid #40516a;border-radius:9px}
QFrame#autoTray QTableWidget {background:#151c2b;alternate-background-color:#182232;gridline-color:transparent;border:0}
QFrame#autoTray QTableWidget::item {padding:0 8px;border:0}
QFrame#autoTray QTableWidget::item:selected {background:#303c64;color:white}
QFrame#autoTray QHeaderView::section {background:#233047;border:none;padding:4px 8px;color:#d0d9e8;font-weight:600}
QFrame#autoTray QSpinBox {padding:0 3px;min-height:30px}
QFrame#autoTray QSpinBox QLineEdit {padding:0;min-height:18px}
QFrame#autoTray QCheckBox::indicator {width:14px;height:14px}
QFrame#autoTray QCheckBox {spacing:5px}
QFrame#autoTray QHeaderView::section:horizontal {font-size:12px}
QFrame#autoTray QPushButton {padding:0 10px}
QPushButton#autoTab {padding:0 16px}
QPushButton#pinAction {border:none;background:transparent;padding:0}
QPushButton#pinAction:hover,QPushButton#pinAction:checked {background:#293856}
QPushButton#palette {padding:0 4px}
QScrollBar:vertical {width:4px;background:#101724;margin:0}
QScrollBar:horizontal {height:4px;background:#101724;margin:0}
QScrollBar::handle:horizontal,QScrollBar::handle:vertical {background:#34435a;border-radius:0}
QScrollBar::handle:hover {background:#607998}
QScrollBar::add-page,QScrollBar::sub-page,QScrollBar::add-line,QScrollBar::sub-line {background:transparent;border:none}
QAbstractScrollArea::corner {background:#101724}

"""
def clear(layout):
    while layout.count():
        item=layout.takeAt(0)
        if item.widget():
            item.widget().hide()
            item.widget().deleteLater()
        elif item.layout():clear(item.layout())

def scroll(layout):
    area=QScrollArea()
    area.setWidgetResizable(True)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    body=QWidget()
    area.setWidget(body)
    layout.addWidget(area,1)
    return box(body,gap=6)

def search(layout,text):
    field=QLineEdit(placeholderText=text)
    layout.addWidget(field,1)
    return field

def choices(layout,items):
    c=QComboBox()
    c.addItems(items)
    layout.addWidget(c)
    return c

def table(layout,names):
    t=QTableWidget(0,len(names))
    t.setHorizontalHeaderLabels(names)
    head=t.horizontalHeader()
    head.setSectionResizeMode(QHeaderView.ResizeToContents)
    head.setMinimumSectionSize(80)
    head.setSectionResizeMode(0,QHeaderView.Stretch)
    head.setSectionResizeMode(len(names)-1,QHeaderView.Stretch)
    head.setFixedHeight(34)
    t.verticalHeader().setDefaultSectionSize(44)
    t.setShowGrid(False)
    t.setAlternatingRowColors(True)
    t.setTextElideMode(Qt.ElideRight)
    t.setWordWrap(False)
    t.verticalHeader().hide()
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.setSelectionMode(QAbstractItemView.SingleSelection)
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    layout.addWidget(t,1)
    return t

def fill(t,rows):
    old=t.currentRow()
    previous=t.blockSignals(True)
    offset=t.verticalScrollBar().value()
    t.setRowCount(len(rows))
    for i,values in enumerate(rows):
        for j,text in enumerate(values):
            cell=QTableWidgetItem(str(text))
            cell.setToolTip(str(text))
            if t.columnCount()!=4:cell.setTextAlignment(Qt.AlignCenter)
            t.setItem(i,j,cell)
    if old>=0 and rows:t.selectRow(min(old,len(rows)-1))
    t.verticalScrollBar().setValue(offset)
    t.blockSignals(previous)

def store(path,data):
    raw=json.dumps(data,ensure_ascii=False).encode()
    f=QSaveFile(str(path))
    if not f.open(QIODevice.WriteOnly) or f.write(raw)!=len(raw) or not f.commit():raise OSError(f.errorString())

def local(path):
    if path and Path(path).exists():QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

class AutomationPage(QFrame):
    def __init__(self,host,root=None):
        super().__init__(objectName="autoRoot")
        self.host=host
        self.exe=Path(host.projects.exe)
        self.root=root or Path(os.environ["LOCALAPPDATA"])/"SD Studio"/"Auto"
        self.root.mkdir(parents=True,exist_ok=True)
        self.lock=QLockFile(str(self.root/"auto.lock"))
        self.lock.setStaleLockTime(0)
        self.setStyleSheet(THEME)
        main=box(self,gap=0)
        heading=badge(main,"Auto",15)
        heading.setFixedHeight(38)
        heading.setStyleSheet("padding-left:18px;background:#121927;border-bottom:1px solid #243046;font-size:15px;font-weight:bold")
        if not self.lock.tryLock(0):
            badge(main,"Auto đang mở ở cửa sổ SD Studio khác.",15)
            return
        self.path=self.root/"workspace.json"
        self.db=dict(channels={},flows=[],queue=[],plans=[],history=[],retry=1,skip=False,keep=True)
        if self.path.exists():
            try:self.db.update(json.loads(self.path.read_text("utf8")))
            except Exception as error:
                badge(main,"Không đọc được dữ liệu Auto · "+str(error))
                return
        else:
            from studio_preferences import profile_home
            old=profile_home()/"AutoSchedules.json"
            if old.is_file():
                try:plans=json.loads(old.read_text("utf-8-sig")) or []
                except (OSError,ValueError):plans=[]
                for plan in plans:
                    try:
                        g=legacy(json.loads(plan["Workflow"]),plan["Name"])
                        g["folder"]=plan["Output"]
                        self.db["plans"].append(dict(graph=g,options=plan["Schedule"],enabled=False,next="",output=""))
                    except (ValueError,KeyError,TypeError,StopIteration):continue
        self.db["retry"]=max(0,min(5,int(self.db["retry"])))
        setup(self.db)
        self.db.setdefault("schedule",any(p.get("enabled") for p in self.db["plans"]))
        for h in self.db["history"]:
            if h["status"]=="Đang chạy":h["status"]="Đã gián đoạn"
        self.pending_resume=None
        self.g=self.selected=self.active=None
        self.enabled=False
        self.tabs=[]
        self.tables={}
        self.process=QProcess(self)
        self.process.readyReadStandardOutput.connect(self.read)
        self.log_timer=QTimer(self,interval=350,singleShot=True)
        self.log_timer.timeout.connect(self.save_db)
        self.process.finished.connect(self.finished)
        self.process.errorOccurred.connect(self.process_error)
        outer=box(None,gap=7)
        outer.setContentsMargins(14,10,14,12)
        main.addLayout(outer,1)
        r=row(outer)
        badge(r,"").setPixmap(host.icon("sidebar/outline/auto").pixmap(28,28))
        badge(r,"Auto",22)
        r.addSpacing(15)
        r.addSpacing(4)
        for i,name in NAV.items():
            b=self.btn(r,name,lambda i=i:self.show_tab(i))
            b.setCheckable(True)
            b.setObjectName("autoTab")
            self.tabs.append(b)
        r.addStretch()
        self.run_label=badge(r,"")
        self.pause=self.btn(r,"Tạm dừng",self.toggle_pause,"pause")
        self.stop=self.btn(r,"Dừng",self.cancel,"stop")
        self.progress_btn=self.btn(r,"Tiến độ chạy",self.open_progress,"play")
        self.progress_btn.hide()
        self.pause.hide()
        self.stop.hide()
        self.manage_connections=connect_button(self,r,self.connections,"Kết nối nền tảng")
        help_btn=self.btn(r,"?",self.help)
        help_btn.setFixedSize(32,32)
        help_btn.setStyleSheet("QPushButton{border-radius:16px;padding:0;font-size:15px;font-weight:bold}")
        help_btn.setToolTip("Hướng dẫn xuất bản Auto")
        self.stack=QStackedWidget()
        self.run_label.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        r.setStretch(r.indexOf(self.run_label),1)
        outer.addWidget(self.stack,1)
        self.home()
        for i in range(1,4):self.tray(i)
        self.editor()
        self.activity()
        self.compose=Compose(self)
        self.stack.addWidget(self.compose)
        self.hashtags=Hashtags(self)
        self.stack.addWidget(self.hashtags)
        self.run_modal=RunModal(self)
        from auto_monitor import RunGuard
        self.guard=RunGuard(self)
        self.status=badge(outer,"")
        self.status.setStyleSheet(MUTED)
        self.status.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        self.status.hide()
        self.timer=QTimer(self,interval=1000)
        self.timer.timeout.connect(self.tick)
        self.timer.start()
        self.show_tab(0)

    def btn(self,l,text,fn,icon="",primary=False):
        b=button(l,text,fn,primary)
        b.setFixedHeight(36)
        if icon:b.setIcon(glyph(self.host,icon))
        return b

    def pane(self):
        w=QWidget()
        self.stack.addWidget(w)
        return box(w)

    def save_db(self):
        try:store(self.path,self.db)
        except OSError as e:
            self.enabled=False
            if hasattr(self,"guard"):self.sync_mode()
            self.info("Không lưu được dữ liệu · "+str(e))
            return False
        return True

    def info(self,text):
        self.status.setText(str(text).replace("\n"," ")[:160])
        self.status.setToolTip(str(text))
        self.status.setVisible(bool(text))

    def help(self):
        from auto_publication import help_dialog
        help_dialog(self)

    def activity(self):
        from auto_monitor import Monitor
        l=self.pane()
        banner=card(l)
        self.eyebrow=badge(banner,"",11)
        self.eyebrow.setStyleSheet("color:#71dec9;font-weight:bold")
        self.active_title=badge(banner,"Auto đã sẵn sàng",16)
        mid=row(l)
        self.live_canvas=Canvas(lambda k:glyph(self.host,ICONS[k]))
        self.live_canvas.setInteractive(False)
        self.live_canvas.setMinimumHeight(94)
        mid.addWidget(self.live_canvas,1)
        inspector=card(mid)
        inspector.parentWidget().setFixedWidth(288)
        badge(inspector,"Lượt chạy hiện tại",15)
        self.current_item=badge(inspector,"Đang chuẩn bị…")
        self.current_item.setTextFormat(Qt.PlainText)
        self.current_item.setWordWrap(True)
        self.current_count=badge(inspector,"")
        self.elapsed=badge(inspector,"")
        self.btn(inspector,"Tiến độ && lịch sử",lambda:self.show_tab(3),"transcript")
        self.monitor=Monitor()
        l.addWidget(self.monitor)
        self.clock=QTimer(self,interval=1000)
        self.clock.timeout.connect(self.update_clock)

    def open_progress(self):
        self.run_modal.show()
        self.run_modal.raise_()
        self.run_modal.activateWindow()

    def update_clock(self):
        import time
        seconds=int(time.monotonic()-self.started_at)
        self.elapsed.setText(f"Thời gian đã chạy  ·  {seconds//60:02}:{seconds%60:02}")
        if self.run_modal.running:self.run_modal.sync()

    def begin_activity(self,g):
        import time
        self.eyebrow.setText("●  CHẾ ĐỘ TỰ ĐỘNG HÓA ĐANG BẬT")
        self.started_at=time.monotonic()
        self.update_clock()
        self.clock.start()
        self.current_item.setText("Đang kiểm tra nguồn và cấu hình")
        self.current_count.setText("Đang chờ số liệu thực tế")
        self.active_title.setText(g["title"][:100])
        self.live_canvas.status.clear()
        self.live_canvas.load(deepcopy(g["nodes"]))
        self.monitor.start(g)
        self.show_tab(5)
        QTimer.singleShot(0,self.live_canvas,self.live_canvas.fit)

    def show_tab(self,i):
        if i==6:self.compose.sync()
        if i==7:self.hashtags.reload()
        for j,b in zip(NAV,self.tabs):b.setChecked(j==i or (j==0 and i in (4,5)))
        if (self.active or self.enabled) and i in (0,4):
            return self.show_tab(5)
        self.stack.setCurrentIndex(i)
        self.refresh()
        if i==4:self.resize_tools()

    def connections(self,kind="facebook"):
        dlg=Connections(self,kind)
        dlg.exec()
        dlg.deleteLater()
        self.refresh()
        self.compose.sync()

    def delete_runs(self,all_runs=False):
        if self.active or self.enabled:return self.info("Tắt Auto trước khi xóa lịch sử.")
        selected=self.chosen(3)
        if not self.db["history"] or not (all_runs or selected):return
        title="Xóa toàn bộ lịch sử" if all_runs else "Xóa lượt đã chọn"
        if not ask(self,title,title+"? Video đã lưu trong Kho vẫn được giữ nguyên."):return
        before=self.db["history"]
        self.db["history"]=[] if all_runs else [h for h in before if h is not selected]
        if not self.save_db():self.db["history"]=before
        self.refresh()

    def home(self):
        l=self.pane()
        r=row(l)
        badge(r,"Quy trình của bạn",15)
        r.addStretch()
        self.btn(r,"Mở từ tệp",self.import_flow,"open")
        self.btn(r,"Tạo từ mẫu",self.templates,"grid")
        self.btn(r,"Tạo quy trình mới",lambda:self.edit(graph()),"add",True)
        r=row(l)
        self.counts=[]
        for _ in range(3):
            b=badge(r,"")
            b.setStyleSheet("padding:4px 12px;background:#151c2b;border:1px solid #28344b;border-radius:6px")
            self.counts.append(b)
        r.addStretch()
        panels=row(l)
        left=card(panels)
        left.setContentsMargins(18,16,18,16)
        panels.setStretch(0,1)
        r=row(left)
        badge(r,"Gần đây",14)
        self.find=search(r,"Tìm quy trình…")
        self.sort=choices(r,["Mới nhất","Cũ nhất","Tên A–Z"])
        self.recent=scroll(left)
        self.recent.setSpacing(10)
        self.find.textChanged.connect(self.list_flows)
        self.sort.currentIndexChanged.connect(self.list_flows)
        right=card(panels)
        right.parentWidget().setFixedWidth(360)
        right.setContentsMargins(18,16,18,16)
        right.setSpacing(12)
        badge(right,"Bắt đầu từ mẫu",15)
        badge(right,"Nạp mẫu chỉ tạo sơ đồ, chưa chạy tác vụ.").setStyleSheet(MUTED)
        for group,icon in zip(CATEGORIES,["mic","film","captions","voice","film","download","export"]):
            self.btn(right,group,lambda g=group:self.templates(g),icon)
        right.addStretch()

    def list_flows(self):
        clear(self.recent)
        flows=[f for f in self.db["flows"] if self.find.text().casefold() in f["title"].casefold()]
        if self.sort.currentIndex()==1:flows.reverse()
        if self.sort.currentIndex()==2:flows.sort(key=lambda g:g["title"].casefold())
        if not flows:
            l=self.recent
            l.addSpacing(40)
            img=badge(l,"")
            img.setPixmap(self.host.icon("sidebar/outline/auto").pixmap(52,52))
            img.setAlignment(Qt.AlignCenter)
            badge(l,"Bạn chưa có quy trình nào" if not self.db["flows"] else "Không tìm thấy quy trình",18).setAlignment(Qt.AlignCenter)
            badge(l,"Hãy tạo quy trình mới hoặc tạo từ mẫu.").setAlignment(Qt.AlignCenter)
            r=row(l)
            r.addStretch()
            self.btn(r,"Tạo quy trình mới",lambda:self.edit(graph()),"add",True)
            self.btn(r,"Tạo từ mẫu",self.templates,"automation")
            r.addStretch()
        flows.sort(key=lambda f:not f.get("pinned",False))
        for f in flows:
            lines=card(self.recent)
            lines.setContentsMargins(13,11,13,11)
            lines.setSpacing(6)
            buttons=row(lines,6)
            title=badge(buttons,f["title"],15)
            title.setWordWrap(True)
            title.setToolTip(f["title"])
            buttons.setStretch(0,1)
            pin=self.btn(buttons,"",lambda f=f:self.pin_flow(f),"pin")
            pin.setCheckable(True)
            pin.setChecked(f.get("pinned",False))
            pin.setToolTip("Bỏ ghim" if pin.isChecked() else "Ghim quy trình")
            delete=self.btn(buttons,"",lambda f=f:self.remove(f),"delete")
            delete.setToolTip("Xóa quy trình")
            delete.setIcon(self.host.icon("delete","#f48898"))
            for b in (pin,delete):
                b.setFixedWidth(32)
                b.setObjectName("pinAction")
            self.btn(buttons,"Mở sơ đồ",lambda f=f:self.edit(f),"automation")
            self.btn(buttons,"Chạy",lambda f=f:self.run_saved(f),"play",True)
            sub=row(lines)
            names=[NAMES[n["kind"]] for n in f["nodes"] if n["kind"] not in ("start","done","schedule")]
            subtitle=badge(sub,"  /  ".join(names[:5]))
            subtitle.setStyleSheet(MUTED)
            subtitle.setWordWrap(True)
            subtitle.setToolTip(" → ".join(names))
            sub.setStretch(0,1)
            badge(sub,f.get("date","")).setStyleSheet(MUTED)
        self.recent.addStretch()

    def pin_flow(self,f):
        f["pinned"]=not f.get("pinned",False)
        self.save_db()
        self.list_flows()

    def remove(self,f):
        if QMessageBox.question(self,"Xóa quy trình",f'Xóa “{f["title"]}”?')==QMessageBox.Yes:
            self.db["flows"].remove(f)
            if self.g and self.g["id"]==f["id"]:self.g=None
            self.save_db()
            self.refresh()

    def templates(self,group=""):
        dlg=QDialog(self,windowTitle="Kho mẫu Auto")
        dlg.resize(820,680)
        l=box(dlg,pad=21)
        badge(l,"Kho mẫu quy trình",21)
        badge(l,"Chọn mẫu chỉ tạo sơ đồ. Bấm Bật Auto khi đã cấu hình xong.").setStyleSheet(MUTED)
        r=row(l)
        field=search(r,"Tìm mẫu…")
        groups=choices(r,["Tất cả nhóm"]+CATEGORIES)
        groups.setCurrentText(group)
        body=scroll(l)
        def reload():
            clear(body)
            found=False
            for i,title,recipe in RECIPES:
                if groups.currentIndex() and groups.currentIndex()!=i+1:continue
                description=" → ".join(NAMES[k] for k in recipe.split())
                if recipe.startswith("video dub render library-save"):
                    channel=title.split(" → ")[-1]
                    description=f"Chọn video từ Kho hoặc đĩa và kết nối {channel}. Tự nhận dạng khi thiếu SRT, dịch, lồng tiếng, kết xuất và lưu vào Kho. Mặc định chạy thử."
                if field.text().strip().casefold() not in (title+" "+description+" "+CATEGORIES[i]).casefold():continue
                found=True
                c=card(body)
                c.setContentsMargins(18,15,18,15)
                c.setSpacing(12)
                badge(c,CATEGORIES[i]).setStyleSheet(MUTED)
                badge(c,title,16)
                desc=badge(c,description)
                desc.setWordWrap(True)
                desc.setStyleSheet(MUTED)
                r=row(c)
                r.addStretch()
                self.btn(r,"Dùng mẫu",lambda t=title,v=recipe:(dlg.accept(),self.edit(graph(t,v))),"sidebar/outline/auto")
            if not found:badge(body,"Không có mẫu phù hợp.")
            body.addStretch()
        groups.currentIndexChanged.connect(reload)
        field.textChanged.connect(reload)
        reload()
        r=row(l)
        r.addStretch()
        self.btn(r,"Hủy",dlg.reject,"cancel")
        dlg.exec()
        dlg.deleteLater()

    def editor(self):
        l=self.pane()
        self.editor_bar=box(None,True,gap=5)
        l.addLayout(self.editor_bar)
        r=box(None,True,gap=5)
        self.editor_bar.addLayout(r,1)
        self.btn(r,"Quy trình",lambda:self.show_tab(0),"back").setMinimumWidth(100)
        self.title=badge(r,"",15)
        self.title.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        r.setStretch(1,1)
        self.title.setMinimumWidth(80)
        r=box(None,True,gap=5)
        self.editor_bar.addLayout(r)
        self.editor_actions=r
        r.addStretch()
        self.btn(r,"Đổi tên",self.rename,"rename")
        self.btn(r,"Kho mẫu",self.templates,"grid")
        self.btn(r,"Lưu",self.save_flow,"save").setIcon(self.host.icon("save","#65d9bf"))
        self.btn(r,"Kiểm tra",self.check,"check")
        self.btn(r,"Bật Auto",self.run_current,"play",True)
        m=self.btn(r,"Thao tác",lambda:None,"settings-auto")
        menu=QMenu(m)
        for title,callback in [("Lưu lịch của sơ đồ",lambda:self.enqueue(2)),
                               ("Xuất quy trình ra tệp…",self.export_flow),("Mở quy trình từ tệp…",self.import_flow),
                               ("Tự sắp xếp khối",self.arrange),("Nhân bản khối đã chọn",self.duplicate_blocks),
                               ("Thêm ghi chú",lambda:self.add_node("note"))]:
            menu.addAction(title,callback)
        m.setMenu(menu)
        split=QSplitter()
        l.addWidget(split,1)
        sections=[]
        for width in (200,540,300):
            frame=QFrame(objectName="card")
            split.addWidget(frame)
            frame.setMinimumWidth(140)
            sections.append(box(frame,pad=9,gap=6))
        split.setStretchFactor(1,1)
        left,mid,right=sections
        split.setChildrenCollapsible(False)
        split.setHandleWidth(4)
        left.parentWidget().setMinimumWidth(155)
        left.parentWidget().setMaximumWidth(230)
        right.parentWidget().setMinimumWidth(245)
        right.parentWidget().setMaximumWidth(350)
        split.setSizes([200,900,300])
        mid.setContentsMargins(7,6,7,7)
        self.split=split
        badge(left,"Khối chức năng")
        q=search(left,"Tìm khối chức năng…")
        palette=scroll(left)
        palette.setSpacing(4)
        palette.setContentsMargins(2,0,3,0)
        def populate():
            clear(palette)
            for group,keys in PALETTE.items():
                kinds=[k for k in keys.split() if q.text().casefold() in NAMES[k].casefold()]
                if kinds:badge(palette,group).setStyleSheet("font-size:10px;font-weight:bold;color:#a8bad1")
                for k in kinds:
                    b=PaletteButton(k,NAMES[k])
                    b.setIcon(glyph(self.host,ICONS[k]))
                    b.clicked.connect(lambda checked=False,k=k:self.add_node(k))
                    palette.addWidget(b)
                    b.setFixedHeight(31)
                    b.setObjectName("palette")
                    b.setToolTip(NAMES[k])
                    b.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed)
            palette.addStretch()
        populate()
        q.textChanged.connect(populate)
        self.canvas=Canvas(lambda k:glyph(self.host,ICONS[k]))
        self.canvas.dropped.connect(self.add_node)
        r=row(mid,4)
        label=badge(r,"Sơ đồ quy trình")
        r.addStretch()
        pct=badge(r,"100%")
        self.canvas.zoomed.connect(pct.setText)
        self.canvas.changed.connect(self.commit)
        self.canvas.selected.connect(self.inspect)
        self.canvas.message.connect(self.info)
        self.tools=[]
        self.tool_label=label
        for name,fn,ic in [("Vừa khung",self.canvas.fit,"library"),("Phóng to",lambda:self.canvas.zoom(1.2),"zoom-in"),
                ("Thu nhỏ",lambda:self.canvas.zoom(.84),"zoom-out"),("Cấu hình node",lambda:right.parentWidget().setVisible(not right.parentWidget().isVisible()),"settings"),
                ("Hoàn tác",lambda:self.undo(-1),"undo"),("Làm lại",lambda:self.undo(1),"redo"),("Xóa khối",self.delete,"delete"),("Sắp xếp",self.arrange,"settings-auto")]:
            b=self.btn(r,"",fn,ic)
            b.setToolTip(name)
            b.setAccessibleName(name)
            b.setFixedWidth(36 if len(self.tools)>=4 else 42)
            b.setFixedHeight(32)
            self.tools.append(b)
        split.splitterMoved.connect(self.resize_tools)
        split_mid=mid.parentWidget()
        split_mid.installEventFilter(self)
        self.tool_panel=split_mid
        mid.addWidget(self.canvas,1)
        badge(right,"Thông số khối")
        self.props=scroll(right)
        self.props.parentWidget().setObjectName("autoInspector")
        self.props.setSpacing(8)
        self.props.setContentsMargins(2,1,5,4)
        self.props.setSizeConstraint(self.props.SizeConstraint.SetMinimumSize)
        self.inspect(None)
        footer=row(l)
        self.saved=badge(footer,"")
        self.outputs=choices(footer,[])
        self.outputs.setPlaceholderText("Chọn tệp đầu ra")
        footer.setStretch(1,1)
        result_buttons=[self.btn(footer,"Mở tệp",lambda:self.open_result(False),"play"),
                        self.btn(footer,"Mở thư mục",lambda:self.open_result(True),"open"),
                        self.btn(footer,"Đưa vào Edit",self.open_edit,"video-edit")]
        for b in result_buttons:b.setEnabled(False)
        self.outputs.currentTextChanged.connect(lambda v:[b.setEnabled(bool(v)) for b in result_buttons])
        for key,fn in [("Delete",self.delete),("Ctrl+Z",lambda:self.undo(-1)),("Ctrl+Y",lambda:self.undo(1)),("Ctrl+S",self.save_flow)]:
            s=QShortcut(QKeySequence(key),self.canvas if key!="Ctrl+S" else l.parentWidget())
            s.setContext(Qt.WidgetWithChildrenShortcut)
            s.activated.connect(fn)

    def eventFilter(self,obj,event):
        if obj is getattr(self,"tool_panel",None) and event.type()==event.Type.Resize:
            self.resize_tools()
        return super().eventFilter(obj,event)

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self,"tool_panel"):self.resize_tools()
        if hasattr(self,"manage_connections"):self.manage_connections.setVisible(not self.active or self.width()>=1100)

    def resize_tools(self,*_):
        width=self.tool_panel.width()
        compact=self.width()<1250 or width<820
        self.tool_label.setVisible(width>=525)
        for i,b in enumerate(self.tools):
            if i<4:
                b.setFixedWidth(32 if width<470 else 42)
                continue
            b.setText("" if compact else b.toolTip())
            b.setMinimumWidth((32 if width<470 else 36) if compact else 0)
            b.setMaximumWidth((32 if width<470 else 36) if compact else 16777215)
            b.setFixedHeight(32 if compact else 35)
        vertical=self.width()<1150
        self.editor_bar.setDirection(QBoxLayout.TopToBottom if vertical else QBoxLayout.LeftToRight)
        self.editor_bar.setStretch(0,0 if vertical else 1)

    def open_result(self,folder):
        name=self.outputs.currentText()
        if name:local(Path(name).parent if folder else name)

    def open_edit(self):
        path=self.outputs.currentText()
        if path.endswith(".rncclone"):self.host.projects.file_command("open",path)
        else:self.info("Chọn dự án .rncclone. Dùng khối Tạo dự án Edit để tạo dự án từ video.")

    def edit(self,g):
        self.pending_resume=None
        self.g=deepcopy(g)
        self.hydrate(self.g)
        self.snapshots=[deepcopy(self.g)]
        self.index=0
        self.outputs.clear()
        self.info("")
        self.show_tab(4)
        self.canvas.status.clear()
        self.redraw()
        QTimer.singleShot(0,self.canvas,self.canvas.fit)

    def redraw(self):
        self.title.setText(self.g["title"][:50])
        self.title.setToolTip(self.g["title"])
        previous=(self.selected or {}).get("id")
        self.canvas.load(self.g["nodes"])
        block=self.canvas.blocks.get(previous)
        if block:block.setSelected(True)
        self.inspect(block.n if block else None)
        self.saved.setText("Đã lưu quy trình" if self.g in self.db["flows"] else "Chưa lưu")

    def commit(self,redraw=True):
        try:ordered(self.g,False)
        except Exception as e:
            self.g=deepcopy(self.snapshots[self.index])
            self.info(str(e))
        if self.g!=self.snapshots[self.index]:
            self.snapshots=self.snapshots[:self.index+1][-49:]+[deepcopy(self.g)]
            self.index=len(self.snapshots)-1
            self.save_flow()
        if redraw:self.redraw()

    def save_flow(self):
        self.g["date"]=datetime.now().strftime("%d/%m/%Y · %H:%M")
        self.db["flows"]=[deepcopy(self.g)]+[f for f in self.db["flows"] if f["id"]!=self.g["id"]]
        if self.save_db():
            self.saved.setText("Đã lưu quy trình")
            self.snapshots[self.index]=deepcopy(self.g)

    def undo(self,delta):
        if 0<=self.index+delta<len(self.snapshots):
            self.index+=delta
            self.g=deepcopy(self.snapshots[self.index])
            self.save_flow()
            self.redraw()

    def rename(self):
        name,ok=QInputDialog.getText(self,"Đổi tên","Tên quy trình",text=self.g["title"])
        if ok and name.strip():
            self.g["title"]=name.strip()
            self.commit()

    def duplicate_blocks(self):
        if self.active or self.enabled:return
        selected=[block.n for block in self.canvas.blocks.values() if block.isSelected()]
        if not selected:return self.info("Chọn khối để nhân bản.")
        mapping={n["id"]:uid() for n in selected}
        for original in selected:
            n=deepcopy(original)
            n.update(id=mapping[n["id"]],x=n["x"]+70,y=n["y"]+70)
            n["inputs"]={port:mapping[source] for port,source in n["inputs"].items() if source in mapping}
            if "branches" in n:n["branches"]={k:v for k,v in n["branches"].items() if k in n["inputs"]}
            self.g["nodes"].append(n)
        self.commit()
        for key,block in self.canvas.blocks.items():block.setSelected(key in mapping.values())
        self.inspect(next((b.n for b in self.canvas.blocks.values() if b.isSelected()),None))

    def duplicate(self):
        g=deepcopy(self.g)
        g.update(id=uid(),title=g["title"]+" · Bản sao")
        self.edit(g)
        self.save_flow()

    def destination(self):
        d=QFileDialog.getExistingDirectory(self,"Thư mục đầu ra",self.g["folder"])
        if d:
            self.g["folder"]=d
            self.commit()

    def import_flow(self):
        name=QFileDialog.getOpenFileName(self,"Mở từ tệp","","Sơ đồ (*.json *.auto *.rncauto);;Tất cả (*)")[0]
        if not name:return
        try:
            data=json.loads(Path(name).read_text("utf-8-sig"))
            g=legacy(data,Path(name).stem) if isinstance(data,list) else data
            ordered(g,False)
            g.update(id=uid(),folder="")
            if not isinstance(g["title"],str):raise ValueError("Thiếu tên sơ đồ.")
            for n in g["nodes"]:
                n["x"]=max(-100000,min(100000,int(n["x"])))
                n["y"]=max(-100000,min(100000,int(n["y"])))
                if n["kind"] in PUBLISH:
                    n["options"]["Live"]=False
                    for key in ("connection_id","compose_post_id","credential","connection_pending","channel","token","access_token","refresh_token","batch","creator","privacy_options","page_access_token","client_secret"):
                        n["options"].pop(key,None)
                n["options"].pop("output_folder",None)
                if n["kind"]=="save":n["value"]=""
                if n["kind"]=="library-save":n["options"].pop("folder",None)
                if not isinstance(n["value"],str) or not isinstance(n["options"],dict):raise ValueError("Thông số không hợp lệ")

            self.edit(g)
        except Exception as e:self.info("Không mở được sơ đồ · "+str(e))

    def export_flow(self):
        path=QFileDialog.getSaveFileName(self,"Xuất sơ đồ","Auto.json","JSON (*.json)")[0]
        if path:
            data=deepcopy(self.g)
            for n in data["nodes"]:
                if n["kind"] in PUBLISH:
                    n["options"]["Live"]=False
                    for key in ("connection_id","compose_post_id","channel","batch","token","refresh_token","access_token","credential","connection_pending","creator","privacy_options","page_access_token","client_secret"):
                        n["options"].pop(key,None)
            store(path,data)

    def add_node(self,k,point=None):
        if self.active:return
        nodes=self.g["nodes"]
        n=node(k,len(nodes))
        if point is None:
            offset=90+len(nodes)*26
            n.update(x=offset,y=offset)
        else:n.update(x=round(point.x()-150),y=round(point.y()-block_height(k)/2))
        nodes.append(n)
        self.hydrate(self.g)
        self.commit()
        if n in self.g["nodes"]:
            b=self.canvas.blocks[n["id"]]
            self.canvas.ensureVisible(b)
            b.setSelected(True)
            self.inspect(n)

    def delete(self):
        n=self.selected
        if not n:return
        if n["kind"] in ("start","schedule") and sum(b["kind"] in ("start","schedule") for b in self.g["nodes"])<=1:return self.info("Giữ một khối kích hoạt.")
        self.g["nodes"].remove(n)
        for b in self.g["nodes"]:
            b["inputs"]={p:x for p,x in b["inputs"].items() if x!=n["id"]}
        self.commit()

    def arrange(self):
        try:nodes=ordered(self.g,False)+[n for n in self.g["nodes"] if n["kind"]=="note"]
        except ValueError:nodes=self.g["nodes"]
        for i,n in enumerate(nodes):n.update(x=80+420*(i%4),y=80+300*(i//4))
        self.commit()
        self.canvas.fit()

    def voice_fields(self,l,k,o,update,field):
        from dubbing_settings import voices,LANG
        from studio_preferences import preference
        from types import SimpleNamespace
        from voice_profiles import profiles
        review=k=="review-ai"
        ek,vk=("Engine","Voice") if review else ("engine","voice")
        source=field(ek,"Nguồn giọng","",["","windows","edge","google","capcut","vieneu","chatterbox","piper","kokoro"])
        source.setPlaceholderText("Theo Thiết lập chung")
        source.setObjectName("autoVoiceSource")
        badge(l,"Ngôn ngữ giọng").setStyleSheet(MUTED)
        lang=choices(l,[])
        lang.setObjectName("autoVoiceLanguage")
        badge(l,"Giọng / hồ sơ clone").setStyleSheet(MUTED)
        voice=choices(l,[])
        voice.setObjectName("autoVoiceProfile")
        voice.setEditable(True)
        voice.setInsertPolicy(QComboBox.NoInsert)
        voice.lineEdit().setPlaceholderText("Theo thiết lập hoặc nhập mã giọng")
        for w in (lang,voice):
            w.setMinimumWidth(0)
            w.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed)
        records=[]
        def load_voices():
            code=lang.currentData() or ""
            voice.blockSignals(True)
            voice.clear()
            voice.addItem("Theo thiết lập",("",""))
            for record in records:
                if code and record["language"].split("-")[0]!=code:continue
                voice.addItem(record.get("label") or record["name"],(record["id"],""))
            if source.currentText() in ("vieneu","chatterbox"):
                for path,name,seconds,_ in profiles():
                    voice.addItem(f"{name} · Clone · {seconds:.1f} giây",((code or "en") if source.currentText()=="chatterbox" else "",path.parent.name))
            value=o.get(vk,""),o.get("clone_id","")
            idx=next((i for i in range(voice.count()) if voice.itemData(i)==value),-1)
            voice.setCurrentIndex(idx)
            if idx<0:voice.setEditText("Hồ sơ không còn trên máy" if value[1] else value[0])
            voice.blockSignals(False)
        def populate(reset=False):
            eng=source.currentText()
            if reset:
                for key in (vk,"clone_id","Language"):o.pop(key,None)
            records.clear()
            if eng not in ("","windows"):
                data={key:preference(key) for key in ("online-records-"+eng,"capcut-catalog-url")}
                records.extend(voices(SimpleNamespace(shell=self.host),eng,"",data))
            lang.blockSignals(True)
            lang.clear()
            lang.addItem("Theo thiết lập","")
            for code in dict.fromkeys(r["language"].split("-")[0] for r in records):
                if code:lang.addItem(LANG.get(code,code),code)
            current=o.get("Language","").split("-")[0]
            if not current and o.get(vk):
                current=next((r["language"].split("-")[0] for r in records if r["id"]==o[vk]),"")
            lang.setCurrentIndex(max(0,lang.findData(current)))
            lang.blockSignals(False)
            load_voices()
            if reset:update(ek,eng)
        def language_changed():
            o.pop("clone_id",None)
            o.pop(vk,None)
            update("Language",lang.currentData())
            load_voices()
        def picked(text):
            i=voice.currentIndex()
            key,profile=voice.itemData(i) if i>=0 and text==voice.itemText(i) else (text.strip(),"")
            if profile:
                o["clone_id"]=profile
                o["Language"]=lang.currentData() or key or "vi"
            else:o.pop("clone_id",None)
            if i>0 and not profile:
                rec=next((r for r in records if r["id"]==key),None)
                if rec:o["Language"]=rec["language"]
            update(vk,key)
        populate()
        source.currentIndexChanged.connect(lambda:populate(True))
        lang.currentIndexChanged.connect(language_changed)
        voice.currentTextChanged.connect(picked)
        voice.activated.connect(lambda:picked(voice.currentText()))
        field("Speed" if review else "speed","Tốc độ giọng (%)",100).setRange(50,200 if k=="tts" else 150)

    def inspect(self,n):
        self.selected=n
        l=self.props
        l.parentWidget().parentWidget().parentWidget().verticalScrollBar().setValue(0)
        clear(l)
        if not n:
            badge(l,"Chọn một khối trên sơ đồ để chỉnh thiết lập.").setWordWrap(True)
            l.addStretch()
            return
        k=n["kind"]
        o=n["options"]
        header=badge(l,NAMES[k],12)
        header.setWordWrap(True)
        header.setStyleSheet("font-weight:600")
        if k=="start":badge(l,"Bắt đầu chạy khi bấm Chạy quy trình.").setWordWrap(True)
        if k=="done":badge(l,"Khối này đánh dấu điểm kết thúc và không sửa dữ liệu.").setWordWrap(True)
        def update(key,value):
            if n not in self.g["nodes"]:return
            if key=="value":n[key]=value
            else:o[key]=value
            self.canvas.blocks[n["id"]].update()
            self.commit(False)
        def field(key,label,default="",items=None):
            caption=badge(l,label)
            caption.setWordWrap(True)
            caption.setStyleSheet(MUTED)
            value=n["value"] if key=="value" else o.get(key,default)
            if items:
                w=choices(l,items)
                w.setCurrentText(value or default)
                w.currentTextChanged.connect(lambda v:update(key,v))
            elif isinstance(default,bool):
                w=QCheckBox(label)
                l.itemAt(l.count()-1).widget().hide()
                l.addWidget(w)
                w.setChecked(value)
                w.toggled.connect(lambda v:update(key,v))
            elif isinstance(default,int):
                w=QSpinBox()
                w.setRange(0,10080)
                w.setValue(value)
                l.addWidget(w)
                w.valueChanged.connect(lambda v:update(key,v))
            else:
                w=QLineEdit(str(value or ""))
                l.addWidget(w)
                w.textEdited.connect(lambda v:update(key,v))
            return w
        if k=="episodes" and (o.get("series") or not n["value"] or n["value"].startswith("https://") or not Path(n["value"].splitlines()[0]).is_file()):
            field("source","Nguồn","Hongguo",["Hongguo","Huolong"])
            field("value","Mã hoặc link bộ phim").setPlaceholderText("Dán mã/link bộ từ nguồn đã chọn")
            field("first","Từ tập",1).setRange(1,10000)
            field("last","Đến tập",10).setRange(1,10000)
            badge(l,"Chất lượng")
            quality=choices(l,["Tốt nhất hiện có","1080p","720p"])
            values=["best","1080","720"]
            if o.get("quality") in values:quality.setCurrentIndex(values.index(o["quality"]))
            quality.currentIndexChanged.connect(lambda i:update("quality",values[i]))
            badge(l,"Mỗi tập là một mục riêng. Nối sang Tải tập đã chọn để tải video.").setWordWrap(True)
        elif k=="download-episodes" and "e" in n["inputs"]:
            badge(l,"Dùng đúng danh sách tập và chất lượng từ khối Chọn bộ và tập.").setWordWrap(True)
        elif k=="library-save":
            folder=field("folder","Thư mục lưu video")
            folder.setPlaceholderText("Để trống để dùng Video đã xuất")
            def pick_target():
                path=QFileDialog.getExistingDirectory(self,"Thư mục lưu video")
                if path:
                    folder.setText(path)
                    update("folder",path)
            self.btn(l,"Chọn thư mục…",pick_target,"open")
            badge(l,"Lưu bản hoàn chỉnh vào Kho → Đã xuất. Mặc định dùng thư mục trong Thiết lập chung → Tải xuống.").setWordWrap(True)
        elif k=="library-last":
            badge(l,"Chỉ lấy đúng video đã ghi nhận từ khối Lưu video vào Kho của mục hiện tại.").setWordWrap(True)
        elif k=="library":
            from picker_catalog import CATEGORIES
            from video_library import pick_media
            badge(l,"Cách lấy nguồn")
            mode=QComboBox()
            mode.addItem("Chọn chính xác từ kho","selected")
            mode.addItem("Lọc kho khi quy trình chạy","filter")
            l.addWidget(mode)
            mode.setCurrentIndex(int(o.get("selection_mode")=="filter"))
            def switch():
                update("selection_mode",mode.currentData())
                self.inspect(n)
            mode.activated.connect(switch)
            if mode.currentData()=="selected":
                paths=n["value"].splitlines()
                info=badge(l,("Đã chọn "+str(len(paths))+" tệp\n"+"\n".join(Path(x).name for x in paths[:5])
                    + (f"\nVà {len(paths)-5} tệp khác…" if len(paths)>5 else "")) if paths else "Chưa chọn tệp nào từ kho.")
                info.setTextFormat(Qt.PlainText)
                info.setWordWrap(True)
                info.setToolTip(n["value"])
                def select_files():
                    chosen=pick_media(self,self.exe.parent,0,auto=True,selected=paths)
                    if chosen is not None:
                        update("value","\n".join(chosen))
                        self.inspect(n)
                def reset():
                    update("value","")
                    self.inspect(n)
                self.btn(l,"Chọn từ kho…",select_files,"library",True)
                self.btn(l,"Bỏ chọn nguồn",reset,"delete").setEnabled(bool(paths))
                badge(l,"Chỉ dùng đúng tệp đã chọn. Nếu thiếu tệp, quy trình sẽ báo lỗi.").setWordWrap(True)
            else:
                from media_picker import series_options
                badge(l,"Loại video")
                cat=QComboBox()
                for key,title in {"":"Theo quy trình cũ · video đã tải",**CATEGORIES}.items():
                    cat.addItem(title,key)
                cat.setCurrentIndex(max(0,cat.findData(o.get("category","all"))))
                l.addWidget(cat)
                cat.currentIndexChanged.connect(lambda:update("category",cat.currentData()))
                badge(l,"Bộ phim")
                series_options(l,o.get("series_key",""),lambda key:update("series_key",key))
                field("query","Từ khóa").setPlaceholderText("Tên video / nền tảng")
                field("limit","Số tệp tối đa mỗi lần chạy",10).setRange(1,10000)
                badge(l,"Lọc lại kho lúc chạy. Muốn cố định từng tệp, chuyển sang Chọn chính xác từ kho.").setWordWrap(True)
        elif k in FILES or k in ("text","note","save","download-urls","download-episodes"):
            text=QPlainTextEdit()
            text.setMaximumHeight(110)
            if k in FILES:
                text.hide()
                summary=badge(l,"")
                summary.setWordWrap(True)
                summary.setStyleSheet(MUTED)
                def summarize():
                    summary.setText(text.toPlainText().strip() or "Chưa chọn nguồn")
                text.textChanged.connect(summarize)
            text.setPlainText(n["value"])
            if k in FILES:summarize()
            text.setPlaceholderText("Mỗi dòng một URL video HTTPS" if k.startswith("download") else "Nhập nội dung hoặc đường dẫn…")
            l.addWidget(text)
            text.textChanged.connect(lambda:update("value",text.toPlainText()))
            def pick(shelf=False):
                if k in ("save","folder"):value=QFileDialog.getExistingDirectory(self,"Chọn thư mục")
                elif shelf:
                    from video_library import pick_media
                    paths=pick_media(self,self.exe.parent,{"audio":1,"srt":3,"video":0}[k],auto=True,selected=n["value"].splitlines())
                    if paths is None:return
                    text.setPlainText("\n".join(paths))
                    return
                else:
                    start=""
                    filt={"srt":"SRT/TXT (*.srt *.txt)","project":"Dự án (*.rncclone)","current-project":"Dự án (*.rncclone)",
                          "audio":"Âm thanh (*.wav *.mp3 *.m4a *.flac *.aac)"}.get(k,"Video (*.mp4 *.mov *.webm *.mkv *.avi *.m4v *.rnv *.ts *.flv *.m2ts *.mpeg *.mpg)")
                    value="\n".join(QFileDialog.getOpenFileNames(self,NAMES[k],start,filt)[0])
                if value:text.setPlainText(value)
            if k.startswith("download-"):
                def load_urls():
                    path=QFileDialog.getOpenFileName(self,"Danh sách liên kết","","TXT (*.txt)")[0]
                    if path:text.setPlainText(Path(path).read_text("utf-8-sig"))
                self.btn(l,"Nhập danh sách TXT",load_urls,"library")
                field("quality","Chất lượng","best",["best","2160","1440","1080","720","540","480","360"])
                if k=="download-episodes":
                    source=field("source","Nguồn khi nhập mã bộ","Tự nhận diện",["Tự nhận diện","Hongguo","Huolong"])
                    selected=field("range","Khoảng tập · ví dụ 1-3,5")
                    low=QSpinBox(prefix="Từ tập ")
                    high=QSpinBox(prefix="Đến tập ")
                    for spin,default in ((low,1),(high,10)):
                        spin.setRange(1,10000)
                        spin.setValue(default)
                        l.addWidget(spin)
                    def use_range():
                        if low.value()>high.value():return self.info("Tập đầu không được lớn hơn tập cuối.")
                        selected.setText(f"{low.value()}-{high.value()}")
                        update("range",selected.text())
                    self.btn(l,"Chọn khoảng",use_range)
                    self.btn(l,"Quét và chọn tập",lambda:choose_episodes(self,text.toPlainText().strip(),source.currentText(),selected),"film")
                    badge(l,"Để trống khoảng tập sẽ tải cả danh sách.").setWordWrap(True)
            if k in FILES or k=="save":
                title="Chọn thư mục" if k in ("save","folder") else "Chọn từ đĩa…" if k=="video" else "Chọn tệp đầu vào"
                self.btn(l,title,pick,"open").setFixedHeight(31)
                if k in ("video","srt","audio"):
                    name={"video":"video","srt":"phụ đề","audio":"âm thanh"}[k]
                    self.btn(l,"Chọn từ Kho "+name+"…",lambda:pick(True),"library").setFixedHeight(31)
                self.btn(l,"Xóa nguồn",text.clear,"delete").setFixedHeight(31)
                badge(l,"Lấy video nằm ngay trong thư mục đã chọn." if k=="folder" else "Có thể chọn nhiều tệp.").setWordWrap(True)
        if k=="condition":
            badge(l,"Kiểm tra")
            rules=QComboBox()
            for rule,label in [("has_subtitles","Đã có phụ đề SRT"),("has_audio","Có âm thanh"),("duration_gte","Thời lượng tối thiểu"),("file_exists","Tệp còn tồn tại"),("video","Có đầu vào video"),("audio","Có tệp âm thanh"),("text","Có văn bản"),("project","Có dự án")]:
                rules.addItem(label,rule)
            rules.setCurrentIndex(max(0,rules.findData(n["value"])))
            l.addWidget(rules)
            rules.currentIndexChanged.connect(lambda _:update("value",rules.currentData()))
            field("seconds","Thời lượng (giây)",60).setRange(1,86400)
            badge(l,"Nối Đúng hoặc Sai vào cổng Điều kiện hoặc Đầu vào của khối tiếp theo.").setWordWrap(True)
        if k=="render":field("format","Định dạng xuất","mp4",["mp4","mov","mkv","webm"])
        if k=="edit":
            field("width","Chiều rộng",1920).setRange(240,7680)
            field("height","Chiều cao",1080).setRange(240,7680)
            field("original_volume","Âm thanh gốc (%)",30).setRange(0,100)
            field("mute_original","Tắt hẳn tiếng video gốc (0%)",False)
        if k=="convert":
            quality=field("quality","Chất lượng","Cân bằng",["Chất lượng cao","Cân bằng","Dung lượng thấp"])
            crf=field("crf","CRF · H.264",{"Chất lượng cao":18,"Dung lượng thấp":28}.get(o.get("quality"),23))
            crf.setRange(0,51)
            quality.currentIndexChanged.connect(lambda i:crf.setValue([18,23,28][i]))
            field("burn_subtitles","Đốt phụ đề SRT vào hình",o.get("burn_subtitles",True))
            field("use_external_audio","Âm thanh ngoài làm track chính",True).setToolTip("Dùng âm thanh ngoài làm track chính")
        custom=True
        if k in ("dub","review-ai","translate"):
            if k=="dub":field("original_volume","Âm thanh gốc (%)",30).setRange(0,100)
            if k=="translate":field("Source","Ngôn ngữ gốc","")
            custom=o.get("custom",bool(set(o)-{"original_volume","Source","output_folder"}))
            toggle=field("custom","Tùy chỉnh cho khối này",custom)
            toggle.toggled.connect(lambda:self.inspect(n))
            badge(l,"Mặc định lấy Thiết lập chung tại lúc bắt đầu chạy. Tùy chỉnh ở đây chỉ áp dụng cho khối này.").setWordWrap(True)
        if custom and k in ("stt","dub","review-ai"):
            field("language","Mã ngôn ngữ nguồn (trống = theo thiết lập)")
            field("model","Whisper","",["","base","small","medium"])
            field("reuse","Dùng SRT cùng tên nếu có",k!="stt")
        if custom and k=="dub":
            field("translate","Dịch lời thoại",True)
            field("local","Dịch cục bộ",False)
        if custom and (k.startswith("translate") or k=="dub"):
            if k!="translate":field("Source","Mã ngôn ngữ gốc","zh" if k=="translate-local" else "")
            field("Target","Ngôn ngữ đích","vi",["vi","en","zh","ja","ko","th","fr","de","es","ru","id"])
        if custom and k in ("tts","dub","review-ai"):
            review=k=="review-ai"
            self.voice_fields(l,k,o,update,field)
            if k=="dub":field("context","Ngữ cảnh, tên nhân vật, cách xưng hô")
            if review:
                from studio_preferences import preference
                default_kind="Review tóm tắt" if preference("review-mode")=="summary" else "Review đầy đủ"
                field("ReviewMode","Kiểu review",default_kind,["Review đầy đủ","Review tóm tắt"])
                field("Writer","Nguồn viết lời","shared-review",["shared-review","local"])
                field("Pace","Nhịp lời dẫn","normal",["brief","normal","detail"])
                field("Density","Mật độ lời dẫn (%)",100).setRange(25,100)
                styles=json.loads((Path(__file__).with_name("review_context_catalog.json") if getattr(sys,"frozen",False) else self.exe.parents[2]/"editor/review_context_catalog.json").read_text("utf8"))
                badge(l,"Phong cách").setStyleSheet(MUTED)
                style=choices(l,[])
                style.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed)
                style.addItem("Theo thiết lập","")
                for entry in styles:style.addItem(entry["name"],entry["id"])
                if o.get("Style") and style.findData(o["Style"])<0:style.addItem(o["Style"],o["Style"])
                style.setCurrentIndex(max(0,style.findData(o.get("Style",""))))
                style.currentIndexChanged.connect(lambda:update("Style",style.currentData()))
                for key,label in [("Context","Ngữ cảnh"),("Character","Nhân vật chính (tùy chọn)"),("Plot","Cốt truyện tham khảo (tùy chọn)"),("Genre","Thể loại")]:field(key,label)
        if k in ("render","convert","download-urls","download-episodes","stt","tts","dub","review-ai","translate","translate-local","translate-srt"):
            badge(l,"Thư mục đầu ra" if k in ("render","convert") else "Thư mục đầu ra (trống: Auto)")
            line=row(l,6)
            folder=QLineEdit(o.get("output_folder",""),placeholderText="Thư mục riêng của lượt chạy Auto")
            folder.setMinimumWidth(0)
            line.addWidget(folder,1)
            folder.textChanged.connect(lambda v:update("output_folder",v.strip()))
            def choose_target():
                path=QFileDialog.getExistingDirectory(self,"Thư mục đầu ra",folder.text())
                if path:folder.setText(path)
            self.btn(line,"…",choose_target,"open").setFixedSize(51,31)
            if k=="render":badge(l,"Kết xuất timeline từ tệp dự án SD Studio.").setWordWrap(True)
        if k in PUBLISH:
            from auto_publication import configure
            configure(self,l,n,field,update)
        if k=="schedule":
            from auto_schedule import configure
            configure(self,l,n,update)
            self.btn(l,"Lưu lịch sơ đồ",lambda:self.enqueue(2),"calendar")
        if n["inputs"] and k not in FILES and k not in ("dub","review-ai","render","done",*PUBLISH):
            badge(l,"Đầu vào",14)
            for port,source in n["inputs"].items():
                def disconnect(p=port):
                    del n["inputs"][p]
                    n.get("branches",{}).pop(p,None)
                    self.commit()
                self.btn(l,"Gỡ · "+NAMES[self.canvas.blocks[source].k],disconnect,"cancel")
        if k not in (*FILES,"dub","review-ai","render","start","done","schedule",*PUBLISH):
            badge(l,"Kéo từ cổng bên phải sang cổng bên trái để nối khối.").setWordWrap(True)
        l.addStretch()
        l.activate()

    def tray(self,i):
        l=self.pane()
        l.setSpacing(5 if i==1 else 6)
        r=row(l)
        if i==2:
            l.setContentsMargins(0,4,0,0)
            l.setSpacing(12)
            head=column(r,gap=2)
            badge(head,"Lịch chạy tự động",15)
            caption=badge(head,"Quản lý các quy trình chạy theo lịch định kỳ. Lịch sẽ tự kích hoạt khi SD Studio đang mở và Auto được bật.")
            caption.setWordWrap(True)
            caption.setStyleSheet(MUTED)
            self.save_plan=self.btn(r,"+ Lưu lịch quy trình hiện tại",lambda:self.enqueue(2),"calendar",True)
            counters=row(l,10)
            self.schedule_stats=[]
            for name in ("Tổng lịch đã lưu","Đang bật","Lần chạy gần nhất"):
                panel=card(counters)
                counters.setStretch(counters.count()-1,1)
                panel.setContentsMargins(14,10,14,10)
                panel.setSpacing(2)
                self.schedule_stats.append(badge(panel,"",18))
                badge(panel,name).setStyleSheet(MUTED+";font-size:11px")
            controls=card(counters)
            controls.setContentsMargins(14,10,14,10)
            self.schedule=QCheckBox("Lịch tự động",checked=self.db["schedule"])
            self.schedule.toggled.connect(lambda value:self.option("schedule",value))
            controls.addWidget(self.schedule)
            self.switch_btn=self.btn(controls,"Bật / tắt lịch đã chọn",lambda:self.action(2,"switch"),"calendar")
            self.switch_btn.hide()
            b=self.btn(controls,"Bật Auto",self.toggle)
            b.hide()
        else:
            badge(r,"Hàng đợi" if i==1 else "Lịch sử chạy Auto",15)
            r.addStretch()
            b=self.btn(r,"Bật Auto",self.toggle,"play",True)
            b.setMinimumWidth(100)
            l.addSpacing(1 if i==1 else 2)
            r=row(l,6)
            badge(r,"Quy trình đang chờ" if i==1 else "Các lượt đã chạy",15)
            r.addStretch()
            if i==1:
                self.btn(r,"Thêm sơ đồ vào hàng đợi",lambda:self.enqueue(1),"add")
            else:
                self.resume_btn=self.btn(r,"Tiếp tục lượt đã chọn",self.resume,"refresh")
                self.folder_btn=self.btn(r,"Thư mục lượt",self.open_run,"open")
                self.delete_run=self.btn(r,"Xóa lượt đã chọn",self.delete_runs,"delete")
                self.clear_runs=self.btn(r,"Xóa toàn bộ lịch sử",lambda:self.delete_runs(True),"delete")
                for button in (self.delete_run,self.clear_runs):button.setStyleSheet(DANGER)
        pane=card(l)
        pane.parentWidget().setObjectName("autoTray")
        pane.setContentsMargins(9,9,9,9)
        pane.setSpacing(6)
        l.setStretch(l.count()-1,1)
        t=table(pane,["Quy trình","Loại","Trạng thái"] if i<3 else ["Thời gian","Quy trình","Trạng thái","Tệp/tập","Credit đã trả"])
        self.tables[i]=(b,t)
        if i==2:
            pane.setContentsMargins(0,2,0,2)
            pane.parentWidget().setStyleSheet("QFrame#autoTray,QFrame#autoTray QTableWidget{background:transparent;border:none}")
            empty=card(pane)
            self.plan_placeholder=empty.parentWidget()
            self.plan_placeholder.setStyleSheet(EMPTY)
            empty.setContentsMargins(32,40,32,40)
            empty.setSpacing(10)
            calendar=badge(empty,"")
            calendar.setPixmap(glyph(self.host,"calendar").pixmap(36,36))
            calendar.setAlignment(Qt.AlignCenter)
            self.empty_plans=badge(empty,"Chưa có lịch chạy tự động nào",15)
            self.empty_plans.setAlignment(Qt.AlignCenter)
            self.empty_tip=badge(empty,"Mở một quy trình có khối Lịch chạy trên sơ đồ, sau đó bấm «+ Lưu lịch quy trình hiện tại» để hẹn giờ tự chạy.")
            self.empty_tip.setAlignment(Qt.AlignCenter)
            self.empty_tip.setWordWrap(True)
            self.empty_tip.setStyleSheet(MUTED)
            self.empty_tip.setMinimumHeight(36)
            buttons=row(empty)
            buttons.addStretch()
            self.first_plan=self.btn(buttons,"+ Lưu lịch quy trình hiện tại",lambda:self.enqueue(2),primary=True)
            buttons.addStretch()
            self.plan_pad=QWidget()
            pane.addWidget(self.plan_pad,1)
        if i<3:
            # One horizontal strip, including on small screens. If necessary scroll it as one unit.
            strip=QScrollArea(objectName="queueOptions",widgetResizable=True)
            strip.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            strip.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
            body=QWidget()
            opts=box(body,True,gap=6)
            for label,action,ic in (("Mở sơ đồ đã chọn","load","open"),("Bỏ mục đã chọn","remove","delete")):
                self.btn(opts,label,lambda action=action:self.action(i,action),ic).setFixedHeight(32)
            for key,label in [("skip","Bỏ qua phần đã xử lý"),("keep","Tiếp tục các tập khác khi lỗi")]:
                w=QCheckBox(label,checked=self.db[key])
                opts.addWidget(w)
                w.toggled.connect(lambda v,key=key:self.option(key,v))
                w.setObjectName(key)
            badge(opts,"Thử lại")
            count=QSpinBox(objectName="retry")
            count.setRange(0,5)
            count.setValue(self.db["retry"])
            count.valueChanged.connect(lambda v:self.option("retry",v))
            opts.addWidget(count)
            for idx in range(opts.count()):opts.setStretch(idx,1)
            strip.setWidget(body)
            # Reserve four pixels for horizontal scrolling without resizing during a layout pass.
            strip.setFixedHeight(40)
            pane.addWidget(strip)
            if i==2:
                t.currentCellChanged.connect(self.selection_changed)
                strip.hide()
            note="Bật Auto để xử lý hàng đợi. Mỗi lượt giữ nguyên sơ đồ đã xếp hàng." if i==1 else "Lịch chỉ chạy khi SD Studio đang mở và Auto được bật."
        else:
            r=row(pane,6)
            self.btn(r,"Làm mới",self.refresh,"refresh").setFixedHeight(32)
            self.btn(r,"Mở thư mục lượt chạy",self.open_runs_root,"open").setFixedHeight(32)
            r.addStretch()
            t.currentCellChanged.connect(self.selection_changed)
            t.cellDoubleClicked.connect(self.show_steps)
            note="Bạn có thể xóa từng lượt hoặc xóa toàn bộ lịch sử khi Auto không chạy (video đã lưu trong Kho vẫn được giữ nguyên)."
        if i!=2:badge(l,note).setStyleSheet(MUTED)

    def selection_changed(self,*_):
        self.switch_btn.setEnabled(bool(self.chosen(2)) and not self.active)
        h=self.chosen(3)
        self.folder_btn.setEnabled(bool(h and h.get("output")))
        self.resume_btn.setEnabled(bool(h) and not (self.active or self.enabled))
        self.delete_run.setEnabled(bool(h) and not (self.active or self.enabled))
        self.clear_runs.setEnabled(bool(self.db["history"]) and not (self.active or self.enabled))

    def show_steps(self,*_):
        h=self.chosen(3)
        if not h:return
        dlg=QDialog(self,windowTitle="Chi tiết lượt chạy · "+h["graph"]["title"])
        dlg.resize(min(940,self.width()-32),min(530,self.height()-32))
        l=box(dlg,pad=12)
        steps=table(l,["Khối","Tệp/tập","Trạng thái","Chi tiết"])
        records=list(h["events"].values())
        fill(steps,[(e["step"],e["file"],e["status"],e.get("message") or "\n".join(e.get("outputs",[]))) for e in records])
        def open_file(i,j):
            if records[i].get("outputs"):local(Path(records[i]["outputs"][0]).parent)
        steps.cellDoubleClicked.connect(open_file)
        self.btn(l,"Đóng",dlg.accept)
        dlg.exec()
        dlg.deleteLater()

    def option(self,key,v):
        if self.db[key]==v:return
        self.db[key]=v
        for w in self.findChildren(QSpinBox if key=="retry" else QCheckBox,key):
            if key=="retry":w.setValue(v)
            else:w.setChecked(v)
        self.save_db()

    def refresh(self):
        db=self.db
        for label,count,unit in zip(self.counts,[len(db["flows"]),sum(p["enabled"] for p in db["plans"]),len(db["connections"])],["quy trình","lịch bật","kết nối"]):
            label.setText(f"{count} {unit}")
        last=next((h["date"] for h in db["history"] if h.get("automatic")),"Chưa có")
        for w,v in zip(self.schedule_stats,(len(db["plans"]),sum(p["enabled"] for p in db["plans"]),last)):w.setText(str(v))
        for w in (self.plan_placeholder,self.plan_pad):w.setVisible(not db["plans"])
        for w in (self.save_plan,self.first_plan):w.setEnabled(not (self.active or self.enabled))
        self.tables[2][1].setVisible(bool(db["plans"]))
        if self.stack.currentIndex()==0:self.list_flows()
        self.sync_mode()
        fill(self.tables[1][1],[(p["graph"]["title"],"Hàng đợi","Đang chờ" if self.enabled else "Chờ bật Auto") for p in db["queue"]])
        self.schedule_cards()
        fill(self.tables[3][1],[(h["date"],h["graph"]["title"],h["status"],len(h["files"]),"—") for h in db["history"]])
        self.selection_changed()

    def schedule_cards(self):
        t=self.tables[2][1]
        t.horizontalHeader().hide()
        t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        t.clearSpans()
        plans=self.db["plans"]
        fill(t,[(p["graph"]["title"],) for p in plans])
        for i,plan in enumerate(plans):
            t.setSpan(i,0,1,3)
            t.setRowHeight(i,94)
            widget=QFrame(objectName="card")
            r=box(widget,True,pad=14,gap=12)
            badge(r,"").setPixmap(glyph(self.host,"calendar").pixmap(24,24))
            left=box(gap=3)
            r.addLayout(left,1)
            heading=row(left)
            title=badge(heading,plan["graph"]["title"],14)
            heading.setStretch(0,1)
            title.setToolTip(title.text())
            steps=[NAMES.get(n["kind"],n["kind"]) for n in plan["graph"]["nodes"] if n["kind"] not in ("note","start","schedule")]
            meta=badge(left,"  →  ".join(steps[:5]) or "Chưa có bước xử lý")
            meta.setToolTip(meta.text())
            for label in (title,meta):label.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
            meta.setStyleSheet(MUTED)
            active=plan["enabled"]
            next_run=plan.get("next","")
            try:next_run=datetime.fromisoformat(next_run).strftime("%H:%M · %d/%m/%Y")
            except (ValueError,TypeError):pass
            trigger=next((n["options"] for n in plan["graph"]["nodes"] if n["kind"]=="schedule"),plan.get("options",{}))
            mode=trigger.get("Mode","daily")
            if mode=="dates":freq=f'{len(trigger.get("runs",[]))} mốc ngày/giờ'
            elif mode=="interval":
                unit={"seconds":"giây","minutes":"phút","hours":"giờ","days":"ngày"}.get(trigger.get("unit","days"),"ngày")
                freq=f'Mỗi {trigger.get("Minutes",1)} {unit}'
            elif mode=="once":freq="Một lần"
            else:
                minutes=int(trigger.get("MinuteOfDay",540))
                days=", ".join(name for d,name in enumerate(("T2","T3","T4","T5","T6","T7","CN")) if trigger.get("Days",127)&(1<<((d+1)%7)))
                freq=(days if mode=="weekly" else "Hằng ngày")+f" · {minutes//60:02}:{minutes%60:02}"
            line=badge(left,"Lịch tiếp theo: "+((next_run or "Chưa có") if active else "Đã tắt")+"  ·  "+freq)
            line.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
            line.setStyleSheet(MUTED)
            badge(heading,"● Đang bật" if active else "○ Đã tắt").setStyleSheet("color:#5fdbb7" if active else MUTED)
            for name,action,icon in (("Tắt lịch" if active else "Bật lịch","switch",""),("Mở sơ đồ","load","automation"),("Xóa","remove","")):
                button=self.btn(r,name,lambda i=i,a=action:self.plan_action(i,a),icon)
                button.setEnabled(not (self.active or self.enabled))
                if action=="remove":button.setStyleSheet(DANGER)
            t.setCellWidget(i,0,widget)

    def plan_action(self,i,action):
        if self.active or i>=len(self.db["plans"]):return
        if action=="remove" and not ask(self,"Xóa lịch","Xóa lịch đã chọn? Quy trình vẫn được giữ lại."):return
        self.tables[2][1].selectRow(i)
        self.action(2,action)

    def chosen(self,i):
        index=self.tables[i][1].currentRow()
        data=self.db[["","queue","plans","history"][i]]
        return data[index] if 0<=index<len(data) else None

    def open_runs_root(self):
        root=self.root/"Runs"
        try:root.mkdir(parents=True,exist_ok=True)
        except OSError as exc:return self.info(exc)
        local(str(root))

    def open_run(self):
        h=self.chosen(3)
        if h:local(h["output"])

    def resume(self):
        h=self.chosen(3)
        if not h or self.active or self.enabled:return
        if not h.get("output") or not (Path(h["output"])/"run.json").is_file():
            return self.info("Không tìm thấy dữ liệu để tiếp tục lượt này.")
        self.edit(h["graph"])
        self.pending_resume=deepcopy(h)
        self.info("Đã nạp lượt cần tiếp tục. Bấm Bật Auto để chạy.")

    def action(self,i,action):
        p=self.chosen(i)
        if not p:return
        if action=="load":return self.edit(p["graph"])
        if action=="switch":
            p["enabled"]=not p["enabled"]
            if p["enabled"] and p.get("blocks"):
                self.plan_next(p,datetime.now())
            elif p["enabled"]:
                options=p["options"]
                when=next_time(options)
                if options.get("Mode")=="interval" and when<=datetime.now():
                    when=datetime.now()+timedelta(seconds=1)
                if not when or when<=datetime.now():
                    p["enabled"]=False
                    return self.info("Lịch đã hết hạn. Hãy tạo lịch mới.")
                p["next"]=when.isoformat(" ",timespec="seconds")
        if action=="remove":self.db["queue" if i==1 else "plans"].remove(p)
        self.save_db()
        self.refresh()

    def hydrate(self,g):
        for n in g["nodes"]:
            if n["kind"]=="current-project" and not n["value"]:
                n["value"]=getattr(self.host,"project_path",None) or ""

    def check(self,g=None):
        from shutil import disk_usage
        try:
            graph=g or self.g
            nodes=ordered(resolve(executable_graph(graph),self.db))
            target=Path(graph.get("folder") or self.root/"Runs").absolute()
            while not target.exists() and target!=target.parent:target=target.parent
            free=disk_usage(target).free
            if free<512*1024**2:raise ValueError("Ổ chứa đầu ra còn dưới 512 MB. Giải phóng dung lượng trước khi chạy.")
            if len(nodes)<2:raise ValueError("Thêm khối xử lý vào sơ đồ.")
            warning=" · Ổ đầu ra còn dưới 5 GB, kiểm tra dung lượng nếu xử lý nhiều tập." if free<5*1024**3 else ""
            self.info(f"Sơ đồ hợp lệ · {len(nodes)} khối"+warning)
            return True
        except Exception as e:self.info(str(e))
        return False

    def enqueue(self,i):
        g=self.g
        if self.stack.currentIndex()!=4 and not (i==2 and self.g):
            flows=self.db["flows"]
            if not flows:return self.info("Tạo và lưu quy trình trước.")
            names=[str(j+1)+" · "+f["title"] for j,f in enumerate(flows)]
            name,ok=QInputDialog.getItem(self,"Chọn sơ đồ","Quy trình",names,0,False)
            if not ok:return
            g=flows[names.index(name)]
        if not self.check(g):return
        if self.live(g):return self.info("Chạy thủ công để xác nhận đăng thật.")
        task=dict(graph=deepcopy(g),output="")
        if i==1:
            starts=[n["id"] for n in g["nodes"] if n["kind"]=="start"]
            try:task["graph"]=executable_graph(g,starts or None)
            except ValueError as exc:return self.info(exc)
            self.db["queue"].append(task)
        else:
            now=datetime.now()
            triggers=[n for n in task["graph"]["nodes"] if n["kind"]=="schedule"]
            if not triggers:return self.info("Thêm khối Lịch chạy, nối vào nguồn và đặt thời gian trước khi lưu lịch.")
            old=next((p for p in self.db["plans"] if p.get("blocks") and p["graph"]["id"]==g["id"]),None)
            try:
                for n in triggers:
                    executable_graph(task["graph"],[n["id"]])
                    if n["options"].get("Mode")=="dates" and not n["options"].get("runs"):
                        raise ValueError("Thêm ít nhất một mốc ngày/giờ.")
                task.update(enabled=old.get("enabled",True) if old else True,blocks=True)
                self.plan_next(task,now)
            except (ValueError,OverflowError) as e:return self.info(e)
            if old is not None:self.db["plans"][self.db["plans"].index(old)]=task
            else:self.db["plans"].append(task)
        self.save_db()
        self.show_tab(i)

    def plan_next(self,plan,now):
        times=[plan_time(n["options"],now) for n in plan["graph"]["nodes"]
               if n["kind"]=="schedule" and n["options"].get("enabled",True)]
        earliest=min((v for v in times if v),default=None)
        plan["next"]=earliest.isoformat(" ",timespec="seconds") if earliest else ""
        return earliest

    def queue_due(self,now):
        groups={}
        for plan in self.db["plans"]:
            if not plan["enabled"] or not plan.get("blocks"):continue
            groups.setdefault(schedule_key(plan["graph"]),[]).append(plan)
        # The current graph and a saved copy can point to the same timer.
        if self.g and any(n["kind"]=="schedule" for n in self.g["nodes"]):
            if not any(p.get("blocks") and not p["enabled"] and p["graph"]["id"]==self.g["id"] for p in self.db["plans"]):
                groups.setdefault(schedule_key(self.g),[]).append(dict(graph=self.g))
        changed=False
        for key,plans in groups.items():
            g=plans[0]["graph"]
            if self.live(g):continue
            try:
                due=[n["id"] for n in g["nodes"] if n["kind"]=="schedule" and n["options"].get("enabled",True)
                     and (when:=plan_time(n["options"],now)) and when<=now]
                if not due:continue
                branch=executable_graph(g,due)
                ordered(branch)
            except (ValueError,OverflowError,KeyError) as exc:
                self.info(exc)
                continue
            if not any(task.get("timed")==key and task.get("triggers")==due for task in self.db["queue"]):
                self.db["queue"].append(dict(graph=branch,output="",timed=key,triggers=due))
            for plan in plans:
                for n in plan["graph"]["nodes"]:
                    if n["id"] in due:mark_schedule(n["options"],now)
                self.plan_next(plan,now)
            for flow in [self.g,*self.db["flows"]]:
                if flow and schedule_key(flow)==key:
                    for n in flow["nodes"]:
                        if n["id"] in due:mark_schedule(n["options"],now)
            changed=True
        if changed:
            self.save_db()
            self.refresh()

    def sync_mode(self):
        self.manage_connections.setEnabled(not (self.enabled or self.active))
        self.compose.setEnabled(not (self.enabled or self.active))
        watching=self.enabled and not self.active
        self.guard.set_running(bool(self.enabled or self.active))
        self.stop.setText("Tắt Auto" if watching else "Dừng")
        self.stop.setVisible(bool(self.enabled or self.active))
        self.progress_btn.setVisible(bool(self.active))
        self.manage_connections.setVisible(not self.active or self.width()>=1100)
        for b,_ in self.tables.values():b.setText("Tắt Auto" if self.enabled else "Bật Auto")

    def watch(self):
        self.enabled=True
        self.wait_origin=self.stack.currentIndex()
        self.sync_mode()
        self.eyebrow.setText("●  CHẾ ĐỘ TỰ ĐỘNG HÓA ĐANG BẬT")
        self.active_title.setText("Auto đã bật · Chờ lượt chạy")
        self.current_item.setText("Đang chờ lịch chạy hoặc hàng đợi.")
        self.current_count.clear()
        self.elapsed.clear()
        self.live_canvas.status.clear()
        self.live_canvas.load(deepcopy(self.g["nodes"]) if self.g else [])
        self.monitor.start(self.g or {"nodes":[]})
        self.monitor.status.setText("Chờ lượt chạy")
        self.show_tab(5)
        QTimer.singleShot(0,self.live_canvas,self.live_canvas.fit)

    def release_mode(self):
        self.enabled=False
        self.sync_mode()
        self.eyebrow.setText("TIẾN ĐỘ TOÀN BỘ QUY TRÌNH")
        if self.stack.currentIndex()==5:
            self.show_tab(getattr(self,"wait_origin",0))
        else:self.refresh()

    def toggle(self):
        if self.enabled:return self.cancel()
        if self.active:return self.info("Chờ tác vụ hiện tại hoàn tất trước khi khởi động Auto.")
        self.watch()
        self.tick()

    def tick(self):
        if not self.enabled or QApplication.activeModalWidget():return
        if self.db["schedule"]:self.queue_due(datetime.now())
        if self.active or not self.enabled:return
        if self.db["queue"]:
            task=self.db["queue"].pop(0)
            previous=next((h["output"] for h in self.db["history"] if schedule_key(h["graph"])==schedule_key(task["graph"])), "")
            if not self.start(task["graph"],previous if self.db["skip"] else "",automatic=True):
                self.db["queue"].insert(0,task)
                self.release_mode()
            return
        if not self.db["schedule"]:return
        now=datetime.now()
        for plan in self.db["plans"]:
            if plan.get("blocks") or not plan["enabled"] or plan["next"]>now.isoformat(" ",timespec="seconds"):continue
            if not plan["output"]:plan["output"]=self.folder(plan["graph"])
            if plan["options"]["Mode"]=="once":plan["enabled"]=False
            else:
                if plan["options"]["Mode"]=="interval":plan["options"]["last_run_at"]=now.isoformat(timespec="seconds")
                following=next_time(plan["options"],now)
                if following:plan["next"]=following.isoformat(" ",timespec="seconds")
                else:plan["enabled"]=False
            if not self.start(plan["graph"],plan["output"],automatic=True):plan["enabled"]=False
            self.save_db()
            self.refresh()
            return

    def folder(self,g):
        return str(Path(g["folder"] or self.root/"Runs")/(datetime.now().strftime("%Y%m%d-%H%M%S-")+uid()[:6]))

    def live(self,g):
        return [n for n in g["nodes"] if n["kind"] in PUBLISH and n["options"].get("Live")]

    def run_saved(self,g):
        starts=[n["id"] for n in g["nodes"] if n["kind"]=="start"]
        if not starts:
            self.edit(g)
            return self.run_current()
        try:branch=executable_graph(g,starts)
        except ValueError as exc:return self.info(exc)
        self.start(branch)

    def run_current(self,partial=False):
        if partial and not self.selected:return self.info("Chọn khối trước khi chạy.")
        if self.pending_resume and not partial:
            record=self.pending_resume
            if self.g!=record["graph"]:
                self.pending_resume=None
                return self.info("Cấu hình đã đổi. Bấm Bật Auto lần nữa để tạo lượt mới.")
            if self.start(self.g,record["output"],resume=True):self.pending_resume=None
            return
        starts=[n["id"] for n in self.g["nodes"] if n["kind"]=="start"]
        if not starts and not partial:
            if not self.check():return
            self.watch()
            self.tick()
            return
        try:g=executable_graph(self.g,None if partial else starts,self.selected["id"] if partial else None)
        except ValueError as e:return self.info(e)
        if partial or self.active or self.enabled:return self.start(g)
        # Arm the queue only after validation and any manual publishing confirmation.
        origin=self.stack.currentIndex()
        if self.start(g) and self.active:
            self.wait_origin=origin
            self.enabled=True
            self.sync_mode()

    def start(self,g,output="",automatic=False,resume=False):
        if self.active:return self.info("Đang có một lượt chạy.")
        from worker_runtime import worker_python
        try:interpreter=worker_python(self.exe.parents[2])
        except OSError as e:
            self.info(e)
            return False
        if resume:
            try:
                # Keep the saved payload and never silently resume on a reassigned account.
                for n in g["nodes"]:
                    opts=n["options"]
                    if n["kind"] in PUBLISH and opts.get("Live") and opts.get("connection_id"):
                        account=next((c for c in self.db["connections"] if c["kind"]==n["kind"] and c["id"]==opts["connection_id"]),None)
                        if not account or any(account.get(k)!=opts.get(k) for k in ("channel","credential","Target") if k in account):
                            raise ValueError("Kết nối của lượt chạy đã thay đổi. Hãy kiểm tra lại trước khi tạo lượt mới.")
            except ValueError as exc:
                self.info(exc)
                return False
        else:
            try:g=resolve(executable_graph(g),self.db)
            except ValueError as e:
                self.info(e)
                return False
        if not self.check(g):return False
        live=self.live(g)
        if live and (automatic or len(live)>1):return self.info("Chỉ xác nhận một khối đăng thật mỗi lần.")
        token=""
        if live:
            n=live[0]
            opts=n["options"]
            if opts.get("connection_pending"):
                return self.info("Mã truy cập mới chưa được lưu. Hãy kết nối hoặc bỏ thay đổi trước khi đăng.")
            if n["kind"]=="tiktok" and not opts.get("Privacy","SELF_ONLY"):
                return self.info("Chọn quyền xem được tài khoản TikTok cho phép.")
            channel=opts.get("channel") if n["kind"]=="youtube" else None
            if channel and channel not in self.db["channels"]:return self.info("Chọn lại kênh YouTube.")
            batch=n["kind"]!="tiktok" and opts.get("batch",False)
            target=self.db["channels"].get(channel) or opts.get("creator") or opts.get("Target","")
            text=NAMES[n["kind"]]+" · "+target+" · "+opts.get("Privacy",{"youtube":"private","tiktok":"SELF_ONLY","facebook":"DRAFT"}.get(n["kind"],""))
            text+="\n"+(opts.get("Title") or "{filename}")
            if opts.get("thumbnail_path"):text+="\nẢnh bìa · "+Path(opts["thumbnail_path"]).name
            if opts.get("cover_time_seconds") is not None:text+=f'\nKhung bìa · {opts["cover_time_seconds"]} giây'
            text+="\nĐăng tất cả video của lượt này?" if batch else "\nĐăng một video của lượt này?"
            if QMessageBox.question(self,"Xuất bản",text,QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:return False
            if not channel and not (n["kind"] in ("facebook","tiktok") and opts.get("credential")):
                token,ok=QInputDialog.getText(self,"Xác nhận","Access token cho lượt này",QLineEdit.Password)
                if not ok or not token:return False
        output=output or self.folder(g)
        try:
            Path(output).mkdir(parents=True,exist_ok=True)
            self.flag=Path(output)/".paused"
            self.flag.unlink(missing_ok=True)
        except OSError as e:
            self.info(e)
            return False
        self.auto_open=not automatic and not resume and any(n["kind"]=="open-edit" for n in g["nodes"])
        self.active=dict(graph=deepcopy(g),automatic=automatic,date=datetime.now().strftime("%d/%m/%Y %H:%M:%S"),status="Đang chạy",events={},files=[],output=output)
        self.db["history"].insert(0,self.active)
        if not self.save_db():
            self.db["history"].pop(0)
            self.active=None
            return False
        if not self.isVisible() and hasattr(self.host,"navigate"):
            self.host.navigate("Auto")
        self.guard.set_running(True)
        self.error=""
        self.success=self.stopping=False
        self.begin_activity(g)
        self.tables[3][1].selectRow(0)
        self.stop.show()
        self.pause.show()
        self.pause.setText("Tạm dừng")
        self.pause.setIcon(glyph(self.host,"pause"))
        self.run_modal.begin(self.active)
        self.canvas.status.clear()
        self.outputs.clear()
        env=QProcessEnvironment.systemEnvironment()
        env.remove("PYTHONHOME")
        env.remove("PYTHONPATH")
        env.remove("SD_AUTO_APPROVED")
        root=self.exe.parents[2]
        self.process.setWorkingDirectory(str(root))
        env.insert("SD_AUTO_SPACE_PIPE","1")
        self.process.setProcessEnvironment(env)
        self.process.start(interpreter,["-X","utf8","-B",str(root/"editor/auto_worker.py")])
        job=dict(graph=g,output=output,retry=self.db["retry"],keep=self.db["keep"],skip=resume or self.db["skip"])
        if live:job.update(approved=n["id"],token=token,batch=batch)
        self.process.write(json.dumps(job).encode()+b"\n")
        self.info("Đang chạy · "+g["title"])
        return True

    def process_error(self,error):
        if error==QProcess.FailedToStart:
            self.error=self.process.errorString()
            self.finished(1)

    def toggle_pause(self):
        if not self.active:return
        if self.flag.exists():
            self.flag.unlink()
            self.pause.setText("Tạm dừng")
            self.pause.setIcon(glyph(self.host,"pause"))
            self.monitor.status.setText("Đang chạy")
        else:
            self.flag.touch()
            self.pause.setText("Tiếp tục")
            self.pause.setIcon(glyph(self.host,"play"))
            self.monitor.status.setText("Đang chờ tạm dừng")
            self.info("Sẽ tạm dừng sau bước hiện tại.")

    def cancel(self):
        if not self.active:
            self.release_mode()
            return self.info("Đã tắt Auto.")
        self.enabled=False
        self.stopping=True
        self.run_modal.sync()
        if self.process.processId():
            QProcess.execute("taskkill.exe",["/T","/F","/PID",str(self.process.processId())])
        self.process.kill()

    def shutdown(self):
        self.enabled=False
        if hasattr(self,"timer"):self.timer.stop()
        if getattr(self,"active",None):
            self.cancel()
            self.process.waitForFinished(3000)
        if hasattr(self,"guard"):self.guard.set_running(False)
        if hasattr(self,"log_timer"):self.log_timer.stop()
        self.lock.unlock()

    def read(self):
        p=self.process
        if not self.active:return
        while p.canReadLine():
            line=bytes(p.readLine())
            if not line.startswith(b"@AUTO "):continue
            event=json.loads(line[6:])
            if "space_request" in event:
                from system_limits import prompt_space
                pid=p.processId()
                error=OSError(28,"Disk full",event.get("failed_path") or None)
                retry=prompt_space(self,event["space_request"],checkpoint=event.get("checkpoint"),error=error)
                if pid and p.processId()==pid and not self.stopping:
                    if not retry:
                        self.stopping=True
                        self.enabled=False
                    p.write(b"resume\n" if retry else b"stop\n")
                continue
            self.monitor.receive(event)
            if "error" in event:
                self.error=event["error"]
                self.monitor.log.appendPlainText(self.error)
            if event.get("done"):self.success=True
            if "key" in event:
                self.active["events"][event["key"]]=event
                self.canvas.status[event["key"].split(":")[0]]=event["status"]
                self.canvas.viewport().update()
                self.live_canvas.status.update(self.canvas.status)
                self.live_canvas.viewport().update()
                self.current_item.setText(event["step"]+" · "+event["file"][:68])
                states=[e["status"] for e in self.active["events"].values()]
                done=sum(x in ("Hoàn tất","Đã xử lý") for x in states)
                self.current_count.setText(f"Đã hoàn tất {done} bước · Có lỗi {states.count('Lỗi')}")
                self.run_label.setText(event["step"]+" · "+event["status"])
                for path in event.get("outputs",[]):
                    if path not in self.active["files"]:
                        self.active["files"].append(path)
                        self.outputs.addItem(path)
                        self.outputs.setCurrentText(path)
                if self.stack.currentIndex()==3:self.refresh()
                if not self.log_timer.isActive():self.log_timer.start()
            self.run_modal.receive(event)

    def finished(self,code,*args):
        self.read()
        if not self.active:return
        message=bytes(self.process.readAllStandardError()).decode("utf8","replace")[-400:]
        result="Đã dừng" if self.stopping else "Hoàn tất" if code==0 and self.success else "Lỗi"
        project=next((p for p in reversed(self.active["files"]) if p.endswith(".rncclone")),None)
        self.clock.stop()
        self.eyebrow.setText("TIẾN ĐỘ TOÀN BỘ QUY TRÌNH")
        self.monitor.finish(result)
        self.run_modal.finish(result)
        self.active_title.setText(result+" · "+self.active["graph"]["title"][:80])
        if result=="Hoàn tất" and self.auto_open and project:
            self.host.projects.file_command("open",project)
        self.active["status"]=result
        self.active["message"]=self.error or message
        self.info(result+" · "+(self.active["message"] if result=="Lỗi" else self.active["output"]))
        if result=="Lỗi" and not self.db["keep"] and self.db["queue"]:
            self.info("Lượt chạy có lỗi · Hàng đợi còn "+str(len(self.db["queue"]))+" mục. Xem Lịch sử để kiểm tra.")
        self.log_timer.stop()
        self.active=None
        self.run_label.clear()
        self.pause.hide()
        self.save_db()
        if self.enabled and (self.db["queue"] or (self.db["schedule"] and any(p.get("enabled") for p in self.db["plans"]))):
            self.eyebrow.setText("●  CHẾ ĐỘ TỰ ĐỘNG HÓA ĐANG BẬT")
            self.current_item.setText("Auto vẫn bật để chờ lịch và hàng đợi. Bấm Tắt Auto để mở khóa chỉnh sửa.")
        self.refresh()
        if self.stopping or (self.enabled and not self.db["queue"] and not (
                self.db["schedule"] and any(p.get("enabled") for p in self.db["plans"]))):
            self.release_mode()
        self.run_modal.sync()
