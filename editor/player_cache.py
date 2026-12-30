"""Discardable HE-AAC seek proxies. The original video stream is copied verbatim."""
from collections import OrderedDict
from hashlib import sha256
import os
from pathlib import Path
import subprocess
from threading import Lock
from uuid import uuid4

from timeline_project import ffmpeg_tool
from rnv import verify

_limit = 2 * 1024**3
_records = OrderedDict()
_guard = Lock()
_locks = [Lock() for _ in range(32)]
_pins = {}


def cache_dir():
    root = Path(os.getenv("SD_STUDIO_QT_VIDEO_TEST_STATE",""))
    if not root.is_absolute():
        from studio_preferences import profile_home
        root = profile_home()
    return root/"Cache"/"native-audio"


def command(args,stopped):
    with subprocess.Popen(args,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE,creationflags=subprocess.CREATE_NO_WINDOW) as p:
        try:
            while not stopped.is_set():
                try:
                    data,error = p.communicate(timeout=.2)
                    if p.returncode:
                        raise ValueError(error.decode("utf8","replace").strip()[-500:] or "Không đọc được luồng âm thanh.")
                    return data
                except subprocess.TimeoutExpired:
                    continue
            raise InterruptedError()
        finally:
            if p.poll() is None:
                p.kill()
                p.communicate()


def prune(folder):
    files = []
    for p in folder.glob("*.mkv"):
        if len(p.stem)!=64 or any(x not in "abcdef0123456789" for x in p.stem):
            continue
        try:
            info = p.stat()
            files.append((info.st_mtime_ns,p,info.st_size))
        except OSError:
            continue
    total=sum(s for _,_,s in files)
    for _,path,size in sorted(files):
        if total<=_limit:
            break
        with _guard:
            if path not in _pins:
                try:
                    path.unlink()
                    total-=size
                except OSError:
                    pass


class PlaybackCache:
    def __init__(self,stopped):
        self.stopped = stopped
        self.pinned = set()
        self.folder = cache_dir()

    def close(self):
        self.stopped.set()
        with _guard:
            for p in self.pinned:
                _pins[p]-=1
                if not _pins[p]:
                    del _pins[p]
            self.pinned.clear()

    def prepare(self,row):
        path = verify(row)
        if row.get("has_audio") is False or self.stopped.is_set():
            return path
        key = (str(path),row["size"],row["mtime_ns"])
        digest = sha256(repr(key).encode("utf8")).hexdigest()
        proxy = self.folder/(digest+".mkv")
        # Serialise duplicate requests from the front decoder and the warmer.
        with _locks[int(digest[:2],16)%len(_locks)]:
            if self.stopped.is_set():
                raise InterruptedError()
            with _guard:
                if key in _records:
                    _records.move_to_end(key)
                    return path
            if not proxy.is_file():
                profile = command([ffmpeg_tool("ffprobe"),"-v","error","-select_streams","a",
                                   "-show_entries","stream=profile","-of","csv=p=0",path],self.stopped)
                if b"HE-AAC" not in profile:
                    with _guard:
                        _records[key] = True
                        if len(_records)>512:
                            _records.popitem(last=False)
                    return path
                self.folder.mkdir(parents=True,exist_ok=True)
                partial = self.folder/(digest+"."+uuid4().hex+".partial.mkv")
                try:
                    command([ffmpeg_tool("ffmpeg"),"-v","error","-nostdin","-xerror","-threads","1",
                             "-i",path,"-map","0:V:0","-map","0:a?","-c:v","copy","-c:a","aac",
                             "-profile:a","aac_low","-b:a","160k","-sn","-dn",partial],self.stopped)
                    verify(row)
                    if partial.stat().st_size<1024:
                        raise ValueError("Tệp âm thanh xem trước không hợp lệ.")
                    if not proxy.is_file():
                        os.replace(partial,proxy)
                finally:
                    partial.unlink(missing_ok=True)
            with _guard:
                if self.stopped.is_set():
                    raise InterruptedError()
                if proxy not in self.pinned:
                    _pins[proxy]=_pins.get(proxy,0)+1
                    self.pinned.add(proxy)
            prune(self.folder)
            return proxy
