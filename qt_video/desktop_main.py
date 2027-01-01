"""SD Studio desktop. Qt owns the main window and navigation."""
import base64
import json
import os
from pathlib import Path
import subprocess
import sys

FROZEN = getattr(sys, "frozen", False)
RELEASE = Path(sys.executable).parent if FROZEN else Path(__file__).resolve().parents[1]/"bin"/"Release"
# Supply the bundled tools to child workers even on machines without FFmpeg.
_media_tools=RELEASE/"HongguoBridge"
if all((_media_tools/name).is_file() for name in ("ffmpeg.exe","ffprobe.exe")):
    os.environ["PATH"]=str(_media_tools)+os.pathsep+os.environ.get("PATH","")
if not FROZEN:
    sys.path.insert(0,str(RELEASE.parents[1]/"editor"))


from worker_runtime import worker_python
if FROZEN:
    for var in ("PYTHONHOME","PYTHONPATH","RINACHI_CLONE_EXE"):
        os.environ.pop(var,None)
    owned = RELEASE.parents[1]/"AI/runtime/workers"
    if (owned/"python.exe").is_file():
        os.environ["PATH"] = str(owned)+os.pathsep+os.environ.get("PATH","")


def cli(args):
    # A windowed PyInstaller executable has no Python stdio even when the
    # calling process redirected handles. Keep the handles available to CLI tasks.
    options = {}
    if sys.platform == "win32":
        import _winapi
        import msvcrt
        for name, number, flags in (("stdin", -10, os.O_RDONLY), ("stdout", -11, os.O_WRONLY),
                                    ("stderr", -12, os.O_WRONLY)):
            handle = _winapi.GetStdHandle(number)
            if handle not in (None, 0, -1):
                options[name] = msvcrt.open_osfhandle(handle, flags | os.O_BINARY)
    if len(args)==4 and args[0]=="--editor" and args[2]=="--embed" and args[3].isdigit():
        for name, fd in options.items():
            setattr(sys, name, os.fdopen(fd,"r" if name=="stdin" else "w",encoding="utf-8",buffering=1))
        sys.argv = [sys.argv[0], *args[1:]]
        from studio_editor import main as editor_main
        return editor_main()
    if args == ["--manga-worker"]:
        from manga_runtime import serve
        with os.fdopen(options["stdin"],"rb") as reader, os.fdopen(options["stdout"],"wb") as writer:
            return serve(reader, writer)
    if args==["--fast-edit-batch"]:
        # Explicit stdin-only batch for local integrations. Run the same Qt queue as the desktop.
        try:
            from PySide6.QtWidgets import QApplication
            from PySide6.QtCore import QTimer
            from types import SimpleNamespace
            from fast_edit import FastEdit,DEFAULT,MODES
            with os.fdopen(options["stdin"],"rb") as stream:
                job=json.loads(stream.read(32*1024*1024+1))
            app=QApplication([])
            app.setQuitOnLastWindowClosed(False)
            ui=FastEdit(SimpleNamespace(projects=SimpleNamespace(exe=RELEASE/"SD Studio.exe")))
            def emit(obj):
                os.write(options["stdout"],(json.dumps(obj)+"\n").encode())
            def fail(error):
                emit(dict(error=str(error)))
                app.exit(1)
            def finish():
                emit(dict(records=[{k:r.get(k) for k in ("result","error","state","project")} for r in ui.records]))
                app.exit(int(any(not r.get("result") for r in ui.records)))
            ui.result_dialog=finish
            ui.warn=fail
            ui.log.textChanged.connect(lambda:emit(dict(message=ui.log.document().lastBlock().text())))
            ui.output.setText(job["output"])
            if not 1<=len(job["records"])<=5000:raise ValueError("Invalid batch size")
            for row in job["records"]:
                source=Path(row["source"]).resolve(strict=True)
                opts=DEFAULT|row["options"]
                if opts["mode"] not in MODES:raise ValueError("Invalid mode")
                record=dict(source=str(source),options=opts,checked=True)
                if row.get("resume"):
                    checkpoint=Path(row["resume"]).resolve(strict=True)
                    if checkpoint.name!="fast-ai.json" or checkpoint.stat().st_size>2**20:
                        raise ValueError("Invalid Fast Edit checkpoint")
                    artifact=json.loads(checkpoint.read_text("utf8"))
                    if Path(artifact["directory"]).resolve()!=checkpoint.parent:
                        raise ValueError("Invalid Fast Edit checkpoint directory")
                    record["artifact"]=artifact
                ui.records.append(record)
            ui.refresh(0)
            if job.get("exportOnly") is True:
                QTimer.singleShot(0,lambda:ui.begin(list(range(len(ui.records))),reuse=True))
            else:
                QTimer.singleShot(0,ui.start_stop)
            code=app.exec()
            ui.scan_pool.waitForDone()
            return code
        except Exception as exc:
            if "stderr" in options:os.write(options["stderr"],str(exc).encode("utf8"))
            return 1
    if args[0] in ("--auto","--trim","--test-video-project"):
        try:
            from project import Project,export_mp4
            from decimal import Decimal
            src=Path(args[1]).resolve()
            dest=Path(args[2]).resolve()
            if args[0]=="--auto":
                root=RELEASE.parents[1]
                return subprocess.call([worker_python(root),"-B","-X","utf8",str(root/"editor/auto_worker.py"),str(src),str(dest)],
                                       creationflags=subprocess.CREATE_NO_WINDOW,**options)
            if args[0]=="--test-video-project":
                path=dest/"Du-an-mau.rncclone"
                if path.exists():raise FileExistsError(path)
                Project("Dự án mẫu",src,True,120,720).save(path)
                export_mp4(Project.load(path),dest/"Du-an-mau.mp4")
            else:
                start,end=(round(Decimal(value)*1000) for value in args[3:])
                export_mp4(Project(src.stem,src,True,start,end),dest)
            return 0
        except Exception as exc:
            if "stderr" in options:os.write(options["stderr"],str(exc).encode())
            return 1
    if args[0] in ("--timeline-review-write","--timeline-dub-translate"):
        try:
            from edit_ai import run
            response=run(RELEASE,args)
            if response is not None:
                with os.fdopen(options["stdout"],"wb") as stream:
                    stream.write(json.dumps(response,ensure_ascii=False).encode())
            return 0
        except Exception as exc:
            if "stderr" in options:os.write(options["stderr"],str(exc).encode())
            return 1
    if args[0] in ("--comic-translate","--manga","--manga-ocr","--manga-page"):
        from comic_engine import manga_cli
        try:
            manga_cli(args,RELEASE)
            return 0
        except Exception as exc:
            if "stderr" in options:
                os.write(options["stderr"],str(exc).encode())
            return 1
    if args[0]=="--qt-video-query":
        from video_worker import execute
        return execute(RELEASE,Path(args[1]),Path(args[2]))
    if args[0] in ("--test-subtitle-editor","--tts-export-check","--stt-srt","--subtitle-translate","--timeline-voices","--timeline-speak"):
        try:
            from speech_jobs import speech_cli
            result=speech_cli(RELEASE,args)
            if result is not None and "stdout" in options:
                os.write(options["stdout"],json.dumps(result,ensure_ascii=False).encode())
            return 0
        except Exception as exc:
            if "stderr" in options:
                os.write(options["stderr"],str(exc).encode())
            return 1
    if args in (["--ai-inference"],["--translate-batch"]):
        from ai_api import Provider
        from profile_store import Profile
        try:
            with os.fdopen(options["stdin"],"rb") as pipe:
                query=json.load(pipe)
            profile=Profile(RELEASE.parent.parent)
            if args[0]=="--translate-batch":
                from translation_engine import translate, comic, dubbing
                run=dubbing if "available" in query else comic if query.get("glossary") is not None else translate
                if query.pop("streamProgress",False) and query.get("delivery")=="stt":
                    def progress(message):
                        os.write(options["stdout"],("progress "+message+"\n").encode("utf8"))
                    query["progress"]=progress
                answer=json.dumps(run(profile,query,RELEASE),ensure_ascii=False)
            elif query["provider"] in ("gemini-web","chatgpt-web"):
                from web_sessions import reply
                answer=reply(profile,query["provider"],[query["prompt"]],RELEASE,image_paths=query.get("image_paths",()))[0]
            else:
                source=Provider(profile,query["provider"])
                if not source.ready:
                    raise ValueError("Kiểm tra lại model và khóa API.")
                answer=source.call(query["prompt"])
            with os.fdopen(options["stdout"],"wb") as pipe:
                pipe.write(answer.encode())
            return 0
        except Exception as exc:
            if "stderr" in options:
                msg=str(exc) if type(exc) is ValueError else "Không nhận được phản hồi từ nguồn AI."
                os.write(options["stderr"],msg.encode())
            return 1
    if len(args)==2 and args[0]=="--test-mcp":
        from mcp_tools import Client
        try:
            client=Client(args[1]).connect()
            if "echo" not in client.tools:
                return 2
            value="SD Studio MCP probe"
            return 0 if value in json.dumps(client.call("echo",{"text":value})) else 3
        except Exception:
            return 4
    if args[0] in ("--install-whisper-base","--task-resources"):
        from model_store import resource_cli
        return resource_cli(RELEASE.parent.parent, args, options.get("stdout"))
    if len(args)==2 and args[0]=="--test-update":
        from system_dialogs import check_feed
        return check_feed(args[1], RELEASE.parents[1])
    if len(args)==3 and args[0]=="--download":
        from video_sources import direct_mp4
        try:
            target=Path(args[2])
            target.parent.mkdir(parents=True,exist_ok=True)
            direct_mp4(args[1],target,target,lambda *_:None)
            return 0
        except Exception as exc:
            if "stderr" in options:os.write(options["stderr"],str(exc).encode())
            return 1
    return 2


if FROZEN and sys.platform == "win32":
    import ctypes
    # Avoid passing the frozen interpreter's DLL search directory to workers.
    if len(sys.argv)>1 and sys.argv[1] != "--open-project":
        ctypes.windll.kernel32.SetDllDirectoryW(None)

if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] != "--open-project":
    sys.exit(cli(sys.argv[1:]))

if sys.platform=="win32":
    os.environ.setdefault("QT_FFMPEG_DECODING_HW_DEVICE_TYPES",",")
from PySide6.QtCore import Qt, QEvent, QTimer, Signal
from PySide6.QtGui import QIcon, QCursor
from PySide6.QtWidgets import QApplication, QMessageBox, QWidget
class Startup(QWidget):
    def __init__(self):
        super().__init__(None,Qt.SplashScreen|Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedSize(500,186)
        self.setWindowTitle("Đang khởi động · SD Studio")
        self.icon=QApplication.windowIcon()
        self.step=0
        self.timer=QTimer(self,interval=22)
        self.timer.timeout.connect(self.advance)
        self.timer.start()
        self.move(QApplication.primaryScreen().availableGeometry().center()-self.rect().center())
    def advance(self):
        self.step=(self.step+4)%644
        self.update()
    def paintEvent(self,event):
        from PySide6.QtGui import QPainter,QColor,QLinearGradient,QFont
        from PySide6.QtCore import QRectF
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        def gradient(x,y,w,h,*colors):
            g=QLinearGradient(x,y,x+w,y+h)
            for i,color in enumerate(colors):g.setColorAt(i/(len(colors)-1),QColor(color))
            return g
        p.setPen(QColor("#485675"))
        p.setBrush(gradient(0,0,140,200,"#242b40","#192130","#192938"))
        p.drawRoundedRect(QRectF(.5,.5,499,185),16,16)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#171823"))
        p.drawRoundedRect(29,63,64,64,16,16)
        self.icon.paint(p,38,72,46,46)
        self.icon.paint(p,18,13,16,16)
        for x,y,size,weight,msg in [(41,26,12,600,"SD Studio"),(109,91,26,700,"Đang khởi động"),(109,120,14,400,"Đang chuẩn bị không gian làm việc...")]:
            f=QFont("Segoe UI")
            f.setPixelSize(size)
            f.setWeight(QFont.Weight(weight))
            p.setFont(f)
            p.setPen(QColor("#edf4ff"))
            p.drawText(x,y,msg)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#303b52"))
        p.drawRoundedRect(29,150,442,8,4,4)
        x=29+abs(self.step-322)
        p.setBrush(gradient(x,150,120,0,"#7975c1","#b4a5f5","#79d0df"))
        p.drawRoundedRect(x,150,120,8,4,4)
        p.end()

def boot():
    app=QApplication(sys.argv)
    from studio_transport import configure_tls
    configure_tls()
    app.setApplicationName("SD Studio")
    app.setWindowIcon(QIcon(str(RELEASE/"app-icon.ico")))
    app.setQuitOnLastWindowClosed(False)
    splash=Startup()
    splash.show()
    app.processEvents()
    return app,splash

if __name__=="__main__":
    application,loading=boot()

from video_page import VideoPage, ACTION_DIR
from studio_workspace import Workspace
from profile_store import Profile
from model_store import Models
from ai_agent import Agent
from ai_api import PROVIDERS, Provider, order


class Desktop(Workspace):
    packet = Signal(object)

    speech_packet = Signal(object)

    def __init__(self, project=None):
        super().__init__(VideoPage(RELEASE/"SD Studio.exe"), ACTION_DIR, RELEASE/"SD Studio.exe")
        self.setWindowTitle("SD Studio")
        self.setWindowFlag(Qt.FramelessWindowHint)
        screen = QApplication.screenAt(QCursor.pos()) or QApplication.primaryScreen()
        area = screen.availableGeometry()
        self.setMinimumSize(min(1060,area.width()), min(690,area.height()))
        self.resize(min(1390, area.width()), min(800, area.height()))
        self.move(area.center() - self.rect().center())
        self.winId()
        self.host_window = self.windowHandle()
        self.video.host_window = self.host_window
        self.editor_panel = QWidget()
        self.editor_panel.setObjectName("editorPanel")
        self.stack.addWidget(self.editor_panel)

        self.profile = Profile(RELEASE.parent.parent)
        from studio_theme import install_theme
        install_theme(self.profile.root)
        try:
            self.profile.migrate_translation()
        except (OSError,ValueError) as exc:
            QMessageBox.warning(self,"Cập nhật thiết lập dịch",str(exc))
        from web_sessions import WebChecks
        import web_pool
        try:
            web_pool.start_desktop(RELEASE.parent.parent,RELEASE)
            QApplication.instance().aboutToQuit.connect(web_pool.stop_desktop)
        except OSError:
            web_pool.shutdown()
        self.web_checks = WebChecks(self.profile,self.packet.emit)
        self.models = Models(RELEASE.parent.parent, self.profile, self.packet.emit)
        from speech_jobs import SpeechJobs
        self.speech_packet.connect(self.apply_state,Qt.QueuedConnection)
        self.speech_jobs = SpeechJobs(RELEASE.parent.parent,self.profile,self.speech_packet.emit)
        from system_limits import space_gate
        self.storage_gate = space_gate(self)
        self.speech_jobs.ask_space = self.storage_gate.ask
        self.agent = Agent(self)
        self.view = {}
        self.pending = []
        self.project = project
        self.stopping = self.ended = False
        self.packet.connect(self.apply_state)
        from edit_session import EditSession
        self.edit_session=EditSession(self,RELEASE/"SD Studio.exe")
        self.editor_panel.installEventFilter(self)
        QApplication.instance().desktop_command = self.dispatch
        self.stack.setCurrentWidget(self.projects)
        self.nav["Edit Video"].setChecked(True)
        from desktop_metrics import Metrics
        self.metrics = Metrics()
        self.usage_timer = QTimer(self, interval=2000)
        self.usage_timer.timeout.connect(self.refresh_usage)
        QTimer.singleShot(0, self.initialize_workspace)

    def initialize_workspace(self):
        if self.stopping:
            return
        self.packet.emit(dict(page="Edit Video", editor=False, maximized=self.isMaximized(),
                              assistant=self.profile.read("assistant-enabled")=="1"))
        self.refresh_usage()
        self.usage_timer.start()

    def refresh_usage(self):
        self.receive_state(self.metrics.sample())

    def eventFilter(self, obj, event):
        if obj is getattr(self, "editor_panel", None) and event.type() in (QEvent.Resize, QEvent.Show):
            self.viewport()
        return super().eventFilter(obj, event)

    def viewport(self):
        self.edit_session.viewport()

    def dispatch(self, command):
        if command in ("Giao diện","Dọn rác","Cập nhật","Hỗ trợ","Account"):
            dialogs=self.__dict__.setdefault("_system_dialogs",{})
            if command in dialogs:
                dialog=dialogs[command]
                dialog.raise_()
                dialog.activateWindow()
                return
            if command=="Giao diện":
                from studio_theme import Appearance
                dialog=Appearance(self)
            elif command=="Dọn rác":
                from studio_storage import StorageDialog
                dialog=StorageDialog(self)
            else:
                from system_dialogs import AccountDialog, SupportDialog, UpdateDialog
                cls = {"Cập nhật":UpdateDialog, "Hỗ trợ":SupportDialog, "Account":AccountDialog}[command]
                dialog = cls(self, RELEASE.parents[1])
            dialogs[command]=dialog
            dialog.finished.connect(lambda *_:dialogs.pop(command,None))
            dialog.setAttribute(Qt.WA_DeleteOnClose)
            dialog.open()
            return
        if command=="settings-get":
            QTimer.singleShot(0, lambda:self.packet.emit(dict(
                engineDefaults={},videoFolder=self.profile.defaults["video-download"],
                mangaFolder=self.profile.defaults["manga-download"])))
            return
        if command=="refresh":
            self.edit_session.refresh()
            return
        if command.startswith(("open ","open-key ","new ")):
            try:
                action,encoded=command.split(" ",1)
                self.edit_session.open(Path(base64.b64decode(encoded,validate=True).decode()),action=="new",with_key=action=="open-key")
            except (OSError,ValueError,TypeError,KeyError,AttributeError) as exc:
                QMessageBox.warning(self,"Edit Video",str(exc))
            return
        if command.startswith(("speech ","recognize ","caption ")):
            self.speech_jobs.command(command)
            return
        if command in ("Kho","Kho video","Kho âm thanh","Kho ảnh","Kho phụ đề") or command.startswith("Kho video "):
            from video_library import Library
            kind={"Kho âm thanh":1,"Kho ảnh":2,"Kho phụ đề":3}.get(command,0)
            self.library_dialog=Library(self,RELEASE,kind)
            if command.startswith("Kho video "):self.library_dialog.focus_export=Path(command[10:])
            self.library_dialog.open()
        elif command=="AI MCP":
            self.agent.command("open")
        elif command.startswith("chat "):
            self.agent.command(command[5:])
        elif command.startswith("settings-web "):
            self.web_checks.command(command)
        elif command=="settings-cancel-probe":
            self.agent.probe_cancel.set()
        elif command.startswith("settings-probe "):
            self.agent.test(command.split(" ",1)[1])
        elif command.startswith("settings-save "):
            try:
                changes = json.loads(base64.b64decode(command.split(" ",1)[1], validate=True))
                self.profile.save(changes)
                self.speech_jobs.reload(changes)
            except (ValueError, OSError, TypeError) as exc:
                self.packet.emit({"settingsError": str(exc)})
                return
            if "catalog-cache-mb" in changes:
                from video_sources import prune_catalog
                prune_catalog(self.profile.root)
            QTimer.singleShot(0, lambda:self.packet.emit(dict(settingsSaved=True,
                settingsAssistant=self.profile.read("assistant-enabled")=="1")))
        elif command in ("settings-resources", "settings-comic-resources"):
            self.open_resources(1 if command == "settings-comic-resources" else -1)
        elif command.startswith("resources "):
            self.models.request(command[10:])
        elif command == "close":
            self.close()
        elif command == "maximize":
            self.showNormal() if self.isMaximized() else self.showMaximized()
        elif command == "minimize":
            self.showMinimized()
        elif command == "drag":
            self.windowHandle().startSystemMove()
        elif command == "fold":
            return
        elif command in ("Kho manga","Soạn lời thoại","Biên tập SRT đa ngôn ngữ") or (command in self.nav and self.nav[command].isCheckable()):
            if not self.view:
                self.pending.append(command)
                return
            self.navigate(command)

    def navigate(self, name):
        if name!="Auto" and getattr(getattr(self,"automation",None),"active",None):return
        self.view.update(editor=self.edit_session.proc is not None,
                         projectPath=str(self.edit_session.path) if self.edit_session.path else None)
        self.view["page"] = name
        self.view["maximized"] = self.isMaximized()
        self.show_page(self.view)
        if name == "Edit Video" and self.editor:
            self.stack.setCurrentWidget(self.editor_panel)
        self.viewport()

    def nativeEvent(self, event_type, message):
        # Windows resize borders for the frameless workspace.
        if sys.platform == "win32" and not self.isMaximized():
            from ctypes.wintypes import MSG
            msg = MSG.from_address(int(message))
            if msg.message == 0x84:  # WM_NCHITTEST
                pos = self.mapFromGlobal(QCursor.pos())
                x = -1 if pos.x() < 5 else 1 if pos.x() >= self.width()-5 else 0
                y = -1 if pos.y() < 5 else 1 if pos.y() >= self.height()-5 else 0
                if x or y:
                    return True, ((13,12,14),(10,1,11),(16,15,17))[y+1][x+1]
        return super().nativeEvent(event_type, message)

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.WindowStateChange and hasattr(self, "zoom"):
            self.zoom.setIcon(self.icon("window/restore" if self.isMaximized() else "window/maximize", "#85e3cc"))

    def apply_state(self, data):
        if "openVideoProject" in data:
            self.projects.file_command("open",data["openVideoProject"])
            return
        if "assistantResult" in data:
            self.agent.task_result(data["assistantResult"])
            return
        if "engineDefaults" in data:
            try:
                self.speech_jobs.defaults(data)
                data["providers"]=[Provider(self.profile,k).metadata() for k in PROVIDERS]
                data["engineDefaults"]["ai-online-order"]=",".join(order(self.profile)) or "off"
                data["engineDefaults"]["ai-local-order"]=",".join(order(self.profile,True))
                self.profile.prepare(data)
            except (ValueError, OSError) as exc:
                data = {"settingsError": str(exc)}
        if "page" in data:
            first = not self.view
            data["mangaRoot"]=str(self.profile.manga_folder())
            self.view = data
            self.navigate(data["page"])
            if first:
                self.edit_session.refresh()
                if self.project:
                    self.projects.file_command("open", self.project)
                pending, self.pending = self.pending, []
                for command in pending:
                    self.dispatch(command)
        else:
            if "settingsSaved" in data and self.view:
                self.agent.refresh()
                self.view["assistant"] = data["settingsAssistant"]
                self.view["mangaRoot"] = data["settingsManga"] = str(self.profile.manga_folder())
            if data.get("closeCancelled"):
                self.stopping = False
            self.receive_state(data)

    def closeEvent(self, event):
        from studio_storage import StorageDialog
        if any(d.task for d in self.findChildren(StorageDialog)):
            event.ignore()
            return
        if hasattr(self,"fast_edit") and not self.fast_edit.leave():
            event.ignore()
            return
        if self.edit_session.proc:
            event.ignore()
            self.edit_session.close_editor()
            return
        if self.comic.production and not self.comic.end_video():
            event.ignore()
            return
        if self.speech_jobs.cancel():
            event.ignore()
            QTimer.singleShot(150,self.close)
            return
        if not self.stopping:
            self.agent.gateway.cancel_own()
            self.agent.invalidate()
            self.stopping = True
            self.usage_timer.stop()
        if self.models.thread and self.models.thread.is_alive():
            self.models.stop.set()
            event.ignore()
            QTimer.singleShot(100, self.close)
            return
        super().closeEvent(event)
        if event.isAccepted():
            self.ended = True
            QApplication.quit()


def main():
    app = application
    if FROZEN and sys.platform == "win32":
        ctypes.windll.kernel32.SetDllDirectoryW(None)
    app.setApplicationName("SD Studio")
    app.setWindowIcon(QIcon(str(RELEASE/"app-icon.ico")))
    app.setQuitOnLastWindowClosed(False)
    project = str(Path(sys.argv[2]).resolve()) if len(sys.argv) == 3 else None
    window = Desktop(project)
    def reveal():
        if loading.isVisible():
            window.showMaximized()
            loading.close()
            loading.timer.stop()
    window.packet.connect(lambda data:reveal() if "page" in data else None)
    def timeout():
        if loading.isVisible():
            loading.close()
            QMessageBox.critical(None,"SD Studio","Không thể khởi tạo không gian làm việc.")
            window.close()
    QTimer.singleShot(45000,timeout)
    if window.view:reveal()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
