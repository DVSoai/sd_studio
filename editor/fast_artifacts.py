"""Fast Edit per-source generation identity, checkpoints and render-only readiness."""
from pathlib import Path
import hashlib,json,os,shutil,time
from studio_preferences import preference

INPUTS=set("ocrNames terms start end speed voice lyrics srt autoOnly plot character target language model engine speaker translate local rate mode density gap gender".split())
def speech_source(c):
    dub=c.get("mode","voiceover")=="voiceover"
    engine=c.get("engine") or preference("voiceover-engine" if dub else "review-voice-engine") or preference("tts-engine")
    direct=engine in ("capcut-web","capcut-direct")
    if direct:engine="capcut"
    key="voiceover-local-voice" if engine in ("piper","kokoro","chatterbox","vieneu") else "voiceover-online-voice-"+engine
    speaker=(c.get("speaker") if c.get("engine") else "") or preference(key if dub else "review-voice-id").split("\t")[0] or preference("tts-voice-"+engine).split("\t")[0]
    if engine=="capcut":
        speaker=speaker or "BV074_streaming"
        if not dub and (direct or not preference("review-capcut-url")):engine="capcut-direct"
    return engine,speaker

def fingerprint(job):
    c=job["options"]
    source=Path(job["source"])
    files=[source]
    if source.suffix.lower()==".rnv":
        from rnv import expand
        files.extend(map(Path,expand(source)))
    if c.get("srt"):files.append(Path(c["srt"]))
    elif not c.get("autoOnly"):files.append(source.with_suffix(".srt"))
    def stamp(path):
        if not path.is_file():return str(path),None
        st=path.stat()
        return str(path.resolve()),st.st_mtime_ns,st.st_size
    settings={k:c[k] for k in INPUTS if k in c}
    if c.get("autoOnly") or not (c.get("srt") or source.with_suffix(".srt").is_file()):
        settings["recognition_revision"]=10
        if c.get("ocrNames",True):
            settings["ocr_revision"]=4
            deps=Path(__file__).resolve().parents[1]/"bin/Release/ComicOCR/ocrdeps"
            if getattr(__import__("sys"),"frozen",False):
                deps=Path(__import__("sys").executable).parent/"ComicOCR/ocrdeps"
            settings["ocr_available"]=[(deps/lib).exists() for lib in ("rapidocr_onnxruntime","pypinyin")]
    engine,speaker=speech_source(c)
    settings.update(engine=engine,speaker=speaker)
    if c.get("mode","voiceover")=="voiceover":settings["speech_timing_revision"]=2
    if c.get("mode")=="review":settings["review_pacing_revision"]=14
    if c.get("mode")=="review_summary":settings["review_pacing_revision"]=13
    prefs=["stt-model","stt-language","tts-reference","tts-use-reference","voice-name","ai-online-order"]
    if c.get("mode")=="voiceover":
        prefs+=["voiceover-online-source","voiceover-local-source","voiceover-dialogue-style","voiceover-adaptation","voiceover-context-first","voiceover-context-profiles","voiceover-context-name","voiceover-custom-prompt","voiceover-story-review","voiceover-translate-lyrics","voiceover-cast-presets","voiceover-context","voiceover-glossary","voiceover-speed","voiceover-translation","voiceover-target-language"]
    else:
        prefs+=["review-context","review-style","review-genre","review-pace","review-rate","review-gap-ms","review-pause-ms","review-online-language","review-density","review-ai-source","review-ai-mode","review-reference","review-reference-enabled","review-tone"]
    if engine.startswith("capcut"):prefs+=["voiceover-capcut-url","tts-capcut-url","review-capcut-url"]
    raw=json.dumps(["speech-master-review-v3",settings,[stamp(f) for f in files],[preference(k) for k in prefs]],sort_keys=True)
    return hashlib.sha256(raw.encode()).hexdigest()

def files(c):
    dub=c["mode"]=="voiceover"
    return ("voice.wav" if dub else "Review-phim.wav",
            ("translation.srt" if c.get("translate",True) else "aligned.srt") if dub else "Review-phim.srt")

def ready(folder,c):
    a,s=files(c)
    import wave, re
    try:
        if c.get("voice",True):
            with wave.open(str(folder/a),"rb") as wav:
                frames=wav.getnframes()
                if not frames:return False
                wav.setpos(frames-1)
                if len(wav.readframes(1))!=wav.getsampwidth()*wav.getnchannels():return False
        if c.get("subtitles",True):
            paths=[folder/s]
            if c.get("voice",True) and c["mode"]=="voiceover" and (folder/"spoken.srt").exists():
                paths.append(folder/"spoken.srt")
            for path in paths:
                body=path.read_text("utf-8-sig").strip()
                if not body:return False
                for block in re.split(r"\n[ \t]*\n+",body):
                    rows=block.splitlines()
                    if rows and rows[0].strip().isdigit():rows.pop(0)
                    if len(rows)<2 or not "".join(rows[1:]).strip():return False
                    times=re.fullmatch(r"(\d+):([0-5]\d):([0-5]\d)[,.](\d{3})\s*-->\s*(\d+):([0-5]\d):([0-5]\d)[,.](\d{3}).*",rows[0].strip())
                    if not times:return False
                    vals=tuple(map(int,times.groups()))
                    if vals[:4]>=vals[4:]:return False
        return True
    except (OSError,ValueError,EOFError,wave.Error):return False

class Stages:
    def __init__(self,job,folder,emit):
        self.folder,self.emit,self.job=folder,emit,job
        self.key=fingerprint(job)
        self.done=[]
        self.previous=None
        self.restorable=set()
        record=job.get("artifact") or {}
        if record.get("key")==self.key:
            try:
                path=Path(record["directory"])
                if not path.is_absolute():return
                data=json.loads((path/"fast-ai.json").read_text("utf8"))
                if data["key"]==self.key:self.previous=path;self.restorable=set(data["done"])
            except (OSError,ValueError,KeyError,TypeError):pass

    def save(self,stage):
        if stage not in self.done:self.done.append(stage)
        data=dict(key=self.key,directory=str(self.folder),done=self.done,config={k:v for k,v in self.job["options"].items() if k in INPUTS})
        tmp=self.folder/"fast-ai.tmp"
        tmp.write_text(json.dumps(data,ensure_ascii=False),"utf8")
        os.replace(tmp,self.folder/"fast-ai.json")
        self.emit(artifact=data)

    def restore(self,stage,name):
        if self.previous and stage in self.restorable and (self.previous/name).is_file():
            shutil.copyfile(self.previous/name,self.folder/name)
            self.save(stage)
            return str(self.folder/name)

    def fragment(self,kind,index,identity,ext="wav"):
        digest=hashlib.sha256(json.dumps([self.key,identity],sort_keys=True).encode()).hexdigest()[:24]
        name=f"{kind}-{index}-{digest}.{ext}"
        base=self.folder/"fragments"
        base.mkdir(exist_ok=True)
        dest=base/name
        if not dest.exists() and self.previous:
            src=self.previous/"fragments"/name
            if src.is_file() and src.stat().st_size:
                if ext=="wav":
                    import wave
                    try:
                        with wave.open(str(src),"rb") as audio:
                            if not audio.getnframes():return dest
                            audio.setpos(audio.getnframes()-1)
                            if len(audio.readframes(1))!=audio.getnchannels()*audio.getsampwidth():return dest
                    except (OSError,EOFError,wave.Error):return dest
                tmp=dest.with_suffix(".part")
                shutil.copyfile(src,tmp)
                tmp.replace(dest)
        return dest

    def attempt(self,fn):
        started=time.monotonic()
        for i in range(4):
            try:return fn()
            except Exception as e:
                msg=str(e).lower()
                if any(k in msg for k in ("disk full","no space left","hết dung lượng đĩa")):raise
                if "exceededqpsquota" in msg:
                    self.emit(waiting_for_ai=True,message="CapCut giới hạn tần suất. Hãy đợi rồi tiếp tục phần còn thiếu.")
                    raise
                auth=any(k in msg for k in ("xác minh","hạn mức","quota","sign in","captcha","challenge","session expired","đăng nhập","hết phiên","unauthorized","login required"))
                if not auth and not any(k in msg for k in ("timeout","timed out","temporar","429","503","connection","web")):raise
                web=any(k in msg for k in ("gemini web","chatgpt web","web ai","ai web","gemini-web","chatgpt-web"))
                delay=max(min(60,10*2**i),float(getattr(e,"web_retry_after",0) or 0))
                if auth or i>=(3 if web else 2) or time.monotonic()-started+delay>=600:
                    self.emit(waiting_for_ai=True,message="Đang chờ AI · Kiểm tra phiên và hạn mức trong Thiết lập chung")
                    raise
                self.emit(message=f"AI tạm gián đoạn · Thử lại sau {delay:g} giây · giữ phần hoàn tất")
                time.sleep(delay)
