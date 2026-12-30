"""Audio processing shared by the Qt speech, subtitle and command line entry points."""
from array import array
import html
import json
import os
from pathlib import Path
import re
import subprocess
import wave
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from tempfile import TemporaryDirectory, TemporaryFile
from threading import Event, Thread

from subtitle_document import Cue, read_srt, caption_text, stamp

LANG = dict(zip(("", "vi","en","zh","ja","ko","fr","de","es","th","id","ru"),
                ("Tự nhận dạng","Tiếng Việt","Tiếng Anh","Tiếng Trung","Tiếng Nhật","Tiếng Hàn","Tiếng Pháp",
                 "Tiếng Đức","Tiếng Tây Ban Nha","Tiếng Thái","Tiếng Indonesia","Tiếng Nga")))
MODELS = ("small","base","medium")
LOCAL = ("windows","vieneu","piper","kokoro","chatterbox")
EDGE = "tts-edge-accepted-2026-05-20"


class Stopped(Exception):
    pass


def voice_rows(text):
    text = re.sub(r"(?m)(-->\s*\d+:\d+:\d+[,.]\d{3})[ \t]+[^\r\n]*",r"\1",text)
    rows = [Cue(c.start,c.end,html.unescape(re.sub(r"<[^>]+>|\{\\[^}]*\}","",c.text)).strip()) for c in read_srt(text)]
    if any(not row.text for row in rows):
        raise ValueError("Đoạn SRT thiếu lời thoại.")
    return rows


def python_for(root):
    from worker_runtime import worker_python
    return worker_python(root)


def present(path):
    return all((path/f).is_file() and (path/f).stat().st_size for f in ("model.bin","config.json","tokenizer.json","vocabulary.txt"))


def speech_chunks(text, limit=240):
    """Match the online workbench's sentence-first chunking for long prose."""
    for sentence in re.split(r"(?<=[.!?。！？])\s+",text.strip()):
        sentence=sentence.strip()
        while len(sentence)>limit:
            at=sentence.rfind(" ",0,limit+1)
            at=at if at>limit//2 else limit
            yield sentence[:at].strip()
            sentence=sentence[at:].strip()
        if sentence:
            yield sentence


class Audio:
    def __init__(self, root, profile, stop=None, report=None):
        self.root, self.profile = root, profile
        self.stop = stop or Event()
        self.report = report or (lambda s: None)

    def check(self):
        if getattr(self,"abort_batch",None) and self.abort_batch.is_set():
            raise RuntimeError("Đã dừng lô vì một đoạn tạo giọng bị lỗi.")
        if self.stop.is_set():
            raise Stopped("Tác vụ đã được dừng.")

    def run(self, args, data=None, env=None, stream=None):
        self.check()
        with TemporaryFile() as stdin, TemporaryFile() as errors:
            if data:
                stdin.write(data.encode())
                stdin.seek(0)
            with subprocess.Popen(args,stdin=stdin,stdout=subprocess.PIPE,stderr=errors,env=env,
                                  creationflags=subprocess.CREATE_NO_WINDOW) as proc:
                lines = []
                def drain():
                    for raw in proc.stdout:
                        line = raw.decode("utf8","replace").rstrip()
                        if stream:
                            stream(line)
                        else:
                            lines.append(line)
                reader = Thread(target=drain,daemon=True)
                reader.start()
                while proc.poll() is None:
                    if self.stop.wait(.08):
                        proc.kill()
                        proc.wait()
                        break
                reader.join()
                self.check()
                if proc.returncode:
                    errors.seek(0)
                    raise RuntimeError(errors.read().decode("utf8","replace").strip()[-1200:] or "Tác vụ âm thanh thất bại.")
                return "\n".join(lines)

    def ff(self,*args):
        self.run(["ffmpeg.exe","-nostdin","-v","error","-y",*args])

    def take(self,job,text,stage,index):
        import random, math, wave
        online=job["engine"] in ("edge","google","capcut")
        from itertools import count
        for attempt in count():
            self.check()
            try:
                take=self.synthesize(job,text,stage)
                if online and take.suffix.lower()==".wav":
                    with wave.open(str(take),"rb") as wav:
                        remaining=wav.getnframes()*wav.getnchannels()*wav.getsampwidth()
                        audible=False
                        while chunk:=wav.readframes(32768):
                            self.check()
                            remaining-=len(chunk)
                            audible=audible or any(chunk)
                        if remaining or (not audible and job["tuning"][1]>0):
                            raise RuntimeError("The speech take is truncated or contains no audio.")
                return take
            except (RuntimeError,OSError,EOFError,wave.Error) as error:
                if (attempt>=3 and not getattr(self,"auto_speech_recovery",False)) or not online or job.get("preview"):raise
                msg=str(error).casefold()
                if getattr(error,"errno",None)==28 or re.search(r"(?:http|status|mã)[ :]*(400|404|405|413|415|422)\b|no space left|disk full",msg):raise
                if not isinstance(error,(TimeoutError,ConnectionError,EOFError,wave.Error)) and not re.search(
                    r"timed? ?out|timeout|connection (?:reset|closed|aborted)|network is unreachable|temporarily unavailable|http error 5\d\d|\b(?:429|502|503|504)\b|no audio was received|speech take is truncated|edge tts không trả về âm thanh|capcut tts (?:không tạo được|trả về|đóng kết nối)",msg):raise
                try:hint=float(getattr(error,"retry_after",0))
                except (TypeError,ValueError):hint=0
                delay=max(min(60,10*2**min(attempt,3)),min(hint,86400) if math.isfinite(hint) else 0)+random.uniform(0,.5)
                self.report(f"TTS {job['engine']} · thử lại câu {index} sau {math.ceil(delay)} giây. Có thể dừng tác vụ.")
                if not getattr(self,"abort_batch",None):
                    self.stop.wait(delay)
                else:
                    import time
                    deadline=time.monotonic()+delay
                    while time.monotonic()<deadline:
                        self.check()
                        self.stop.wait(max(0,min(.25,deadline-time.monotonic())))

    def synthesize(self, job, text, stage):
        engine, voice = job["engine"], job["voice"]
        speed,gain,pitch,bass,treble,echo,compression = job["tuning"]
        style_filters=[]
        if engine=="vieneu" and voice.startswith("__vieneu_style__:"):
            from dubbing_local_voice import vieneu_catalog
            name=voice.split(":",1)[1]
            style=next((v for v in vieneu_catalog()["styles"] if v["id"]==name),None)
            if not style:raise ValueError("Không có phong cách VieNeu đã chọn.")
            style_filters=style["filters"]
            if name=="horror_story":pitch=max(-8,min(8,pitch-2))
        if job.get("workbench"):
            self.report("Đang kết nối dịch vụ giọng đọc…" if engine=="edge" else
                        "Đang tạo giọng bằng "+{"google":"Google TTS","capcut":"CapCut TTS","vieneu":"VieNeu"}.get(engine,engine)+"…")
        raw = stage/("take.mp3" if engine in ("edge","google") else "take.wav")
        raw.unlink(missing_ok=True)
        from dubbing_local_voice import use_sherpa, local_runtime
        service = job.get("service","")
        if engine == "piper" and not service:
            service = str(self.profile.models()/"piper-vi")
        native = bool(service) and use_sherpa(engine, Path(service))
        if engine=="piper" and not native:
            model = self.profile.models()/"piper-vi/vi_VN-vais1000-medium.onnx"
            self.run([python_for(self.root),"-B","-X","utf8","-m","piper","-m",model,"-f",raw], text+"\n")
        else:
            exe = local_runtime(self.root, engine, python_for(self.root), Path(service) if service else None)
            config = dict(engine=engine,voice=voice,text=text,target=str(raw),rate=speed,volume=gain,
                          service=service,reference=job.get("reference",""),
                          randomVoice=job.get("randomVoice",voice=="__chatterbox_random__"))
            if style_filters:config["deferStyle"]=True
            publish=job.get("preview_ready")
            if publish and engine in ("edge","vieneu","kokoro","piper","chatterbox"):
                config["previewDir"]=str(stage)
            def relay(line):
                if line.startswith("__TTS_PREVIEW__|"):
                    part=stage/line.split("|",1)[1]
                    if publish and part.parent==stage and part.is_file() and not self.stop.is_set():
                        publish(part)
                elif engine=="capcut":
                    self.report(line)
            self.run([exe,"-X","utf8",self.root/"editor/studio_tts.py"],json.dumps(config),
                     stream=relay if publish or engine=="capcut" else None)
        if native:
            speed = gain = 100
        if not raw.exists() or raw.stat().st_size < 45:
            raise RuntimeError("No audio was received. Nguồn giọng không tạo ra âm thanh.")
        if job.get("workbench"):self.report("Đã tổng hợp xong giọng đọc, đang hoàn thiện tệp…")
        edge = engine=="edge"
        def apply(name, filters, mp3=False):
            nonlocal raw
            args = ["-i",raw,"-map","0:a:0","-vn"]
            if filters:
                args += ["-af",",".join(filters)]
            if engine in ("google","capcut"):
                args += ["-ar","24000","-ac","1"]
            args += ["-c:a","libmp3lame" if mp3 else "pcm_s16le"]
            if mp3 and name=="effects":
                args += ["-q:a","2"]
            result = stage/(name+(".mp3" if mp3 else ".wav"))
            self.ff(*args,result)
            raw=result
        if not edge:
            pre = []
            if speed!=100:
                pre.append(f"atempo={speed/100:g}")
            if gain!=100:
                pre.append(f"volume={gain/100:g}")
            if pre or engine=="google":
                apply("adjusted",pre)
        if pitch:
            rate = "44100" if edge else self.run(["ffprobe.exe","-v","error","-select_streams","a:0","-show_entries","stream=sample_rate","-of","csv=p=0",raw])
            factor = 2**(pitch/12)
            if job.get("workbench"):self.report("Đang áp dụng cao độ giọng…")
            preserve=job.get("preserve_formants",False)
            if preserve:
                try:
                    apply("pitch",[f"rubberband=pitch={factor:.8f}:formant=preserved"],edge)
                except RuntimeError as error:
                    if not re.search("no such filter|filter not found",str(error),re.I):raise
                    self.check()
                    preserve=False
            if not preserve:
                apply("pitch",[f"asetrate={rate}*{factor:.8f}",f"aresample={rate}",f"atempo={1/factor:.8f}"],edge)
        effects = list(style_filters)
        if bass:
            effects.append(f"equalizer=f=120:t=q:w=1:g={bass}")
        if treble:
            effects.append(f"equalizer=f=5000:t=q:w=1:g={treble}")
        if echo:
            effects.append(f"aecho=0.8:0.88:65:{echo*.004:g}")
        if compression:
            effects.append(f"acompressor=threshold=-20dB:ratio={1+compression*.05:g}:attack=15:release=220")
        if job.get("normalize"):
            target=float(job.get("loudness_lufs",-16))
            if not -70<=target<=-5:raise ValueError("Mức LUFS nằm ngoài phạm vi.")
            effects.append(f"loudnorm=I={target:g}:TP=-1.5:LRA=11")
        elif bass>0 or treble>0 or echo:
            effects.append("alimiter=limit=0.96")
        if effects:
            if job.get("workbench"):self.report("Đang cân chỉnh âm sắc và âm lượng…")
            apply("effects",effects,edge)
        if edge and not job.get("native_mp3"):
            apply("decoded",[])
        return raw

    def mix(self, mix, take, cue, stage, total):
        offset = round(cue.start*44100/1000)
        capacity = min(round((cue.end-cue.start)*44100/1000),total-offset)
        duration = float(self.run(["ffprobe.exe","-v","error","-show_entries","format=duration","-of","default=noprint_wrappers=1:nokey=1",take]))
        if not 0 < duration < float("inf") or capacity<=0:
            raise ValueError("Thời lượng câu SRT không hợp lệ.")
        slot = (cue.end-cue.start)/1000
        ratio = max(1,duration/slot)
        filters = ["aresample=44100","aformat=sample_fmts=fltp:channel_layouts=stereo"]
        while ratio>2:
            filters.append("atempo=2")
            ratio /= 2
        filters.extend([f"atempo={ratio:.9f}",f"apad=whole_len={capacity}",f"atrim=end_sample={capacity}","asetpts=PTS-STARTPTS"])
        pcm = stage/"cue.s16"
        self.ff("-xerror","-ss","0","-t",f"{max(slot,duration):.9f}","-i",take,"-map","0:a:0","-vn",
                "-ar","44100","-ac","2","-af",",".join(filters),"-f","s16le",pcm)
        if pcm.stat().st_size!=capacity*4:
            raise ValueError("Khoảng thời gian SRT quá ngắn để tạo giọng.")
        mix.seek(offset*8)
        with pcm.open("rb") as audio:
            while block:=audio.read(32768):
                self.check()
                pos = mix.tell()
                current = array("f",mix.read(2*len(block)))
                for i,sample in enumerate(array("h",block)):
                    current[i] += sample/32768
                mix.seek(pos)
                mix.write(current.tobytes())

    def ordered_takes(self,job,texts,stage):
        """Do not share scratch files between sentences. Consumers mix in time order."""
        failed=Event()
        errors=[]
        def make(pair):
            index,text=pair
            dest=stage/str(index)
            dest.mkdir()
            try:
                child=Audio(self.root,self.profile,self.stop,lambda msg: self.report(msg) if "thử lại" in msg else None)
                child.auto_speech_recovery=getattr(self,"auto_speech_recovery",False)
                child.abort_batch=failed
                return child.take(job,text,dest,index)
            except Exception as error:
                errors.append(error)
                failed.set()
                raise
        with ThreadPoolExecutor(max_workers=min(4,len(texts))) as pool:
            # Keep only a small number of tasks in flight, including on Python 3.12.
            pending={}
            try:
                for i in range(len(texts)):
                    self.check()
                    while len(pending)<4 and i+len(pending)<len(texts):
                        n=i+len(pending)
                        pending[n]=pool.submit(make,(n+1,texts[n]))
                    try:
                        take=pending.pop(i).result()
                    except Exception:
                        if errors:raise errors[0]
                        raise
                    self.report(f"Đã tạo xong đoạn {i+1}/{len(texts)}")
                    yield take
            finally:
                failed.set()
                for task in pending.values():task.cancel()

    def join_prose(self,job,texts,stage):
        result=stage/"ordered.wav"
        fmt=None
        with wave.open(str(result),"wb") as dest:
            for take in self.ordered_takes(job,texts,stage):
                with wave.open(str(take),"rb") as source:
                    if fmt is None:
                        fmt=source.getparams()[:3]
                        dest.setparams(source.getparams())
                    if source.getparams()[:3]!=fmt:
                        raise ValueError("Các đoạn giọng không cùng định dạng PCM.")
                    while block:=source.readframes(8192):
                        self.check()
                        dest.writeframesraw(block)
                take.unlink()
        return result

    def export(self, job, path):
        path = Path(path)
        cues = job.get("cues")
        if cues is not None and (not cues or max(c.end for c in cues)>7200000):
            raise ValueError("SRT cần có ít nhất một đoạn và kết thúc trong 2 giờ.")
        if job.get("reference") and not Path(job["reference"]).is_file():
            raise ValueError("Không tìm thấy giọng mẫu.")
        if path.exists():
            raise FileExistsError("Tệp đầu ra đã tồn tại.")
        path.parent.mkdir(parents=True,exist_ok=True)
        with TemporaryDirectory(dir=path.parent,prefix=".sd-voice-") as tmp:
            stage = Path(tmp)
            out = stage/("result"+path.suffix)
            online=job.get("workbench") and job["engine"] in ("edge","google","capcut")
            if cues is None:
                text=job["text"]
                chunks=list(speech_chunks(text)) if online and len(text)>=500 and not job.get("preview_ready") else []
                if len(chunks)>1:
                    take=self.join_prose(job,chunks,stage)
                else:
                    native=job.get("workbench") and job["engine"]=="edge" and path.suffix.lower()==".mp3"
                    take=self.take(dict(job,native_mp3=native),text,stage,1)
                if job.get("workbench") and take.suffix.lower()==path.suffix.lower():
                    self.ff("-xerror","-i",take,"-map","0:a:0","-f","null","-")
                    self.check()
                    take.rename(path)
                    return
                if job.get("workbench"):self.report("Đang chuyển đổi định dạng âm thanh…")
                args = ["-i",take]
                if not job.get("workbench"):args+=["-ar","24000","-ac","1"]
            else:
                timeline = stage/"timeline.f32"
                end_ms = max(c.end for c in cues)
                if "caption_end" in job:
                    end_ms = max(end_ms,job["caption_end"])
                    if end_ms > 7200000:
                        raise ValueError("Mốc kết thúc WAV vượt quá 2 giờ.")
                total = round(end_ms*44100/1000)
                with timeline.open("w+b") as mix:
                    mix.truncate(total*8)
                    takes=self.ordered_takes(job,[cue.text for cue in cues],stage) if online else None
                    try:
                        for index,cue in enumerate(cues,1):
                            self.report(f"Đang tạo giọng từ SRT · câu {index}/{len(cues)}")
                            take=next(takes) if takes else self.take(job,cue.text,stage,index)
                            self.mix(mix,take,cue,stage,total)
                            if takes:take.unlink()
                    finally:
                        if takes:takes.close()
                args = ["-f","f32le","-ar","44100","-ac","2","-i",timeline,"-af","alimiter=limit=0.98:level=0:latency=1"]
            if cues and "caption_end" in job:
                self.report("Đang căn âm thanh theo timeline…")
                args[-1] += f",aresample=24000,apad,atrim=end_sample={24*end_ms}"
                args += ["-ac","1"]
            mp3 = path.suffix.lower()==".mp3"
            args += ["-c:a","libmp3lame" if mp3 else "pcm_s16le"]
            if cues and mp3:
                args += ["-b:a","192k"]
            elif mp3 and job.get("workbench"):
                args += ["-q:a","2"]
            self.ff(*args,out)
            if cues or job["engine"]=="capcut":
                self.ff("-xerror","-i",out,"-map","0:a:0","-f","null","-")
            self.check()
            out.rename(path)

    def virtual_audio(self,source,output):
        """One mono 16 kHz timeline, including silent clips and stream offsets."""
        import wave
        import rnv
        data=rnv.load(source)
        rate=16000
        total=round(data["duration"]*rate)
        if total*2>0xffffffff-44:raise ValueError("Tệp ghép quá dài để tạo WAV. Hãy chia nhỏ danh sách tập.")
        if not any(s.get("has_audio") for s in data["sources"]):
            raise ValueError("Không có tập nào chứa âm thanh.")
        with wave.open(str(output),"wb") as wav:
            wav.setparams((1,2,rate,total,"NONE","not compressed"))
            for i,row in enumerate(data["sources"]):
                self.check()
                end=data["starts"][i+1] if i+1<len(data["starts"]) else data["duration"]
                samples=round(end*rate)-wav.tell()
                if row.get("has_audio") and samples>0:
                    part=output.with_suffix(".pcm")
                    self.ff("-i",rnv.verify(row),"-map","0:a:0","-vn","-af",
                            f"aresample=16000:async=1:first_pts=0,atrim=end_sample={samples}",
                            "-ac","1","-ar","16000","-f","s16le",part)
                    with part.open("rb") as raw:
                        while chunk:=raw.read(131072):
                            self.check()
                            wav.writeframesraw(chunk)
                    part.unlink()
                while wav.tell()<round(end*rate):
                    self.check()
                    wav.writeframesraw(bytes(2*min(65536,round(end*rate)-wav.tell())))

    def recognize(self, source, path, language, model, captions=False, stream=None, vad=False):
        if Path(source).suffix.lower()==".rnv":
            with TemporaryDirectory(dir=Path(path).parent,prefix=".sd-rnv-") as tmp:
                wav=Path(tmp)/"speech.wav"
                self.virtual_audio(source,wav)
                return self.recognize(wav,path,language,model,captions,stream,vad)
        ai = self.root/"AI"
        from stt_runtime import whisper_runtime
        exe, worker, packages = whisper_runtime(self.root)
        if vad:
            self.run([exe,"-I","-B","-X","utf8",worker,"--vad",packages,source,path])
            return
        if language=="auto":
            language=""
        if model not in MODELS or language not in LANG:
            raise ValueError("Ngôn ngữ hoặc model chưa được hỗ trợ.")
        directory = self.profile.models()/("whisper-"+model)
        if not present(directory):
            raise ValueError("Chưa cài Whisper "+model+".")
        self.run([exe,"-I","-B","-X","utf8",worker,
                  "--captions" if captions else "--stt",packages,source,path,language],
                 env=dict(os.environ,SD_STT_SKIP_LYRICS="1" if getattr(self,"skip_lyrics",False) else "0",RINACHI_WHISPER_DIR=str(directory),RINACHI_WHISPER_VARIANT=model),stream=stream)
