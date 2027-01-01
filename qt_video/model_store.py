"""Model inventory, verified downloads and managed removal for the Qt desktop."""
import hashlib
from studio_transport import verified_context, network_diagnostic
from urllib.error import URLError
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import tempfile
from threading import Event, Thread
from urllib.request import Request, urlopen
import uuid

from PySide6.QtCore import QLockFile

CATALOG = json.loads(Path(__file__).with_name("resource_catalog.json").read_text("utf8"))
SHARED = {"1-0":"runtime","1-1":"models/detection","1-2":"models/ocr","1-3":"models/inpainting"}
MARK, MANIFEST = ".rinachi-model", ".rinachi-files"
REV = "89d7a8ead7fc6f9b21236a6c51d3854ccfe0acbf"
EMBED = ("python.zip","https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip",
         "4acbed6dd1c744b0376e3b1cf57ce906f9dc9e95e68824584c8099a63025a3c3",20000000)
MANGA = [
    ("source.zip","https://codeload.github.com/zyddnys/manga-image-translator/zip/"+REV,
     "ddb2fb749acecc990724586e612e4f8f603f1a8fb3fd3aa2909866c0515a5c32",100000000),
    ("pip-25.1.1-py3-none-any.whl","https://files.pythonhosted.org/packages/29/a2/d40fb2460e883eca5199c62cfc2463fd261f760556ae6290f88488c362c0/pip-25.1.1-py3-none-any.whl",
     "2913a38a2abf4ea6b64ab507bd9e967f3b53dc1ede74b01b0931e1ce548751af",4000000),
    ("antlr4-python3-runtime-4.9.3.tar.gz","https://files.pythonhosted.org/packages/3e/38/7859ff46355f76f8d19459005ca000b6e7012f2f1ca597746cbcd1fbfe5e/antlr4-python3-runtime-4.9.3.tar.gz",
     "f224469b4168294902bb1efa80a8bf7855f24c99aef99cbefc1bcd3cce77881b",200000)
]


def present(path):
    try:
        with path.open("rb") as f:
            return bool(f.read(1))
    except OSError:
        return False


def linked(path):
    try:
        return bool(getattr(path.lstat(),"st_file_attributes",0) & stat.FILE_ATTRIBUTE_REPARSE_POINT) or path.is_symlink()
    except FileNotFoundError:
        return False


def managed(folder, entry):
    marker=folder/MARK
    try:
        return (not linked(folder) and not linked(marker)
                and marker.read_text("utf-8-sig").strip()==entry["pkgSource"])
    except (OSError,UnicodeError):
        return False


def size_of(folder):
    total=0
    for base,dirs,files in os.walk(folder):
        dirs[:]=[d for d in dirs if not linked(Path(base)/d)]
        for name in files:
            try:
                total+=(Path(base)/name).stat().st_size
            except OSError:
                pass
    return total


def inspect(root, entry, local, preview=False):
    key=entry["id"]
    path=root/entry.get("pkgFolder","")
    row={k:entry[k] for k in ("id","title","note","source")}
    row.update(path=str(path),ready=False,managed=False,size=0,maximum=entry.get("pkgMaximum",0),status="Đang kiểm tra…")
    if preview:
        return row
    if not row["maximum"]:
        ready=present(root/"silero_vad_v6.onnx")
        return dict(row,ready=ready,status="Sẵn sàng" if ready else "Thiếu tệp")
    required=entry["required"]
    ready=all(present(path/f) for f in required)
    if not ready and key in SHARED:
        for app in ("SD Studio",):
            alt=local/app/"StoryTranslation/Manga"/SHARED[key]
            if all(present(alt/f) for f in required if key!="1-0" or not any(lib in f for lib in ("ctranslate2","sentencepiece"))):
                return dict(row,path=str(alt),ready=True,status="Dùng chung · chỉ đọc",size=size_of(alt))
    status="Có model" if key in ("1-1","1-2","1-3","3-1","4-0") else "Đã cài"
    if not ready:
        status="Thiếu tệp · có thể cài lại" if any((path/f).is_file() for f in required) else "Chưa tải"
    return dict(row,ready=ready,managed=managed(path,entry),size=size_of(path),status=status)


def remove(root, entry):
    folder=root/entry["pkgFolder"]
    if not managed(folder,entry):
        raise ValueError("Chỉ có thể gỡ model do SD Studio cài.")
    files=set(entry["required"])
    manifest=folder/MANIFEST
    if linked(manifest):
        raise ValueError("Danh sách tệp gói là liên kết.")
    if entry["id"] in ("1-0","3-2","5-0") and manifest.exists():
        files.update(manifest.read_text("utf-8-sig").splitlines())
        files.add(MANIFEST)
    paths=[]
    for name in files:
        rel=Path(name)
        if not rel.parts or rel.anchor or ".." in rel.parts or ":" in name:
            raise ValueError("Đường dẫn trong gói không hợp lệ.")
        path=folder
        for part in rel.parts:
            path/=part
            if linked(path):
                raise ValueError("Không thể gỡ model có tệp liên kết.")
        if path.is_dir():
            raise ValueError("Danh sách tệp gói không hợp lệ.")
        paths.append(path)
    for path in paths:
        path.unlink(missing_ok=True)
    (folder/MARK).unlink()
    parents={folder}
    for path in paths:
        while path.parent!=folder:
            path=path.parent
            parents.add(path)
    for path in sorted(parents,key=lambda p:len(p.parts),reverse=True):
        if path.is_dir() and not any(path.iterdir()):
            path.rmdir()


class Models:
    def __init__(self, project, profile, emit):
        self.project=project
        self.profile=profile
        self.emit=emit
        self.stop=Event()
        self.thread=None

    def check(self):
        if self.stop.is_set():
            raise InterruptedError("Đã dừng tải.")

    def progress(self, text):
        self.emit({"resourceProgress":text})

    def fetch(self, path, url, expected, limit):
        self.check()
        path.parent.mkdir(parents=True,exist_ok=True)
        total=0
        digest=hashlib.sha256()
        with urlopen(Request(url,headers={"User-Agent":"SD-Studio"}),timeout=30,context=verified_context()) as response, path.open("xb") as out:
            while True:
                self.check()
                chunk=response.read(256*1024)
                if not chunk:
                    break
                total+=len(chunk)
                if total>limit:
                    raise ValueError("Gói vượt quá kích thước cho phép.")
                digest.update(chunk)
                out.write(chunk)
                if total<=len(chunk) or total%(1024*1024)==0:
                    self.progress(f"Đang tải {path.name} · {total/1048576:.1f} MiB")
        if len(expected)==40:  # Git blob identifier of small repository files
            digest=hashlib.sha1(f"blob {total}\0".encode())
            with path.open("rb") as f:
                for chunk in iter(lambda:f.read(262144),b""):
                    digest.update(chunk)
        if not total or digest.hexdigest()!=expected.lower():
            raise ValueError("Không xác minh được tệp "+path.name)
        return total

    def run(self, python, *args):
        self.check()
        with tempfile.TemporaryDirectory() as temp, tempfile.TemporaryFile() as log:
            with subprocess.Popen([python,"-I","-B","-X","utf8",*args],env=dict(os.environ,TMP=temp,TEMP=temp),
                    creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0),stdout=log,stderr=log,stdin=subprocess.DEVNULL) as proc:
                while proc.poll() is None:
                    if self.stop.wait(.2):
                        proc.kill()
                        proc.wait()
                        self.check()
                if proc.returncode:
                    log.seek(max(0,log.tell()-450))
                    raise OSError("Không cài được tài nguyên. "+log.read().decode("utf8","replace"))

    def prepare(self, stage, e):
        editor=self.project/"editor"
        from worker_runtime import worker_python
        if e["id"] in ("1-0","5-0") or e["pkgarchiveHash"]:
            python=worker_python(self.project)
        if e["id"] in ("1-0","5-0"):
            manga=e["id"]=="1-0"
            helper=editor/"manga_resource_runtime.py"
            embedded=stage/"python/python.exe"
            files=[EMBED]+(MANGA if manga else [])
            for name,url,digest,limit in files:
                self.fetch(stage/name,url,digest,limit)
            if manga:
                self.run(python,"-m","pip","--isolated","wheel","--no-cache-dir","--disable-pip-version-check",
                         "--no-build-isolation","--no-deps","--wheel-dir",stage,stage/MANGA[-1][0])
                wheel,=stage.glob("antlr4_python3_runtime-4.9.3-*.whl")
                self.run(python,helper,"unpack",stage,REV)
                self.progress("Đang cài thư viện Manga và PyTorch CPU…")
                self.run(embedded,helper,"pip",stage,"install","--no-cache-dir","--no-compile","--disable-pip-version-check",
                         "--no-warn-script-location","--only-binary=:all:","--target",stage/"site","--retries","2","--timeout","20",
                         "-r",editor/"manga_cpu_requirements.txt",wheel,"torch==2.6.0+cpu","torchvision==0.21.0+cpu",
                         "--extra-index-url","https://download.pytorch.org/whl/cpu")
                self.run(embedded,helper,"probe",stage)
                wheel.unlink()
            else:
                self.run(python,helper,"unpack-python",stage)
                self.run(embedded,helper,"probe-python",stage)
            for name,*_ in files:
                (stage/name).unlink()
        elif e["pkgarchiveHash"]:
            archive=stage/"download.tar.bz2"
            self.fetch(archive,e["pkgSource"],e["pkgarchiveHash"],e["pkgMaximum"])
            self.run(python,editor/"resource_archive.py",archive,stage,e["pkgarchivePrefix"],str(e["pkgMaximum"]))
            archive.unlink()
        else:
            remaining=e["pkgMaximum"]
            for f in e["files"]:
                remaining-=self.fetch(stage/f["path"],f["url"],f["sha"],remaining)
            if e["id"]=="0-2":
                ref=stage/e["required"][-1]
                ref.parent.mkdir(parents=True,exist_ok=True)
                ref.write_text("ceff0d0749bfb3fa2d61149794ec6feef0d1e1ae")
            return
        names=[str(f.relative_to(stage)) for f in stage.rglob("*") if f.is_file()]
        (stage/MANIFEST).write_text("\n".join(names),encoding="utf8")

    def install(self, root, e):
        target=root/e["pkgFolder"]
        stage=Path(tempfile.mkdtemp(prefix=".tai-",dir=root))
        backup=None
        try:
            self.prepare(stage,e)
            self.check()
            if not all(present(stage/f) for f in e["required"]):
                raise OSError("Gói chưa chứa đủ các tệp cần thiết.")
            (stage/MARK).write_text(e["pkgSource"],encoding="utf8")
            if target.exists():
                if all(present(target/f) for f in e["required"]):
                    return "Đã có "+e["pkgName"]
                if linked(target):
                    raise ValueError("Thư mục model là liên kết.")
                backup=target.with_name(target.name+"-truoc-khi-cai-"+uuid.uuid4().hex)
                target.rename(backup)
            try:
                stage.rename(target)
            except Exception:
                if backup and not target.exists():
                    backup.rename(target)
                raise
            return "Đã cài "+e["pkgName"]+(" · Bản cũ được lưu tại "+str(backup) if backup else "")
        finally:
            if stage.exists():
                shutil.rmtree(stage)

    def execute(self, root, request, *, local_only=False):
        action,_,ids=request.partition(" ")
        catalog={e["id"]:e for e in CATALOG if e.get("pkgMaximum")}
        if action not in ("install","remove") or not set(ids.split(","))<=catalog.keys():
            raise ValueError("Lệnh không hợp lệ.")
        root.mkdir(parents=True,exist_ok=True)
        lock=QLockFile(str(root/".sd-install.lock"))
        lock.setStaleLockTime(0)
        if not lock.tryLock(0):
            raise OSError("Tài nguyên đang được xử lý.")
        try:
            packages=[catalog[key] for key in dict.fromkeys(ids.split(","))]
            if action=="install":
                from worker_runtime import ensure_component, installed_launcher
                if installed_launcher(self.project):
                    needs = {"0-2": "vieneu", "3-0": "local-tts312", "6-0": "vision"}
                    # Older Piper/Kokoro packs use workers, Sherpa packs use Python 3.12.
                    for entry in packages:
                        if entry["id"] in ("3-1", "3-2") and any(f in entry["required"] for f in ("tokens.txt","model.int8.onnx")):
                            needs[entry["id"]] = "local-tts312"
                    for name in dict.fromkeys(needs[e["id"]] for e in packages if e["id"] in needs):
                        self.check()
                        ensure_component(self.project,name,self.progress)
                    if any(e["pkgFolder"].startswith("whisper-") for e in packages):
                        import ctypes
                        try:
                            if ctypes.WinDLL("nvcuda.dll", winmode=0x800).cuInit(0)==0:
                                ensure_component(self.project,"cuda",self.progress)
                        except OSError:
                            self.progress("Chưa có CUDA. Whisper vẫn chạy được bằng CPU.")
                if local_only:
                    packages=[e for e in packages if not all(present(root/e["pkgFolder"]/f) for f in e["required"])]
                else:
                    packages=[e for e in packages if not inspect(root,e,self.profile.ini.parent.parent)["ready"]]
                required=sum(e["pkgMaximum"] for e in packages)
                if required>shutil.disk_usage(root).free:
                    error=OSError("Không đủ dung lượng trống để tải.")
                    error.required_bytes=required
                    raise error
            messages=[]
            for e in packages:
                self.check()
                if action=="install":
                    messages.append(self.install(root,e))
                else:
                    remove(root,e)
                    messages.append("Đã gỡ "+e["pkgName"])
            return " · ".join(messages) or "Tài nguyên đã có."
        finally:
            lock.unlock()

    def request(self, request):
        if request=="cancel":
            self.stop.set()
            return
        if self.thread and self.thread.is_alive():
            return
        self.stop.clear()
        root=self.profile.models()
        local=self.profile.ini.parent.parent
        def work():
            state={"root":str(root)}
            try:
                if request=="list":
                    self.emit({"resourceState":dict(state,checking=True,entries=[inspect(root,e,local,True) for e in CATALOG])})
                else:
                    state["message"]=self.execute(root,request)
            except (URLError,ConnectionError,TimeoutError) as exc:
                state["message"]="Không tải được tài nguyên · "+network_diagnostic(exc)
            except Exception as exc:
                from system_limits import full_disk
                if request.startswith("install ") and full_disk(exc) and not self.stop.is_set():
                    state.update(spaceRetry=request,requiredBytes=getattr(exc,"required_bytes",0))
                state["message"]=str(exc)
            try:
                state["entries"]=[inspect(root,e,local) for e in CATALOG]
            except OSError as exc:
                state["message"]=str(exc)
            self.emit({"resourceState":state})
        self.thread=Thread(target=work,name="SD models")
        self.thread.start()


def resource_cli(project,args,stdout=None):
    """Legacy callers wait for this separate Qt process before resuming their job."""
    import base64
    from profile_store import Profile
    from PySide6.QtCore import QObject, Signal, Qt
    from PySide6.QtWidgets import QApplication, QMessageBox, QProgressDialog
    profile=Profile(project)
    if args[0]=="--install-whisper-base" and len(args)==2:
        try:
            result=Models(project,profile,lambda _:None).execute(Path(args[1]),"install 2-0")
            if stdout is not None:
                os.write(stdout,(result+"\n").encode())
            return 0
        except OSError as exc:
            if stdout is not None:
                os.write(stdout,(str(exc)+"\n").encode())
            return 1
        except ValueError:
            return 1
    if len(args)!=3:
        return 2
    class Events(QObject):
        progress=Signal(str)
        done=Signal(str)
    app=QApplication([])
    app.setQuitOnLastWindowClosed(False)
    app.setStyle("Fusion")
    app.setStyleSheet("QWidget{background:#131a27;color:#eef4ff;font:13px 'Segoe UI'}"
                      "QPushButton{background:#273454;border:1px solid #526388;padding:8px 14px;border-radius:7px}"
                      "QPushButton:hover{background:#5058cb}QProgressBar::chunk{background:#6565fa}")
    task=base64.b64decode(args[2]).decode()
    packages=[e for e in CATALOG if e["id"] in args[1].split(",") and e.get("pkgMaximum")]
    if not packages:
        return 2
    text=task+"\n\n"+"\n".join(e["pkgName"] for e in packages)
    text+=f"\n\nCài vào thư mục model cục bộ (tối đa {sum(e['pkgMaximum'] for e in packages)/1000000:.0f} MB) và tiếp tục?"
    if QMessageBox.question(None,"Tài nguyên cho tác vụ đang chờ",text,QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:
        return 1
    events=Events()
    dialog=QProgressDialog("Đang cài tài nguyên cần thiết…","Dừng tải",0,0)
    dialog.setWindowTitle("Trung tâm tài nguyên")
    dialog.setMinimumWidth(540)
    dialog.setWindowModality(Qt.ApplicationModal)
    events.progress.connect(dialog.setLabelText)
    models=Models(project,profile,lambda data:events.progress.emit(data["resourceProgress"]))
    dialog.canceled.connect(models.stop.set)
    def install():
        try:
            models.execute(profile.models(),"install "+args[1],local_only=True)
        except Exception as exc:
            events.done.emit(str(exc))
        else:
            events.done.emit("")
    def finish(error):
        dialog.hide()
        if error and not models.stop.is_set():
            QMessageBox.warning(None,"Trung tâm tài nguyên",error)
        app.exit(int(bool(error)))
    events.done.connect(finish,Qt.QueuedConnection)
    dialog.show()
    Thread(target=install).start()
    return app.exec()
