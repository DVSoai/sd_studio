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
    QStackedWidget,QMessageBox,QFileDialog,QInputDialog,QSplitter,QLabel,QPushButton)
from subtitle_page import box,row,card,badge,button,STYLE
import sys
if not getattr(sys,"frozen",False):
    for parent in Path(__file__).resolve().parents:
        if (parent/"editor/auto_graph.py").is_file():
            sys.path.insert(0,str(parent/"editor"))
            break
from auto_graph import GROUPS,IO,FILES,PUBLISH,NAMES,RECIPES,CATEGORIES,uid,node,graph,ordered,legacy,next_time
from auto_canvas import Canvas
from auto_dialogs import connect_channel, choose_episodes, helper

ICONS={"video":"film","library":"library","srt":"captions","stt":"captions","tts":"voice",
       "dub":"mic","start":"play","schedule":"calendar","done":"check","review-ai":"film",
       "audio":"audio","text":"text","folder":"library","translate":"translate","translate-local":"translate"}
ICONS.update({"episodes":"download-action","download-episodes":"download","download-urls":"download",
              "current-project":"film","project":"film","library-save":"library","library-last":"library",
              "open-edit":"video-edit","edit":"film","render":"export","save":"save","schedule":"calendar",
              "convert":"video-edit","translate-srt":"translate","youtube":"account","done":"check"})
NAV=["Quy trình","Hàng đợi","Lịch chạy","Lịch sử"]
MUTED="color:#98abc6"
THEME=STYLE+"""
QFrame#autoRoot,QDialog {background:#0e121b}
QPushButton#autoTab {background:transparent;border:1px solid transparent}
QPushButton#autoTab:checked,QPushButton#autoTab:hover {background:#21274b;border-color:#565dae;font-weight:600}
QPushButton#palette {text-align:left;padding:0 7px}
QLineEdit {min-height:26px}
QScrollArea {background:transparent;border:none}
QScrollArea > QWidget > QWidget {background:transparent}
QMenu {background:#172035;border:1px solid #364761;padding:6px}
QMenu::item {padding:7px 16px}
QMenu::item:selected {background:#374575}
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
    t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
    t.verticalHeader().hide()
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.setSelectionMode(QAbstractItemView.SingleSelection)
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    layout.addWidget(t,1)
    return t

def fill(t,rows):
    old=t.currentRow()
    t.setRowCount(len(rows))
    for i,values in enumerate(rows):
        for j,text in enumerate(values):
            cell=QTableWidgetItem(str(text))
            cell.setToolTip(str(text))
            t.setItem(i,j,cell)
    if old>=0:t.selectRow(min(old,len(rows)-1))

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
        self.db=dict(channels={},flows=[],queue=[],plans=[],history=[],retry=1,skip=True,keep=True)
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
        self.db.setdefault("schedule",any(p.get("enabled") for p in self.db["plans"]))
        for h in self.db["history"]:
            if h["status"]=="Đang chạy":h["status"]="Đã gián đoạn"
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
        for i,name in enumerate(NAV):
            b=self.btn(r,name,lambda i=i:self.show_tab(i))
            b.setCheckable(True)
            b.setObjectName("autoTab")
            self.tabs.append(b)
        r.addStretch()
        self.run_label=badge(r,"")
        self.pause=self.btn(r,"Tạm dừng",self.toggle_pause)
        self.stop=self.btn(r,"Dừng",self.cancel)
        self.pause.hide()
        self.stop.hide()
        self.btn(r,"?",self.help).setToolTip("Hướng dẫn xuất bản Auto")
        self.stack=QStackedWidget()
        outer.addWidget(self.stack,1)
        self.home()
        for i in range(1,4):self.tray(i)
        self.editor()
        self.activity()
        from auto_monitor import RunGuard
        self.guard=RunGuard(self)
        self.status=badge(outer,"")
        self.status.setStyleSheet(MUTED)
        self.status.hide()
        self.timer=QTimer(self,interval=1000)
        self.timer.timeout.connect(self.tick)
        self.timer.start()
        self.show_tab(0)

    def btn(self,l,text,fn,icon="",primary=False):
        b=button(l,text,fn,primary)
        b.setFixedHeight(35)
        if icon:b.setIcon(self.host.icon(icon,"#acbfff"))
        return b

    def pane(self):
        w=QWidget()
        self.stack.addWidget(w)
        return box(w)

    def save_db(self):
        try:store(self.path,self.db)
        except OSError as e:
            self.enabled=False
            self.info("Không lưu được dữ liệu · "+str(e))
            return False
        return True

    def info(self,text):
        self.status.setText(str(text).replace("\n"," ")[:160])
        self.status.setToolTip(str(text))
        self.status.setVisible(bool(text))

    def help(self):
        QMessageBox.information(self,"Hướng dẫn xuất bản Auto",
            "Chọn mẫu, cấu hình các khối và kiểm tra sơ đồ. Kéo từ cổng phải sang cổng trái để nối, bấm phải để gỡ dây.\n\n"
            "Mặc định chỉ chạy thử. Muốn đăng thật, chọn Đăng thật và xác nhận khi chạy thủ công. Hàng đợi và lịch không tự đăng. Chỉ đăng theo lô khi bạn bật tùy chọn này và xác nhận."
            "\n\nGiữ SD Studio mở và bật Auto để chạy lịch. Tạm dừng có hiệu lực sau bước hiện tại.")

    def activity(self):
        from auto_monitor import Monitor
        l=self.pane()
        banner=card(l)
        self.eyebrow=badge(banner,"",11)
        self.eyebrow.setStyleSheet("color:#71dec9;font-weight:bold")
        self.active_title=badge(banner,"Auto đã sẵn sàng",16)
        mid=row(l)
        self.live_canvas=Canvas(lambda k:self.host.icon(ICONS.get(k,"automation"),"#a2bff7"))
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

    def update_clock(self):
        import time
        seconds=int(time.monotonic()-self.started_at)
        self.elapsed.setText(f"Thời gian đã chạy  ·  {seconds//60:02}:{seconds%60:02}")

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
        QTimer.singleShot(0,self.live_canvas.fit)

    def show_tab(self,i):
        for j,b in enumerate(self.tabs):b.setChecked(j==i or (j==0 and i==4))
        if self.active and i in (0,4):
            return self.show_tab(5)
        self.stack.setCurrentIndex(i)
        self.refresh()

    def home(self):
        l=self.pane()
        r=row(l)
        badge(r,"Quy trình của bạn",15)
        r.addStretch()
        self.btn(r,"Mở từ tệp",self.import_flow,"library")
        self.btn(r,"Tạo từ mẫu",self.templates,"automation")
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
        self.find.textChanged.connect(self.list_flows)
        self.sort.currentIndexChanged.connect(self.list_flows)
        right=card(panels)
        right.parentWidget().setFixedWidth(360)
        right.setContentsMargins(18,16,18,16)
        right.setSpacing(12)
        badge(right,"Bắt đầu từ mẫu",15)
        badge(right,"Nạp mẫu chỉ tạo sơ đồ, chưa chạy tác vụ.").setStyleSheet(MUTED)
        for group,icon in zip(CATEGORIES,["mic","film","captions","voice","film","download","automation"]):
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
            r=card(self.recent,True)
            lines=box(None,gap=7)
            r.addLayout(lines,1)
            badge(lines,f["title"],14).setWordWrap(True)
            detail="  /  ".join(NAMES[n["kind"]] for n in f["nodes"] if n["kind"] not in ("start","done","schedule"))
            subtitle=badge(lines,detail[:90]+("…" if len(detail)>90 else ""))
            subtitle.setStyleSheet(MUTED)
            subtitle.setWordWrap(True)
            subtitle.setToolTip(detail)
            actions=box(None,gap=4)
            r.addLayout(actions)
            buttons=row(actions)
            pin=self.btn(buttons,"",lambda f=f:self.pin_flow(f),"pin")
            pin.setCheckable(True)
            pin.setChecked(f.get("pinned",False))
            pin.setToolTip("Bỏ ghim" if pin.isChecked() else "Ghim quy trình")
            self.btn(buttons,"",lambda f=f:self.remove(f),"delete").setToolTip("Xóa quy trình")
            self.btn(buttons,"Mở sơ đồ",lambda f=f:self.edit(f),"automation")
            self.btn(buttons,"Chạy",lambda f=f:self.start(deepcopy(f)),"play",True)
            badge(actions,f.get("date","")).setAlignment(Qt.AlignRight)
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
            for i,title,recipe in RECIPES:
                if groups.currentIndex() and groups.currentIndex()!=i+1:continue
                if field.text().casefold() not in title.casefold():continue
                c=card(body)
                c.setContentsMargins(18,15,18,15)
                c.setSpacing(12)
                badge(c,CATEGORIES[i]).setStyleSheet(MUTED)
                badge(c,title,16)
                desc=badge(c," → ".join(NAMES[k] for k in recipe.split()))
                desc.setWordWrap(True)
                desc.setStyleSheet(MUTED)
                r=row(c)
                r.addStretch()
                self.btn(r,"Dùng mẫu",lambda t=title,v=recipe:(dlg.accept(),self.edit(graph(t,v))),"sidebar/outline/auto")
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
        r=row(l,5)
        self.btn(r,"Quy trình",lambda:self.show_tab(0),"back")
        self.title=badge(r,"",15)
        self.title.setMinimumWidth(80)
        r.addStretch()
        self.btn(r,"Đổi tên",self.rename,"rename")
        self.btn(r,"Kho mẫu",self.templates,"automation")
        self.btn(r,"Lưu",self.save_flow,"save")
        self.btn(r,"Kiểm tra",self.check,"check")
        self.btn(r,"Bật Auto",self.run_current,"play",True)
        m=self.btn(r,"Thao tác",lambda:None,"settings")
        menu=QMenu(m)
        for title,callback in [("Thêm sơ đồ vào hàng đợi",lambda:self.enqueue(1)),("Lưu lịch sơ đồ",lambda:self.enqueue(2)),
                               ("Thư mục đầu ra",self.destination),("Xuất sơ đồ ra tệp",self.export_flow),
                               ("Nhân bản",self.duplicate),("Chạy tới khối đã chọn",lambda:self.run_current(True)),
                               ("Xem tiến độ",lambda:self.show_tab(3))]:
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
        split.setSizes([200,1150,300])
        left,mid,right=sections
        badge(left,"Khối chức năng")
        q=search(left,"Tìm khối chức năng…")
        palette=scroll(left)
        def populate():
            clear(palette)
            for group,keys in GROUPS.items():
                kinds=[k for k in keys.split() if q.text().casefold() in NAMES[k].casefold()]
                if kinds:badge(palette,group).setStyleSheet("font-size:10px;font-weight:bold;color:#a8bad1")
                for k in kinds:
                    b=self.btn(palette,NAMES[k],lambda k=k:self.add_node(k),ICONS.get(k,"automation"))
                    b.setFixedHeight(31)
                    b.setObjectName("palette")
            palette.addStretch()
        populate()
        q.textChanged.connect(populate)
        self.canvas=Canvas(lambda k:self.host.icon(ICONS.get(k,"automation"),"#a2bff7"))
        r=row(mid,4)
        label=badge(r,"Sơ đồ quy trình")
        r.addStretch()
        pct=badge(r,"100%")
        self.canvas.zoomed.connect(pct.setText)
        self.canvas.changed.connect(self.commit)
        self.canvas.selected.connect(self.inspect)
        self.canvas.message.connect(self.info)
        for name,fn,ic in [("Vừa khung",self.canvas.fit,"editor-fit"),("Phóng to",lambda:self.canvas.zoom(1.2),"zoom-in"),
                ("Thu nhỏ",lambda:self.canvas.zoom(.84),"zoom-out"),("Cấu hình node",lambda:right.parentWidget().setVisible(not right.parentWidget().isVisible()),"settings"),
                ("Hoàn tác",lambda:self.undo(-1),"undo"),("Làm lại",lambda:self.undo(1),"redo"),("Xóa khối",self.delete,"delete"),("Sắp xếp",self.arrange,"settings")]:
            b=self.btn(r,name if r.count()>6 and self.width()>1470 else "",fn,ic)
            if not b.text():b.setFixedWidth(40)
            b.setToolTip(name)
            b.setFixedHeight(32)
        mid.addWidget(self.canvas,1)
        badge(right,"Thông số khối")
        self.props=scroll(right)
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

    def open_result(self,folder):
        name=self.outputs.currentText()
        if name:local(Path(name).parent if folder else name)

    def open_edit(self):
        path=self.outputs.currentText()
        if path.endswith(".rncclone"):self.host.projects.file_command("open",path)
        else:self.info("Chọn dự án .rncclone. Dùng khối Tạo dự án Edit để tạo dự án từ video.")

    def edit(self,g):
        self.g=deepcopy(g)
        self.hydrate(self.g)
        self.snapshots=[deepcopy(self.g)]
        self.index=0
        self.outputs.clear()
        self.info("")
        self.show_tab(4)
        self.canvas.status.clear()
        self.redraw()
        QTimer.singleShot(0,self.canvas.fit)

    def redraw(self):
        self.title.setText(self.g["title"][:50])
        self.title.setToolTip(self.g["title"])
        self.canvas.load(self.g["nodes"])
        self.inspect(None)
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
                    for key in ("credential","channel","token","access_token","refresh_token","batch"):
                        n["options"].pop(key,None)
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
                    for key in ("channel","batch","token","refresh_token","access_token","credential"):
                        n["options"].pop(key,None)
            store(path,data)

    def add_node(self,k):
        nodes=self.g["nodes"]
        if k in ("start","schedule"):
            n=next(b for b in nodes if b["kind"] in ("start","schedule"))
            n["kind"]=k
        else:
            n=node(k,len(nodes))
            prev=self.selected or next((a for a in reversed(nodes) if a["kind"] not in ("note","done")),None)
            if prev and k!="note":
                p=next((p for p in IO[k][0] if p in IO[prev["kind"]][1]),"f")
                n["inputs"][p]=prev["id"]
            nodes.append(n)
            self.hydrate(self.g)
        self.commit()
        if n in self.g["nodes"]:
            b=self.canvas.blocks[n["id"]]
            self.canvas.centerOn(b)
            b.setSelected(True)
            self.inspect(n)

    def delete(self):
        n=self.selected
        if not n:return
        if n["kind"] in ("start","schedule"):return self.info("Giữ một khối kích hoạt.")
        self.g["nodes"].remove(n)
        for b in self.g["nodes"]:
            b["inputs"]={p:x for p,x in b["inputs"].items() if x!=n["id"]}
        self.commit()

    def arrange(self):
        for i,n in enumerate(self.g["nodes"]):n.update(x=30+420*(i%4),y=30+300*(i//4))
        self.commit()
        self.canvas.fit()

    def inspect(self,n):
        self.selected=n
        l=self.props
        clear(l)
        if not n:
            badge(l,"Chọn một khối trên sơ đồ để chỉnh thiết lập.").setWordWrap(True)
            l.addStretch()
            return
        k=n["kind"]
        o=n["options"]
        badge(l,NAMES[k],16)
        def update(key,value):
            if n not in self.g["nodes"]:return
            if key=="value":n[key]=value
            else:o[key]=value
            self.canvas.blocks[n["id"]].update()
            self.commit(False)
        def field(key,label,default="",items=None):
            badge(l,label).setStyleSheet(MUTED)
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
            text.setMaximumHeight(135)
            text.setPlainText(n["value"])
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
                    r=row(l)
                    low=QSpinBox(prefix="Từ tập ")
                    high=QSpinBox(prefix="Đến tập ")
                    for spin,default in ((low,1),(high,10)):
                        spin.setRange(1,10000)
                        spin.setValue(default)
                        r.addWidget(spin)
                    def use_range():
                        if low.value()>high.value():return self.info("Tập đầu không được lớn hơn tập cuối.")
                        selected.setText(f"{low.value()}-{high.value()}")
                        update("range",selected.text())
                    self.btn(l,"Chọn khoảng",use_range)
                    self.btn(l,"Quét và chọn tập",lambda:choose_episodes(self,text.toPlainText().strip(),source.currentText(),selected),"film")
                    badge(l,"Để trống khoảng tập sẽ tải cả danh sách.").setWordWrap(True)
            if k in FILES or k=="save":
                title="Chọn thư mục" if k in ("save","folder") else "Chọn từ đĩa…" if k=="video" else "Chọn tệp đầu vào"
                self.btn(l,title,pick,"open")
                if k in ("video","srt","audio"):
                    name={"video":"video","srt":"phụ đề","audio":"âm thanh"}[k]
                    self.btn(l,"Chọn từ Kho "+name+"…",lambda:pick(True),"library")
                self.btn(l,"Xóa nguồn",text.clear,"delete")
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
        if k=="edit":
            field("width","Chiều rộng",1920).setRange(240,7680)
            field("height","Chiều cao",1080).setRange(240,7680)
            field("original_volume","Âm thanh gốc (%)",30).setRange(0,100)
        if k=="convert":field("crf","CRF · H.264",20).setRange(0,51)
        if k in ("stt","dub","review-ai"):
            field("language","Mã ngôn ngữ nguồn (trống = theo thiết lập)")
            field("model","Whisper","",["","base","small","medium"])
            field("reuse","Dùng SRT cùng tên nếu có",k!="stt")
        if k=="dub":
            field("original_volume","Âm lượng gốc (%)",30).setRange(0,100)
            field("translate","Dịch lời thoại",True)
            field("local","Dịch cục bộ",False)
        if k.startswith("translate") or k=="dub":
            field("Source","Mã ngôn ngữ gốc","zh" if k=="translate-local" else "")
            field("Target","Ngôn ngữ đích","vi",["vi","en","zh","ja","ko","th","fr","de","es","ru","id"])
        if k in ("tts","dub","review-ai"):
            review=k=="review-ai"
            field("Engine" if review else "engine","Nguồn giọng · để trống dùng thiết lập","",["","windows","edge","google","capcut","vieneu","chatterbox","piper","kokoro"])
            field("Voice" if review else "voice","Mã giọng")
            field("Speed" if review else "speed","Tốc độ (%)",100).setRange(50,200)
            if review:
                from studio_preferences import preference
                default_kind="Review tóm tắt" if preference("review-mode")=="summary" else "Review đầy đủ"
                field("ReviewMode","Kiểu review",default_kind,["Review đầy đủ","Review tóm tắt"])
                field("Writer","Nguồn viết lời","shared-review",["shared-review","local"])
                field("Pace","Nhịp lời dẫn","normal",["brief","normal","detail"])
                for key,label in [("Context","Ngữ cảnh"),("Character","Nhân vật"),("Plot","Cốt truyện"),("Genre","Thể loại"),("Style","Phong cách")]:field(key,label)
        if k=="youtube":
            badge(l,"Kênh YouTube")
            channels=self.db["channels"]
            combo=QComboBox()
            combo.addItem("Nhập token khi chạy","")
            for key,name in channels.items():combo.addItem(name,key)
            combo.setCurrentIndex(max(0,combo.findData(o.get("channel",""))))
            combo.currentIndexChanged.connect(lambda _:update("channel",combo.currentData()))
            l.addWidget(combo)
            def connect():
                account=connect_channel(self)
                if account:
                    channels[account["id"]]=account["name"]
                    update("channel",account["id"])
                    self.save_db()
                    self.inspect(n)
            def remove():
                channel=combo.currentData()
                if not channel:return
                if QMessageBox.question(self,"Gỡ kênh","Gỡ kết nối "+combo.currentText()+" khỏi SD Studio?")!=QMessageBox.Yes:return
                if helper(self,dict(action="remove",id=channel)).get("removed"):
                    channels.pop(channel,None)
                    update("channel","")
                    self.save_db()
                    self.inspect(n)
            self.btn(l,"Kết nối YouTube",connect,"add")
            remove_btn=self.btn(l,"Gỡ kết nối",remove,"delete")
            remove_btn.setEnabled(bool(combo.currentData()))
            combo.currentIndexChanged.connect(lambda _:remove_btn.setEnabled(bool(combo.currentData())))
            field("Category","Mã danh mục","22")
            field("Tags","Thẻ, ngăn cách bằng dấu phẩy")
            field("PublishAt","Hẹn đăng · YYYY-MM-DD HH:MM")
        if k in PUBLISH:
            field("Title","Tiêu đề","{filename}")
            field("Description","Mô tả")
            if k in ("facebook","publish-api"):field("Target","Page ID" if k=="facebook" else "URL dịch vụ HTTPS")
            if k=="publish-api":field("Field","Trường tệp","file")
            else:
                items=dict(youtube=["private","unlisted","public"],facebook=["DRAFT","PUBLISHED"],tiktok=["SELF_ONLY","PUBLIC_TO_EVERYONE","MUTUAL_FOLLOW_FRIENDS","FOLLOWER_OF_CREATOR"])[k]
                field("Privacy","Quyền xem",items[0],items)
            if k!="tiktok":field("batch","Cho phép đăng nhiều video trong lượt",False)
            field("Live","Đăng thật · cần xác nhận từng lượt",False)
        if k=="schedule":self.btn(l,"Thiết lập lịch",lambda:self.enqueue(2),"calendar")
        if n["inputs"]:
            badge(l,"Đầu vào",14)
            for port,source in n["inputs"].items():
                def disconnect(p=port):
                    del n["inputs"][p]
                    n.get("branches",{}).pop(p,None)
                    self.commit()
                self.btn(l,"Gỡ · "+NAMES[self.canvas.blocks[source].k],disconnect,"cancel")
        badge(l,"Kéo từ cổng bên phải sang cổng bên trái để nối khối.").setWordWrap(True)
        l.addStretch()

    def tray(self,i):
        l=self.pane()
        r=row(l)
        badge(r,["","Hàng đợi","Lịch chạy","Lịch sử và thanh toán"][i],16)
        r.addStretch()
        b=self.btn(r,"Bật Auto",self.toggle,"play",True)
        self.tables[i]=(b,None)
        pane=card(l)
        r=row(pane)
        badge(r,["","Quy trình đang chờ","Lịch đã lưu","Các lượt đã chạy"][i],15)
        r.addStretch()
        if i<3:self.btn(r,"Thêm sơ đồ vào hàng đợi" if i==1 else "Lưu lịch sơ đồ",lambda:self.enqueue(i),"add")
        else:
            self.btn(r,"Tiếp tục lượt đã chọn",self.resume,"play")
            self.btn(r,"Thư mục lượt",lambda:self.open_run(),"library")
        if i==2:
            controls=row(pane)
            self.schedule=QCheckBox("Lịch tự động",checked=self.db["schedule"])
            self.schedule.toggled.connect(lambda value:self.option("schedule",value))
            controls.addWidget(self.schedule)
            badge(controls,"Lịch chạy khi SD Studio đang mở và Auto được bật.").setStyleSheet(MUTED)
            controls.addStretch()
            self.btn(controls,"Bật / tắt lịch đã chọn",lambda:self.action(2,"switch"),"calendar")
        t=table(pane,["Quy trình","Loại","Trạng thái"] if i<3 else ["Thời gian","Quy trình","Trạng thái","Tệp/tập","Credit đã trả"])
        self.tables[i]=(b,t)
        r=row(pane)
        if i<3:
            self.btn(r,"Mở sơ đồ đã chọn",lambda:self.action(i,"load"),"library")
            self.btn(r,"Bỏ mục đã chọn",lambda:self.action(i,"remove"),"delete")
            r.addStretch()
            opts=row(l)
            for key,label in [("skip","Bỏ qua phần đã xử lý"),("keep","Tiếp tục các tập khác khi lỗi")]:
                w=QCheckBox(label,checked=self.db[key])
                opts.addWidget(w)
                w.toggled.connect(lambda v,key=key:self.option(key,v))
                w.setObjectName(key)
            badge(opts,"Thử lại")
            count=QSpinBox(objectName="retry")
            count.setRange(0,10)
            count.setValue(self.db["retry"])
            count.valueChanged.connect(lambda v:self.option("retry",v))
            opts.addWidget(count)
            opts.addStretch()
            badge(l,"Bật Auto để xử lý hàng đợi. Mỗi lượt giữ nguyên sơ đồ đã xếp hàng." if i==1 else "Lịch chỉ chạy khi SD Studio đang mở và Auto được bật.").setStyleSheet(MUTED)
        else:
            self.btn(r,"Làm mới",self.refresh,"refresh")
            self.btn(r,"Mở thư mục lượt chạy",lambda:self.open_run(),"library")
            t.currentCellChanged.connect(self.details)
            self.steps=table(l,["Khối","Tệp/tập","Trạng thái","Chi tiết"])
            self.steps.cellDoubleClicked.connect(self.open_step)
            badge(l,"Kết quả đã hoàn tất và biên nhận được giữ theo lượt chạy. Chọn lượt để tiếp tục.").setStyleSheet(MUTED)

    def option(self,key,v):
        if self.db[key]==v:return
        self.db[key]=v
        for w in self.findChildren(QSpinBox if key=="retry" else QCheckBox,key):
            if key=="retry":w.setValue(v)
            else:w.setChecked(v)
        self.save_db()

    def refresh(self):
        db=self.db
        for label,count,unit in zip(self.counts,[len(db["flows"]),len(db["queue"]),sum(p["enabled"] for p in db["plans"])],["quy trình","chờ xử lý","lịch bật"]):
            label.setText(f"{count} {unit}")
        if self.stack.currentIndex()==0:self.list_flows()
        for b,t in self.tables.values():b.setText("Tắt Auto" if self.enabled else "Bật Auto")
        fill(self.tables[1][1],[(p["graph"]["title"],"Thủ công","Chờ xử lý") for p in db["queue"]])
        fill(self.tables[2][1],[(p["graph"]["title"],p["options"]["Mode"],p["next"] if p["enabled"] else "Đã tắt") for p in db["plans"]])
        fill(self.tables[3][1],[(h["date"],h["graph"]["title"],h["status"],len(h["files"]),"—") for h in db["history"]])
        self.details()

    def chosen(self,i):
        index=self.tables[i][1].currentRow()
        data=self.db[["","queue","plans","history"][i]]
        return data[index] if 0<=index<len(data) else None

    def details(self,*args):
        h=self.chosen(3)
        if hasattr(self,"steps"):
            fill(self.steps,[(e["step"],e["file"],e["status"],e.get("message") or "\n".join(e.get("outputs",[]))) for e in h["events"].values()] if h else [])

    def open_step(self,i,j):
        row=list(self.chosen(3)["events"].values())[i]
        if row.get("outputs"):local(Path(row["outputs"][0]).parent)

    def open_run(self):
        h=self.chosen(3)
        if h:local(h["output"])

    def resume(self):
        h=self.chosen(3)
        if h and not self.active:self.start(h["graph"],h["output"],resume=True)

    def action(self,i,action):
        p=self.chosen(i)
        if not p:return
        if action=="load":return self.edit(p["graph"])
        if action=="switch":
            p["enabled"]=not p["enabled"]
            if p["enabled"]:
                options=p["options"]
                when=next_time(options)
                if options["Mode"]=="interval" and when<=datetime.now():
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
        try:
            nodes=ordered(g or self.g)
            if len(nodes)<2:raise ValueError("Thêm khối xử lý vào sơ đồ.")
            self.info(f"Sơ đồ hợp lệ · {len(nodes)} khối")
            return True
        except Exception as e:self.info(str(e))
        return False

    def enqueue(self,i):
        g=self.g
        if self.stack.currentIndex()!=4:
            flows=self.db["flows"]
            if not flows:return self.info("Tạo và lưu quy trình trước.")
            names=[str(j+1)+" · "+f["title"] for j,f in enumerate(flows)]
            name,ok=QInputDialog.getItem(self,"Chọn sơ đồ","Quy trình",names,0,False)
            if not ok:return
            g=flows[names.index(name)]
        if not self.check(g):return
        if self.live(g):return self.info("Chạy thủ công để xác nhận đăng thật.")
        task=dict(graph=deepcopy(g),output="")
        if i==1:self.db["queue"].append(task)
        else:
            from PySide6.QtWidgets import QDateTimeEdit
            from PySide6.QtCore import QDateTime
            dlg=QDialog(self,windowTitle="Lưu lịch sơ đồ")
            lay=box(dlg,pad=20)
            badge(lay,"Lịch chạy · "+g["title"],16)
            mode=choices(lay,["Hằng ngày","Hằng tuần","Lặp lại","Một lần","Nhiều mốc thời gian"])
            dt=QDateTimeEdit(QDateTime.currentDateTime().addSecs(3600))
            dt.setDisplayFormat("dd/MM/yyyy HH:mm")
            dt.setCalendarPopup(True)
            lay.addWidget(dt)
            interval=QSpinBox()
            interval.setRange(1,10080)
            interval.setValue(60)
            lay.addWidget(interval)
            unit=choices(lay,["Giây","Phút","Giờ","Ngày"])
            unit.setCurrentIndex(1)
            dates=QPlainTextEdit(placeholderText="Mỗi dòng một mốc, ví dụ 2027-01-01 09:00")
            lay.addWidget(dates)
            r=row(lay)
            days=[]
            for j in range(7):
                w=QCheckBox("CN" if not j else f"T{j+1}",checked=0<j<6)
                days.append(w)
                r.addWidget(w)
            def sync(v):
                dt.setVisible(v!=4)
                unit.setVisible(v==2)
                dates.setVisible(v==4)
                interval.setVisible(v==2)
                for w in days:w.setVisible(v==1)
            mode.currentIndexChanged.connect(sync)
            sync(0)
            enabled=QCheckBox("Lịch tự động",checked=True)
            lay.addWidget(enabled)
            self.btn(lay,"Lưu lịch sơ đồ",dlg.accept,"save",True)
            if not dlg.exec():return
            o=dict(Mode=["daily","weekly","interval","once","dates"][mode.currentIndex()],Minutes=interval.value(),
                   unit=["seconds","minutes","hours","days"][unit.currentIndex()],
                   runs=[line.strip() for line in dates.toPlainText().splitlines() if line.strip()],
                   At=dt.dateTime().toString("yyyy-MM-dd HH:mm"),MinuteOfDay=dt.time().hour()*60+dt.time().minute(),
                   Days=sum(1<<j for j,w in enumerate(days) if w.isChecked()))
            try:
                if o['Mode']=='interval':o['start_at']=o['At']
                when=next_time(o)
                if not when or when<=datetime.now():raise ValueError("Chọn thời gian trong tương lai.")
            except ValueError as e:return self.info(str(e))
            task.update(options=o,next=when.isoformat(" ",timespec="seconds"),enabled=enabled.isChecked())
            self.db["plans"].append(task)
            if task["enabled"]:self.schedule.setChecked(True)
        self.save_db()
        self.show_tab(i)

    def toggle(self):
        self.enabled=not self.enabled
        self.refresh()
        self.tick()

    def tick(self):
        if not self.enabled or self.active or QApplication.activeModalWidget():return
        if self.db["queue"]:
            task=self.db["queue"].pop(0)
            previous=next((h["output"] for h in self.db["history"] if h["graph"]==task["graph"]), "")
            if not self.start(task["graph"],previous if self.db["skip"] else "",automatic=True):
                self.db["queue"].insert(0,task)
                self.enabled=False
                self.refresh()
            return
        if not self.db["schedule"]:return
        now=datetime.now()
        for plan in self.db["plans"]:
            if not plan["enabled"] or plan["next"]>now.isoformat(" ",timespec="seconds"):continue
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

    def run_current(self,partial=False):
        g=deepcopy(self.g)
        if partial:
            if not self.selected:return self.info("Chọn khối trước khi chạy.")
            if self.selected["kind"]=="note":return self.info("Ghi chú không phải khối chạy.")
            ids={self.selected["id"]}
            for n in reversed(ordered(g,False)):
                if n["id"] in ids:ids.update(n["inputs"].values())
            g["nodes"]=[n for n in g["nodes"] if n["id"] in ids]
        self.start(g)

    def start(self,g,output="",automatic=False,resume=False):
        if self.active:return self.info("Đang có một lượt chạy.")
        from worker_runtime import worker_python
        try:interpreter=worker_python(self.exe.parents[2])
        except OSError as e:
            self.info(e)
            return False
        if not self.check(g):return False
        live=self.live(g)
        if live and (automatic or len(live)>1):return self.info("Chỉ xác nhận một khối đăng thật mỗi lần.")
        token=""
        if live:
            n=live[0]
            opts=n["options"]
            channel=opts.get("channel") if n["kind"]=="youtube" else None
            if channel and channel not in self.db["channels"]:return self.info("Chọn lại kênh YouTube.")
            batch=n["kind"]!="tiktok" and opts.get("batch",False)
            target=self.db["channels"].get(channel) or opts.get("Target","")
            text=NAMES[n["kind"]]+" · "+target+" · "+opts.get("Privacy","")
            text+="\nĐăng tất cả video của lượt này?" if batch else "\nĐăng một video của lượt này?"
            if QMessageBox.question(self,"Xuất bản",text,QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:return False
            if not channel:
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
        self.active=dict(graph=deepcopy(g),date=datetime.now().strftime("%d/%m/%Y %H:%M:%S"),status="Đang chạy",events={},files=[],output=output)
        self.db["history"].insert(0,self.active)
        if not self.save_db():
            self.db["history"].pop(0)
            self.active=None
            return False
        if not self.isVisible() and hasattr(self.host,"navigate"):
            self.host.navigate("Auto")
        self.guard.set_running(True)
        self.begin_activity(g)
        self.tables[3][1].selectRow(0)
        self.error=""
        self.success=self.stopping=False
        self.stop.show()
        self.pause.show()
        self.pause.setText("Tạm dừng")
        self.canvas.status.clear()
        self.outputs.clear()
        env=QProcessEnvironment.systemEnvironment()
        env.remove("PYTHONHOME")
        env.remove("PYTHONPATH")
        env.remove("SD_AUTO_APPROVED")
        root=self.exe.parents[2]
        self.process.setWorkingDirectory(str(root))
        self.process.setProcessEnvironment(env)
        self.process.start(interpreter,["-X","utf8","-B",str(root/"editor/auto_worker.py")])
        job=dict(graph=g,output=output,retry=self.db["retry"],keep=self.db["keep"],skip=resume or self.db["skip"])
        if live:job.update(approved=n["id"],token=token,batch=batch)
        self.process.write(json.dumps(job).encode())
        self.process.closeWriteChannel()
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
            self.monitor.status.setText("Đang chạy")
        else:
            self.flag.touch()
            self.pause.setText("Tiếp tục")
            self.monitor.status.setText("Đang chờ tạm dừng")
            self.info("Sẽ tạm dừng sau bước hiện tại.")

    def cancel(self):
        self.enabled=False
        self.stopping=True
        if self.process.processId():
            QProcess.execute("taskkill.exe",["/T","/F","/PID",str(self.process.processId())])
        self.process.kill()

    def shutdown(self):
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
                if self.stack.currentIndex()==3:self.details()
                if not self.log_timer.isActive():self.log_timer.start()

    def finished(self,code,*args):
        self.read()
        if not self.active:return
        message=bytes(self.process.readAllStandardError()).decode("utf8","replace")[-400:]
        result="Đã dừng" if self.stopping else "Hoàn tất" if code==0 and self.success else "Lỗi"
        project=next((p for p in reversed(self.active["files"]) if p.endswith(".rncclone")),None)
        self.guard.set_running(False)
        self.clock.stop()
        self.eyebrow.setText("TIẾN ĐỘ TOÀN BỘ QUY TRÌNH")
        self.monitor.finish(result)
        self.active_title.setText(result+" · "+self.active["graph"]["title"][:80])
        if result=="Hoàn tất" and self.auto_open and project:
            self.host.projects.file_command("open",project)
        self.active["status"]=result
        self.active["message"]=self.error or message
        self.info(result+" · "+(self.active["message"] if result=="Lỗi" else self.active["output"]))
        if result=="Lỗi" and not self.db["keep"]:self.enabled=False
        self.log_timer.stop()
        self.active=None
        self.run_label.clear()
        self.pause.hide()
        self.stop.hide()
        self.save_db()
        self.refresh()
