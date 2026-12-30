"""Qt settings profile and the text-file compatibility layer for media workers."""
import base64
import hashlib

_LEGACY_REVIEW_HASHES = {'072670967e661c1a136f73cc3346a61f945776e31344bf5fcc473821579a191a',
    'f4c641bc9f3799f501bc255ee67f2009bf7f2b9042c968b098b4fbb080f2bc57'}
import ctypes as ct
import json
import os
import re
from pathlib import Path
from urllib.parse import urlsplit

from PySide6.QtCore import QLockFile, QSaveFile, QSettings, QIODevice
from preference_keys import KEYS

QUALITY = ("best","2160","1440","1080","720","540","480","360")


def protect(text):
    if not text:
        return ""
    class Blob(ct.Structure):
        _fields_ = [("length", ct.c_uint32), ("data", ct.c_void_p)]
    raw = text.encode()
    buf = ct.create_string_buffer(raw)
    src, out = Blob(len(raw), ct.addressof(buf)), Blob()
    if not ct.windll.crypt32.CryptProtectData(ct.byref(src), None, None, None, None, 1, ct.byref(out)):
        raise ct.WinError()
    try:
        return base64.b64encode(ct.string_at(out.data, out.length)).decode()
    finally:
        ct.windll.kernel32.LocalFree(ct.c_void_p(out.data))


def atomic(path, raw):
    if raw is None:
        path.unlink(missing_ok=True)
        return
    f = QSaveFile(str(path))
    if not f.open(QIODevice.WriteOnly) or f.write(raw) != len(raw) or not f.commit():
        raise OSError(f.errorString())


def validate_url(value, capcut=False):
    url = urlsplit(value)
    if (not url.hostname or url.username is not None or url.query or url.fragment
            or url.scheme not in ("http","https") or url.port == 0
            or (not capcut and url.scheme == "http" and url.hostname not in ("localhost","127.0.0.1","::1"))):
        raise ValueError("URL dịch vụ không hợp lệ.")


def chat_model(source, value):
    name = value.lower().strip()
    if not name or len(name)>512 or any(ord(c)<32 for c in value) or re.search(r"(?:^|[/_.-])(?:m2m100|nllb|embeddings?|embed|reranker|rerank|whisper|tts|stable-diffusion|flux|parakeet)(?:$|[/_.-])", name):
        return False
    if source == "openai":
        return not name.startswith(("babbage","davinci","curie","ada","text-")) and not any(
            word in name for word in "embedding whisper tts transcribe realtime moderation dall-e image sora audio search deep-research".split())
    if source == "gemini":
        return not any(word in name for word in "embedding tts image audio live robotics computer-use deep-research".split())
    return True


class Profile:
    def __init__(self, project, local=None):
        local = Path(local or os.environ["LOCALAPPDATA"])
        from studio_preferences import profile_home
        self.root = profile_home(local)
        self.ini = local/"SD Studio"/"preferences.ini"
        self.default_models = project/"AI"/"models"
        config=QSettings(str(self.ini), QSettings.IniFormat)
        stored=config.value("preferences/profile", {})
        self.saved=stored if isinstance(stored,dict) else {}
        self.providers = {}
        self.keys = set(KEYS)
        self.defaults = {"video-download":str(self.root/"Output"),"manga-download":str(self.root/"MangaLibrary")}

    def read(self, key):
        try:
            return (self.root/(key+".txt")).read_bytes().decode("utf-8-sig")
        except FileNotFoundError:
            # Recover only non-secret settings if an older worker file is absent.
            value = self.saved.get(key, "")
            return value if isinstance(value,str) and not key.startswith("assistant-key-") else ""

    def manga_folder(self):
        value=self.read("manga-download").strip() or self.read("manga-library").strip()
        return Path(value) if value and Path(value).is_dir() else self.root/"MangaLibrary"

    def models(self, values=None):
        value = self.read("models-directory") if values is None else values["models-directory"]
        return Path(value) if value and Path(value).is_dir() else self.default_models

    def prepare(self, packet):
        self.providers = {p["id"]:p for p in packet["providers"] if not p["web"]}
        for p in self.providers.values():
            self.keys.update((p["model"],p["secret"]))
            if p["editable"]:
                self.keys.add("assistant-"+p["id"]+"-url")
        # Workers can still modify individual files. Import their latest values
        # on each open, leaving unrelated preferences and credentials untouched.
        values = {k:self.read(k) for k in self.keys if not k.startswith("assistant-key-")}
        for k,v in packet.pop("engineDefaults").items():
            if k.startswith("ai-") or not values[k]:
                values[k] = v
        for k,default in self.defaults.items():
            if not values[k] or not Path(values[k]).is_dir():
                values[k] = default
        q = values["download-quality"].lower().strip().rstrip("p")
        values["download-quality"] = q if q in QUALITY else "best"
        try:
            cache = int(values["catalog-cache-mb"])
        except ValueError:
            cache = 200
        values["catalog-cache-mb"] = str(max(1,min(cache,4096)))
        packet.update(settings=values, whisperRoot=str(self.models(values)))

    def validate(self, changes):
        if not isinstance(changes,dict) or any(k not in self.keys or not isinstance(v,str) for k,v in changes.items()):
            raise ValueError("Thiết lập không hợp lệ.")
        values = {k:self.read(k) for k in self.keys if not k.startswith("assistant-key-")}
        values.update(changes)
        for k,v in changes.items():
            if k=="catalog-cache-mb" and (not v.isdecimal() or not 1<=int(v)<=4096):
                raise ValueError("Bộ nhớ đệm phải từ 1 đến 4096 MB.")
            if k=="download-quality" and v not in QUALITY:
                raise ValueError("Chất lượng video không hợp lệ.")
            if k in (*self.defaults,"models-directory","video-export-folder") and v and v!=self.defaults.get(k) and not Path(v).is_dir():
                raise ValueError("Thư mục chưa tồn tại.")
            if k=="stt-model":
                folder = self.models(values)/("whisper-"+v)
                if v not in ("base","small","medium") or not all((folder/f).is_file() and (folder/f).stat().st_size
                        for f in ("model.bin","config.json","tokenizer.json","vocabulary.txt")):
                    raise ValueError("Model Whisper chưa được cài đầy đủ. Mở Tài nguyên để cài.")
            if k.startswith("ai-") and k.endswith("-profiles") and v:
                cfg=json.loads(v)
                for key,limit in (("accounts",99),("lanes",4)):
                    if not isinstance(cfg,dict) or not isinstance(cfg.get(key),list) or not all(type(n)==int and 1<=n<=limit for n in cfg[key]):
                        raise ValueError("Kiểm tra lại hồ sơ Web.")
            if k.startswith("assistant-key-") and ("\n" in v or "\r" in v):
                raise ValueError("Khóa API không được chứa ký tự xuống dòng.")
            if k.startswith("assistant-") and k.endswith("-url") and v:
                validate_url(v)
            if k in ("voice-rate","voiceover-rate") and v and not -10<=int(v)<=10:
                raise ValueError("Tốc độ giọng đọc phải từ -10 đến 10.")
            if k=="assistant-source" and v:
                p=self.providers.get(v)
                if not p or not chat_model(v,values[p["model"]]) or (p["required"] and not changes.get(p["secret"],"stored" if p["hasKey"] else "").strip()):
                    raise ValueError("Chọn nguồn API hỗ trợ hội thoại trong Cấu hình AI.")
        for prefix in ("voiceover","tts","review"):
            url,flag = prefix+"-capcut-url",prefix+"-capcut-private"
            if prefix=="review":
                if (url in changes and values[url]) or (values["review-voice-engine"]=="capcut" and {url,"review-voice-engine"} & changes.keys()):
                    validate_url(values[url], True)
            elif {url,flag} & changes.keys() and values[flag]=="1":
                validate_url(values[url], True)

    def migrate_translation(self):
        if self.read("review-context-revision")!="219":
            self.save({},migrate="review")
        if self.read("translation-batch-revision") not in ("","0","1"):
            return
        self.save({}, migrate=True)

    def save(self, changes, *, migrate=False):
        self.ini.parent.mkdir(parents=True,exist_ok=True)
        self.root.mkdir(parents=True,exist_ok=True)
        lock = QLockFile(str(self.ini)+".transaction")
        if not lock.tryLock(1000):
            raise OSError("Cửa sổ khác đang lưu thiết lập.")
        try:
            if migrate=="review":
                if self.read("review-context-revision")=="219":
                    return
                old=self.read("review-context").strip().replace("\r\n","\n")
                if hashlib.sha256(old.encode()).hexdigest() in _LEGACY_REVIEW_HASHES:
                    changes["review-context"]=""
                    changes["review-style"]="chinese_movie_story"
            elif migrate:
                if self.read("translation-batch-revision") not in ("","0","1"):
                    return
                if self.read("review-style") in ['chinese_movie_costume', 'chinese_movie_urban', 'chinese_movie_family', 'international_cinema', 'international_television', 'international_comedy', 'international_anime']:
                    changes["review-style"]="chinese_movie_story"
                if self.read("voiceover-web-batch-size") in ("100","30"):
                    changes["voiceover-web-batch-size"]="20"
                if self.read("voiceover-api-batch-size")=="70":
                    changes["voiceover-api-batch-size"]="50"
                if self.read("voiceover-web-browsers")=="4" and self.read("voiceover-web-tabs") in ("","4"):
                    changes["voiceover-web-browsers"]="2"
            self.validate(changes)
            payload = {k:protect(v) if k.startswith("assistant-key-") else v for k,v in changes.items()}
            if migrate=="review":
                payload["review-context-revision"]="219"
            elif migrate:
                payload["translation-batch-revision"]="2"
            previous = {}
            try:
                for k,v in payload.items():
                    path=self.root/(k+".txt")
                    old=path.read_bytes() if path.exists() else None
                    atomic(path,v.encode())
                    previous[path]=old
                # Persist the same profile as the worker files without duplicating API keys.
                config=QSettings(str(self.ini),QSettings.IniFormat)
                profile={k:self.read(k) for k in sorted(self.keys) if not k.startswith("assistant-key-")}
                if migrate:
                    current=config.value("preferences/profile",{})
                    profile={**(current if isinstance(current,dict) else {}),**changes}
                config.setValue("preferences/profile",profile)
                config.sync()
                if config.status()!=QSettings.NoError:
                    raise OSError("Không thể ghi hồ sơ thiết lập.")
                self.saved=profile
            except Exception:
                for path,raw in previous.items():
                    atomic(path,raw)
                raise
        finally:
            lock.unlock()
