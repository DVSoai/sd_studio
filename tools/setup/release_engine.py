"""Per-user SD Studio updates. No executable code is loaded from an unsigned feed."""
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import re
import shutil
import stat
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import zipfile

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature

APP="bin/Release/SD Studio.exe"
SIGNED=".release.signed"
CORE=("runtime","studio")
EXTRA={
    "vieneu": ("AI/runtime/vieneu","AI/voice-runtime"),
    "local-tts312": ("AI/runtime/local-tts312",),
    "vision": ("AI/runtime/llama",),
    "cuda": ("bin/Release/SDStudioRuntime/stt/lib/nvidia",),
}
BLOCK=1024**2
MAX_MANIFEST=32*BLOCK


class Cancelled(Exception):
    pass


def check_path(name):
    path=PureWindowsPath(name)
    if (path.drive or path.root or not path.parts or path.as_posix()!=name
            or any(p in (".","..") or ":" in p or p.endswith((" ",".")) or os.path.isreserved(p)
                   for p in path.parts)):
        raise ValueError("Đường dẫn không an toàn trong gói cài.")
    return name


def version(name):
    if not re.fullmatch(r"\d{1,8}(?:\.\d{1,8}){3}",name):
        raise ValueError("Phiên bản không hợp lệ.")
    return tuple(map(int,name.split(".")))


def verify(raw, public):
    try:
        Ed25519PublicKey.from_public_bytes(public).verify(raw[:64],raw[64:])
    except InvalidSignature as exc:
        raise ValueError("Chữ ký bản phát hành SD Studio không hợp lệ.") from exc
    doc=json.loads(raw[64:])
    if doc["product"]!="SD Studio" or doc["format"]!=1:
        raise ValueError("Sai định dạng bản phát hành.")
    version(doc["version"])
    packages=doc["packages"]
    if not set(CORE)<=packages.keys()<=set(CORE)|set(EXTRA) or APP not in packages["studio"]["files"]:
        raise ValueError("Danh mục gói cài không hợp lệ.")
    seen=set()
    for name,group in packages.items():
        check_path(group["path"])
        if not 0<group["size"]<=8*1024**3 or not 0<group["unpacked"]<=16*1024**3:
            raise ValueError("Dung lượng gói cài không hợp lệ.")
        total=0
        for filename,(size,sha) in group["files"].items():
            check_path(filename)
            if (filename.casefold() in seen or size<0 or not re.fullmatch("[a-f0-9]{64}",sha)
                    or filename.casefold().startswith("ai/models/")):
                raise ValueError("Danh sách tệp không hợp lệ.")
            if name in EXTRA and not any(filename.startswith(d+"/") for d in EXTRA[name]):
                raise ValueError("Thư viện ở sai thư mục.")
            seen.add(filename.casefold())
            total+=size
        if total!=group["unpacked"]:
            raise ValueError("Kích thước tệp đã giải nén không hợp lệ.")
    return doc


def valid_url(value):
    u=urllib.parse.urlsplit(value)
    if (not u.hostname or u.username is not None or u.password is not None
        or not (u.scheme=="https" or (u.scheme=="http" and u.hostname in ("127.0.0.1","::1")))):
        raise ValueError("Máy chủ phát hành phải sử dụng HTTPS.")
    return value


class Redirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        if req.type=="https" and not newurl.startswith("https://"):
            raise ValueError("Chuyển hướng không an toàn.")
        return super().redirect_request(req,fp,code,msg,headers,valid_url(newurl))


def fetch(source,name,offset=0):
    check_path(name)
    if "://" in source:
        url=valid_url(source.rstrip("/")+"/"+name)
        request=urllib.request.Request(url,headers={"Range":f"bytes={offset}-"} if offset else {})
        return urllib.request.build_opener(Redirect()).open(request,timeout=20 if name.endswith(".zip") else 6)
    if not source or not Path(source).is_absolute():
        raise ValueError("Chưa thiết lập nguồn phát hành của SD Studio.")
    f=(Path(source)/name).open("rb")
    f.seek(offset)
    return f


def safe_dir(path):
    if path.is_symlink() or path.is_junction():
        raise ValueError("Thư mục cài đặt không được là liên kết.")


def file_hash(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def valid_files(root,group,full=False):
    try:
        for name,(size,digest) in group["files"].items():
            if not full and name not in (APP,"bin/Release/SDStudio.Services.exe",
                    "AI/runtime/workers/python.exe","bin/Release/SDStudioRuntime/title_presets.json"):
                continue
            f=root/name
            if not f.is_file() or f.is_symlink() or f.stat().st_size!=size or file_hash(f)!=digest:
                return False
        return True
    except OSError:
        return False


class Updater:
    def __init__(self,root,public,source,report=lambda text,percent:None):
        self.root=Path(root).resolve()
        self.root.mkdir(parents=True,exist_ok=True)
        self.app=self.root/"app"
        self.pending=self.root/"pending"
        self.cache=self.root/"downloads"
        self.public=public
        self.source=source
        self.report=report
        for d in (self.app,self.pending,self.cache):
            safe_dir(d)

    def read(self,folder):
        raw=(folder/SIGNED).read_bytes()
        return verify(raw,self.public)

    def get_archive(self,group):
        self.cache.mkdir(exist_ok=True)
        tmp=self.cache/(group["sha256"]+".part")
        safe_dir(tmp)
        size=group["size"]
        if tmp.exists() and tmp.stat().st_size>size:
            tmp.unlink()
        for attempt in range(2):
            offset=tmp.stat().st_size if tmp.exists() else 0
            if offset<size:
                with fetch(self.source,group["path"],offset) as remote:
                    if offset and getattr(remote,"status",206)!=206:
                        offset=0
                    if offset and hasattr(remote,"headers") and not remote.headers.get("Content-Range","").startswith(f"bytes {offset}-"):
                        raise ValueError("Máy chủ trả sai vị trí tải tiếp.")
                    with tmp.open("ab" if offset else "wb") as f:
                        while chunk:=remote.read(BLOCK):
                            offset+=len(chunk)
                            if offset>size:
                                raise ValueError("Gói tải vượt quá dung lượng đã ký.")
                            f.write(chunk)
                            self.report(f"Đang tải {offset//BLOCK} / {size//BLOCK} MB",int(offset*100/size))
            self.report("Đang xác minh gói cài đặt",0)
            if tmp.stat().st_size!=size:
                raise OSError("Tải gián đoạn. Mở lại để tải tiếp.")
            if file_hash(tmp)==group["sha256"]:
                return tmp
            tmp.unlink()
        raise ValueError("Gói tải sai mã SHA-256. Đã giữ nguyên bản cũ.")

    def extract(self,group,dest):
        if shutil.disk_usage(self.root).free<group["unpacked"]+group["size"]+64*BLOCK:
            raise OSError("Không đủ dung lượng để cài đặt an toàn.")
        archive=self.get_archive(group)
        files=group["files"]
        count=0
        with zipfile.ZipFile(archive) as z:
            if len(z.infolist())!=len(files) or set(z.namelist())!=files.keys():
                raise ValueError("Gói cài thiếu tệp hoặc có tệp lạ.")
            for entry in z.infolist():
                length,sha=files[entry.filename]
                if entry.file_size!=length or stat.S_ISLNK(entry.external_attr>>16):
                    raise ValueError("Tệp nén không hợp lệ.")
                out=dest/entry.filename
                out.parent.mkdir(exist_ok=True,parents=True)
                digest=hashlib.sha256()
                with z.open(entry) as src,out.open("xb") as target:
                    while b:=src.read(BLOCK):
                        digest.update(b)
                        target.write(b)
                        count+=len(b)
                        self.report("Đang giải nén và kiểm tra từng tệp",int(count*100/group["unpacked"]))
                if digest.hexdigest()!=sha:
                    raise ValueError("Tệp không đúng bản đã ký.")
        archive.unlink()

    def component(self,name):
        doc=self.read(self.app)
        group=doc["packages"][name]
        if valid_files(self.app,group,True):
            return
        with tempfile.TemporaryDirectory(dir=self.root,prefix="component-") as tmp:
            stage=Path(tmp)
            self.extract(group,stage)
            self.move_dirs(stage,self.app,EXTRA[name])

    def move_dirs(self,src,dest,dirs):
        undo=[]
        try:
            for directory in dirs:
                old,new=src/directory,dest/directory
                safe_dir(old)
                safe_dir(new)
                if not old.is_dir():continue
                new.parent.mkdir(exist_ok=True,parents=True)
                if new.exists():
                    backup=src/(".old-"+new.name)
                    new.rename(backup)
                    undo.append((backup,new))
                old.rename(new)
                undo.append((new,old))
        except Exception:
            for before,after in reversed(undo):
                before.rename(after)
            raise

    def stage(self,raw,doc,current,repair=False):
        if self.pending.exists():
            saved=self.read(self.pending)
            if version(saved["version"])>version(doc["version"]):
                raise ValueError("Đã có bản cập nhật mới hơn đang chờ.")
            if saved==doc and all(valid_files(self.pending,doc["packages"][k],True) for k in CORE):
                return
            shutil.rmtree(self.pending)
        with tempfile.TemporaryDirectory(dir=self.root,prefix="stage-") as tmp:
            dest=Path(tmp)/"app"
            for k in CORE:
                group=doc["packages"][k]
                if (current and not repair and current["packages"][k]==group and valid_files(self.app,group,True)):
                    if shutil.disk_usage(self.root).free<group["unpacked"]+64*BLOCK:
                        raise OSError("Không đủ dung lượng để cập nhật.")
                    self.report("Giữ lại thư viện đã xác minh",0)
                    for f in group["files"]:
                        (dest/f).parent.mkdir(exist_ok=True,parents=True)
                        shutil.copy2(self.app/f,dest/f)
                else:
                    self.extract(group,dest)
            (dest/SIGNED).write_bytes(raw)
            dest.rename(self.pending)

    def recover(self):
        journal=self.root/".switch"
        if not journal.exists():return
        previous=self.root/"previous"
        safe_dir(previous)
        if self.app.exists():
            # An interruption either preceded the first rename or followed the last one.
            journal.unlink()
            return
        if not previous.is_dir() or not self.pending.is_dir():
            raise OSError("Không đủ dữ liệu để phục hồi bản cũ.")
        self.read(previous)
        self.read(self.pending)
        dirs=json.loads(journal.read_text("utf8"))
        if not set(dirs)<=set(["AI/models",*(d for group in EXTRA.values() for d in group)]):
            raise ValueError("Nhật ký phục hồi không hợp lệ.")
        for d in dirs:
            if (self.pending/d).exists() and not (previous/d).exists():
                (previous/d).parent.mkdir(exist_ok=True,parents=True)
                (self.pending/d).rename(previous/d)
        previous.rename(self.app)
        journal.unlink()

    def activate(self,current):
        doc=self.read(self.pending)
        if current and version(doc["version"])<version(current["version"]):
            raise ValueError("Từ chối hạ phiên bản.")
        if not all(valid_files(self.pending,doc["packages"][k],True) for k in CORE):
            raise ValueError("Bản chờ cài không còn nguyên vẹn.")
        if not current:
            self.pending.rename(self.app)
            return
        previous=self.root/"previous"
        safe_dir(previous)
        if previous.exists():
            self.read(previous)
            if (previous/"AI/models").exists():
                raise OSError("Bản cũ vẫn còn dữ liệu model. Cần kiểm tra trước khi cập nhật.")
            shutil.rmtree(previous)
        dirs=["AI/models"]
        for name,paths in EXTRA.items():
            if current["packages"].get(name)==doc["packages"].get(name):
                dirs.extend(paths)
            elif name in doc["packages"] and any((self.app/path).exists() for path in paths):
                # Only refresh optional runtimes already in use.
                if not valid_files(self.pending,doc["packages"][name],True):
                    with tempfile.TemporaryDirectory(dir=self.root,prefix="component-") as tmp:
                        stage=Path(tmp)
                        self.extract(doc["packages"][name],stage)
                        self.move_dirs(stage,self.pending,paths)
        self.report("Đang chuyển phiên bản và giữ lại model",99)
        journal=self.root/".switch"
        journal.write_text(json.dumps(dirs),"utf8")
        try:
            self.app.rename(previous)
            self.move_dirs(previous,self.pending,dirs)
            self.pending.rename(self.app)
        except Exception:
            self.recover()
            raise
        journal.unlink()

    def update(self,check=False):
        self.recover()
        current=self.read(self.app) if self.app.exists() else None
        if self.pending.exists() and not check:
            self.report("Đang kiểm tra lại bản chờ cài",0)
            try:
                self.activate(current)
            except (ValueError,KeyError):
                # Quarantine a damaged pending update, keeping the installed app usable.
                quarantine=Path(tempfile.mkdtemp(prefix="rejected-",dir=self.root))
                self.pending.rename(quarantine/"pending")
                raise
            return "Đã cập nhật "+self.read(self.app)["version"]
        self.report("Đang kiểm tra bản phát hành",0)
        healthy=current and all(valid_files(self.app,current["packages"][k],check) for k in CORE)
        try:
            with fetch(self.source,"release.signed") as response:
                raw=response.read(MAX_MANIFEST+1)
        except OSError as exc:
            if isinstance(exc,urllib.error.HTTPError):
                exc.close()
            if healthy and not check:return "Đang dùng bản đã xác minh khi ngoại tuyến"
            raise
        if len(raw)>MAX_MANIFEST:raise ValueError("Danh mục quá lớn.")
        self.report("Đang xác minh chữ ký bản phát hành",0)
        doc=verify(raw,self.public)
        if current:
            if version(doc["version"])<version(current["version"]):
                raise ValueError("Từ chối hạ phiên bản.")
            if doc["version"]==current["version"]:
                if doc!=current:raise ValueError("Không cho phép thay gói cùng phiên bản.")
                if healthy:return "Đã xác minh bản mới nhất "+doc["version"]
        self.stage(raw,doc,current,repair=bool(current and not healthy))
        if check and current:
            return "Đã tải và xác minh "+doc["version"]+". Đóng SD Studio rồi mở lại từ lối tắt để cập nhật."
        self.activate(current)
        return "Đã cài SD Studio "+doc["version"]
