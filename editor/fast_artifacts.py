"""Fast Edit per-source generation identity, checkpoints and render-only readiness."""
from pathlib import Path
import hashlib,json,os,shutil,time
from math import ceil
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
    if c.get("ocrNames","recognition_revision" in settings):
        settings["ocr_revision"]=11 if "recognition_revision" in settings and c.get("terms") else 10
        deps=Path(__file__).resolve().parents[1]/"bin/Release/ComicOCR/ocrdeps"
        if getattr(__import__("sys"),"frozen",False):
            deps=Path(__import__("sys").executable).parent/"ComicOCR/ocrdeps"
        settings["ocr_available"]=[(deps/lib).exists() for lib in ("rapidocr_onnxruntime","pypinyin")]
    engine,speaker=speech_source(c)
    settings.update(engine=engine,speaker=speaker)
    if c.get("mode","voiceover")=="voiceover":settings["speech_timing_revision"]=2
    if c.get("mode") in ("review","review_summary"):
        from review_guard import VISUAL_STYLES
        settings["chapter_clock_revision"]=2
        if preference("review-style") in VISUAL_STYLES:
            settings.update(scene_revision=3, flipX=c.get("flipX",False), flipY=c.get("flipY",False))
    if c.get("mode")=="review":settings["review_pacing_revision"]=18
    if c.get("mode")=="review_summary":settings["review_pacing_revision"]=17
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
        self.progress_floor={}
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

    def advanced(self,kind,completed):
        # A replayed checkpoint must not restart the stall clock a second time.
        self.progress_floor[kind]=max(completed,self.progress_floor.get(kind,0))

    def attempt(self,fn):
        high=sum(self.progress_floor.values())
        started=time.monotonic()
        i=0
        while True:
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
                completed=sum(self.progress_floor.values())
                if completed>high:
                    high=completed
                    i=0
                    started=time.monotonic()
                delay=max(min(60,10*2**i),ceil(float(getattr(e,"web_retry_after",0) or 0)))
                if auth or i>=(3 if web else 2) or time.monotonic()-started>=600:
                    self.emit(waiting_for_ai=True,message="Đang chờ AI · Kiểm tra phiên và hạn mức trong Thiết lập chung")
                    raise
                self.emit(message=f"AI tạm gián đoạn · Thử lại sau {delay:g} giây · giữ phần hoàn tất")
                i+=1
                time.sleep(delay)

def import_record_audio(record, raw, base, imports):
    """Materialize a Fast Edit voice track and its revisions without writing into the original project."""
    import tempfile, wave
    from timeline_project import MAX_TIME, Clip, new_id
    from redub_session import merge
    from subtitle_tracks import write_cues
    def ms(value):
        return round(float(value)*1000)
    def local(value):
        if not isinstance(value,str) or not value or "\0" in value:
            raise ValueError("Đường dẫn không hợp lệ.")
        path=Path(value)
        if path.drive.startswith("\\") or (path.drive and not path.is_absolute()):
            raise ValueError("Chỉ hỗ trợ đường dẫn cục bộ.")
        return base/path
    record["source"]=str(local(record["source"]))
    art=raw.get("artifact")
    if not art:
        return 0
    cues=art["cues"]
    rows=[(ms(c["start"]),ms(c["end"]),str(c["text"]).strip()) for c in cues]
    if not rows or any(not (0<=a<b<=MAX_TIME and t) for a,b,t in rows) or rows!=sorted(rows,key=lambda c:c[0]):
        raise ValueError("Mốc câu không hợp lệ.")
    options=record["options"]
    wav,srt=files(options)
    imports.mkdir(parents=True,exist_ok=True)
    root=Path(tempfile.mkdtemp(dir=imports))
    def materialize(name,item,texts):
        path=local(item["path"])
        if path.suffix.lower()!=".wav" or not path.is_file():
            raise ValueError("Không tìm thấy WAV của dự án.")
        with wave.open(str(path),"rb") as w:
            length=round(w.getnframes()*1000/w.getframerate())
            pcm=w.getparams()[:3]==(1,2,24000)
            w.setpos(max(0,w.getnframes()-1))
            if len(w.readframes(1))!=w.getnchannels()*w.getsampwidth():
                raise ValueError("WAV bị thiếu dữ liệu.")
        start=ms(item.get("start",0))
        trim=ms(item.get("trim_in",0))
        speed=float(item.get("speed",1))
        duration=ms(item["duration"]) if item.get("duration") else length-trim
        if not (0<=trim<length<=MAX_TIME and 0<=start<start+duration<=MAX_TIME and .25<=speed<=4):
            raise ValueError("Thời lượng âm lồng không hợp lệ.")
        dest=root/name
        dest.mkdir()
        if pcm and not start and not trim and speed==1 and duration==length:
            shutil.copyfile(path,dest/wav)
        else:
            clip=Clip(new_id(),"",str(path),"audio",duration,start=start,trim=trim,speed=speed,has_audio=True)
            merge([clip],dest/wav,start+duration)
        write_cues(dest/srt,[(a,b,t) for (a,b,_),t in zip(rows,texts)])
        if options["mode"]!="voiceover":
            words="\n\n".join(texts)
            windows=[[a,b,i,i+1] for i,(a,b,_) in enumerate(rows)]
            (dest/"Loi-dan.txt").write_text(words,"utf8")
            (dest/".review-script.json").write_text(json.dumps(dict(start=0,words=words,windows=windows)),"utf8")
            (dest/".review-timing.json").write_text(json.dumps(windows),"utf8")
        if not ready(dest,options):
            raise ValueError("Không thể nhập bản lồng tiếng.")
        saved={}
        Stages(record,dest,saved.update).save("generated")
        return saved["artifact"]
    texts=[t for _,_,t in rows]
    try:
        current=materialize("current",art["narration"],texts)
        info=art.get("_subtitle_dubbing_history") or {}
        bucket=info.get("captions",{}) if isinstance(info,dict) else {}
        entries=bucket.get("entries",[]) if isinstance(bucket,dict) else []
        history=[]
        missing=int(not isinstance(entries,list))
        if missing:entries=[]
        for i,e in enumerate(entries[:1]+entries[1:][-29:]):
            try:
                old=[e["cues"][f"fast-cue-{n}"].strip() for n in range(len(rows))]
                item,=e["voice_items"]
                same=old==texts and all(item.get(k,v)==art["narration"].get(k,v)
                    for k,v in (("path",None),("start",0),("duration",0),("trim_in",0),("speed",1)))
                saved=current if same else materialize(str(i),item,old)
                details=e.get("details")
                history.append(dict(label=str(e.get("title") or "Bản đã lưu"),date=str(e.get("time","")),
                                    texts=old,artifact=saved,voices={},pending=[],kind=str(e.get("kind","")),
                                    details=list(map(str,details)) if isinstance(details,list) else []))
            except (OSError,ValueError,TypeError,KeyError,AttributeError,EOFError,wave.Error,OverflowError,ZeroDivisionError):
                shutil.rmtree(root/str(i),ignore_errors=True)
                missing+=1
        record.update(artifact=current,redub_fast=dict(key=current["key"],history=history,voices={},pending=[]))
        return missing
    except Exception:
        shutil.rmtree(root,ignore_errors=True)
        raise
