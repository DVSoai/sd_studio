"""Page analysis and rendering. Only text is sent for online translation."""
from pathlib import Path
import re, json, os, sys, subprocess, tempfile
if not getattr(sys,"frozen",False):
    sys.path.append(str(Path(__file__).resolve().parents[1]/"editor"))
from studio_preferences import preference
from PySide6.QtCore import Qt,QRect,QRectF
from PySide6.QtGui import QPainter,QFont,QFontMetrics,QFontMetricsF,QColor,QImage

ROOT=Path(os.environ["LOCALAPPDATA"])/"SD Studio"/"StoryTranslation"/"Projects"
SCRIPT=Path(__file__).with_name("comic_ocr.ps1")
if not SCRIPT.exists():
    SCRIPT=Path(__file__).parents[1]/"AI"/"comic_ocr.ps1"


def manga_folder(part):
    # Allow each component to be installed independently in Resource Center.
    relative,files={
        "runtime":("runtime",("python/python.exe","source/manga_translator/__init__.py","site/torch/__init__.py","ready.json")),
        "detector":("models/detection",("detect-20241225.ckpt",)),
        "ocr48":("models/ocr",("ocr_ar_48px.ckpt","alphabet-all-v7.txt")),
        "lama":("models/inpainting",("inpainting_lama_mpe.ckpt",)),
    }[part]
    custom=preference("models-directory")
    main=Path(sys.executable).resolve().parents[2] if getattr(sys,"frozen",False) else Path(__file__).resolve().parents[1]
    if main.name=="Release" and main.parent.name=="bin":main=main.parent.parent
    models=Path(custom) if custom and Path(custom).is_dir() else main/"AI/models"
    folders=[models/("manga-"+part)]
    folders.extend(Path(os.environ["LOCALAPPDATA"])/app/"StoryTranslation/Manga"/relative for app in ("SD Studio",))
    for folder in folders:
        if all((folder/f).is_file() and (folder/f).stat().st_size for f in files):return folder
    raise RuntimeError("Thiếu tài nguyên "+part+". Kiểm tra Trung tâm tài nguyên → Tài nguyên dịch truyện.")


def recognize(path,language,engine="RapidOCR"):
    if engine=="Manga OCR 48px":
        runtime=manga_folder("runtime")
        folder=Path(sys.executable).parent/"ComicOCR" if getattr(sys,"frozen",False) else Path(__file__).resolve().parent.parent/"bin/Release/ComicOCR"
        if not folder.exists():folder=Path(__file__).resolve().parent.parent/"ComicOCR"
        with tempfile.TemporaryDirectory() as tmp:
            result=Path(tmp)/"lines.json"
            proc=subprocess.run([str(runtime/"python/python.exe"),"-I","-B",str(folder/"manga_ocr_worker.py"),
                str(path),str(runtime),str(manga_folder("detector")),str(manga_folder("ocr48")),
                str(setting("detection-size",1536,512,2560)),preference("comic-reading-order","rtl"),str(result)],
                capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW,timeout=300)
            if proc.returncode or not result.exists():raise RuntimeError("Manga OCR 48px. "+proc.stderr.decode(errors="replace")[-300:])
            return group(json.loads(result.read_text("utf8")))

    if engine=="RapidOCR":
        folder=(Path(sys.executable).parent/"ComicOCR" if getattr(sys,"frozen",False)
                else Path(__file__).parents[1]/"bin"/"Release"/"ComicOCR")
        with tempfile.TemporaryDirectory() as tmp:
            result=Path(tmp)/"ocr.json"
            from worker_runtime import worker_python
            proc=subprocess.run([worker_python(),"-I",str(folder/"comic_rapid.py"),str(path),str(result),str(setting("detection-size",1536,512,2560))],
                capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW,timeout=120)
            if proc.returncode or not result.exists():
                raise RuntimeError("RapidOCR không chạy được. Chọn Windows OCR hoặc kiểm tra ComicOCR. "+proc.stderr.decode(errors="replace")[-240:])
            rapid=json.loads(result.read_text("utf8"))
            if language in ("auto","en") and any(re.search(r"[A-Za-z]{7}",l["text"]) for l in rapid):
                try:
                    spaced=windows_lines(path,"en")
                except (ValueError,OSError,subprocess.TimeoutExpired):
                    spaced=[]
                for l in rapid:
                    box=l["words"][0]
                    for candidate in spaced:
                        words=candidate["words"]
                        if not words or not (box["y"] <= words[0]["y"]+words[0]["h"]/2 <= box["y"]+box["h"]):continue
                        if abs(words[0]["x"]-box["x"])>box["h"]:continue
                        a,b=l["text"],candidate["text"]
                        key=lambda t:re.sub(r"[^a-z0-9]","",t.lower())
                        if b.count(" ")>a.count(" ") and key(a) and key(a)==key(b):
                            l["text"]=b
                            break
            for line in rapid:
                line["text"]=re.sub(r"([,!?])(?=[A-Za-z])",r"\1 ",line["text"])
            return group(rapid)
    return group(windows_lines(path,language))


def windows_lines(path,language):

    with tempfile.TemporaryDirectory() as tmp:
        result=Path(tmp)/"words.json"
        proc=subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-File",str(SCRIPT),
            "-InputFile",str(path),"-OutputFile",str(result),"-Regions","-Language",language],
            capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW,timeout=90)
        if proc.returncode or not result.exists():
            raise ValueError("Không nhận dạng được ảnh. Kiểm tra gói OCR Windows cho "+language+" hoặc chọn Tự động.")
        lines=json.loads(result.read_text("utf-8-sig"))
    return lines


EFFECTS=set("TAP BUZZ RUSTLE THUMP HITCH BRUSH KNOCK CLICK CLACK CREAK CRUNCH SIGH SWISH SIP CLINK GIGGLE CHUCKLE SHAKE SPLASH SWAY THUD STEP DRIP HUM SWIRL SWASH BRUSH SWOSH PADDLE CATCH SLIP HISS SNAP ZIP HUSH ROLL TICK CRASH BREATHE".split())


def group(lines):
    groups=[]
    for line in lines:
        words=line["words"]
        if not words or not line["text"].strip():continue
        x=min(w["x"] for w in words)
        y=min(w["y"] for w in words)
        right=max(w["x"]+w["w"] for w in words)
        bottom=max(w["y"]+w["h"] for w in words)
        h=bottom-y
        rect=[int(x),int(y),int(right-x),int(h)]
        for g in reversed(groups):
            if line["text"].strip().upper() in EFFECTS or g["original"].strip().upper() in EFFECTS:
                continue
            a,b,c,d=g["rect"]
            if (-.55*h<=y-b-d<.95*h and y>b and min(right,a+c)>max(x,a)
                    and abs(x+right-2*a-c)<max(c,right-x)*.85):
                g["rect"]=[min(x,a),b,max(a+c,right)-min(x,a),bottom-b]
                g["original"]+=" "+line["text"]
                g["lines"].append(rect)
                break
        else:
            groups.append(dict(rect=rect,lines=[rect.copy()],original=line["text"],translated="",size=0))
    for group in groups:
        t=group["original"]
        t=re.sub(r"(?<=[a-z])- (?=[a-z])","",t)
        t=re.sub(r"(?<=[a-z])\.(?=[A-Z])",". ",t)
        group["original"]=t
        if t.split() and all(part in EFFECTS for part in re.findall("[A-Z]+",t.upper())) and re.search("[a-zA-Z]",t):
            group["hidden"]=True
            group["effect"]=True
    return groups


def setting(key,default,lo,hi):
    try:return min(hi,max(lo,int(preference("comic-"+key))))
    except ValueError:return default


def route():
    mode="local" if preference("comic-ai-mode")=="local" else "online"
    provider=preference("comic-"+mode+"-source") or "shared-ai"
    names={"shared-ai":"Theo thứ tự nguồn của Cấu hình AI","google":"Google Dịch","m2m100":"M2M100",
           "lmstudio":"LM Studio","ollama":"Ollama","gemini-web":"Gemini Web","chatgpt-web":"ChatGPT Web"}
    return mode,("Cục bộ" if mode=="local" else "Trực tuyến")+" · "+names.get(provider,provider)


def translate(texts,source,target,exe=None,mode=None):
    if not texts:return []
    from profile_store import Profile
    from ai_api import order
    from speech_jobs import routes,providers
    from translation_engine import comic
    release=Path(exe).resolve().parent if exe else (Path(sys.executable).parent if getattr(sys,"frozen",False) else Path(__file__).resolve().parents[1]/"bin/Release")
    root=release.parents[1]
    profile=Profile(root)
    current="local" if profile.read("comic-ai-mode").strip()=="local" else "online"
    if mode and mode!=current:
        raise ValueError("Chế độ dịch đã thay đổi. Vui lòng bắt đầu lại.")
    local=current=="local"
    first=profile.read("comic-"+current+"-source").strip() or "shared-ai"
    if first not in dict(providers(local)):
        raise ValueError("Nguồn dịch truyện không thuộc chế độ đang chọn.")
    keys=list(dict.fromkeys(([first] if first!="shared-ai" else [])+order(profile,local)))
    if local:keys=keys[:1]
    source="zh" if source=="zh-CN" else source
    target="zh" if target=="zh-CN" else target
    if source=="auto" and keys==["m2m100"]:
        sample=" ".join(texts)
        source=next((code for pattern,code in [("[ぁ-ヿ]","ja"),("[가-힣]","ko"),("[一-鿿]","zh"),("[ăâđêôơưạ-ỹ]","vi")]
                     if re.search(pattern,sample,re.I)),"en")
    context=profile.read("comic-context-notes")[:4000]
    chain=[]
    if source!=target:
        for key in keys:
            try:
                chain.extend(dict(item,context=context) for item in routes(root,profile,local,key,source))
            except ValueError:
                if local:raise
    job=dict(rows=texts,source=source,target=target,routes=chain,glossary=context,apiSize=12)
    output=comic(profile,job,release)["lines"]
    if len(output)!=len(texts) or any(not isinstance(t,str) or not t.strip() for t in output):
        raise ValueError("Nguồn dịch trả thiếu lời thoại.")
    return output


def ordered(regions,direction):
    bands=[]
    for r in sorted(regions,key=lambda r:r["rect"][1]):
        if bands:
            first=bands[-1][0]["rect"]
            if r["rect"][1]-first[1]<=min(24,first[3]/2,r["rect"][3]/2):
                bands[-1].append(r)
                continue
        bands.append([r])
    return [r for band in bands for r in sorted(band,key=lambda r:r["rect"][0],reverse=direction!="ltr")]


def restore(path,regions,method):
    import hashlib
    active=[r for r in regions if r.get("lines") and not r.get("hidden")]
    if not active or method=="flat":return
    folder=(Path(sys.executable).parent/"ComicOCR" if getattr(sys,"frozen",False)
            else Path(__file__).parents[1]/"bin"/"Release"/"ComicOCR")
    request=json.dumps(dict(path=str(path),size=setting("inpainting-size",1024,512,2048),regions=[r["lines"] for r in active]))
    key=hashlib.sha256((method+"-v1-"+request).encode()).hexdigest()
    dest=path.parent/("clean-"+key+".png")
    if not dest.is_file():
        from worker_runtime import worker_python
        python=worker_python()
        extra=[]
        if method=="lama":
            runtime=manga_folder("runtime")
            python=str(runtime/"python/python.exe")
            extra=[str(runtime),str(manga_folder("lama"))]
        with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
            spec=Path(tmp)/"mask.json"
            spec.write_text(request,"utf8")
            output=Path(tmp)/"clean.png"
            proc=subprocess.run([python,"-I","-B",str(folder/"comic_clean.py"),str(spec),str(output),*extra],
                capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW,timeout=240)
            if proc.returncode or not output.is_file():
                raise RuntimeError("Lỗi phục hồi nền. "+proc.stderr.decode(errors="replace")[-220:])
            output.replace(dest)
    for r in active:r["background"]=dest.name


def phrase_key(text):
    import unicodedata
    return re.sub(r"[^\w]","",unicodedata.normalize("NFKC",text).casefold())


def reviewed_phrases(path):
    if not path:return {}
    data=json.loads(Path(path).read_text("utf-8-sig"))
    if data.get("format")!="sd-comic":raise ValueError("Chọn dự án dịch của SD Studio.")
    candidates={}
    for page in data["pages"]:
        for r in page["regions"]:
            key=phrase_key(r["original"])
            if len(key)>=12 and not r.get("hidden") and r["translated"].strip():
                candidates.setdefault(key,set()).add(r["translated"])
    return {key:next(iter(values)) for key,values in candidates.items() if len(values)==1}


def process(path,regions,source,target,ocr_only=False,engine="RapidOCR",method="fast",effects=False,memory=None,exe=None,mode=None):
    new=ocr_only or not regions
    if new:
        regions=ordered(recognize(path,source,engine),preference("comic-reading-order","rtl"))
        size=setting("font-size",0,0,100)
        for r in regions:r["size"]=size
    for r in regions:
        if r.get("effect") and effects and not r.get("translated") and not r.get("manual_visibility"):
            r["hidden"]=False
        r.pop("background",None)
    restore(path,regions,method)
    if not ocr_only:
        todo=[]
        for r in regions:
            if r.get("hidden") or not r["original"].strip() or r["translated"].strip():continue
            reviewed=(memory or {}).get(phrase_key(r["original"]))
            if reviewed:r["translated"]=reviewed
            else:todo.append(r)
        options=dict(exe=exe,mode=mode) if exe else {}
        for r,t in zip(todo,translate([r["original"] for r in todo],source,target,**options)):
            r["translated"]=t
    return regions


FLAGS=int(Qt.AlignCenter)|int(Qt.TextWordWrap)

def protect_edges(image,rect):
    """Keep ink connected to the drawing outside the OCR group."""
    from PySide6.QtGui import QRegion
    outer=rect.adjusted(-3,-3,3,3).intersected(image.rect())
    if outer.isEmpty() or outer.width()*outer.height()>500000:return QRegion()
    left,right,top,bottom=outer.left(),outer.right(),outer.top(),outer.bottom()
    stack=[(x,y) for x in range(left,right+1) for y in (top,bottom)]
    stack.extend((x,y) for x in (left,right) for y in range(top,bottom+1))
    seen=set()
    keep=QRegion()
    while stack:
        x,y=stack.pop()
        if (x,y) in seen or not outer.contains(x,y):continue
        seen.add((x,y))
        if image.pixelColor(x,y).lightness()>182:continue
        if rect.contains(x,y):keep=keep.united(QRect(x-1,y-1,3,3))
        if len(seen)>16000:break
        stack.extend(((x-1,y),(x+1,y),(x,y-1),(x,y+1)))
    return keep


def prepare(image,regions,clean=False,assets=None,page=None):
    backgrounds={}
    paper=QImage(str(assets/page["panel_clean"])) if assets and page and page.get("panel_clean") else QImage()
    use_paper=not paper.isNull() and paper.size()==image.size()
    out=(paper if use_paper else image).convertToFormat(QImage.Format_RGB32).copy()
    runs=[]
    p=QPainter(out)
    try:
        hidden={p["id"] for p in (page or {}).get("panels",[]) if p.get("hidden")}
        for r in regions:
            if r.get("panel_id") in hidden or r.get("hidden") or (not clean and not r["translated"]):continue
            name=r.get("background","")
            if assets and re.fullmatch(r"clean-[a-f0-9]{64}\.png",name) and name not in backgrounds:
                backgrounds[name]=QImage(str(assets/name))
            restored=backgrounds.get(name)
            samples=[]
            keep=None
            p.save()
            for line in r.get("lines") or [r["rect"]]:
                box=QRect(*line).intersected(image.rect())
                if box.isEmpty():continue
                colors=[image.pixelColor(i,j) for i in range(box.left(),box.right()+1,2)
                        for j in (box.top(),box.bottom())]
                colors.sort(key=lambda z:z.lightness())
                color=colors[len(colors)//2]
                if color.lightness()>195:
                    color=colors[int(.8*len(colors))]
                    if color.lightness()>246:color=QColor("white")
                samples.append(color.lightness())
                if use_paper and r.get('on_clean'):continue
                if restored is not None and restored.size()==image.size():
                    p.drawImage(box,restored,box)
                    continue
                if keep is None and color.lightness()>195 and r.get("lines"):
                    keep=protect_edges(image,QRect(*r["rect"]))
                    if not keep.isEmpty():
                        from PySide6.QtGui import QRegion
                        p.setClipRegion(QRegion(image.rect()).subtracted(keep))
                p.fillRect(box,color)
            p.restore()
            if clean or not samples:continue
            rect=QRectF(*r["rect"])
            font=QFont(r.get("font","Segoe UI"))
            imported=r.get("imported_style")
            if not imported:
                font.setHintingPreference(QFont.PreferNoHinting)
                font.setStyleStrategy(QFont.PreferAntialias|QFont.NoSubpixelAntialias)
            font.setBold(r.get("bold",True))
            if imported:rect=rect.adjusted(2,2,-2,-2)
            flags=int(Qt.TextWordWrap|Qt.AlignVCenter|{"left":Qt.AlignLeft,"right":Qt.AlignRight}.get(r.get("align"),Qt.AlignHCenter))
            size=min(300,r.get("size") or min(52,int(rect.height()+2)))
            while True:
                font.setPixelSize(max(1,size))
                bound=QFontMetrics(font).boundingRect(rect.toRect(),int(Qt.TextWordWrap|Qt.AlignCenter),r["translated"]) if imported else QFontMetricsF(font).boundingRect(rect,flags,r["translated"])
                if size<=4 or (bound.height()<=rect.height() and bound.width()<=rect.width()):break
                size-=1
            color=QColor(r.get("color") or ("#101222" if sum(samples)/len(samples)>128 else "#ffffff"))
            runs.append((rect,font,color,r["translated"],r.get("rotation",0),flags,QRectF(*r["rect"])))
    finally:
        p.end()
    return out,runs


def draw_text(p,runs):
    p.save()
    p.setRenderHint(QPainter.TextAntialiasing)
    p.setRenderHint(QPainter.Antialiasing)
    for rect,font,color,text,angle,flags,bounds in runs:
        p.save()
        if angle:
            p.translate(bounds.topLeft())
            p.rotate(angle)
            p.translate(-bounds.topLeft())
        p.setClipRect(bounds,Qt.IntersectClip)
        p.setFont(font)
        p.setPen(color)
        p.drawText(rect,flags,text)
        p.restore()
    p.restore()


def composite(out,page,assets):
    if page.get("overlay"):
        from comic_brush import layer
        overlay=layer(page,assets,out.size())
        p=QPainter(out)
        p.drawImage(0,0,overlay)
        p.end()
    return out


def render(image,regions,clean=False,scale=1,assets=None,page=None):
    out,runs=prepare(image,regions,clean,assets,page)
    if page:composite(out,page,assets)
    if scale!=1:
        out=out.scaled(out.size()*scale,Qt.IgnoreAspectRatio,Qt.SmoothTransformation)
    p=QPainter(out)
    try:
        p.scale(scale,scale)
        draw_text(p,runs)
    finally:p.end()
    return out


def manga_cli(args,release):
    """Keep directory, chapter and page arguments compatible with existing jobs."""
    command=args[0]
    if command=="--comic-translate":
        job=json.loads(Path(args[1]).read_text("utf-8-sig"))
        output=translate(job["Lines"],job["Source"],job["Target"],release/"SD Studio.exe",job["Mode"])
        Path(args[2]).write_text(json.dumps(output,ensure_ascii=False),"utf8")
        return
    if command=="--manga":
        import manga_library as library
        from threading import Event
        root,name,urls=Path(args[1]),args[2].strip(),args[3:]
        if not name or name.endswith(".") or re.search(r'[<>:"/\\|?*\x00-\x1f]',name) or Path(name).is_reserved():
            raise ValueError("Tên chương không hợp lệ.")
        library.direct_links(urls)
        folder=root/name
        folder.mkdir(parents=True,exist_ok=False)
        library.download(root,dict(title=name),dict(title=name),Event(),lambda *_:None,folder,urls)
        return
    image,models=map(lambda x:Path(x).resolve(),args[1:3])
    runtime=models/"manga-runtime"
    detector=models/"manga-detector"
    ocr=models/"manga-ocr48"
    editor=release.parents[1]/"editor"
    python=runtime/"python/python.exe"
    size=setting("detection-size",1536,512,2560)
    direction=preference("comic-reading-order") or "rtl"
    def worker(script,params=(),job=None):
        proc=subprocess.run([python,"-I","-B","-X","utf8",editor/script,*params],
            input=json.dumps(job).encode() if job else None,timeout=600,
            capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW)
        if proc.returncode:raise RuntimeError(proc.stderr.decode("utf8","replace")[-350:])
        return proc.stdout.decode("utf8").rstrip()
    if command=="--manga-ocr":
        text=worker("manga_ocr_worker.py",[image,runtime,detector,ocr,str(size),direction])
        Path(args[3]).write_text(text,"utf8")
        return
    source,target=args[3:5]
    destinations=[None if x=="-" else Path(x).absolute() for x in args[5:7]]
    active=[p for p in destinations if p]
    if not active or len(set(active))!=len(active) or any(p.exists() or p.suffix.lower()!=".png" for p in active) or Path(args[7]).absolute() in active:
        raise ValueError("Chọn tên tệp PNG mới cho từng kết quả.")
    with tempfile.TemporaryDirectory() as tmp:
        clean,output=Path(tmp)/"clean.png",Path(tmp)/"translated.png"
        def run(**kw):
            return json.loads(worker("manga_page_worker.py",job=dict(runtime=str(runtime),clean=str(clean),**kw)))
        result=run(phase="prepare",image=str(image),detector=str(detector),ocr=str(ocr),
            lama=str(models/"manga-lama"),source=source,detectLanguage=bool(destinations[1]),
            readingOrder=direction,detectionSize=size,inpaintingSize=setting("inpainting-size",1024,512,2048))
        if len(result["original"])!=len(result["regions"]):raise ValueError("Thiếu vùng chữ.")
        if destinations[1]:
            result["translated"]=translate(result["original"],result["language"],target,release/"SD Studio.exe")
            run(phase="render",output=str(output),target=target,regions=result["regions"],
                translated=result["translated"],fontSize=setting("font-size",0,0,100))
        published=[]
        try:
            for path,stage in zip(destinations,[clean,output]):
                if path:
                    with path.open("xb") as file:
                        published.append(path)
                        file.write(stage.read_bytes())
            Path(args[7]).write_text(json.dumps(result,ensure_ascii=False),"utf8")
        except Exception:
            for path in published:path.unlink(missing_ok=True)
            raise
