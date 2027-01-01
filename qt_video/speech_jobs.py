"""Qt dispatch and independent five-item speech queues."""
import base64
import json
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory, gettempdir
from threading import Event, Thread
from uuid import uuid4
import winsound

from ai_api import PROVIDERS, Provider, order
from profile_store import atomic
import speech_catalog as voices
from speech_engine import Audio, EDGE, LANG, LOCAL, MODELS, Stopped, present, python_for, voice_rows
from subtitle_document import read_srt, caption_text, stamp, Cue


def providers(local):
    first = ["m2m100","M2M100"] if local else ["google","Google Dịch"]
    return [first]+[[k,v[0]] for k,v in PROVIDERS.items() if (k in ("lmstudio","ollama"))==local]+[
        ["shared-ai","Theo thứ tự nguồn Cấu hình AI"]]


def routes(root, profile, local, selected, source, *, detect=False):
    choices = dict(providers(local))
    if selected not in choices:
        raise ValueError("Chọn lại nguồn dịch.")
    result = []
    for key in order(profile,local) if selected=="shared-ai" else [selected]:
        route = dict(id=key,Name=choices[key])
        if key=="m2m100":
            if not source and not detect:
                continue
            models = profile.models()
            override = os.getenv("SD_M2M100_DIR")
            cache = Path(os.getenv("HF_HUB_CACHE") or Path(os.getenv("HF_HOME") or Path.home()/".cache/huggingface")/"hub")
            snapshots = cache/"models--facebook--m2m100_418M/snapshots"
            paths = [Path(override)] if override else [models,models/"m2m100_418M",models/"m2m100",*snapshots.glob("*")]
            directory = next((d for d in paths if (d/"sentencepiece.bpe.model").is_file() and
                any((d/f).is_file() for f in ("model.bin","pytorch_model.bin","model.safetensors","model.safetensors.index.json","pytorch_model.bin.index.json"))),None)
            if not directory:
                continue
            python = os.getenv("SD_M2M100_PYTHON")
            if not python and not (directory/"shared_vocabulary.json").is_file():
                from worker_runtime import worker_python
                python = worker_python(root,"local-tts312")
            route.update(source=source,directory=str(directory),python=python or python_for(root))
        elif key!="google" and not key.endswith("-web") and not Provider(profile,key).ready:
            continue
        result.append(route)
    if not result:
        raise ValueError("Chọn ngôn ngữ nguồn khi dùng M2M100." if local and not source else "Kiểm tra Cấu hình AI và Tài nguyên.")
    return result


def reserve(path, suffix, jobs):
    if not path.is_absolute() or not path.stem:
        raise ValueError("Chọn nơi lưu và tên tệp.")
    path.parent.mkdir(parents=True,exist_ok=True)
    used = {Path(j["output"]) for j in jobs}
    for i in range(1,10001):
        target = path.with_name(path.stem+("" if i==1 else f" ({i})")+"."+suffix)
        if target not in used and not target.exists():
            return target
    raise ValueError("Chọn tên tệp khác.")


def transcript(audio, req, target, emit, queued):
    lang, dest = req["language"], req["target"]
    detected, confidence = lang, ""
    def notify(line):
        nonlocal detected, confidence
        if not lang and line.startswith("language "):
            fields = line.split()
            if len(fields)==3:
                detected = fields[1]
                confidence = f" · độ tin cậy {float(fields[2]):.0%}"
        elif line.startswith(("Whisper ","CUDA ")):
            # A failed CUDA pass may already have streamed language and cues.
            # Drop provisional results before CPU repeats the same source.
            if line.startswith("CUDA không khả dụng, thử lại"):
                detected, confidence = lang, ""
                emit(prepare=True)
            match = re.fullmatch(r"Whisper (\w+) · (\w+) · (\d+) CPU",line)
            if match:
                device, kind, count = match.groups()
                logical = os.cpu_count() or 2
                line = (f"Nhận dạng · {device} · {kind} · Luồng CPU {count}/{logical}"
                        f" · dành lại {max(0,logical-int(count))}")
            if queued:
                audio.report(line)
            else:
                emit(message=line)
        elif line.startswith("["):
            emit(partial=line)
    emit(prepare=True,message="Đang nhận dạng "+Path(req["source"]).name+"…")
    with TemporaryDirectory(dir=target.parent,prefix=".sd-stt-") as tmp:
        raw = Path(tmp)/"source.srt"
        audio.skip_lyrics=req.get("skip_lyrics",False)
        checkpoint=None
        rows=[]
        if req.get("routes") and Path(req["source"]).suffix.lower()!=".rnv":
            import hashlib
            media=Path(req["source"]).resolve()
            stat=media.stat()
            key=json.dumps([1,str(media),stat.st_size,stat.st_mtime_ns,lang,req["model"],audio.skip_lyrics,str(target)])
            checkpoint=audio.profile.root/".recovery"/"stt"/(hashlib.sha256(key.encode()).hexdigest()+".json")
            try:
                if checkpoint.stat().st_size<16*1024**2:
                    cached=json.loads(checkpoint.read_text("utf8"))
                    rows=read_srt(cached["srt"])
                    detected=cached["language"]
                    if not isinstance(detected,str):raise ValueError()
            except (OSError,ValueError,TypeError,KeyError,AttributeError):
                rows=[]
                detected=lang
        if rows:
            audio.report("Đang tiếp tục dịch từ bản nhận dạng đã lưu…")
        else:
            audio.recognize(req["source"],raw,lang,req["model"],stream=notify)
            text=raw.read_text(encoding="utf-8-sig")
            rows=read_srt(text)
            if checkpoint and rows:
                try:
                    checkpoint.parent.mkdir(exist_ok=True,parents=True)
                    atomic(checkpoint,json.dumps(dict(srt=text,language=detected),ensure_ascii=False).encode())
                except OSError:
                    audio.report("Không lưu được tiến độ nhận dạng.")
        if not rows:raise ValueError("Không nhận dạng được lời thoại.")
        plain = [f"[{stamp(c.start)} – {stamp(c.end)}] "+c.text.replace("\n"," ") for c in rows]
        normalized=(detected or lang).lower().split("-")[0]
        if req.get("routes") and dest!=normalized:
            audio.report(f"Đang dịch {len(rows)} đoạn…")
            selected=[dict(r,source=normalized) if r["id"]=="m2m100" else r for r in req["routes"]]
            if not normalized and any(r["id"]=="m2m100" for r in selected):
                raise ValueError("Whisper chưa xác định được ngôn ngữ. Hãy chọn ngôn ngữ gốc rồi thử lại.")
            payload = dict(routes=selected,rows=[c.text for c in rows],target=dest,name=LANG[dest],
                           source=normalized,delivery="stt",dialogueSettings=req.get("dialogueSettings"),
                           scope=[str(req["source"]),req["model"],[(c.start,c.end) for c in rows]])
            payload["streamProgress"]=True
            result=[]
            def receive(line):
                if line.startswith("progress "):audio.report(line[9:])
                else:result.append(line)
            audio.run([audio.root/"bin/Release/SD Studio.exe","--translate-batch"],json.dumps(payload),stream=receive)
            response=json.loads("".join(result))
            for msg in response["messages"]:
                audio.report(msg)
            rows = [Cue(c.start,c.end,s) for c,s in zip(rows,response["lines"],strict=True)]
            plain = [s+"\n    → "+c.text for s,c in zip(plain,rows)]
        plain = "\n".join(plain)
        output = Path(tmp)/"output"
        output.write_text(caption_text(rows) if target.suffix==".srt" else plain,encoding="utf-8-sig",newline="\r\n")
        audio.check()
        output.rename(target)
        if checkpoint:
            try:checkpoint.unlink(missing_ok=True)
            except OSError:audio.report("Chưa dọn được bản nhận dạng tạm.")
    emit(saved=True,queuedResult=queued,text=plain,message=f"Đã lưu {len(rows)} đoạn · {detected}{confidence} · {target}")


class Queue:
    def __init__(self, owner, channel):
        self.owner, self.channel = owner, channel
        self.jobs = []
        self.busy = False
        self.stop = Event()

    def emit(self, **data):
        self.owner.emit({self.channel:data})

    def publish(self):
        if self.channel!="caption":
            self.emit(jobs=[{k:v for k,v in j.items() if k!="work"} for j in self.jobs],busy=self.busy,count=self.count)

    @property
    def count(self):
        return sum(j["state"]!="Hoàn tất" for j in self.jobs)

    def control(self, req):
        action = req["action"]
        if action=="stop":
            self.stop.set()
        elif action=="clear" and not self.busy:
            self.jobs.clear()
        elif action=="remove":
            self.jobs[:] = [j for j in self.jobs if j["id"]!=req["id"] or j["state"]=="Đang xử lý"]
        elif action in ("run","one"):
            if not self.busy:
                self.start([j for j in self.jobs if j["state"]!="Hoàn tất" and (action=="run" or j["id"]==req["id"])],True)
        elif action!="clear":
            return False
        self.publish()
        return True

    def add(self, req, name, path, detail, work):
        job = dict(id=uuid4().hex,name=name,output=str(path),detail=detail,work=work,log="",
                   state="Đang chờ",message="Sẵn sàng xử lý")
        if req["action"]=="add":
            self.jobs.append(job)
            self.publish()
            self.emit(queued=True,finished=True,message="Đã thêm vào hàng đợi.")
        else:
            self.start([job],False)

    def start(self, items, queued):
        if not items:
            return
        self.busy = True
        self.stop.clear()
        self.publish()
        if not queued and self.channel=="recognition":
            self.emit(started=True,message="Đang nhận dạng…")
        def execute():
            try:
                for j in items:
                    if queued and self.stop.is_set():
                        break
                    if queued and j not in self.jobs:
                        continue
                    j.update(state="Đang xử lý",message="Đang tạo giọng đọc…" if self.channel=="speech" else "Đang nhận dạng…")
                    self.publish()
                    def report(line):
                        j.update(message=line,log="\n".join((j["log"]+"\n"+line).splitlines()[-500:]))
                        if queued:
                            self.publish()
                        else:
                            self.emit(message=line)
                    try:
                        audio = Audio(self.owner.root,self.owner.profile,self.stop,report)
                        audio.auto_speech_recovery=queued
                        from system_limits import full_disk
                        while True:
                            if self.stop.is_set():
                                raise Stopped("Tác vụ đã được dừng.")
                            try:
                                j["work"](audio)
                                break
                            except Exception as exc:
                                ask=getattr(self.owner,"ask_space",None)
                                if not ask or not full_disk(exc) or isinstance(exc,Stopped):
                                    raise
                                report("Tạm dừng · Hết dung lượng")
                                directory=Path(j["output"]).parent if j["output"] else gettempdir()
                                if not ask(directory,exc,self.stop):
                                    self.stop.set()
                                    raise Stopped("Đã dừng do thiếu dung lượng.") from exc
                                report("Đã kiểm tra dung lượng · Thử lại tác vụ hiện tại")
                        j.update(state="Hoàn tất",work=None)
                        message = (("Đã tạo tệp: " if self.channel=="speech" else "Đã lưu tệp ")+j["output"] if j["output"] else "Đã phát câu mẫu.")
                    except Exception as exc:
                        j["state"] = "Đã dừng" if isinstance(exc,Stopped) else "Lỗi"
                        message = str(exc)
                    ok = j["state"]=="Hoàn tất"
                    if queued:
                        report(message)
                        if not ok:
                            self.emit(message=message)
                    elif self.channel=="caption":
                        self.emit(**({"done":True} if ok else {"error":message}))
                    elif self.channel=="speech":
                        self.emit(finished=ok,message=message)
                    else:
                        self.emit(finished=True,**({} if ok else {"message":message}))
            finally:
                self.busy = False
                self.publish()
        Thread(target=execute,daemon=True).start()


class SpeechJobs:
    def __init__(self, root, profile, emit):
        self.root, self.profile, self.emit = root, profile, emit
        self.queues = {k:Queue(self,k) for k in ("speech","recognition","caption")}
        self.data = {}
        self.stt_loaded = False

    def cancel(self):
        active = [q for q in self.queues.values() if q.busy]
        for q in active:
            q.stop.set()
        return bool(active)

    def defaults(self, data):
        data["ttsChoices"] = voices.local_choices(self.root,self.profile)
        data["ttsProfiles"] = voices.profiles(self.profile)
        data["engineDefaults"]["tts-speed"] = str(voices.speed(self.profile))
        url = voices.endpoint(self.profile)
        if url:
            data["engineDefaults"].update({"tts-capcut-private":"1","tts-capcut-url":url})

    def init_tts(self):
        self.data = voices.catalog(self.root,self.profile)
        q = self.queues["speech"]
        q.emit(**self.data)
        q.publish()

    def reload(self,changes):
        if self.data and any(k.startswith("tts-") or k=="voice-name" for k in changes):
            self.init_tts()
        if self.stt_loaded and any(k.startswith("stt-") or k=="subtitle-ai-mode" for k in changes):
            self.init_stt(True)

    def refresh(self,q,r):
        data = self.data
        key = r.get("source") or data["capcut"]
        def work():
            try:
                items = voices.refresh(self.root,self.profile,key)
                if self.data is not data:
                    return
                data["catalog"][key] = items
                if q.channel=="caption":
                    self.caption_voices(q)
                else:
                    q.emit(source=key,voices=items,finished=False,message=f"Đã nạp {len(items)} giọng đọc.")
            except Exception as exc:
                if q.channel=="caption":
                    q.emit(error=str(exc))
                else:
                    q.emit(finished=False,message=str(exc))
        Thread(target=work,daemon=True).start()

    def configured_caption_voice(self):
        data = self.data
        engine = data["engine"]
        if engine in ("local","windows"):
            engine = data["model"]
        elif engine not in ("edge","google"):
            engine = data["capcut"]
        return engine, data["selected"].get(engine,"")

    def caption_voices(self,q):
        data = self.data
        key, ident = self.configured_caption_voice()
        q.emit(capcut=data["catalog"][data["capcut"]],google=data["catalog"]["google"],
               configured=dict(data["catalog"].get(key,())).get(ident,""),clone=key=="profile")

    def command(self, command):
        channel, payload = command.split(" ",1)
        q = self.queues["recognition" if channel=="recognize" else channel]
        try:
            req = json.loads(base64.b64decode(payload,validate=True))
            action = req["action"]
            if channel=="speech" and action=="init":
                self.init_tts()
                return True
            if channel=="speech" and action=="accept":
                voices.save(self.profile,EDGE,"1")
                return True
            if channel=="speech" and action=="select":
                key = req["source"]
                if key in ("edge","google","capcut","capcut-web",*LOCAL) and req["voice"] in dict(self.data["catalog"].get(key,[])):
                    voices.save(self.profile,"tts-voice-"+key,req["voice"])
                return True
            if channel=="caption" and action in ("voices","voice","refresh"):
                self.data = voices.catalog(self.root,self.profile)
                if action=="voices":
                    self.caption_voices(q)
                    return True
            if action=="refresh":
                self.refresh(q,req)
                return True
            if q.control(req):
                return True
            if channel=="recognize" and action in ("init","models"):
                self.init_stt(action=="init")
            elif q.busy and not (channel=="recognize" and action=="add"):
                raise ValueError("Một tác vụ đang chạy.")
            elif action=="add" and q.count>=5:
                raise ValueError("Hàng đợi đã đủ 5 mục.")
            elif channel=="recognize":
                self.recognize(q,req)
            elif channel=="caption":
                self.caption(q,req)
            else:
                self.speak(q,req)
        except Exception as exc:
            if channel=="speech":
                q.emit(finished=False,message=str(exc),missing=str(exc).startswith("Chưa cài đủ tài nguyên"))
            else:
                q.emit(error=str(exc),finished=True)
        return True

    def init_stt(self, full):
        q = self.queues["recognition"]
        data = dict(models={k:present(self.profile.models()/("whisper-"+k)) for k in MODELS})
        if full:
            self.stt_loaded = True
            read = self.profile.read
            folder = read("stt-output")
            if not folder or not Path(folder).is_dir():
                folder = str(self.profile.ini.parent/"SpeechToText/Output")
            data.update(languages=list(LANG.items()),model=read("stt-model") or "small",language=read("stt-language"),
                        folder=folder,mode=read("subtitle-ai-mode") or "online")
            for local,key in ((True,"local"),(False,"online")):
                names=dict(providers(local))
                ranked=list(dict.fromkeys([*order(self.profile,local),*names]))
                data[key]=[[k,names[k]] for k in ranked if k in names]
        q.emit(**data)
        q.publish()

    def recognize(self,q,r):
        source = Path(r["source"])
        if not source.is_file():
            raise ValueError("Không tìm thấy tệp nguồn.")
        vad = r["action"]=="vad"
        suffix = "tsv" if vad else "txt" if r["extension"]=="txt" else "srt"
        path = reserve(Path(r["output"]),suffix,q.jobs)
        if vad:
            def detect(audio):
                with TemporaryDirectory(dir=path.parent) as d:
                    tmp = Path(d)/"out.tsv"
                    audio.recognize(source,tmp,"","base",vad=True)
                    audio.check()
                    tmp.rename(path)
                q.emit(text=path.read_text(encoding="utf-8-sig"),message="Đã lưu "+str(path))
            q.add(r,path.name,path,"",detect)
            return
        if r["model"] not in MODELS or r["language"] not in LANG or r["target"] not in LANG:
            raise ValueError("Chọn lại ngôn ngữ và model.")
        if not present(self.profile.models()/("whisper-"+r["model"])):
            q.emit(missing=True,error="Chưa cài Whisper "+r["model"]+".",finished=True)
            return
        desc = r["model"]+" · "+(r["language"] or "auto")
        if r["target"] and r["target"]!=r["language"]:
            local = r["mode"]=="local"
            try:
                r["routes"] = routes(self.root,self.profile,local,r["provider"],r["language"],detect=True)
            except ValueError as exc:
                q.emit(missing=local and bool(r["language"]),error=str(exc),finished=True)
                return
            from dialogue_translation import settings
            r["dialogueSettings"]=settings(self.profile)
            r["skip_lyrics"]=self.profile.read("voiceover-translate-lyrics")!="1"
            desc += " → "+r["target"]+" · "+dict(providers(local))[r["provider"]]
        else:
            desc += " · Giữ nguyên"
        voices.save(self.profile,"stt-output",str(path.parent))
        q.add(r,source.name,path,desc+"\n"+str(path),lambda a:transcript(a,r,path,q.emit,r["action"]=="add"))

    def speak(self,q,r):
        action = r["action"]
        if action in ("import","plain"):
            srt = action=="import"
            if srt:
                path = Path(r["path"])
                if path.suffix.lower()!=".srt" or path.stat().st_size>450000:
                    raise ValueError("Chọn tệp SRT tối đa 450.000 byte.")
                raw = path.read_bytes()
                body = raw.decode("utf-16" if raw.startswith((b"\xff\xfe",b"\xfe\xff")) else "utf-8-sig")
            else:
                body = r["text"]
            if len(body)>120000:
                raise ValueError("Nội dung vượt quá 120.000 ký tự.")
            cues = voice_rows(body)
            q.emit(srt=srt,text=body if srt else "\n".join(c.text for c in cues),
                   message=f"Đã nhập {len(cues)} đoạn SRT." if srt else "Đã chuyển sang văn bản thường.")
            return
        source, voice = r["source"],r["voice"]
        catalog = dict(self.data["catalog"].get(source,[]))
        if voice not in catalog:
            raise ValueError("Chọn lại giọng đọc.")
        preview = action=="preview"
        text = "Xin chào, đây là giọng nói từ ứng dụng SD Studio" if preview else r["text"]
        if not text.strip() or len(text.strip())>100000:
            raise ValueError("Nội dung phải có từ 1 đến 100.000 ký tự.")
        job = self.voice(source,voice,r.get("language"))
        job.update(text=text.strip(),tuning=list(r["tuning"]),normalize=r.get("normalize"),workbench=True,
                   preserve_formants=bool(r.get("preserve_formants",False)),loudness_lufs=r.get("loudness_lufs",-16))
        if not preview and r.get("srt"):
            job["cues"] = voice_rows(text)
        if preview:
            def play(audio):
                with TemporaryDirectory() as tmp:
                    path = Path(tmp)/"preview.wav"
                    audio.export(dict(job,preview=True),path)
                    import wave
                    with wave.open(str(path)) as w:
                        duration = w.getnframes()/w.getframerate()
                    winsound.PlaySound(str(path),winsound.SND_FILENAME|winsound.SND_ASYNC)
                    try:
                        audio.stop.wait(duration+.1)
                        audio.check()
                    finally:
                        winsound.PlaySound(None,0)
            q.add(r,"Nghe thử","","",play)
            return
        name = r["filename"].strip()
        if not name or re.search(r'[\\/:*?"<>|\x00-\x1f]',name) or not r["folder"]:
            raise ValueError("Tên tệp hoặc thư mục không hợp lệ.")
        path = reserve(Path(r["folder"]).resolve()/name,r["format"].lower(),q.jobs)
        if path.suffix not in (".mp3",".wav"):
            raise ValueError("Chọn WAV hoặc MP3.")
        self.profile.root.mkdir(parents=True,exist_ok=True)
        for k,v in (("folder",str(path.parent)),("filename",Path(name).stem),("format",r["format"])):
            atomic(self.profile.root/("tts-output-"+k+".txt"),v.encode())
        detail = f"{catalog[voice]} · {len(text)} ký tự · {source}\n{path}\n"+" ".join(text.split())[:160]
        q.add(r,path.name,path,detail,lambda a:a.export(job,path))

    def voice(self,engine,voice,language=None):
        reference = ""
        if engine=="profile":
            reference = self.data["references"].get(voice,"")
            if not reference or not Path(reference).is_file():
                raise ValueError("Chọn lại hồ sơ giọng trong Thiết lập chung.")
            if Path(reference).name=="reference.wav" and voice==reference:
                from voice_profiles import resolve_profile
                reference=str(resolve_profile(reference,self.profile.ini.parent/"TTS/create voice")[0])
            engine = self.data["profileEngine"]
            language = self.data["profileLanguage"]
            if engine not in ("vieneu","chatterbox") or language not in (("vi","en") if engine=="vieneu" else dict(voices.LANGUAGES)):
                raise ValueError("Ngôn ngữ chưa được model clone hỗ trợ. Kiểm tra Thiết lập chung → Giọng đọc.")
            voice = ""
        if engine=="edge" and self.profile.read(EDGE)!="1":
            raise ValueError("Hãy xác nhận điều khoản Edge ở TTS.")
        if engine=="chatterbox":
            language = language or self.profile.read("tts-chatter-language") or "en"
        service = self.data.get("endpoint","")
        if engine in ("capcut","capcut-web") and service!=voices.endpoint(self.profile):
            raise ValueError("Hãy tải lại danh sách giọng CapCut.")
        if engine in LOCAL:
            if not voices.installed(self.profile).get(engine):
                raise ValueError("Chưa cài đủ tài nguyên "+engine+".")
            service = str(self.profile.models()/("piper-vi" if engine=="piper" else engine))
        return dict(engine="capcut" if engine=="capcut-web" else engine,
                    voice=language if engine=="chatterbox" else voice,randomVoice=voice=="__chatterbox_random__",
                    reference=reference,service=service)

    def caption(self,q,r):
        if r["action"]=="init":
            q.emit(language=self.profile.read("stt-language"),languages=list(LANG.items()))
            return
        output = Path(r["output"])
        if r["action"]=="recognize":
            model = self.profile.read("stt-model") or "small"
            def recognize(audio):
                with TemporaryDirectory(dir=output.parent) as tmp:
                    staged = Path(tmp)/"captions.srt"
                    audio.recognize(r["media"],staged,r["language"],model,captions=True)
                    audio.check()
                    staged.rename(output)
            q.add(r,output.name,output,"",recognize)
            return
        engine,voice = r["engine"],r["voice"]
        if engine=="configured":
            engine,voice = self.configured_caption_voice()
        job = self.voice(engine,voice)
        from html import unescape
        rows = read_srt(Path(r["path"]).read_text(encoding="utf-8-sig"))
        cues = []
        for row in rows:
            text = unescape(re.sub(r"</?(?:b|i|u|font)\b[^>]*>", "", row.text, flags=re.I)).strip()
            if any(ch.isalnum() for ch in text):
                cues.append(Cue(row.start,row.end,text))
        if not cues:
            raise ValueError("Phụ đề chưa có lời để tạo giọng đọc.")
        if not 50<=r["speed"]<=200:
            raise ValueError("Tốc độ cần từ 50 đến 200%.")
        job.update(cues=cues,caption_end=max(c.end for c in rows),tuning=[r["speed"],100,0,0,0,0,0])
        q.add(r,output.name,output,"",lambda a:a.export(job,output))


def speech_cli(release,args):
    from profile_store import Profile
    from translation_engine import translate
    from textwrap import fill
    root = release.parents[1]
    profile = Profile(root)
    audio = Audio(root,profile)
    flag = args[0]
    if flag=="--timeline-voices":
        return voices.windows()
    source,target = Path(args[1]),Path(args[2])
    if flag=="--test-subtitle-editor":
        rows = read_srt("1\n00:00:00,100 --> 00:00:00,600\nXin chào\nSD Studio")
        output = caption_text([Cue(rows[0].start,800,rows[0].text)])
        if read_srt(output)[0].end!=800:
            raise ValueError("Mốc kết thúc không khớp.")
        audio.run(["ffmpeg.exe","-nostdin","-v","error","-n","-ss","0.120","-i",source,"-frames:v","1","-vf","scale=960:-2","-update","1",target/"Khung-hinh.png"])
        atomic(target/"Phu-de.srt",output.encode())
        return
    if flag=="--subtitle-translate":
        if source.stat().st_size>4*1024*1024:
            raise ValueError("Danh sách phụ đề quá lớn.")
        job = json.loads(source.read_text("utf-8-sig"))
        lang,dest,lines = job["Source"],job["Target"],job["Lines"]
        if lang not in LANG or not dest or dest not in LANG or not all(x.strip() for x in lines):
            raise ValueError("Nội dung phụ đề không hợp lệ.")
        if lang!=dest and lines:
            local = (job.get("Mode") or profile.read("subtitle-ai-mode"))=="local"
            spec = dict(routes=routes(root,profile,local,"shared-ai",lang),target=dest,name=LANG[dest],rows=lines,
                        source=lang,delivery="subtitle")
            lines = translate(profile,spec,release)["lines"]
        atomic(target,json.dumps(lines,ensure_ascii=False).encode())
        return
    if flag=="--stt-srt":
        target.parent.mkdir(parents=True,exist_ok=True)
        with TemporaryDirectory(dir=target.parent) as d:
            tmp = Path(d)/"raw.srt"
            audio.recognize(source,tmp,args[3],profile.read("stt-model") or "small")
            rows = read_srt(tmp.read_text(encoding="utf-8-sig"))
            try:
                width = min(80,max(20,int(profile.read("stt-line-width"))))
            except ValueError:
                width = 54
            rows = [Cue(c.start,c.end,"\n".join(fill(line,width,break_on_hyphens=False) for line in c.text.splitlines())) for c in rows]
            atomic(target,caption_text(rows).replace("\n","\r\n").encode())
        return
    text = source.read_text(encoding="utf-8-sig").strip()
    if not text:
        raise ValueError("Chưa có văn bản để tạo giọng.")
    if flag=="--timeline-speak":
        rate = int(args[4])
        if not -10<=rate<=10 or target.suffix.lower()!=".wav" or target.exists():
            raise ValueError("Kiểm tra tốc độ và tệp WAV đích.")
        with TemporaryDirectory(dir=target.parent) as tmp:
            path = Path(tmp)/"voice.wav"
            config = dict(engine="windows",windowsRate=rate,text=text,target=str(path),voice=args[3])
            audio.run([python_for(root),"-X","utf8",root/"editor/studio_tts.py"],json.dumps(config))
            path.rename(target)
        return
    engine,voice = args[3:5]
    speed = max(50,min(150,int(args[5]))) if len(args)>5 else voices.speed(profile)
    service = str(profile.models()/("piper-vi" if engine=="piper" else engine)) if engine in LOCAL else ""
    audio.export(dict(engine=engine,voice=voice,service=service,text=text,tuning=[speed,100,0,0,0,0,0],
                      cues=voice_rows(text) if source.suffix.lower()==".srt" else None),target)
