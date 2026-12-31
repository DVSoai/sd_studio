"""Fast Edit: isolate STT, translation, narration and export from the desktop."""
import json, sys, tempfile, traceback
from pathlib import Path
from PySide6.QtWidgets import QApplication
import auto_worker as auto
from timeline_project import TimelineProject
from fast_style import caption, review_cues, split_cues, adjusted, text_rows, validate_titles
from timeline_render import export_timeline, ExportOptions
from video_overlays import SubtitleCover
from subtitle_tracks import parse_srt, write_cues
from studio_preferences import preference
from fast_review_check import check_review
from fast_artifacts import Stages,ready,files
from fast_style import cover_settings,decorate


def visual_captions(media,folder):
    """Describe local frames without streaming images to a remote provider."""
    import shutil,subprocess,os,re
    from timeline_project import probe,ffmpeg_tool
    models=Path(preference("models-directory") or auto.AI/"models")/"ReviewVision"
    model=models/"SmolVLM-500M-Instruct-Q8_0.gguf"
    projector=models/"mmproj-SmolVLM-500M-Instruct-Q8_0.gguf"
    cli=next((str(p) for p in (models/"llama-mtmd-cli.exe",auto.AI/"runtime/llama/llama-mtmd-cli.exe") if p.is_file()),None) or shutil.which("llama-mtmd-cli")
    if not model.is_file() or not projector.is_file() or not cli:
        raise RuntimeError("Review đọc cảnh cần SmolVLM 500M và llama-mtmd-cli. Kiểm tra Đọc cảnh video trong Trung tâm tài nguyên.")
    length=probe(media)[1]
    cues=[]
    step=max(1000,min(12000,length//3))
    frame=folder/"scene.jpg"
    for start in range(0,length,step):
        end=min(start+step,length)
        if end-start<80:continue
        at=(start+end)/2000
        auto.command(ffmpeg_tool("ffmpeg"),"-nostdin","-loglevel","error","-y","-ss",at,"-i",media,"-frames:v","1","-vf","scale=512:-2",frame)
        if not frame.is_file():continue
        proc=subprocess.run([cli,"-m",str(model),"--mmproj",str(projector),"--image",str(frame),
            "-p","Describe only visible actions, people and objects in this frame in one brief sentence. No speculation.",
            "-n","80","--temp","0","-t","2"],stdin=subprocess.DEVNULL,capture_output=True,
            timeout=360,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        frame.unlink(missing_ok=True)
        if proc.returncode:raise RuntimeError("Không đọc được cảnh bằng llama.cpp. "+proc.stderr.decode("utf8","replace")[-320:])
        text=" ".join(re.sub(r"<\|.*?\|>|\[end of text\]","",proc.stdout.decode("utf8","replace")).split())
        if text:cues.append((start,end,text))
        auto.event(percent=16.9*end/length,message=f"Đọc cảnh cục bộ · {len(cues)} cảnh")
    if not cues:raise ValueError("Không đọc được cảnh hình ảnh.")
    path=folder/"visual-scenes.srt"
    write_cues(path,cues)
    return str(path)


def process(job):
    src = Path(job["source"]).resolve(strict=True)
    c = job["options"]
    validate_titles(c)
    if not (c.get("showVideo", True) or c.get("voice", True) or c.get("subtitles", True)
            or any(row.get("text", "").strip() for row in text_rows(c))
            or any(c.get(k) for k in ("logo", "brand", "marks", "watermark", "music"))):
        raise ValueError("Timeline không có đối tượng để xuất.")
    mode = c["mode"]
    root = Path(job["output"])
    root.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix=src.stem[:45]+"-"+mode+"-", dir=root))
    def report(percent, message):
        auto.event(percent=percent, message=message)
    report(0,"Đang đọc video")
    start, end, speed = c.get("start",0), c.get("end",0), c.get("speed",1)
    media = src
    if src.suffix.lower()==".rnv":
        joined = TimelineProject(src.stem)
        joined.import_clip(src,joined.add_track(),0)
        media = folder/"joined.mp4"
        export_timeline(joined,media,ExportOptions(prefer_gpu=True))
    if end and end<=start:
        raise ValueError("Kết thúc phải sau thời điểm bắt đầu.")
    if start or end or speed!=1 or c.get("flipX") or c.get("flipY"):
        filters=[f"setpts=(PTS-STARTPTS)/{speed}"]
        if c.get("flipX"):filters.append("hflip")
        if c.get("flipY"):filters.append("vflip")
        audio=f"atempo=0.5,atempo={speed*2}" if speed<.5 else f"atempo=2,atempo={speed/2}" if speed>2 else f"atempo={speed}"
        cut = folder/"input.mp4"
        auto.ff("-ss",start,"-i",media,*(["-t",(end-start)/speed] if end else []),
                "-vf",",".join(filters),"-af",audio,
                "-preset","veryfast","-crf","16",cut)
        media=cut
    item={"v":str(media)}
    dub = mode=="voiceover"
    stages=Stages(job,folder,auto.event)
    cached=None
    if stages.previous and "generated" in stages.restorable and ready(stages.previous,c):
        cached=str(stages.previous/"fast-ai.json")
    if job.get("artifact") and not stages.previous:cached=None

    if cached and not dub:
        try:check_review(stages.previous)
        except (ValueError,OSError,AttributeError,TypeError,IndexError):cached=None
    if job.get("exportOnly") and not cached and (c.get("voice",True) or c.get("subtitles",True)):
        raise ValueError("Không thể xuất lại vì thiếu kết quả hoặc dữ liệu đã thay đổi. Hãy xử lý lại video trước.")
    if cached:
        previous=Path(cached).resolve(strict=True).parent
        if (previous/"fast-ai.json").exists():
            saved=json.loads((previous/"fast-ai.json").read_text("utf8"))
            if saved["key"]!=stages.key or not ready(previous,c):raise ValueError("Kết quả AI đã thay đổi hoặc thiếu tệp. Hãy xử lý lại.")
        audio=previous/("voice.wav" if dub else "Review-phim.wav")
        subtitles=previous/("translation.srt" if dub and c.get("translate",True) else "aligned.srt" if dub else "Review-phim.srt")
        if dub and c.get("voice",True) and (previous/"spoken.srt").is_file():subtitles=previous/"spoken.srt"
        import shutil
        for file in [audio,subtitles,previous/"translation.srt",previous/"Loi-dan.txt",previous/"review-script.txt",previous/".review-script.json",previous/".review-timing.json",previous/"aligned.srt",previous/"ocr-names.json"]:
            if file.is_file():shutil.copyfile(file,folder/file.name)
        if c.get("voice",True):
            item["a"]=str((folder/audio.name).resolve(strict=True))
        if c.get("subtitles",True):
            item["s"]=str((folder/subtitles.name).resolve(strict=True))
        report(35,"Dùng phụ đề và âm lồng đã lưu")
    elif c.get("voice",True) or c.get("subtitles",True):
        report(0,"Đang đọc lời thoại")
        srt=Path(c["srt"]) if c.get("srt") else src.with_suffix(".srt")
        recognized=False
        from review_guard import VISUAL_STYLES
        aligned=stages.restore("aligned","aligned.srt")
        if aligned:item["s"]=aligned
        elif not dub and preference("review-style") in VISUAL_STYLES:
            item["s"]=visual_captions(media,folder)
        elif srt.is_file() and not c.get('autoOnly'):
            rows=list(adjusted(parse_srt(srt),c,0))
            if not rows:raise ValueError("Không có câu phụ đề trong khoảng video đã chọn.")
            write_cues(folder/"source.srt",rows)
            item["s"]=str(folder/"source.srt")
        elif c.get("srt"):
            raise FileNotFoundError(str(srt))
        else:
            import shutil
            if stages.previous and "recognizing" in stages.restorable and (stages.previous/"speech.srt").is_file():
                shutil.copyfile(stages.previous/"speech.srt",folder/"speech.srt")
                if (stages.previous/"speech-vad.json").is_file():
                    shutil.copyfile(stages.previous/"speech-vad.json",folder/"speech-vad.json")
            stages.save("recognizing")
            recognized=True
            item["s"]=auto.caption(media,folder,{"fast":True,"model":c.get("model"),"language":c.get("language"),"skip_lyrics":c.get("lyrics",True)})
        from timeline_project import probe
        limit=probe(media)[1]
        original=list(parse_srt(Path(item["s"])))
        cues=[(a,min(b,limit),text) for a,b,text in original if a<limit and b>a]
        if not aligned and c.get("lyrics",True):
            from subtitle_timing import mask_lyrics
            cues=[(a,b,t) for a,b,s in cues if (t:=mask_lyrics(s).strip())]
        from fast_names import FilmNames
        names=FilmNames(c.get("terms",""))
        words=[]
        if aligned and stages.previous and (stages.previous/"ocr-names.json").is_file():
            saved=stages.restore("aligned","ocr-names.json")
            if saved:words=json.loads(Path(saved).read_text("utf8")).get("words",[])
        if recognized and c.get("ocrNames",True) and (c.get("language") or "auto").lower().split("-")[0] in ("zh","auto") and any(
                "\u4e00"<=ch<="\u9fff" for _,_,t in cues for ch in t):
            from fast_ocr import correct
            import subprocess
            report(16.9,"Đang đối chiếu tên riêng với phụ đề trên phim · RapidOCR")
            try:
                data=correct(media,cues,limit,folder,c.get("flipX",False),c.get("flipY",False),c.get("lyrics",True))
                cues=data["cues"]
                words=data["words"]
                auto.event(message=f'OCR · {data["lines"]} dòng, {len(words)} tên gợi ý, {len(data["changes"])} thay đổi')
            except (OSError,subprocess.SubprocessError,ValueError) as exc:
                auto.event(message=f"Không chạy được OCR ({type(exc).__name__}). Kiểm tra RapidOCR trong Tài nguyên. Giữ nhận dạng âm thanh.")
        if words:
            names.hint+=" Use these recurring Chinese names from on-screen subtitles only when mentioned. For Vietnamese use their standard Sino-Vietnamese readings, not pinyin. Prefer manual spellings. "+", ".join(words)
        if not aligned:
            cues=list(names.align(cues,start,speed,limit))
        if not cues:raise ValueError("Không có lời thoại trong video.")
        generated_dialogue = (dub and not c.get("gender") and c.get("voice",True)
                              and not (srt.is_file() and not c.get("autoOnly")))
        if generated_dialogue and not aligned and c.get("translate",True):
            from subtitle_tracks import connected_dialogue
            times=[line for line in Path(item["s"]).read_text("utf8").splitlines() if " --> " in line]
            joins={(original[i][0],original[i+1][0]) for i,t in enumerate(times)
                   if i+1<len(original) and t.endswith(" X-Continue:1")}
            cues=connected_dialogue(cues,{i for i,(a,b) in enumerate(zip(cues,cues[1:])) if (a[0],b[0]) in joins})
        if not aligned:write_cues(folder/"aligned.srt",cues)
        item["s"]=str(folder/"aligned.srt")
        stages.save("aligned")
        auto.event(message=f"Đã nhận dạng {len(cues)} câu",cues=len(cues))
        from fast_artifacts import speech_source
        engine,voice=speech_source(c)
        if engine and not voice:
            voice=preference("tts-voice-"+engine).split("\t")[0] or {"google":"vi","edge":"vi-VN-HoaiMyNeural"}.get(engine,"")
        if dub:
            cast={}
            if c.get("gender"):
                from dubbing_cast import scope,DEFAULTS
                lang=c.get("target","vi")
                try:pairs=json.loads(preference("voiceover-cast-presets") or "{}")
                except ValueError:pairs={}
                pair=pairs.get(scope(engine,lang,preference("voiceover-capcut-url"))) or DEFAULTS.get((engine,lang))
                if not pair or len(pair)!=2 or not all(pair):raise ValueError("Hãy chọn cặp giọng nam nữ trong Thiết lập chung.")
                cast=dict(male=pair[0],female=pair[1])
            if c.get("translate",True):
                report(17,"Đang dịch lời thoại")
                translated=stages.restore("translated","translation.srt")
                if translated:item["s"]=translated
                else:stages.attempt(lambda:auto.translate(item,{**cast,"names":names,"steps":stages,"Target":c.get("target","vi"),"Source":c.get("language","").replace("auto","")},folder,
                               c.get("local",False),dubbing=True))
                stages.save("translated")
            if c.get("voice",True):
                report(29,"Đang tạo giọng lồng tiếng")
                stages.attempt(lambda:auto.speech(item,dict(**cast,steps=stages,fast=True,follow_audio=True,timeline_end=limit,gap=c.get("gap",500),engine=engine,voice=voice,speed=c.get("rate",100),skip_lyrics=c.get("lyrics",True)),folder))
        else:
            report(17,"Đang viết và đọc "+("Review tóm tắt" if mode=="review_summary" else "Review"))
            if stages.restore("script",".review-script.json"):
                report(28.9,"Tiếp tục với kịch bản Review đã lưu")
            def part_done(stage,n,total):
                if stage=="write":report(17+12*n/total,f"Đã viết lời dẫn {n}/{total} phần")
                else:report(29+11*n/total,f"Đã tạo giọng {n}/{total} phần")
            part_done.cache=stages.fragment
            from threading import Lock
            event_lock=Lock()
            def log_part(message):
                with event_lock:auto.event(message=message)
            part_done.log=log_part
            stages.attempt(lambda:auto.review(item,dict(ocr_names=words,terms=c.get("terms",""),steps=stages,part_done=part_done,on_voice=lambda:report(29,"Đang tạo giọng Review"),Density=c.get("density"),ReviewMode="summary" if mode=="review_summary" else "detailed",
                        Engine=engine,Voice=voice,Plot=c.get("plot",""),Character=c.get("character",""),Speed=c.get("rate")),folder))
    if not dub and (item.get("s") or item.get("a")):check_review(folder)
    if ready(folder,c):stages.save("generated")
    report(40,"Đang áp dụng các lớp")
    if dub and c.get("gender") and item.get("s"):
        import re
        rows=[(a,b,re.sub(r"^\[(NAM|NU)\]\s*","",t)) for a,b,t in parse_srt(Path(item["s"]))]
        write_cues(folder/"clean.srt",rows)
        item["s"]=str(folder/"clean.srt")
    if "p" not in item:
        auto.project(item,folder,include_audio_tail=True)
    p=TimelineProject.load(Path(item["p"]))
    p.name="Fast Edit · "+src.stem
    p.subtitles_visible=c.get("subtitlesVisible",True)
    v=next(x for x in p.clips if x.kind=="video")
    if v.has_audio:v.base["volume"]=c.get("original",.3)
    v.base.update(scale=c.get("scale",1),rotation=c.get("rotation",0),
                  x=c.get("x",.5),y=c.get("y",.5))
    v.crop_edges=tuple(c.get("crop",[0,0,0,0]))
    if not c.get("showVideo",True):
        v.base["opacity"] = 0
        v.muted = True
    v.crop=c.get("aspect","")
    v.effect=c.get("filter","")
    from fast_style import filter_values,canvas_size
    if v.effect:v.visual_effects={v.effect:filter_values(c)}
    if c.get("remove_source"):v.watermark_removal=SubtitleCover(**c["remove_source"])
    if c.get("cover"):
        v.cover=cover_settings(c)
        if v.cover.track_id:v.cover.track_id=""
    for clip in p.clips[:]:
        if clip.start>=v.duration:
            p.clips.remove(clip)
            continue
        clip.duration=min(clip.duration,v.duration-clip.start)
        if clip.kind=="audio":
            if not c.get("voice",True):p.clips.remove(clip)
            else:
                clip.base["volume"]=c.get("gain",1)
                p.find_track(clip.track).name="Lồng tiếng" if dub else "Review phim"
        if clip.kind=="text":p.clips.remove(clip)
    if item.get("s") and c.get("subtitles",True):
        path=Path(item["s"])
        raw=parse_srt(path)
        if not dub:raw=review_cues(path,raw)
        rows=list(split_cues(((a,min(b,v.duration),t) for a,b,t in raw if a<v.duration),c))
        write_cues(folder/"Fast Edit.srt",rows)
        if not dub:check_review(folder,final=True)
        lane=p.add_track()
        lane.name="Phụ đề"
        if v.cover and c.get("coverTrack"):v.cover.track_id=lane.id
        for a,b,t in rows:
            caption(p.add_text(t,"Segoe UI","#ffffff",b-a,lane,a),c)
    for index,row in enumerate(text_rows(c),1):
        if not row["text"].strip():continue
        lane=p.add_track()
        lane.name=f"Text {index}"
        caption(p.add_text(row["text"],"Segoe UI","#ffffff",v.duration,lane,0),row)
    for key,top in (("watermark",.08),):
        if c.get(key,"").strip():
            t=p.add_text(c[key],c.get(key+"Font","Segoe UI"),c.get(key+"Color","#ffffff"),v.duration,p.add_track(),0)
            t.base.update(scale=c.get(key+"Scale",1),y=c.get(key+"Y",top),x=c.get(key+"X",.5),font_size=c.get(key+"Size",36),opacity=c.get(key+"Opacity",1))
    for row in c.get("marks",[]):
        t=p.add_text(row["text"],row["font"],row["color"],v.duration,p.add_track(),0)
        decorate(t,row)
    if c.get("brand"):
        row=c["brand"]
        t=p.add_text(row["text"],row["font"],"#ffffff",v.duration,p.add_track(),0)
        decorate(t,row)
    elif c.get("logo"):
        logo=p.import_clip(Path(c["logo"]),p.add_track(),0)
        logo.duration=v.duration
        logo.base.update(x=c.get("logoX",.85),y=c.get("logoY",.15),scale=c.get("logoScale",.16),opacity=c.get("logoOpacity",1))
    if c.get("music"):
        lane=p.add_track()
        pos=0
        while pos<v.duration:
            music=p.import_clip(Path(c["music"]),lane,pos)
            if music.kind!="audio" or music.duration<=0:raise ValueError("Nhạc nền không hợp lệ")
            music.duration=min(music.duration,v.duration-pos)
            music.base["volume"]=c.get("musicVolume",25)/100
            pos=music.end
    if not c.get("resolution") and c.get("custom"):
        if c["width"]%2 or c["height"]%2:raise ValueError("Chiều rộng và chiều cao phải là số chẵn.")
        p.width,p.height=c["width"],c["height"]
    p.width,p.height=canvas_size(c,p.width,p.height)
    p.fps=c.get("fps",30)
    edit=folder/"Fast Edit.rncclone"
    p.save(edit)
    ext=c.get("format","mp4")
    if ext not in ("mp4","mov","mkv","webm","avi"):raise ValueError("Định dạng xuất không hợp lệ.")
    def next_path(i):
        return root/(src.stem[:90]+" - Fast Edit"+(f" ({i})" if i else "")+"."+ext)
    index=0
    while next_path(index).exists():index+=1
    dest=next_path(index)
    staged=folder/("render."+ext)
    auto.event(destination=str(dest),percent=45,message="Đang xuất video")
    # Keep the AAC track at the timeline mixer rate unless explicitly overridden.
    rate=c.get("sample_rate") or (44100 if ext in ("mp4","mov","mkv") else None)
    export_timeline(p,staged,ExportOptions(prefer_gpu=c.get("gpu",True),crf=c.get("crf",21),sample_rate=rate,
                    normalize_output=bool(c.get("output_normalize",False)),target_lufs=float(c.get("output_lufs",-16)),
                    rate_control="bitrate" if c.get("kbps") else "crf",video_kbps=c.get("kbps") or 8000,
                    short_edge=c.get("resolution") or None,codec=c.get("codec",""),speed_preset=c.get("exportSpeed","balanced"),
                    brightness=c.get("brightness",0),contrast=c.get("contrast",1),saturation=c.get("saturation",1)),
                    update=lambda stage,n,msg:report(45+round(n*.54,3),msg or "Đang xuất video"))
    report(99,"Đang lưu vào Kho")
    import os
    while True:
        try:
            if os.name=="nt":staged.rename(dest)
            else:
                os.link(staged,dest)
                staged.unlink()
            break
        except FileExistsError:
            index+=1
            dest=next_path(index)
    auto.event(percent=100,message="Hoàn tất",destination=str(dest),result=str(dest),project=str(edit))


if __name__=="__main__":
    app=QApplication([])
    try:
        process(json.load(sys.stdin))
    except Exception as exc:
        traceback.print_exc()
        auto.event(error=str(exc) or type(exc).__name__)
        sys.exit(1)

