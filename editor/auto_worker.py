"""One isolated Auto run. JSON events go to stdout, media tools run outside Qt."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

from auto_graph import FILES, PUBLISH, NAMES, ordered, uid
from studio_preferences import preference

ROOT=Path(__file__).resolve().parents[1]
AI=ROOT/"AI"

def event(**data):
    print("@AUTO "+json.dumps(data),flush=True)

def command(*args):
    result=subprocess.run(list(map(str,args)),stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    if result.returncode:
        raise RuntimeError((result.stderr or result.stdout).decode("utf8","replace")[-700:] or "Không chạy được "+str(args[0]))
    return result.stdout

def ff(*args):
    command("ffmpeg","-v","error","-nostdin","-n",*args)

def caption(media,folder,options):
    alongside=Path(media).with_suffix(".srt")
    if options.get("reuse") and alongside.is_file():return str(alongside)
    target=folder/"speech.srt"
    from stt_runtime import whisper_runtime
    runtime,worker,packages=whisper_runtime(ROOT)
    model=options.get("model") or preference("stt-model","base")
    if model not in ("base","small","medium"):model="base"
    os.environ["RINACHI_WHISPER_VARIANT"]=model
    lang=options.get("language") or preference("stt-language")
    os.environ["RINACHI_WHISPER_MODELS"]=str(preference("models-directory") or AI/"models")
    args=[runtime,"-I","-B","-X","utf8",worker,"--stt",packages,media,target,
          "" if lang=="auto" else lang]
    if not options.get("fast") and not options.get("monitor"):
        command(*args)
    else:
        import re,tempfile
        from timeline_project import probe
        total=max(1,probe(Path(media))[1])
        event(message=f"Recognizing clip 1/1: {Path(media).name}")
        event(message="Checking speech-recognition acceleration...")
        with tempfile.TemporaryFile() as errors, subprocess.Popen(list(map(str,args)),stdin=subprocess.DEVNULL,env=dict(os.environ,SD_FAST_STT_RESUME="1",SD_SKIP_LYRICS="1" if options.get("skip_lyrics") else "0") if options.get("fast") else None,
                stdout=subprocess.PIPE,stderr=errors,encoding="utf8",errors="replace",
                creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0)) as worker:
            last=0
            for line in worker.stdout:
                detail=line.strip()
                if detail.startswith("Whisper "):
                    info=re.fullmatch(r"Whisper (\w+) · (\w+) · (\d+) CPU",detail)
                    if info:
                        device,compute,threads=info.groups()
                        cpus=os.cpu_count() or 2
                        event(message=f"Speech recognition | {device} | {compute} | CPU threads {threads}/{cpus} | reserved {max(0,cpus-int(threads))}")
                    else:event(message=detail)
                elif detail.startswith(("Extracting audio","Recognizing speech","CUDA ","VAD unavailable","language ")):
                    event(message=detail)
                match=re.match(r"^\[.*? (\d+):(\d+):(\d+)[.,](\d{3})\]",line)
                if not match:continue
                h,m,sec,ms=map(int,match.groups())
                progress=min(16.9,round(17*((h*3600+m*60+sec)*1000+ms)/total,2))
                if progress>last:
                    if options.get("monitor"):
                        event(phase="recognize",percent=min(99,round(progress*100/17)),message=detail[:220])
                    else:event(percent=progress)
                    last=progress
            if worker.wait():
                errors.seek(0)
                raise RuntimeError(errors.read().decode("utf8","replace")[-700:] or "Nhận dạng thất bại.")
    if not target.read_text("utf-8-sig").strip():raise ValueError("Không nhận dạng được lời thoại.")
    return str(target)

def translate_checked(cues,run,target,steps=None,cast=False):
    import re
    def valid(text):
        if not text.strip():return False
        if not target.lower().startswith("vi"):return True
        if text.lstrip().startswith(("♪","♫")):return True
        return not re.search(r"[一-鿿]|\((?:bản gốc|ghi chú|nhận dạng lỗi|lỗi nhận diện)|\b(?:i|you|he|she|we|they)(?:['’](?:m|re|ve|ll)|\s+(?:am|are|will|have|was|were))\s+[a-z]{2,}\b",text,re.I)
    rows=[None]*len(cues)
    paths={}
    if steps:
        for i,(a,b,s) in enumerate(cues):
            path=steps.fragment("dialogue",i,[a,b,s,target,cast],"txt")
            paths[i]=path
            if path.is_file():
                text=path.read_text("utf8").strip()
                if valid(text):rows[i]=(a,b,text)
    # Retry only a failed multi-clause split, with the same cue boundaries.
    completed=sum(row is not None for row in rows)
    split_retry=set()
    for attempt in range(4):
        missing=[i for i,row in enumerate(rows) if row is None and (attempt<3 or i in split_retry)]
        if not missing:break
        if attempt:event(message=f"Dịch lại {len(missing)} câu chưa đạt")
        chunks=[]
        groups=[]
        for i in missing:
            a,b,s=cues[i]
            parts=re.split(r"(?<=[。！？；])\s*|\s+",s.strip()) if attempt>=2 and not cast and len(s)>20 else [s]
            # Keep short names with the neighbouring clause during a retry.
            if len(parts)>1 and len(parts[0])<=4 and target.lower().startswith("vi"):
                parts[:2]=[" ".join(parts[:2])]
            if len(parts)>1:split_retry.add(i)
            first=len(chunks)
            chunks.extend((a,b,x) for x in parts if x)
            groups.append((i,first,len(chunks)))
        for offset in range(0,len(chunks),50):
            batch=chunks[offset:offset+50]
            translated=run(batch)
            if len(translated)!=len(batch):raise ValueError("Nguồn dịch trả thiếu câu.")
            chunks[offset:offset+len(batch)]=translated
            for i,first,stop in groups:
                if not offset<stop<=offset+len(batch):continue
                if not all(valid(t) for _,_,t in chunks[first:stop]):continue
                text=" ".join(t.strip() for _,_,t in chunks[first:stop])
                rows[i]=(*cues[i][:2],text)
                if steps:
                    tmp=paths[i].with_suffix(".tmp")
                    tmp.write_text(text,"utf8")
                    tmp.replace(paths[i])
                    completed+=1
                    steps.advanced("dialogue",completed)
    failed=[str(i+1) for i,row in enumerate(rows) if row is None]
    if failed:raise ValueError("Nguồn dịch chưa trả về bản dịch hợp lệ cho câu "+", ".join(failed[:12])+". Hãy thử tiếp tục.")
    return rows


def translate(item,o,folder,local=False,*,dubbing=False):
    from auto_subtitles import translate_cues
    from subtitle_tracks import parse_srt,write_cues
    cues=list(parse_srt(Path(item["s"]))) if item.get("s") else [(0,1000,item["t"])]
    source=o.get("Source","") or ("zh" if local else "")
    target=o.get("Target") or "vi"
    mode="local" if local else "online"
    if dubbing:
        from timeline_dubbing import translate_dialogue
        names=o.get("names")
        config=SimpleNamespace(name_hint=names.hint if names else "",dubbing_target=target,dubbing_translation=mode,
                               language=source,dubbing_male=o.get("male",""),dubbing_female=o.get("female",""))
        rejected={}
        def run(batch):
            spellings=names.hints_for((t for _,_,t in batch),o.get("ocr_names",()),target) if names else ""
            hint="\n".join(filter(None,(spellings,o.get("context","").strip())))
            if target.lower().startswith("vi") and any((a,b) in rejected for a,b,_ in batch):
                hint+="\nLượt trước còn chữ nước ngoài. Hãy chuyển đủ từng dòng sang chữ Quốc ngữ. Dùng âm Hán Việt cho tên riêng và dịch cả danh từ chỉ địa điểm. Không ghi nguyên ngữ trong ngoặc."
            config.name_hint=hint
            result=translate_dialogue(batch,config,folder,lambda msg:event(message=msg))
            for a,b,text in result:
                if any("一"<=ch<="鿿" for ch in text):
                    rejected[a,b]=True
            return result
        rows=translate_checked(cues,run,target,o.get("steps"),bool(config.dubbing_male or config.dubbing_female))
    else:
        rows=translate_cues(cues,source,target,mode)
    if item.get("s"):
        if dubbing and names:
            rows=[(a,b,names.target(t)) for a,b,t in rows]
        path=folder/"translation.srt"
        write_cues(path,rows)
        item["s"]=str(path)
    item["t"]="\n".join(line for _,_,line in rows)

def profile_sample(profile):
    # Projects store a local profile ID, never an arbitrary reference file path.
    base=(Path(os.environ["LOCALAPPDATA"])/"SD Studio"/"TTS"/"create voice").resolve()
    if not isinstance(profile,str) or not profile or Path(profile).name!=profile or ":" in profile:
        raise ValueError("Mã hồ sơ giọng không hợp lệ.")
    sample=base/profile/"reference.wav"
    meta=sample.with_name("profile.json")
    if (sample.resolve()!=sample or sample.resolve().parent.parent!=base or meta.resolve()!=meta
            or not sample.is_file() or not meta.is_file()):
        raise ValueError("Thiếu hồ sơ giọng trên máy này. Chọn lại trong Giọng clone.")
    data=json.loads(meta.read_text("utf-8-sig"))
    if not isinstance(data,dict) or not isinstance(data.get("name"),str):
        raise ValueError("Hồ sơ giọng không hợp lệ.")
    return str(sample)


def speech(item,o,folder):
    from timeline_review import render_voice
    from subtitle_tracks import parse_srt
    engine=o.get("engine") or preference("tts-engine") or "windows"
    if engine=="local":engine=preference("tts-local-model") or "vieneu"
    if engine in ("capcut-web","capcut-direct"):engine="capcut"
    voice=o.get("voice") or preference("voice-name" if engine=="windows" else "tts-voice-"+engine).split("\t")[0]
    voice=voice or {"google":"vi","edge":"vi-VN-HoaiMyNeural","vieneu":"__vieneu_preset__:Adam bựa"}.get(engine,"")
    opts=SimpleNamespace(engine=engine,voice=voice.removeprefix("google:"),voice_language=o.get("Language") or "vi-VN",
        capcut_url=preference("tts-capcut-url"),configured_pacing=True,voice_speed=100,
        reference_audio=o.get("_reference",preference("tts-reference") if preference("tts-use-reference")=="1" else ""))
    cues=list(parse_srt(Path(item["s"]))) if item.get("s") else [(0,None,item["t"])]
    if o.get("skip_lyrics",False):
        from subtitle_timing import mask_lyrics
        cues=[(a,b,t) for a,b,s in cues if (t:=mask_lyrics(s).strip())]
    if not cues:raise ValueError("Phụ đề không có lời đọc.")
    if engine not in ("google","edge","windows","capcut","vieneu","chatterbox","kokoro","piper"):
        raise ValueError("Chọn lại nguồn giọng đọc.")
    import wave
    from timeline_dubbing import speaker_lines,speech_limit
    cast=bool(o.get("male") or o.get("female"))
    roles=list(speaker_lines(cues)) if cast else [(cue,"") for cue in cues]
    measured=[]
    target=folder/"voice.wav"
    with wave.open(str(target),"wb") as wav:
        wav.setparams((1,2,24000,0,"NONE",""))
        for index,((start,end,words),role) in enumerate(roles):
            if o.get("monitor"):
                event(phase="synthesize",percent=round(100*index/len(roles)),message=f"Tạo giọng {index+1}/{len(roles)}")
            opts.voice=o.get(role) or voice.removeprefix("google:")
            if o.get("fast") and index%5==0:event(message=f"Đang tạo giọng {index+1}/{len(cues)}",percent=29+int(index/len(cues)*10))
            part=None
            steps=o.get("steps")
            sound=steps.fragment("voice",index,[words,engine,opts.voice]) if steps else None
            if not sound or not sound.exists():
                import tempfile
                part=Path(tempfile.mkdtemp(dir=folder,prefix=f"voice-{index}-"))
                generated=render_voice(words,opts,part)
                if sound:
                    tmp=sound.with_suffix(".part.wav")
                    ff("-i",generated,"-ar",24000,"-ac",1,tmp)
                    tmp.replace(sound)
                    steps.advanced("voice",index+1)
                else:sound=generated
            length=float(command("ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",sound))
            next_start=cues[index+1][0] if index+1<len(cues) else None
            room=speech_limit(start,end,next_start,round(length*1000),o.get("gap",0),1)
            rate=max(o.get("speed",100)/100,length*1000/max(1,room) if end else 0)
            chain="atempo="+str(min(100,rate))
            if o.get("follow_audio") and steps:
                from speech_master import dialogue_filter
                from timeline_dubbing import fast_speech_room
                room=fast_speech_room(start,end,next_start,o.get("timeline_end") or end,o.get("gap",0))
                chain=dialogue_filter(sound,room,o.get("speed",100)/100)
            pcm=command("ffmpeg","-v","error","-i",sound,"-af",chain,
                        "-ac",1,"-ar",24000,"-f","s16le","-")
            if not pcm:raise ValueError("Tệp giọng trống.")
            from speech_master import master_pcm
            pcm=master_pcm(pcm)
            gap=start*24-wav.tell()
            while gap>0:
                wav.writeframesraw(bytes(2*min(gap,24000)))
                gap-=24000
            begin=round(wav.tell()/24)
            wav.writeframes(pcm)
            measured.append((begin,round(wav.tell()/24),words))
            if part is not None and part.parent==folder:shutil.rmtree(part)
    if o.get("follow_audio") and item.get("s"):
        from subtitle_tracks import write_cues
        target_srt=folder/"spoken.srt"
        write_cues(target_srt,measured)
        item["s"]=str(target_srt)
    item["a"]=str(target)

def project(item,folder,dub=None,options=None,*,include_audio_tail=False):
    from timeline_project import TimelineProject
    from subtitle_tracks import parse_srt
    p=TimelineProject("SD Studio Auto")
    for port in ("v","a"):
        if item.get(port):
            clip=p.import_clip(Path(item[port]),p.add_track(),0,include_audio_tail=include_audio_tail and port=='v')
            if port=="v" and clip.has_audio and dub is not None:clip.base["volume"]=max(0,min(100,dub))/100
    if item.get("s"):
        track=p.add_track()
        for start,end,text in parse_srt(Path(item["s"])):
            p.add_text(text,"Arial","#ffffff",end-start,track,start)
    if options:
        p.width=int(options.get("width",1920))
        p.height=int(options.get("height",1080))
        if not (240<=p.width<=7680 and 240<=p.height<=7680):raise ValueError("Kích thước dự án không hợp lệ.")
    path=folder/"Auto.rncclone"
    p.save(path)
    item["p"]=str(path)

def review(item,o,folder):
    from workflow_review import create
    opts=dict(ReviewMode=preference("review-mode") or "detailed",Writer="shared-review",Engine=preference("review-voice-engine") or "windows",
        Voice=preference("review-voice-id"),Context=preference("review-context"),Style=preference("review-style") or "natural",
        Tone="genre",Character="",Plot="",Genre=preference("review-genre"),Pace=preference("review-pace") or "normal",
        Speed=int(preference("review-rate") or 100),Language=preference("review-online-language") or "vi-VN")
    if o.get("Style") and o["Style"]!=opts["Style"] and not o.get("Context"):
        from timeline_review import review_context
        opts["Context"]=review_context(o["Style"])["notes"]
    if "_reference" in o:opts["AutoReference"]=o["_reference"]
    opts.update({k:v for k,v in o.items() if k in opts and v})
    if o.get("Density"):opts["Density"]=o["Density"]
    if opts["Engine"]=="capcut-web" or (opts["Engine"]=="capcut" and not preference("review-capcut-url")):opts["Engine"]="capcut-direct"
    create(dict(ocr_names=o.get("ocr_names",[]),terms=o.get("terms",""),video=item["v"],captions=item["s"],options=opts,stage=str(folder),destination=str(folder),on_voice=o.get("on_voice"),steps=o.get("steps"),part_done=o.get("part_done")))
    item.update(p=str(folder/"Review-phim.rncclone"),s=str(folder/"Review-phim.srt"),t=(folder/"Loi-dan.txt").read_text("utf-8-sig"))

def download(url,path,o,duration=0):
    from auto_sources import transfer,site
    if site(url) and url.startswith("https://"):
        return transfer(url,path,o.get("quality","best"),duration)
    if not url.startswith("https://"):raise ValueError("Cần URL HTTPS.")
    from urllib.parse import urlsplit
    if Path(urlsplit(url).path).suffix.lower() not in (".mp4",".webm",".mov",".mkv"):
        from yt_dlp import YoutubeDL
        quality=o.get("quality","best")
        limit=f"[height<={int(quality)}]" if quality!="best" else ""
        opts=dict(quiet=True,no_warnings=True,noplaylist=True,outtmpl=str(path.with_suffix(".%(ext)s")),
                  merge_output_format="mp4",format=f"bv*{limit}+ba/b{limit}")
        with YoutubeDL(opts) as client:client.download([url])
        if not path.exists():
            source=next((p for p in path.parent.glob("video.*") if p.suffix in (".mkv",".webm",".mov")),None)
            if not source:raise ValueError("Nguồn chưa trả tệp video.")
            ff("-i",source,"-c:v","libx264","-c:a","aac",path)
        return
    import requests
    with requests.get(url,stream=True,timeout=(15,60)) as response:
        response.raise_for_status()
        with path.open("xb") as f:
            for chunk in response.iter_content(262144):f.write(chunk)
    if not command("ffprobe","-v","error","-select_streams","v:0","-show_entries","stream=codec_name","-of","csv=p=0",path).strip():
        raise ValueError("Liên kết không trả video trực tiếp. Dùng Tải qua link để quét bộ trước.")

def block_options(n):
    """Resolve inherited options in the worker without mutating the project."""
    k=n["kind"]
    o=dict(n["options"])
    if not o.get("custom",True) and k in ("dub","review-ai","translate"):
        o={key:o[key] for key in ("original_volume","output_folder","Source","monitor") if key in o}
    o.pop("_reference",None)
    if k in ("dub","tts","review-ai"):
        if o.get("clone_id"):
            if o.get("Engine" if k=="review-ai" else "engine") not in ("vieneu","chatterbox"):
                raise ValueError("Chọn VieNeu hoặc Chatterbox để dùng hồ sơ clone.")
            o["_reference"]=profile_sample(o["clone_id"])
        elif o.get("Voice" if k=="review-ai" else "voice"):
            o["_reference"]=""
        elif k=="dub":
            o["_reference"]=preference("voiceover-reference") if preference("voiceover-reference-enabled")=="1" else ""
    if k in ("dub","tts"):
        def number(key,default,low,high):
            try:return max(low,min(high,int(preference(key) or default)))
            except (TypeError,ValueError):return default
        o.setdefault("speed",number("voiceover-speed" if k=="dub" else "tts-speed",100,50,150))
        if k=="dub":
            mode=preference("voiceover-translation") or "online"
            o.setdefault("gap",number("voiceover-gap-ms",500,0,1000))
            o.setdefault("translate",mode!="none")
            o.setdefault("local",mode=="local")
    return o


def execute(n,item,d,job):
    k=n["kind"]
    o=block_options(n)
    value=n["value"]
    if o.get("output_folder") and k in ("render","convert","download-urls","download-episodes","stt","tts","dub","review-ai","translate","translate-local","translate-srt"):
        # Keep sidecars and temporary files isolated across episodes and retries.
        d=Path(o["output_folder"])/d.parent.name/d.name
        d.mkdir(parents=True,exist_ok=False)
    if k in ("stt","dub","tts","review-ai"):
        o["monitor"]=True
    if k=="episodes" and "_episode" in item:
        episode=item.pop("_episode")
        metadata=d/(str(episode["number"]).zfill(5)+".episode.json")
        metadata.write_text(json.dumps(episode,ensure_ascii=False),"utf8")
        item["e"]=str(metadata)
        return item
    if k=="condition":
        media=item.get("v") or item.get("a")
        if value in ("","srt","has_subtitles"):
            srt=Path(item["s"]) if item.get("s") else Path(media).with_suffix(".srt") if media else None
            passed=bool(srt and srt.is_file())
            if passed:item["s"]=str(srt)
        elif value=="has_audio":
            passed=any(command("ffprobe","-v","error","-select_streams","a","-show_entries","stream=codec_name","-of","csv=p=0",item[key]).strip() for key in ("v","a") if item.get(key))
        elif value=="duration_gte":
            passed=bool(media) and float(command("ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",media))>=o.get("seconds",60)
        elif value=="file_exists":
            files=[item[key] for key in "vasp" if item.get(key)]
            passed=bool(files) and all(Path(f).is_file() for f in files)
        else:passed=bool(item.get(dict(video="v",audio="a",project="p",text="t").get(value,"v")))
        item["_branch"]="y" if passed else "n"
    elif k in FILES:
        src=str(Path(item.pop("_src")).resolve())
        if k in ("video","library","episodes") and src.lower().endswith(".rnv"):
            from timeline_project import TimelineProject
            from timeline_render import export_timeline,ExportOptions
            joined=TimelineProject(Path(src).stem)
            joined.import_clip(Path(src),joined.add_track(),0)
            target=d/"joined.mp4"
            export_timeline(joined,target,ExportOptions(prefer_gpu=True))
            src=str(target)
        if k=="srt" and src.lower().endswith(".txt"):item["t"]=Path(src).read_text("utf-8-sig")
        else:item[FILES[k][0]]=src
    elif k=="text":item["t"]=value
    elif k.startswith("download-"):
        from auto_library import change,state
        from auto_sources import site
        url=item.pop("_src")
        episode=item.pop("_number",None)
        if episode:o["quality"]=item.pop("_quality","best")
        path=d/(f"Tập {episode}.mp4" if episode else "video.mp4")
        download(url,path,o,item.pop("_duration",0))
        change(state(),path=path,kind="download",source=site(url))
        item["v"]=str(path)
    elif k=="convert":
        quality={"Chất lượng cao":18,"Cân bằng":23,"Dung lượng thấp":28}
        crf=int(o.get("crf",quality.get(o.get("quality"),23)))
        if not 0<=crf<=51:raise ValueError("CRF phải từ 0 đến 51.")
        path=d/(Path(item["v"]).stem+".mp4")
        args=["-i",item["v"]]
        if o.get("use_external_audio",True) and item.get("a"):args+=["-i",item["a"],"-map","0:v:0","-map","1:a:0"]
        if o.get("burn_subtitles",True) and item.get("s"):
            import tempfile
            with tempfile.TemporaryDirectory(dir=ROOT/"bin") as scratch:
                sub=Path(scratch)/"captions.srt"
                shutil.copyfile(item["s"],sub)
                escaped=sub.as_posix().replace(":","\\:")
                ff(*args,"-vf",f"subtitles='{escaped}'","-c:v","libx264","-crf",str(crf),"-c:a","aac",path)
        else:ff(*args,"-c:v","libx264","-preset","veryfast","-crf",str(crf),"-c:a","aac",path)
        item["v"]=str(path)
    elif k=="stt":
        event(phase="recognize",percent=0,message="Đang chuẩn bị nhận diện lời thoại")
        item["s"]=caption(item.get("a") or item["v"],d,o)
        event(phase="recognize",percent=100,message="Đã lưu phụ đề nguồn")
    elif k.startswith("translate"):
        translate(item,o,d,k=="translate-local")
    elif k=="tts":speech(item,o,d)
    elif k in ("edit","open-edit"):
        if k=="edit":project(item,d,0 if o.get("mute_original") else o.get("original_volume",30),o or None)
        elif not item.get("p"):project(item,d)
    elif k in ("dub","review-ai"):
        if not item.get("s"):
            event(phase="recognize",percent=0,message="Nhận diện lời thoại")
            item["s"]=caption(item["v"],d,{"reuse":True,**o})
            event(phase="recognize",percent=100,message="Đã nhận diện lời thoại")
        if k=="review-ai":
            event(phase="translate",percent=0,message="Viết lời dẫn")
            o["on_voice"]=lambda:event(phase="synthesize",percent=0,message="Tạo giọng Review")
            o["part_done"]=lambda phase,i,total:event(phase="translate" if phase=="write" else "synthesize",
                percent=round(i*100/total),message=f"Đã xử lý phần {i}/{total}")
            review(item,o,d)
            event(phase="timeline",percent=100,message="Đã dựng dự án Review")
        else:
            engine=preference("voiceover-engine")
            o=dict(o)
            if not o.get("engine") and engine:
                o["engine"]=engine
                key="local-voice" if engine in ("vieneu","chatterbox","piper","kokoro") else "online-voice-"+engine
                o["voice"]=o.get("voice") or preference("voiceover-"+key)
            if o.get("translate",True):
                o.setdefault("Target",preference("voiceover-target-language") or "vi")
                event(phase="translate",percent=0,message="Dịch lời thoại")
                translate(item,o,d,o.get("local",False),dubbing=True)
                event(phase="translate",percent=100,message="Đã dịch lời thoại")
            o.setdefault("skip_lyrics",preference("voiceover-translate-lyrics")!="1")
            speech(item,o,d)
            event(phase="mix",percent=100,message="Đã ghép âm lồng")
            event(phase="timeline",percent=0,message="Đang tạo dự án")
            project(item,d,o.get("original_volume",30))
    elif k=="render":
        fmt=o.get("format","mp4")
        if fmt not in ("mp4","mov","mkv","webm"):raise ValueError("Định dạng xuất không hợp lệ.")
        path=d/("render."+fmt)
        from auto_library import change,state
        command(sys.executable,ROOT/"editor/workflow_project.py","--render",item["p"],path)
        change(state(),path=path,kind="render")
        item["v"]=str(path)
    elif k=="save":
        from subtitle_tracks import parse_srt
        dest=Path(value) if value else d
        dest.mkdir(parents=True,exist_ok=True)
        ports=n["inputs"]
        all_ports=not ports or "f" in ports
        if (all_ports or "s" in ports) and item.get("s"):item["t"]="\n".join(line for _,_,line in parse_srt(Path(item["s"])))
        for port in "vsap":
            if item.get(port) and (all_ports or port in ports):
                src=Path(item[port])
                path=dest/src.name
                if path.exists():path=dest/(uid()[:8]+"-"+src.name)
                shutil.copy2(src,path)
                item[port]=str(path)
        if item.get("t") and (all_ports or "s" in ports or "t" in ports):
            path=dest/("text-"+uid()[:8]+".txt")
            path.write_text(item["t"],encoding="utf8")
            item["txt"]=str(path)
    elif k=="library-save":
        from auto_library import destination,store
        from system_limits import full_disk
        target=destination(o.get("folder"))
        while True:
            try:
                item["v"]=item["stored"]=store(item["v"],target,d.parent,n["id"])
                break
            except Exception as exc:
                if not job.get("_space_pipe") or not full_disk(exc):
                    raise
                # Retry only the idempotent copy. Never replay an upload.
                event(space_request=str(target),checkpoint=str(d.parent),failed_path=str(getattr(exc,"filename","") or ""))
                if sys.stdin.buffer.readline().strip()!=b"resume":
                    raise InterruptedError("Đã dừng lưu Kho do thiếu dung lượng.") from exc
    elif k=="library-last":
        from auto_library import verified
        if item.get("stored")!=item.get("v"):
            raise ValueError("Khối này chỉ nhận video vừa lưu từ Kho.")
        item["v"]=verified(item["stored"])
    elif k in PUBLISH:
        if o.get("Live"):
            if job.get("approved")!=n["id"]:raise ValueError("Cần xác nhận trước khi đăng.")
            if o.get("connection_pending"):raise ValueError("Mã truy cập mới chưa được lưu.")
            from auto_publish import upload
            token=job.get("token","")
            if k=="youtube" and o.get("channel"):
                from auto_accounts import access
                token=access(o["channel"])
            elif k in ("facebook","tiktok") and o.get("credential"):
                from auto_accounts import social_secret
                token=social_secret(k,o["credential"])
            result=upload(k,o,Path(item["v"]),token,folder=job["output"],digest=job["_upload_key"],
                          resume=job["_resume_upload"],notify=lambda msg,p:event(message=msg,phase="publish",percent=p))
            item["publication"]=result
        else:
            from auto_publish import validate
            if k!="facebook" or o.get("Target"):validate(k,o,Path(item["v"]))
            elif o.get("thumbnail_path"):
                from auto_publish import thumbnail
                thumbnail(k,o["thumbnail_path"])
            # The final status event carries the result to the log and the progress table.
            item["publication"]="Chạy thử · Không đăng video"
    return item

def expand(n,rows):
    k=n["kind"]
    if k not in FILES and not k.startswith("download-"):return rows
    paths=[s.strip() for s in n["value"].splitlines() if s.strip()]
    if k=="episodes" and (n["options"].get("series") or not paths or paths[0].startswith("https://") or not Path(paths[0]).is_file()):
        from auto_sources import scan
        o=n["options"]
        first,last=int(o.get("first",1)),int(o.get("last",10))
        found=scan(n["value"].strip(),o.get("source","Hongguo"))
        batch=[dict(e,quality=o.get("quality","best")) for e in found if first<=e["number"]<=last]
        if not batch:raise ValueError("Nguồn chưa trả tập trong khoảng đã chọn.")
        return [dict(r,_episode=e) if r is not None else None for r in rows for e in batch]
    if k=="library":
        paths=list(dict.fromkeys(Path(p) for p in paths))
        paths=list(map(str,paths))
    if k=="library" and n["options"].get("selection_mode")=="filter":
        folder=str(ROOT/"qt_video")
        if folder not in sys.path:sys.path.insert(0,folder)
        from video_library import scan as scan_library, state_folder
        from picker_catalog import auto_paths
        paths=auto_paths(scan_library(state_folder(),0),n["options"])
        if not paths:raise ValueError("Kho video chưa có tệp phù hợp với loại, bộ hoặc từ khóa đã chọn.")
    if k=="download-episodes" and any(r and r.get("e") for r in rows):
        picked=[]
        for row in rows:
            if not row:
                picked.append(None)
                continue
            e=json.loads(Path(row["e"]).read_text("utf8"))
            picked.append(dict(row,_src=e["url"],_number=e["number"],_duration=e["duration"],_quality=e["quality"]))
        return picked
    if k=="download-episodes":
        from auto_sources import scan,select
        opts=n["options"]
        if len(paths)==1:
            episodes=scan(paths[0],opts.get("source","").replace("Tự nhận diện",""))
        else:
            episodes=[dict(number=i,url=url,duration=0) for i,url in enumerate(paths,1)]
        batch=select(episodes,opts.get("range",""))
        return [dict(row,_src=e["url"],_duration=e["duration"]) if row is not None else None for row in rows for e in batch]
    if k=="folder":
        import re
        def natural(p):
            return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)",p.name.casefold())]
        paths=[str(p) for f in paths for p in sorted(Path(f).iterdir(),key=natural)
               if p.suffix.lower() in (".mov",".mp4",".webm",".avi",".mkv",".m4v",".ts",".flv",".m2ts",".mpeg",".mpg",".3gp") and p.is_file()]
    if not paths:raise ValueError("Không có tệp phù hợp.")
    paths=list(dict.fromkeys(paths))
    if len(paths)>10000:raise ValueError("Chọn tối đa 10.000 tệp.")
    return [dict(r,_src=path) if r is not None else None for r in rows for path in paths]

def join(n,results):
    parents=list(dict.fromkeys(n["inputs"].values()))
    if not parents:return [{}]
    sets=[results[p] for p in parents]
    if n.get("kind")=="done":
        # A terminal is a sink, not an inner join. Conditional branches are mutually exclusive.
        return [row for batch in sets for row in batch if row is not None]
    if any(not r for r in sets):return []
    # Pair independent video and subtitle lists by title, never by file dialog order.
    if len(parents)>1 and "s" in n["inputs"] and "v" in n["inputs"] and n["inputs"]["s"]!=n["inputs"]["v"]:
        import re
        def alias(p):
            return re.sub(r"[\s_-]+","",Path(p).stem.casefold())
        sid=n["inputs"]["s"]
        videos=results[n["inputs"]["v"]]
        subs=results[sid]
        if len(videos)>1 or len(subs)>1:
            lookup={}
            for row in subs:
                if row and row.get("s"):
                    lookup.setdefault(alias(row["s"]),[]).append(row)
            selected=[]
            for video in videos:
                if video is None:
                    selected.append(None)
                    continue
                match=lookup.get(alias(video["v"]),[])
                if len(match)!=1:
                    raise ValueError(("Nhiều phụ đề trùng tên với " if match else "Chưa có phụ đề trùng tên với ")+Path(video["v"]).name)
                selected.append(match[0])
            sets[parents.index(sid)]=selected
    size=max(map(len,sets))
    if any(len(r) not in (1,size) for r in sets):raise ValueError("Số tệp giữa các nhánh không khớp.")
    rows=[]
    for i in range(size):
        parts={p:r[i if len(r)>1 else 0] for p,r in zip(parents,sets)}
        if any(v is None for v in parts.values()) or any(
            "_branch" in parts[parent] and parts[parent]["_branch"]!=n.get("branches",{}).get(port,"y")
            for port,parent in n["inputs"].items()):
            rows.append(None)
            continue
        merged={}
        for v in parts.values():merged.update(v)
        for port,p in n["inputs"].items():
            if port in parts[p]:merged[port]=parts[p][port]
        merged.pop("_branch",None)
        rows.append(merged)
    return rows

def fingerprint(n,row):
    stamps={}
    for k in ("v","a","s","p","e","_src"):
        if row.get(k) and not row[k].startswith("https://"):
            stat=Path(row[k]).stat()
            stamps[k]=(stat.st_size,stat.st_mtime_ns)
    if n["kind"] in ("stt","condition","review-ai","dub") and row.get("v"):
        sibling=Path(row["v"]).with_suffix(".srt")
        if sibling.is_file():stamps["sibling"]=sibling.stat().st_mtime_ns
    if n["kind"] in ("facebook","youtube") and n["options"].get("thumbnail_path"):
        cover=Path(n["options"]["thumbnail_path"])
        if cover.is_file():
            stat=cover.stat()
            stamps["cover"]=(stat.st_size,stat.st_mtime_ns)
    step={key:value for key,value in n.items() if key not in ("x","y")}
    if n["kind"]=="schedule":step["options"]={}
    return hashlib.sha256(json.dumps([step,row,stamps],sort_keys=True).encode()).hexdigest()

def output_stamps(result):
    stamps={}
    for key in ("v","a","p","s","txt","e"):
        if result.get(key):
            info=Path(result[key]).stat()
            stamps[key]=[info.st_size,info.st_mtime_ns]
    return stamps

def workflow_hash(graph):
    nodes=[]
    for n in graph["nodes"]:
        if n["kind"]=="note":continue
        step={k:n.get(k) for k in ("id","kind","inputs","value","options")}
        if n.get("branches"):step["branches"]=n["branches"]
        if n["kind"]=="schedule":
            step["options"]={k:v for k,v in (step["options"] or {}).items()
                             if k not in ("last_run_at","last_run_date","completed_runs","last_run")}
        nodes.append(step)
    return hashlib.sha256(json.dumps(sorted(nodes,key=lambda n:n["id"]),sort_keys=True).encode()).hexdigest()


def run(job):
    folder=Path(job["output"])
    folder.mkdir(parents=True,exist_ok=True)
    path=folder/"run.json"
    key=workflow_hash(job["graph"])
    if path.is_file():
        record=json.loads(path.read_text("utf8"))
        if record.get("workflow_hash")!=key:
            raise ValueError("Sơ đồ hoặc cấu hình đã đổi. Hãy tạo lượt chạy mới.")
    else:
        record=dict(workflow_hash=key,created=time.time(),steps={})
    def save(state):
        record.update(updated=time.time(),status=state)
        tmp=path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(record,ensure_ascii=False),"utf8")
        tmp.replace(path)
    def step(identity,state):
        record["steps"][identity]=state
        save("running")
    save("running")
    try:_run_steps(job,step,record["steps"].copy())
    except Exception:
        save("failed")
        raise
    save("done")


def _run_steps(job,step,prior):
    folder=Path(job["output"])
    folder.mkdir(parents=True,exist_ok=True)
    cache=folder/"steps.json"
    saved=json.loads(cache.read_text("utf8")) if cache.is_file() else {}
    results={}
    errors=0
    def produced(result,row,kind):
        if kind in FILES or kind=="condition":return []
        return [result[p] for p in ("v","s","a","p","txt") if result.get(p) and result[p]!=row.get(p)]
    for n in ordered(job["graph"]):
        k=n["kind"]
        rows=expand(n,join(n,results))
        if k in PUBLISH and n["options"].get("Live") and len(rows)>1 and (not job.get("batch") or k=="tiktok"):
            raise ValueError("Cần xác nhận đăng theo lô. TikTok chỉ đăng từng video.")
        dest=results[n["id"]]=[]
        for i,row in enumerate(rows):
            if row is None:
                event(key=f'{n["id"]}:{i}',step=NAMES[k],file="—",status="Bỏ qua")
                dest.append(None)
                continue
            while (folder/".paused").exists():time.sleep(.2)
            key=f'{n["id"]}:{i}'
            label=Path(row.get("_src") or row.get("v") or row.get("s") or row.get("a") or row.get("p") or "—").name
            info=dict(key=key,step=NAMES[k],file=label)
            digest=fingerprint(n,row)
            hit=saved.get(digest)
            try:
                stamps=output_stamps(hit) if hit is not None else {}
                valid=hit is not None and stamps==saved.get("stamps:"+digest) and all(size>0 for size,_ in stamps.values())
            except OSError:valid=False
            if k in PUBLISH and n["options"].get("Live"):
                job["_upload_key"]=digest
                job["_resume_upload"]=False
                # A successful upload from an older release may have no output stamps.
                if hit is not None:
                    valid=True
                elif prior.get(key) in ("running","done","cached","failed"):
                    from auto_publish import session_url
                    if k=="youtube" and prior.get(key) in ("running","failed") and session_url(folder,digest):
                        job["_resume_upload"]=True
                    else:
                        raise ValueError("Chưa xác định kết quả lần đăng trước. Kiểm tra trên kênh trước khi tạo lượt đăng mới.")
            if valid and k in ("library-save","library-last"):
                from auto_library import verified
                try:verified(hit["v"])
                except (ValueError,OSError,KeyError):valid=False
            if valid and (job["skip"] or k in PUBLISH):
                step(key,"cached")
                dest.append(hit)
                event(**info,status="Đã xử lý",message=hit.get("publication","") if k in PUBLISH else "",outputs=produced(hit,row,k))
                continue
            for attempt in range(1 if k in PUBLISH else 1+job["retry"]):
                step(key,"running")
                event(**info,status="Đang chạy" if not attempt else "Thử lại",kind=k,index=i+1,total=len(rows))
                try:
                    d=folder/(f"{len(results):02}-{k}-{i+1}-"+uid()[:5])
                    d.mkdir()
                    result=execute(n,row.copy(),d,job)
                    outputs=produced(result,row,k)
                    if any(not Path(path).stat().st_size for path in outputs):raise ValueError("Đầu ra trống.")
                    saved[digest]=result
                    saved["stamps:"+digest]=output_stamps(result)
                    tmp=cache.with_suffix(".tmp")
                    tmp.write_text(json.dumps(saved),encoding="utf8")
                    tmp.replace(cache)
                    step(key,"done")
                    dest.append(result)
                    try:
                        if not any(d.iterdir()):d.rmdir()
                    except OSError:pass
                    event(**info,status="Hoàn tất",outputs=outputs,message=result.get("publication","Chạy thử · Không đăng video") if k in PUBLISH else "")
                    break
                except InterruptedError:
                    step(key,"failed")
                    raise
                except Exception as exc:
                    if attempt<job["retry"] and k not in PUBLISH:continue
                    step(key,"failed")
                    errors+=1
                    event(**info,status="Lỗi",message=str(exc))
                    if not job["keep"]:raise
                    dest.append(None)
    if errors:raise RuntimeError(f"{errors} bước lỗi.")

def cli(source,target):
    from tempfile import TemporaryDirectory
    target.mkdir(exist_ok=True,parents=True)
    video=target/(source.stem+"-auto.mp4")
    words=target/(source.stem+"-auto.txt")
    if video.exists() or words.exists():raise FileExistsError("Tệp đích đã tồn tại.")
    with TemporaryDirectory(dir=target) as staging:
        d=Path(staging)
        ff("-i",source,"-c:v","libx264","-c:a","aac",d/video.name)
        from subtitle_tracks import parse_srt
        subs=caption(str(source),d,dict(model="base"))
        (d/words.name).write_text("\n".join(line for _,_,line in parse_srt(Path(subs)))+"\n",encoding="utf8")
        (d/video.name).rename(video)
        try:(d/words.name).rename(words)
        except OSError:
            video.rename(d/video.name)
            raise

if __name__=="__main__" and len(sys.argv)==3:
    cli(Path(sys.argv[1]),Path(sys.argv[2]))
elif __name__=="__main__":
    try:
        interactive=os.environ.pop("SD_AUTO_SPACE_PIPE","")=="1"
        job=json.loads(sys.stdin.buffer.readline() if interactive else sys.stdin.buffer.read())
        job["_space_pipe"]=interactive
        run(job)
        event(done=True)
    except Exception as error:
        event(error=str(error))
        sys.exit(1)
