"""Audio processing shared by the Qt speech, subtitle and command line entry points."""
from array import array
import html
import json
import os
from pathlib import Path
import re
import subprocess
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
    exe = root/".venv/Scripts/python.exe"
    return str(exe) if exe.is_file() else "python.exe"


def present(path):
    return all((path/f).is_file() and (path/f).stat().st_size for f in ("model.bin","config.json","tokenizer.json","vocabulary.txt"))


class Audio:
    def __init__(self, root, profile, stop=None, report=None):
        self.root, self.profile = root, profile
        self.stop = stop or Event()
        self.report = report or (lambda s: None)

    def check(self):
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
                self.stop.wait(delay)

    def synthesize(self, job, text, stage):
        engine, voice = job["engine"], job["voice"]
        speed,gain,pitch,bass,treble,echo,compression = job["tuning"]
        raw = stage/("take.mp3" if engine in ("edge","google") else "take.wav")
        raw.unlink(missing_ok=True)
        from dubbing_local_voice import use_sherpa, local_runtime
        service = job.get("service","")
        if engine == "piper" and not service:
            service = str(self.profile.models()/"piper-vi")
        native = bool(service) and use_sherpa(engine, Path(service))
        if engine=="piper" and not native:
            model = self.profile.models()/"piper-vi/vi_VN-vais1000-medium.onnx"
            self.run(["piper.exe","--model",model,"--output_file",raw], text+"\n")
        else:
            exe = local_runtime(self.root, engine, python_for(self.root), Path(service) if service else None)
            config = dict(engine=engine,voice=voice,text=text,target=str(raw),rate=speed,volume=gain,
                          service=service,reference=job.get("reference",""),
                          randomVoice=job.get("randomVoice",voice=="__chatterbox_random__"))
            self.run([exe,"-X","utf8",self.root/"editor/studio_tts.py"],json.dumps(config),
                     stream=self.report if engine=="capcut" else None)
        if native:
            speed = gain = 100
        if not raw.exists() or raw.stat().st_size < 45:
            raise RuntimeError("No audio was received. Nguồn giọng không tạo ra âm thanh.")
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
            raw = stage/(name+(".mp3" if mp3 else ".wav"))
            self.ff(*args,raw)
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
            apply("pitch",[f"asetrate={rate}*{factor:.8f}",f"aresample={rate}",f"atempo={1/factor:.8f}"],edge)
        effects = []
        if bass:
            effects.append(f"equalizer=f=120:t=q:w=1:g={bass}")
        if treble:
            effects.append(f"equalizer=f=5000:t=q:w=1:g={treble}")
        if echo:
            effects.append(f"aecho=0.8:0.88:65:{echo*.004:g}")
        if compression:
            effects.append(f"acompressor=threshold=-20dB:ratio={1+compression*.05:g}:attack=15:release=220")
        if job.get("normalize"):
            effects.append("loudnorm=I=-16:TP=-1.5:LRA=11")
        elif bass>0 or treble>0 or echo:
            effects.append("alimiter=limit=0.96")
        if effects:
            apply("effects",effects,edge)
        if edge:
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
            if cues is None:
                args = ["-i",self.take(job,job["text"],stage,1),"-ar","24000","-ac","1"]
            else:
                timeline = stage/"timeline.f32"
                total = round(max(c.end for c in cues)*44100/1000)
                with timeline.open("w+b") as mix:
                    mix.truncate(total*8)
                    for index,cue in enumerate(cues,1):
                        self.report(f"Đang tạo giọng từ SRT · câu {index}/{len(cues)}")
                        take=self.take(job,cue.text,stage,index)
                        self.mix(mix,take,cue,stage,total)
                args = ["-f","f32le","-ar","44100","-ac","2","-i",timeline,"-af","alimiter=limit=0.98:level=0:latency=1"]
            mp3 = path.suffix.lower()==".mp3"
            args += ["-c:a","libmp3lame" if mp3 else "pcm_s16le"]
            if cues and mp3:
                args += ["-b:a","192k"]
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
        exe = ai/"runtime/python/python.exe"
        if vad:
            vad_python = ai/"voice-runtime/Scripts/python.exe"
            self.run([vad_python if vad_python.is_file() else exe,"-I","-B",ai/"detect_speech.py",source,path])
            return
        if language=="auto":
            language=""
        if model not in MODELS or language not in LANG:
            raise ValueError("Ngôn ngữ hoặc model chưa được hỗ trợ.")
        directory = self.profile.models()/("whisper-"+model)
        if not present(directory):
            raise ValueError("Chưa cài Whisper "+model+".")
        self.run([exe,"-I","-B","-X","utf8",self.root/"editor/review_transcribe.py",
                  "--captions" if captions else "--stt",ai,source,path,language],
                 env=dict(os.environ,SD_STT_SKIP_LYRICS="1" if getattr(self,"skip_lyrics",False) else "0",RINACHI_WHISPER_DIR=str(directory),RINACHI_WHISPER_VARIANT=model),stream=stream)
