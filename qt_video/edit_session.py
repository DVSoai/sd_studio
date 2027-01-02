"""Qt project library and isolated PySide editor lifecycle."""
import json
from datetime import datetime
from pathlib import Path
from threading import Thread
from uuid import uuid4

from PySide6.QtCore import QObject,QProcess,QProcessEnvironment,Signal,Qt,QTimer
from PySide6.QtWidgets import QMessageBox,QDialog,QLabel,QProgressBar,QVBoxLayout
from timeline_project import FORMAT, MAX_BYTES
from project import Project


def summary(path):
    stat=path.stat()
    if stat.st_size>MAX_BYTES:
        raise ValueError("Tệp dự án vượt quá giới hạn.")
    with path.open(encoding="utf-8-sig") as stream:
        if stream.readline().rstrip()==FORMAT:
            data=json.load(stream)
            name,clips=data["name"],data["clips"]
            if not isinstance(name,str) or not name.strip() or not isinstance(clips,list):
                raise ValueError("Timeline không hợp lệ.")
            source=clips[0].get("path","") if clips else ""
            if not isinstance(source,str):raise ValueError("Đường dẫn clip không hợp lệ.")
        else:
            old=Project.load(path)
            name,source=old.name,str(old.source)
    return dict(name=name,source=source,path=str(path),
                date=datetime.fromtimestamp(stat.st_mtime).strftime("%d/%m/%Y · %H:%M"))


class OpeningProject(QDialog):
    def __init__(self,parent):
        super().__init__(parent)
        self.setWindowTitle("Đang mở dự án")
        self.setWindowModality(Qt.WindowModal)
        self.setMinimumWidth(420)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setStyleSheet("""QDialog{background:#141c2b}
            QLabel{color:#edf4ff;background:transparent}
            QProgressBar{background:#222e43;color:white;border:0;border-radius:5px;min-height:16px;text-align:center}
            QProgressBar::chunk{background:#5655ee;border-radius:5px}""")
        box=QVBoxLayout(self)
        box.setContentsMargins(20,20,20,16)
        self.label=QLabel("Đang mở dự án…")
        self.bar=QProgressBar()
        self.bar.setRange(0,0)
        box.addWidget(self.label)
        box.addWidget(self.bar)

    def update_stage(self,ready):
        self.label.setText("Dự án đã sẵn sàng" if ready else "Đang nạp timeline và các layer…")
        self.bar.setRange(0,100)
        self.bar.setValue(100 if ready else 91)
        if ready:QTimer.singleShot(120,self,self.accept)

    def reject(self):
        pass


class EditSession(QObject):
    listed=Signal(int,object)

    def __init__(self,shell,exe):
        super().__init__(shell)
        self.shell=shell
        self.exe=exe
        self.folder=shell.profile.root/"Projects"
        self.proc=self.path=None
        self.revision=0
        self.quitting=False
        self.listed.connect(self.receive,Qt.QueuedConnection)

    def receive(self,revision,rows):
        if self.revision==revision:self.shell.projects.set_projects(rows)

    def refresh(self):
        self.revision+=1
        revision=self.revision
        def read():
            rows=[]
            for path in self.folder.glob("*.rncclone"):
                try:rows.append((path.stat().st_mtime_ns,summary(path)))
                except (OSError,ValueError,TypeError,KeyError,AttributeError,OverflowError):continue
            rows.sort(key=lambda row:row[0],reverse=True)
            try:self.listed.emit(revision,[row for _,row in rows])
            except RuntimeError:pass
        Thread(target=read,daemon=True).start()

    def info(self):
        if not self.path:return "Chưa mở dự án Edit Video."
        row=summary(self.path)
        text=row["name"]+"\n"+Path(row["source"]).name
        with self.path.open(encoding="utf-8-sig") as stream:
            if stream.readline().rstrip()!=FORMAT:
                old=Project.load(self.path)
                if old.trim:text+=f"\nĐoạn cắt {old.start_ms/1000:g} – {old.end_ms/1000:g} giây."
        return text

    def open(self,path,create=False,*,with_key=False):
        if self.proc:
            self.shell.navigate("Edit Video")
            return
        if not path.is_absolute() or not path.is_file():
            raise ValueError("Không tìm thấy tệp dự án hoặc video.")
        if create:
            if path.suffix.lower() not in (".mp4",".mkv",".mov",".avi",".webm",".rnv"):
                raise ValueError("Định dạng video không hỗ trợ.")
            self.folder.mkdir(parents=True,exist_ok=True)
            project=Project(path.stem,path)
            path=self.folder/(uuid4().hex+".rncclone")
            project.save(path)
            self.refresh()
        if path.suffix.lower() in (".rnc",".rinachi",".json"):
            from edit_import import read_project
            from rnv import ProjectKeyRequired
            key = None
            if with_key:
                from PySide6.QtWidgets import QFileDialog
                key,_ = QFileDialog.getOpenFileName(self.shell,"Chọn khóa dự án (32 byte hoặc 64 ký tự hex)",
                                                     "","Tệp khóa (*.key *.bin *.hex *.txt);;Tất cả (*)")
                if not key:
                    return
            try:
                from edit_project_key import load_key
                project, warnings = read_project(path,key_file=key,key_loader=load_key)
            except ProjectKeyRequired:
                if with_key:
                    raise ValueError("Tệp khóa dự án trống.") from None
                raise ValueError(
                    "Dự án RNCX được mã hóa. SD Studio cần khóa hợp lệ để đọc tệp này. "
                    "Vào Edit Video → Khóa .rnc để lưu khóa một lần hoặc chọn Nhập bằng tệp khóa khi mở. "
                    "Tệp gốc vẫn được giữ nguyên.") from None
            if warnings and QMessageBox.question(self.shell,"Nhập dự án Rinachi",
                    "Các mục chưa chuyển được gồm " + ", ".join(warnings) +
                    ". Mở bản sao SD Studio và giữ nguyên bản gốc?",
                    QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:
                return
            self.folder.mkdir(parents=True,exist_ok=True)
            path=self.folder/(uuid4().hex+".rncclone")
            project.save(path)
            self.refresh()
        if path.suffix.lower()!=".rncclone":raise ValueError("Tệp dự án không hợp lệ.")
        summary(path)
        root=self.exe.parents[2]
        script=root/"editor/studio_editor.py"
        bundled = getattr(__import__("sys"), "frozen", False)
        if not bundled and not script.is_file():raise FileNotFoundError(str(script))
        python=root/".venv/Scripts/python.exe"
        env=QProcessEnvironment.systemEnvironment()
        env.insert("PYTHONIOENCODING","utf-8")
        from ai_api import Provider
        key=Provider(self.shell.profile,"gemini").key
        if key:env.insert("GEMINI_API_KEY",key)
        self.path=path
        self.ready=False
        self.last=None
        self.loading=OpeningProject(self.shell)
        self.loading.show()
        self.proc=p=QProcess(self)
        p.setProcessEnvironment(env)
        p.readyReadStandardOutput.connect(self.read)
        p.finished.connect(self.finished)
        p.errorOccurred.connect(self.error)
        self.shell.navigate("Edit Video")
        args = [str(path),"--embed",str(int(self.shell.editor_panel.winId()))]
        if bundled:
            p.start(str(self.exe), ["--editor", *args])
        else:
            import sys
            p.start(str(python) if python.exists() else sys.executable, ["-B","-X","utf8",str(script),*args])

    def read(self):
        while self.proc and self.proc.canReadLine():
            line=bytes(self.proc.readLine()).strip()
            if line==b"timeline-loaded":
                self.loading.update_stage(False)
            elif line==b"ready":
                self.loading.update_stage(True)
                self.loading=None
                self.ready=True
                self.viewport()
                if self.quitting:self.proc.write(b"close\n")
            elif line == b"review-settings":
                if getattr(self.shell, "prefs", None) is None:
                    self.shell.review_settings_owner = self
                else:
                    self.shell.prefs.finished.connect(self.refresh_review_settings)
                self.shell.open_settings(3)
            elif line.startswith(b"mcp "):
                try:
                    seq,reply=json.loads(line[4:])
                    if type(seq) is int and isinstance(reply,dict):
                        self.shell.agent.gateway.editor_result(seq,reply)
                except (ValueError,TypeError):
                    continue
            elif line==b"close-cancelled":
                self.quitting=False

    def refresh_review_settings(self, *_):
        if self.ready and not self.quitting:
            self.proc.write(b"review-settings-changed\n")

    def viewport(self):
        if not self.proc or not self.ready:return
        panel=self.shell.editor_panel
        active=self.shell.stack.currentWidget() is panel
        view=f"view {panel.width()} {panel.height()} {int(active)}\n"
        if self.last!=view:
            self.proc.write(view.encode())
            self.last=view

    def close_editor(self):
        if not self.quitting:
            self.quitting=True
            self.shell.navigate("Edit Video")
            if self.ready:self.proc.write(b"close\n")

    def error(self,error):
        if error==QProcess.FailedToStart:self.finished(-1)

    def finished(self,code):
        p=self.proc
        if not p:return
        if self.loading:
            self.loading.accept()
            self.loading=None
        message=bytes(p.readAllStandardError()).decode("utf8","replace").strip()
        self.proc=self.path=None
        p.deleteLater()
        self.shell.navigate(self.shell.view["page"])
        self.refresh()
        if code:
            self.quitting=False
            QMessageBox.warning(self.shell,"Edit Video",message.splitlines()[-1] if message else p.errorString())
        if self.quitting:
            self.quitting=False
            self.shell.close()
