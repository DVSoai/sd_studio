"""Inventory first. Only explicitly selected, unchanged local files can be removed."""
from dataclasses import dataclass
from pathlib import Path
import time
import re
from threading import Event

from PySide6.QtCore import Qt, QThread, Signal, QSignalBlocker
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QGridLayout, QTableWidget,
    QTableWidgetItem, QHeaderView, QFrame, QProgressBar, QMessageBox, QAbstractItemView)

from studio_theme import SKIN, button, label
from video_worker import state_folder, JOBS, DIRECT, BUSY, lease
from video_library import job_rows, prune, scan, home, pref
from editor_speech import speech_files


@dataclass(frozen=True)
class Entry:
    path: Path
    size: int
    stamp: int
    identity: tuple


@dataclass
class Group:
    title: str
    kind: str
    files: list
    note: str
    folder: Path = None
    pattern: str = ""

    @property
    def size(self):
        return sum(entry.size for entry in self.files)


def snapshot(path):
    if not path.is_absolute() or ".." in path.parts or path.drive.startswith("\\\\"):
        return None
    try:
        if any(p.is_symlink() or p.is_junction() for p in (path,*path.parents)):
            return None
        st=path.lstat()
        if path.is_file() and st.st_nlink==1 and not getattr(st,"st_file_attributes",0)&1024:
            return Entry(path,st.st_size,st.st_mtime_ns,(st.st_dev,st.st_ino,st.st_ctime_ns))
    except OSError:
        pass
    return None


def display(size):
    for unit in ("B","KB","MB","GB","TB"):
        if size<1024 or unit=="TB":
            return (f"{size} B" if unit=="B" else f"{size:.1f} {unit}").replace(".",",")
        size/=1024


def groups(root):
    return [
        ("Tệp tải dở quá 24 giờ",root/"Cache",r"[a-f0-9]{32}\.partial"),
        ("Video xem trước",root.parent/"Preview",r"[a-f0-9]{32}\.mp4"),
        ("Âm thanh xem trước",root/"Cache/native-audio",r"[a-f0-9]{64}\.mkv"),
        ("Nghe thử hiệu ứng",root.parent/"Preview/audio-live-preview",r"live-\d+\.mp3"),
        ("Ảnh thu nhỏ danh mục",root/"Cache/thumbnails",r"v2-[a-f0-9]{64}\.img"),
        ("Bộ nhớ đệm danh mục tải video",root/"catalog-v1",r"(?:[a-f0-9]{64}|hongguo-comic-reversal)\.json"),
        ("Ảnh thu nhỏ Kho video",root/"Cache/shelf-covers",r"[a-f0-9]{64}\.jpg"),
        ("Ảnh thu nhỏ trình dựng",root/"Cache/editor-thumbnails",r"[a-f0-9]{32,64}\.(?:png|jpg|img)")]


def inventory(root,stop,progress):
    rows=[]
    notices=[]
    seen=set()
    def add(title,kind,paths,note,folder=None,pattern=""):
        files=[]
        for path in paths:
            if stop.is_set():
                raise InterruptedError()
            if path not in seen and (entry:=snapshot(path)):
                if path.suffix.lower()==".partial" and time.time_ns()-entry.stamp<86400*10**9:continue
                files.append(entry)
                seen.add(path)
        if files or kind!="video":
            rows.append(Group(title,kind,files,note,folder,pattern))
    for i,(title,folder,pattern) in enumerate(groups(root)):
        progress(i*8,"Đang quét "+title.lower()+"…")
        try:
            paths=[p for p in folder.iterdir() if re.fullmatch(pattern,p.name,re.I|re.ASCII)]
        except FileNotFoundError:
            paths=[]
        except OSError:
            notices.append(str(folder))
            paths=[]
        add(title,"cache",paths,"Có thể tạo lại khi cần.",folder,pattern)
    progress(58,"Đang thống kê tệp dự án gần đây…")
    projects=list((root/"Projects").glob("*.rncclone"))+list((root/"FastEdit").rglob("*.sdfast"))
    add("Tệp dự án gần đây","project",projects,"Chỉ thống kê. Không xóa tệp dự án.")
    progress(65,"Đang quét lồng tiếng và phụ đề từ Edit…")
    add("Lồng tiếng và phụ đề từ Edit","speech",(p for _,p,_ in speech_files()),
        "Khi xóa, các đoạn liên kết sẽ được gỡ khi mở lại dự án.")
    progress(70,"Đang quét video trong kho…")
    videos=scan(root,0,stop=stop)
    for i,v in enumerate(videos):
        if i%32==0:
            progress(70+29*i//len(videos),"Đang kiểm tra video…")
        add(v["path"].name,"video",[v["path"]],"Xóa sẽ xóa vĩnh viễn video khỏi ổ đĩa.")
    return rows,notices


def remove_selected(root,rows,blocked,stop,progress):
    removed=set()
    speech=set()
    videos=set()
    skipped=[]
    size=0
    count=sum(len(g.files) for g in rows)
    with lease(root,False):
        jobs={name:job_rows(root,name) for name in (JOBS,DIRECT)}
        active=set(blocked)
        active.update(Path(j["Path"]) for queue in jobs.values() for j in queue if j.get("Path") and j.get("Status")==BUSY)
        known={p for _,p,_ in speech_files()} if any(g.kind=="speech" for g in rows) else set()
        locations=[home(root),Path(pref(root,"video-export-folder")),Path(pref(root,"media-library"))]
        allowed={v["path"] for v in scan(root,0,stop=stop)
                 if any(d.is_absolute() and v["path"].is_relative_to(d) for d in locations)
                 } if any(g.kind=="video" for g in rows) else set()
        try:
            for g in rows:
                for entry in g.files:
                    if stop.is_set():
                        break
                    p=entry.path
                    valid=((g.kind=="cache" and (g.title,g.folder,g.pattern) in groups(root)
                            and p.parent==g.folder and re.fullmatch(g.pattern,p.name,re.I|re.ASCII))
                           or (g.kind=="video" and p in allowed)
                           or (g.kind=="speech" and p in known))
                    if p.suffix.lower()==".partial" and time.time_ns()-entry.stamp<86400*10**9:valid=False
                    try:
                        if not valid or p in active or snapshot(p)!=entry:
                            skipped.append(p)
                        else:
                            p.unlink()
                            size+=entry.size
                            removed.add(p)
                            if g.kind=="speech":
                                speech.add(p)
                            if g.kind=="video":
                                videos.add(p)
                    except OSError:
                        skipped.append(p)
                    n=len(removed)+len(skipped)
                    if n%20==0 or n==count:
                        progress(int(n*100/count),f"Đã kiểm tra {n}/{count} tệp…")
        finally:
            if speech:
                speech_files(forget=speech,deleted=True)
            if videos:
                prune(root,videos,jobs)
    return len(removed),size,skipped


class Task(QThread):
    progress=Signal(int,str)

    def __init__(self,parent,fn,*args):
        super().__init__(parent)
        self.fn,self.args=fn,args
        self.stop=Event()
        self.result=self.error=None

    def run(self):
        try:
            self.result=self.fn(*self.args,self.stop,self.progress.emit)
        except InterruptedError:
            self.stop.set()
        except Exception as e:
            self.error=str(e)


class StorageDialog(QDialog):
    def __init__(self,parent,root=None):
        super().__init__(parent)
        self.root=root or state_folder()
        self.task=None
        self.rows={}
        self.message=""
        self.setObjectName("system")
        self.setWindowTitle("Dọn rác · SD Studio")
        self.setStyleSheet(SKIN+"""
QDialog#system QTableWidget {background:#0e131d;border:1px solid #26354d;selection-background-color:#233047}
QDialog#system QHeaderView::section {background:#182233;color:#94a3b8;font-weight:600;padding:8px;border:none}
QDialog#system QTableWidget::indicator {width:14px;height:14px}
QDialog#system QFrame#metric {background:#141c2b;border:1px solid #26354d;border-radius:12px}
QDialog#system QProgressBar {background:#233047;border:none;border-radius:6px;text-align:center}
QDialog#system QProgressBar::chunk {border-radius:6px;background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #a423b4,stop:1 #168f8a)}
""")
        self.resize(1035,min(710,self.screen().availableGeometry().height()-56))
        outer=QVBoxLayout(self)
        outer.setContentsMargins(22,17,22,17)
        outer.setSpacing(10)
        title=label("Dọn rác","name")
        title.setFixedHeight(30)
        outer.addWidget(title)
        self.stats=QGridLayout()
        self.stats.setSpacing(10)
        self.columns=0
        self.tiles=[]
        outer.addLayout(self.stats)
        self.metrics=[]
        for t,color in zip(("Cache có thể tạo lại","Video trong kho","Dữ liệu dự án gần đây","Dung lượng đã chọn"),
                           ("#56ddd5","#9bc5ff","#f4c983","#eb8edf")):
            box=QFrame()
            box.setObjectName("metric")
            box.setFixedHeight(48)
            row=QHBoxLayout(box)
            row.setContentsMargins(12,1,12,1)
            row.setSpacing(5)
            caption=label(t)
            row.addWidget(caption,1)
            value=label("0 B","name")
            value.setStyleSheet("QDialog#system QLabel#name {font-size:20px;color:"+color+"}")
            self.metrics.append(value)
            value.setAlignment(Qt.AlignRight|Qt.AlignVCenter)
            row.addWidget(value)
            self.tiles.append((box,caption,value))
        self.layout_metrics()
        tools=QHBoxLayout()
        outer.addLayout(tools)
        self.check=button("Chọn cache","check",lambda:self.select(True),121)
        self.clear=button("Bỏ chọn","cancel",lambda:self.select(False),100)
        tools.addWidget(self.check)
        tools.addWidget(self.clear)
        tools.addStretch()
        self.details=button("Chi tiết","transcript",self.detail,96)
        self.again=button("Quét lại","search",self.scan,98)
        tools.addWidget(self.details)
        tools.addWidget(self.again)
        self.table=t=QTableWidget(0,4)
        t.setHorizontalHeaderLabels(["Mục","Dung lượng","Số tệp","Trạng thái"])
        t.verticalHeader().hide()
        t.verticalHeader().setDefaultSectionSize(30)
        t.horizontalHeader().setSectionResizeMode(0,QHeaderView.Stretch)
        t.horizontalHeader().setDefaultAlignment(Qt.AlignLeft|Qt.AlignVCenter)
        for i,w in enumerate([105,64,124],1):
            t.setColumnWidth(i,w)
        t.setEditTriggers(QAbstractItemView.NoEditTriggers)
        t.setSelectionBehavior(QAbstractItemView.SelectRows)
        t.setSelectionMode(QAbstractItemView.SingleSelection)
        t.setShowGrid(False)
        t.itemChanged.connect(self.update_selection)
        t.cellDoubleClicked.connect(self.detail)
        outer.addWidget(t,1)
        self.summary=label("","plain")
        self.bar=QProgressBar()
        self.bar.setFixedHeight(14)
        self.status=label("")
        for w in (self.summary,self.bar,self.status):
            outer.addWidget(w)
        footer=QHBoxLayout()
        outer.addLayout(footer)
        self.close_btn=button("Đóng","cancel",self.reject,85)
        footer.addWidget(self.close_btn)
        footer.addStretch()
        self.stop=button("Dừng","",self.cancel,61)
        self.clean=button("Dọn mục đã chọn","delete",self.confirm,164,True)
        footer.addWidget(self.stop)
        footer.addWidget(self.clean)
        self.scan()

    def resizeEvent(self,event):
        super().resizeEvent(event)
        self.layout_metrics()

    def layout_metrics(self):
        # A fixed reservation fails with a new font, scaling or a larger unit.
        if len(getattr(self,"tiles",()))!=4:return
        required=0
        for tile,caption,value in self.tiles:
            for field in (caption,value):
                field.ensurePolished()
                fm=field.fontMetrics()
                field.setMinimumWidth(max(fm.horizontalAdvance(field.text()),fm.boundingRect(field.text()).width())+3)
            required=max(required,caption.minimumWidth()+value.minimumWidth()+32)
            tile.setMinimumWidth(0)
        cols=4 if self.width()-44 >= required*4+30 else 2
        if cols!=self.columns:
            self.columns=cols
            for tile,_,_ in self.tiles:self.stats.removeWidget(tile)
            for i in range(4):
                self.stats.setColumnStretch(i,int(i<cols))
            for i,(tile,_,_) in enumerate(self.tiles):
                self.stats.addWidget(tile,i//cols,i%cols)
        # A scan changes the values without resizing the window. Reflow the
        # child rows before Qt paints the new text in the previous rectangles.
        if self.isVisible():
            self.layout().activate()
            for tile,_,_ in self.tiles:
                tile.layout().activate()

    def scan(self):
        if self.task:
            return
        self.rows.clear()
        self.table.setRowCount(0)
        self.start(inventory,self.root)

    def start(self,fn,*args):
        self.task=Task(self,fn,*args)
        for w in (self.check,self.clear,self.details,self.again,self.table,self.clean,self.close_btn):
            w.setEnabled(False)
        self.stop.setEnabled(True)
        self.progress(0,"Đang quét…" if fn==inventory else "Đang dọn rác…")
        self.task.progress.connect(self.progress)
        self.task.finished.connect(self.finished_task)
        self.task.start()

    def progress(self,n,s):
        self.bar.setValue(n)
        self.status.setText(s)

    def finished_task(self):
        job,self.task=self.task,None
        job.deleteLater()
        self.stop.setEnabled(False)
        self.again.setEnabled(True)
        self.close_btn.setEnabled(True)
        if job.fn==remove_selected:
            if job.error:
                self.message="Không thể dọn. "+job.error
            elif job.result:
                n,size,skipped=job.result
                self.message=("Đã dừng. " if job.stop.is_set() else "")+f"Đã dọn {n} tệp · {display(size)}. Bỏ qua {len(skipped)} tệp."
                self.status.setToolTip("\n".join(map(str,skipped[:100])))
            else:
                self.message="Đã dừng."
            self.scan()
            return
        if job.error or job.stop.is_set():
            self.status.setText(job.error or "Đã dừng.")
            return
        groups,notices=job.result
        self.table.setEnabled(True)
        self.details.setEnabled(True)
        with QSignalBlocker(self.table):
            for i,g in enumerate(groups):
                if i==0 or (g.kind=="video" and groups[i-1].kind!="video"):
                    r=self.table.rowCount()
                    self.table.insertRow(r)
                    head=QTableWidgetItem("VIDEO TRONG KHO · XÓA VĨNH VIỄN KHỎI Ổ ĐĨA" if i else "DỮ LIỆU ĐỆM · CÓ THỂ TẠO LẠI")
                    head.setForeground(QColor("#f4c983" if i else "#eb8edf"))
                    f=head.font()
                    f.setBold(True)
                    head.setFont(f)
                    self.table.setItem(r,0,head)
                    self.table.setSpan(r,0,1,4)
                r=self.table.rowCount()
                self.rows[r]=g
                self.table.insertRow(r)
                status=dict(cache="Có thể dọn",speech="Ảnh hưởng dự án",video="Cần xác nhận xóa",project="Chỉ thống kê")[g.kind]
                for j,v in enumerate([g.title,display(g.size),str(len(g.files)),status if g.files else "Trống"]):
                    cell=QTableWidgetItem(v)
                    if not j:
                        cell.setToolTip(str(g.files[0].path) if g.kind=="video" else g.note)
                        if g.files and g.kind!="project":
                            cell.setCheckState(Qt.Unchecked)
                    self.table.setItem(r,j,cell)
        for w,kind in zip(self.metrics,("cache","video","project")):
            w.setText(display(sum(g.size for g in groups if g.kind==kind)))
        self.check.setEnabled(any(g.files for g in groups if g.kind=="cache"))
        self.update_selection()
        self.progress(100,self.message or ("Một số thư mục không đọc được." if notices else "Đã quét. Chọn một mục để xem chi tiết trước khi dọn."))
        self.message=""

    def select(self,checked):
        with QSignalBlocker(self.table):
            for r,g in self.rows.items():
                if g.files and (g.kind=="cache" or not checked and g.kind!="project"):
                    self.table.item(r,0).setCheckState(Qt.Checked if checked else Qt.Unchecked)
        self.update_selection()

    def selection(self):
        return [g for r,g in self.rows.items() if g.files and g.kind!="project" and self.table.item(r,0).checkState()==Qt.Checked]

    def update_selection(self):
        selected=self.selection()
        self.metrics[-1].setText(display(sum(g.size for g in selected)))
        self.layout_metrics()
        self.clear.setEnabled(bool(selected))
        self.clean.setEnabled(bool(selected) and not self.task)
        size=display(sum(g.size for g in self.rows.values() if g.kind!="project"))
        count=sum(len(g.files) for g in selected)
        self.summary.setText(f"Có thể dọn {size} · Đã chọn {count} tệp, gồm {sum(g.kind=='video' for g in selected)} video")

    def detail(self):
        g=self.rows.get(self.table.currentRow())
        if not g:
            self.status.setText("Chọn một mục để xem dung lượng và vị trí lưu.")
            return
        box=QMessageBox(self)
        box.setWindowTitle("Chi tiết · "+g.title)
        box.setTextFormat(Qt.PlainText)
        box.setText(f"{g.title} · {display(g.size)} · {len(g.files)} tệp\n\n{g.note}")
        files="\n".join(str(e.path) for e in g.files)
        box.setInformativeText("\n".join(files.splitlines()[:3]) or str(g.folder or ""))
        if len(g.files)>3:
            box.setDetailedText(files)
        box.exec()

    def confirm(self):
        selected=self.selection()
        if not selected or self.task:
            return
        risk={g.kind for g in selected}-{"cache"}
        box=QMessageBox(self)
        box.setTextFormat(Qt.PlainText)
        box.setWindowTitle("Dọn rác")
        box.setIcon(QMessageBox.Warning if risk else QMessageBox.Question)
        box.setText(f"Dọn {sum(len(g.files) for g in selected)} tệp, khoảng {self.metrics[-1].text()}?")
        note=[]
        if "video" in risk:
            note.append("Video đã chọn sẽ bị xóa vĩnh viễn khỏi ổ đĩa và Kho. Tệp ngoài thư mục Kho được giữ lại.")
        if "speech" in risk:
            note.append("Tệp lồng tiếng và phụ đề từ Edit sẽ bị xóa. Các đoạn liên kết sẽ bị gỡ khi mở lại dự án.")
        box.setInformativeText("\n\n".join(note or ["Các tệp cache được tạo lại khi cần."]))
        box.setDetailedText("\n".join(str(e.path) for g in selected for e in g.files))
        ok=box.addButton("Xóa khỏi ổ đĩa" if risk else "Dọn cache",QMessageBox.DestructiveRole)
        cancel=box.addButton("Hủy",QMessageBox.RejectRole)
        box.setDefaultButton(cancel)
        box.setEscapeButton(cancel)
        box.exec()
        if box.clickedButton()!=ok:
            return
        parent=self.parent()
        fast=getattr(parent,"fast_edit",None)
        jobs=getattr(parent,"speech_jobs",None)
        if (getattr(fast,"busy",False) or getattr(getattr(parent,"automation",None),"active",None)
            or getattr(getattr(parent,"edit_session",None),"proc",None)
            or getattr(getattr(parent,"video",None),"workers",[])
            or any(getattr(q,"busy",False) for q in getattr(jobs,"queues",{}).values())):
            QMessageBox.information(self,"Đang xử lý","Đóng trình dựng và đợi tác vụ hiện tại hoàn tất rồi dọn rác.")
            return
        blocked={Path(r["source"]) for r in getattr(fast,"records",[]) if r.get("source")}
        self.start(remove_selected,self.root,selected,blocked)

    def cancel(self):
        if self.task:
            self.stop.setEnabled(False)
            self.status.setText("Đang dừng…")
            self.task.stop.set()

    def reject(self):
        if self.task:
            self.cancel()
        else:
            super().reject()
