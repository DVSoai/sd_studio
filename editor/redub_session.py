"""Immutable, sample-aligned voice edits shared by the two editors. Times in ms."""
from bisect import bisect_right
from dataclasses import asdict, replace
from datetime import datetime
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import wave
from uuid import uuid4

from fast_artifacts import files, speech_source
from speech_master import dialogue_filter, master_pcm
from studio_preferences import preference
from subtitle_tracks import parse_srt, write_cues
from timeline_project import Clip, MAX_TIME, ffmpeg_tool, new_id
from timeline_review import ReviewOptions, render_voice


def is_voice(clip, track):
    return clip.kind == "audio" and bool(clip.voiceover_source_track_id or clip.voiceover_ranges
        or track.name.casefold().startswith(("lồng tiếng", "âm lồng", "review phim", "voiceover", "lời dẫn")))


def is_voice_asset(kind, path, linked):
    if kind != "audio" or not path:
        return False
    normalized = str(path).replace(chr(92), "/").casefold()
    return (path in linked or "/voiceovers/" in normalized or "/filmreview/" in normalized
            or normalized.rsplit("/",1)[-1].startswith(("voiceover_", "voiceover-", "review_unified_", "cue-", "long-tieng-")))


def is_caption(clip, track):
    return (clip.kind == "text" and not (clip.watermark or clip.logo or clip.waveform)
            and (clip.editor_subtitle_path or track.name.casefold().startswith(("phụ đề", "subtitle", "caption", "srt"))))


def ff(*args):
    process = subprocess.run([ffmpeg_tool("ffmpeg"), "-nostdin", "-loglevel", "error", "-y", *map(str,args)],
                             capture_output=True, timeout=600, creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    if process.returncode:
        raise ValueError(process.stderr.decode("utf8","replace")[-450:])
    return process.stdout


def merge(clips, path, duration):
    """Mix in bounded blocks, including gaps. Never modify any source WAV."""
    import numpy as np
    if not 0 < duration <= MAX_TIME:
        raise ValueError("Thời lượng không hợp lệ.")
    with tempfile.TemporaryFile(dir=path.parent) as base:
        size = duration * 48
        base.truncate(size)
        for c in clips:
            if len(clips)>1 and c.muted:
                continue
            effects = c.keys or c.audio_effects or c.audio_tuning or c.base.get("volume",1)!=1
            flatten = bool(effects and (len(clips)>1 or c.start or c.duration!=duration))
            if c.start < 0 or c.end > duration or c.duration <= 0:
                raise ValueError("Mốc âm lồng vượt giới hạn.")
            try:
                stream = wave.open(c.path, "rb")
                if stream.getparams()[:3] != (1,2,24000) or c.speed != 1 or flatten:
                    stream.close()
                    stream = None
            except (wave.Error, EOFError):
                stream = None
            if stream is None:
                tmp = path.with_suffix(".part.wav")
                if flatten:
                    from timeline_render import clip_audio_filters, expression
                    gain = expression(c.keys.get("volume",[]),c.base.get("volume",1))
                    # For a mono take, forcing stereo here would attenuate it by 3 dB.
                    chain = clip_audio_filters(c,24000,export_gain=gain,layer_mp3=True)
                    chain = chain.replace(":channel_layouts=stereo","")
                else:
                    chain = f"atempo={c.speed}" if c.speed!=1 else "anull"
                ff("-ss",c.trim/1000,"-i",c.path,"-af",chain,"-t",c.duration/1000,
                   "-vn","-ar",24000,"-ac",1,"-c:a","pcm_s16le",tmp)
                stream = wave.open(str(tmp),"rb")
            else:
                stream.setpos(min(c.trim*24,stream.getnframes()))
            with stream:
                base.seek(c.start*48)
                left = c.duration*24
                while left:
                    data = stream.readframes(min(65536,left))
                    if not data:
                        break
                    prior = base.read(len(data))
                    mix = np.frombuffer(prior,"<i2").astype("i4") + np.frombuffer(data,"<i2")
                    base.seek(-len(data),1)
                    base.write(np.clip(mix,-32768,32767).astype("<i2").tobytes())
                    left -= len(data)//2
        path.with_suffix(".part.wav").unlink(missing_ok=True)
        base.seek(0)
        with wave.open(str(path),"wb") as out:
            out.setparams((1,2,24000,0,"NONE",""))
            while block := base.read(262144):
                out.writeframesraw(block)


def synthesize(text, spec, room, folder):
    engine, voice, lang, rate = spec
    private = preference("voiceover-capcut-private") == "1"
    url = preference("voiceover-capcut-url") if private and engine == "capcut" else ""
    options = ReviewOptions("manual",lang,"","",voice,lang,engine.removesuffix("-direct"),False,folder,capcut_url=url)
    if engine in ("vieneu","chatterbox"):
        options = replace(options, configured_pacing=True)
        if voice.startswith("profile:"):
            from voice_profiles import profiles
            path = next((p for p,_,_,_ in profiles() if p.parent.name==voice[8:]),None)
            if path is None:
                raise ValueError("Không tìm thấy hồ sơ giọng clone.")
            options = replace(options,reference_audio=str(path),voice="" if engine=="vieneu" else lang)
    if engine in ("piper","kokoro"):
        from dubbing_local_voice import model_directory, synthesize_local, use_sherpa
        if use_sherpa(engine, model_directory(engine)):
            raw = synthesize_local(text,options,folder,rate=rate)
            rate = 100  # Sherpa has already applied the requested speaking speed.
        else:
            raw = render_voice(text,options,folder)
    else:
        raw = render_voice(text,options,folder)
    normal = folder/"normalized.wav"
    ff("-i",raw,"-vn","-ar",24000,"-ac",1,"-c:a","pcm_s16le",normal)
    filters = dialogue_filter(normal,room,rate/100)
    return master_pcm(ff("-i",normal,"-af",filters,"-f","s16le","pipe:1"))[:room*48]


def patch(base, output, rows, indices, voices, gap, progress):
    """Copy the original stream once. Replace only requested slots, in order."""
    with wave.open(str(base),"rb") as src, wave.open(str(output),"wb") as dst:
        dst.setparams(src.getparams())
        def copy_to(limit):
            while src.tell() < limit:
                block = src.readframes(min(limit-src.tell(),65536))
                if not block:
                    raise ValueError("Âm lồng bị thiếu dữ liệu.")
                dst.writeframesraw(block)
        for order,i in enumerate(sorted(indices),1):
            progress(f"Đang tạo lại âm lồng {order}/{len(indices)} · Câu #{i+1}")
            a,b,text = rows[i]
            following = rows[i+1][0] if i+1 < len(rows) else src.getnframes()//24
            extra = max(gap,800) if b-a < 400 else gap
            room = min(b+extra,following,src.getnframes()//24)-a
            if room <= 0 or a*24 < src.tell():
                raise ValueError(f"Câu #{i+1} trùng mốc hoặc ngoài âm lồng.")
            with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
                pcm = synthesize(text,voices[i],room,Path(tmp))[:room*48]
            copy_to(a*24)
            count = max(len(pcm)//2,min(b-a,room)*24)
            dst.writeframesraw(pcm.ljust(count*2,b"\0"))
            src.setpos(a*24+count)
        copy_to(src.getnframes())


def default_voice(options):
    engine,voice = speech_source(options)
    review = options.get("mode","voiceover") != "voiceover"
    rate = options.get("rate") or preference("review-rate" if review else "voiceover-speed")
    prefix = "review-" if review else "voiceover-"
    engine = engine or "capcut"
    local = engine in ("piper","kokoro","chatterbox","vieneu")
    lang = preference(prefix + ("local-language" if local else "online-language")) or "vi"
    if local:
        from dubbing_local_voice import choices
        records = choices(engine)
        supported = {v["language"] for v in records}
        if lang not in supported:
            lang = records[0]["language"]
        if not voice.startswith("profile:"):
            chosen = next((v for v in records if v["id"] == voice and v["language"] == lang), None)
            chosen = chosen or next((v for v in records if v["id"] == voice), None)
            chosen = chosen or next(v for v in records if v["language"] == lang)
            voice,lang = chosen["id"],chosen["language"]
            if engine in ("vieneu","chatterbox") and preference(prefix+"reference-enabled") == "1":
                from voice_profiles import profiles
                ref = preference(prefix+"reference")
                if ref:
                    match = next((p for p,_,_,_ in profiles() if p.resolve() == Path(ref).resolve()),None)
                    if match:
                        voice = "profile:"+match.parent.name
    defaults = {"capcut":"BV074_streaming","edge":"vi-VN-HoaiMyNeural","google":"vi"}
    return engine, voice or defaults.get(engine,""), lang, int(rate) if str(rate).isdigit() and 50<=int(rate)<=150 else 100


class Session:
    """One caption track paired with its voice track, or one Fast Edit record."""
    def __init__(self, owner, track=None):
        self.owner = owner
        self.fast = track is None
        self.source = []
        if self.fast:
            r = self.record = owner.record()
            options = r["options"]
            self.container = r
            self.track_id = "fast"
            self.artifact = r.get("artifact") or {}
            self.folder = Path(self.artifact["directory"])
            self.wav,self.srt = files(options)
            if options["mode"] == "voiceover" and (self.folder/"spoken.srt").is_file():
                self.srt = "spoken.srt"
            self.rows = parse_srt(self.folder/self.srt)
            if options["mode"]!="voiceover":
                from fast_style import review_cues
                self.rows = review_cues(self.folder/self.srt,self.rows)
            if not self.rows:
                raise ValueError("Không có câu phụ đề để sửa.")
            if self.srt != "aligned.srt" and (self.folder/"aligned.srt").is_file():
                self.source = parse_srt(self.folder/"aligned.srt")
            audio = self.folder/self.wav
            with wave.open(str(audio),"rb") as w:
                length = round(1000*w.getnframes()/w.getframerate())
            self.clips = [Clip(new_id(),"",str(audio),"audio",length,has_audio=True)]
            self.duration = max(length,max(b for a,b,t in self.rows))
            self.root = self.folder.parent
            self.title = Path(r["source"]).stem
            self.name = "Phụ đề"
            self.key = self.artifact.get("key")
        else:
            p = owner.project
            self.track_id = track.id
            self.name = track.name
            self.title = p.name
            self.container = p.dubbing_history
            self.root = owner.audio_directory()
            self.texts = sorted([c for c in p.clips if c.track == track.id and c.kind=="text"
                                and not (c.watermark or c.logo or c.waveform)],key=lambda c:c.start)
            self.rows = [(c.start,c.end,c.text) for c in self.texts]
            self.key = [c.id for c in self.texts]
            originals = {t.id for t in p.tracks if t.id!=track.id and ("gốc" in t.name.lower() or "source" in t.name.lower())}
            self.source = [(c.start,c.end,c.text) for c in p.clips if c.track in originals and c.kind=="text"]
            candidates = [c for c in p.clips if is_voice(c,p.find_track(c.track))]
            voice = next((c for c in candidates if c.voiceover_source_track_id == track.id),candidates[0])
            self.lane = p.find_track(voice.track)
            self.clips = [c for c in candidates if c.track==voice.track]
            self.duration = p.duration
            options = {"mode":"review" if "review" in self.lane.name.lower() else "voiceover"}
        self.review = options["mode"]!="voiceover"
        self.default = default_voice(options)
        self.gap = max(0,int(options.get("gap",preference("review-gap-ms" if self.review else "voiceover-gap-ms")) or 0))
        self.bucket = self.container.get("redub_"+self.track_id,{})
        if self.bucket.get("key") != self.key:
            self.bucket = {}
        self.history = self.bucket.get("history",[])
        self.pending = set(self.bucket.get("pending",[]))
        self.redubbed = set(self.bucket.get("redubbed", []))
        self.reasons = {int(k):v for k,v in self.bucket.get("ai_reasons", {}).items()
                        if str(k).isdigit() and 0 <= int(k) < len(self.rows) and isinstance(v,str)}
        self.voices = {int(i):v for i,v in self.bucket.get("voices",{}).items()}
        self.saved = list(self.rows)
        self.base = None
        self.starts = [row[0] for row in self.rows]
        self.source.sort(key=lambda row:row[0])
        self._source_starts = [row[0] for row in self.source]
        self._source_cache = {}
        if not self.history:
            self.history = [self.capture("Bản gốc")]

    def original(self,i):
        a,b,_ = self.rows[i]
        if i not in self._source_cache:
            first = max(0,bisect_right(self._source_starts,a)-2)
            best,word = 0,""
            for x,y,t in self.source[first:first+6]:
                if x >= b:
                    break
                overlap = min(b,y)-max(a,x)
                if overlap > best:
                    best,word = overlap,t
            self._source_cache[i] = word
        return self._source_cache[i]

    def capture(self,label):
        item = dict(label=label, date=datetime.now().strftime("%d/%m %H:%M:%S"),
                    texts=[t for a,b,t in self.saved], pending=sorted(self.bucket.get("pending",[])),
                    redubbed=self.bucket.get("redubbed", []),
                    ai_reasons=self.bucket.get("ai_reasons", {}),
                    voices=self.bucket.get("voices",{}))
        if self.fast:
            item["artifact"] = self.artifact
        else:
            item["audio"] = []
            for c in self.clips:
                empty = Clip(c.id,c.track,c.path,c.kind,c.duration)
                item["audio"].append({k:v for k,v in asdict(c).items() if k in
                    ("id","track","path","kind","duration") or v!=getattr(empty,k)})
        return item

    def prepare(self, scratch):
        if not self.base:
            if len(self.clips)==1:
                c = self.clips[0]
                if not c.trim and not c.start and c.duration==self.duration and c.speed==1:
                    try:
                        with wave.open(c.path,"rb") as w:
                            if w.getparams()[:4]==(1,2,24000,self.duration*24):
                                self.base = Path(c.path)
                                return self.base
                    except (wave.Error,EOFError):
                        pass
            path = scratch/(uuid4().hex+".wav")
            merge(self.clips,path,self.duration)
            self.base = path
        return self.base

    def generate(self, scratch, indices, progress):
        target = scratch/(uuid4().hex+".wav")
        voices = {i:self.voices.get(i,self.default) for i in indices}
        patch(self.prepare(scratch),target,self.rows,indices,voices,self.gap,progress)
        return target

    def fast_copy(self, wav):
        dest = self.root/("redub-"+uuid4().hex[:12])
        dest.mkdir()
        try:
            for name in ("translation.srt","spoken.srt","aligned.srt","Loi-dan.txt",
                         ".review-script.json",".review-timing.json","ocr-names.json"):
                path = self.folder/name
                if path.is_file() and name != self.srt:
                    shutil.copyfile(path,dest/name)
            shutil.copyfile(wav or self.folder/self.wav,dest/self.wav)
            write_cues(dest/self.srt,self.rows)
            if self.review:
                script = json.loads((dest/".review-script.json").read_text("utf8"))
                timing = dest/".review-timing.json"
                spans = json.loads(timing.read_text("utf8")) if timing.exists() else script.get("windows")
                groups = [[] for _ in spans] if spans else [[]]
                for a,b,text in self.rows:
                    i = max(range(len(groups)),key=lambda i:min(b,spans[i][1]+script["start"])-max(a,spans[i][0]+script["start"])) if spans else 0
                    groups[i].append(" ".join(text.split()))
                script["words"] = "\n\n".join(" ".join(part) for part in groups)
                (dest/"Loi-dan.txt").write_text(script["words"],"utf8")
                (dest/".review-script.json").write_text(json.dumps(script,ensure_ascii=False),"utf8")
                from fast_review_check import check_review
                check_review(dest)
            artifact = self.artifact | {"directory":str(dest)}
            (dest/"fast-ai.json").write_text(json.dumps(artifact),"utf8")
            return artifact
        except Exception:
            shutil.rmtree(dest,ignore_errors=True)
            raise

    def commit(self, indices=(), wav=None, restore=None, clear=False):
        history = list(self.history) or [self.capture("Bản gốc")]
        if clear:
            # Clearing history must not save any changes still held in the form.
            self.bucket = dict(self.bucket,key=self.key,history=[self.capture("Bản gốc")])
            self.history = self.bucket["history"]
            self.container["redub_"+self.track_id] = self.bucket
            if self.fast:
                if not self.owner.persist():
                    self.owner.mark(True)
            else:
                self.owner.changed()
            return
        before = self.saved
        if restore is not None:
            state = history[restore]
            if len(state["texts"]) != len(self.rows):
                raise ValueError("Số câu đã thay đổi.")
            restored = [(a,b,t) for (a,b,_),t in zip(self.rows,state["texts"])]
        if self.fast:
            artifact = state["artifact"] if restore is not None else self.fast_copy(wav)
            directory = Path(artifact["directory"])
            if not all((directory/name).is_file() for name in (self.wav,self.srt)):
                raise ValueError("Thiếu tệp của bản đã lưu.")
            self.owner.remember(action="Sửa phụ đề và âm lồng")
            self.artifact = self.record["artifact"] = artifact
            self.folder = directory
            self.clips[0].path = str(directory/self.wav)
            for k in ("result","state","error","project"):
                self.record.pop(k,None)
        else:
            from copy import deepcopy
            p = self.owner.project
            if p.find_track(self.track_id).locked or ((wav or restore is not None) and self.lane.locked):
                raise ValueError("Hãy mở khóa lớp trước khi chỉnh sửa.")
            audio = self.clips
            if restore is not None and any(c.kind=="audio" and c.track==self.lane.id and c not in self.clips for c in p.clips):
                raise ValueError("Lớp âm thanh đã thay đổi.")
            if restore is not None:
                audio = [Clip(**c) for c in state["audio"]]
                if not audio or any(c.kind!="audio" or c.track!=self.lane.id or not Path(c.path).is_file() for c in audio):
                    raise ValueError("Không tìm được âm lồng của phiên bản này.")
            elif wav:
                self.root.mkdir(parents=True,exist_ok=True)
                target = self.root/("Long-tieng-"+uuid4().hex+".wav")
                shutil.copyfile(wav,target)
                audio = [Clip(self.clips[0].id,self.lane.id,str(target),"audio",self.duration,
                              has_audio=True,voiceover_source_track_id=self.track_id,
                              voiceover_ranges=[[a/1000,b/1000] for a,b,_ in self.rows])]
                first = self.clips[0]
                if len(self.clips)==1:
                    audio[0].muted = first.muted
                    if first.start==0 and first.duration==self.duration:
                        audio[0] = replace(first,path=str(target),trim=0,speed=1.,
                            voiceover_source_track_id=self.track_id,voiceover_ranges=audio[0].voiceover_ranges)
            others = [c for c in p.clips if c not in self.clips]
            trial = deepcopy(p)
            trial.clips = deepcopy(others+audio)
            by_id = {c.id:c for c in trial.clips}
            for clip,(_,_,text) in zip(self.texts,restored if restore is not None else self.rows):
                by_id[clip.id].text = text
            trial.validate()
            self.owner.snapshot()
            for c,(_,_,text) in zip(self.texts,restored if restore is not None else self.rows):
                c.text = text
            p.clips = others+audio
            self.clips = audio
        if restore is not None:
            self.rows = restored
            self.pending = set(state["pending"])
            self.redubbed = set(state.get("redubbed", []))
            self.reasons = {int(k):v for k,v in state.get("ai_reasons", {}).items()}
            self.voices = {int(i):v for i,v in state["voices"].items()}
        self.base = None
        self.pending.difference_update(indices)
        self.redubbed.difference_update(self.pending)
        self.redubbed.update(indices)
        for i in indices:
            self.reasons.pop(i,None)
        self.saved = list(self.rows)
        self.bucket = dict(key=self.key, pending=sorted(self.pending), redubbed=sorted(self.redubbed),
                           ai_reasons={str(k):v for k,v in self.reasons.items()},
                           voices={str(k):v for k,v in self.voices.items()})
        label = "Khôi phục" if restore is not None else f"Tạo lại {len(indices)} câu" if wav else "Lưu phụ đề"
        entry = self.capture(label)
        changed = [(a,old,new) for (a,_,old),(_,_,new) in zip(before,self.rows) if old != new]
        entry["details"] = [f"{a//60000:02}:{a//1000%60:02}  «{old[:48]}» → «{new[:48]}»"
                            for a,old,new in changed[:4]]
        if len(changed)>4:
            entry["details"].append(f"… và {len(changed)-4} câu khác")
        entry["kind"] = "redub" if wav else "text"
        history.append(entry)
        self.history = self.bucket["history"] = history[:1]+history[1:][-29:]
        self.container["redub_"+self.track_id] = self.bucket
        if self.fast:
            self.owner.strip.signature = self.owner.strip.rawkey = None
            self.owner.mark()
            self.owner.summary()
            self.owner.label(self.owner.index)
            if not self.owner.persist():
                self.owner.mark(True)
        else:
            self.owner.changed()
