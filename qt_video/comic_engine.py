"""Page analysis and rendering. Only text is sent for online translation."""
from pathlib import Path
import re, json, os, sys, subprocess, tempfile
if not getattr(sys,"frozen",False):
    sys.path.append(str(Path(__file__).resolve().parents[1]/"editor"))
from studio_preferences import preference
from PySide6.QtCore import Qt,QRect,QRectF
from PySide6.QtGui import QPainter,QFont,QFontMetricsF,QColor,QImage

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
    main=Path(sys.executable).resolve().parents[3] if getattr(sys,"frozen",False) else Path(__file__).resolve().parents[1]
    if main.name=="Release" and main.parent.name=="bin":main=main.parent.parent
    models=Path(custom) if custom and Path(custom).is_dir() else main/"AI/models"
    folders=[models/("manga-"+part)]
    folders.extend(Path(os.environ["LOCALAPPDATA"])/app/"StoryTranslation/Manga"/relative for app in ("SD Studio","Rinachi Studio"))
    for folder in folders:
        if all((folder/f).is_file() and (folder/f).stat().st_size for f in files):return folder
    raise RuntimeError("Thiếu tài nguyên "+part+". Kiểm tra Trung tâm tài nguyên → Tài nguyên dịch truyện.")


def recognize(path,language,engine="RapidOCR"):
    if engine=="Manga OCR 48px":
        runtime=manga_folder("runtime")
        folder=Path(sys.executable).parent.parent/"ComicOCR" if getattr(sys,"frozen",False) else Path(__file__).resolve().parent.parent/"bin/Release/ComicOCR"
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
        folder=(Path(sys.executable).parent.parent/"ComicOCR" if getattr(sys,"frozen",False)
                else Path(__file__).parents[1]/"bin"/"Release"/"ComicOCR")
        with tempfile.TemporaryDirectory() as tmp:
            result=Path(tmp)/"ocr.json"
            proc=subprocess.run(["python.exe","-I",str(folder/"comic_rapid.py"),str(path),str(result),str(setting("detection-size",1536,512,2560))],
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
    if not exe:
        folder=Path(sys.executable).parent.parent if getattr(sys,"frozen",False) else Path(__file__).parents[1]/"bin"/"Release"
        exe=folder/"SD Studio.exe"
    with tempfile.TemporaryDirectory() as tmp:
        request=Path(tmp)/"source.json"
        reply=Path(tmp)/"result.json"
        request.write_text(json.dumps(dict(Mode=mode or route()[0],Source=source,Target=target,Lines=texts)),"utf8")
        proc=subprocess.run([str(exe),"--comic-translate",str(request),str(reply)],
                            capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW,timeout=360)
        if proc.returncode or not reply.exists():
            raise RuntimeError(proc.stderr.decode("utf8","replace").strip()[-350:] or "Nguồn dịch chưa sẵn sàng. Kiểm tra Cấu hình AI.")
        output=json.loads(reply.read_text("utf-8-sig"))
        if not isinstance(output,list) or len(output)!=len(texts) or any(not isinstance(t,str) or not t.strip() for t in output):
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
    folder=(Path(sys.executable).parent.parent/"ComicOCR" if getattr(sys,"frozen",False)
            else Path(__file__).parents[1]/"bin"/"Release"/"ComicOCR")
    request=json.dumps(dict(path=str(path),size=setting("inpainting-size",1024,512,2048),regions=[r["lines"] for r in active]))
    key=hashlib.sha256((method+"-v1-"+request).encode()).hexdigest()
    dest=path.parent/("clean-"+key+".png")
    if not dest.is_file():
        python="python.exe"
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


def prepare(image,regions,clean=False,assets=None):
    backgrounds={}
    out=image.convertToFormat(QImage.Format_RGB32).copy()
    runs=[]
    p=QPainter(out)
    try:
        for r in regions:
            if r.get("hidden") or (not clean and not r["translated"]):continue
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
            font.setHintingPreference(QFont.PreferNoHinting)
            font.setStyleStrategy(QFont.PreferAntialias|QFont.NoSubpixelAntialias)
            font.setBold(r.get("bold",True))
            size=r.get("size") or min(52,int(rect.height()+2))
            while True:
                font.setPixelSize(max(1,size))
                bound=QFontMetricsF(font).boundingRect(rect,FLAGS,r["translated"])
                if size<=5 or r.get("size") or (bound.height()<=rect.height() and bound.width()<=rect.width()):break
                size-=1
            color=QColor(r.get("color") or ("#101222" if sum(samples)/len(samples)>128 else "#ffffff"))
            runs.append((rect,font,color,r["translated"]))
    finally:
        p.end()
    return out,runs


def draw_text(p,runs):
    p.save()
    p.setRenderHint(QPainter.TextAntialiasing)
    for rect,font,color,text in runs:
        p.setFont(font)
        p.setPen(color)
        p.drawText(rect,FLAGS,text)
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
    out,runs=prepare(image,regions,clean,assets)
    if page:composite(out,page,assets)
    if scale!=1:
        out=out.scaled(out.size()*scale,Qt.IgnoreAspectRatio,Qt.SmoothTransformation)
    p=QPainter(out)
    try:
        p.scale(scale,scale)
        draw_text(p,runs)
    finally:p.end()
    return out
