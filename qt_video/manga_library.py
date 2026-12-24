"""Durable chapter records shared with SD Studio's comic editor."""
import hashlib
import json
import re
from pathlib import Path
from zipfile import ZipFile
from PySide6.QtGui import QImage, QImageReader
from manga_sources import pages, image_bytes


def segment(item):
    title = re.sub(r'[\x00-\x1f<>:"/\\|?*]', "_", item["title"]).strip(" .")[:44]
    return title+"--"+hashlib.sha256(item["url"].encode()).hexdigest()[:14]


def location(root, b, ch):
    return Path(root)/segment(b)/segment(ch)


def natural(name):
    return re.sub(r"\d+",lambda m:m.group().zfill(12),name.casefold())


def record(folder):
    if not (folder/"chapter.json").exists():
        try:
            names=sorted((f.name for f in folder.iterdir() if not f.name.startswith(".")
                          and f.suffix.lower() in {".jpg",".jpeg",".png",".bmp",".gif",".webp"}
                          and not f.is_symlink() and f.is_file()),key=natural)
        except OSError:
            return {}
        if not names:
            return {}
        return {"book":{"title":folder.parent.name},"chapter":{"title":folder.name},
                "files":names,"total":len(names),"status":"Hoàn tất","local":True}
    try:
        obj=json.loads((folder/"chapter.json").read_text("utf-8-sig"))
        if not isinstance(obj,dict):
            return {}
        for key,default in (("book",folder.parent.name),("chapter",folder.name)):
            if not isinstance(obj.get(key),dict):
                obj[key]={}
            obj[key].setdefault("title",default)
        if not isinstance(obj.get("files"),list):
            mapping=obj.get("page_files")
            if not isinstance(mapping,dict):
                return {}
            obj["files"]=[mapping[k] for k in sorted(mapping,key=natural)]
        obj["total"]=int(obj.get("total") or len(obj["files"]))
        return obj
    except (ValueError,OSError,TypeError):
        return {}


def save(folder, data):
    tmp=folder/"chapter.json.tmp"
    tmp.write_text(json.dumps(data,ensure_ascii=False),encoding="utf8")
    tmp.replace(folder/"chapter.json")


def files(folder, data):
    return [folder/x for x in data.get("files",[]) if isinstance(x,str) and Path(x).name==x
            and (folder/x).is_file() and not (folder/x).is_symlink()]


def shelf(root):
    if not root.is_dir():
        return []
    items=[]
    def folders(parent):
        try:
            return [d for d in parent.iterdir() if not d.name.startswith(".") and d.is_dir()
                    and not d.is_symlink() and not getattr(d,"is_junction",lambda:False)()
                    and d.resolve().is_relative_to(root.resolve())]
        except OSError:
            return []
    for book in folders(root):
        children=[(d,data) for d in folders(book) if (data:=record(d))]
        if children:
            items.extend(children)
        elif (data:=record(book)):
            if data.get("local"):
                data["book"]["title"]=book.name
            items.append((book,data))
    return sorted(items,key=lambda x:x[0].stat().st_mtime,reverse=True)


def download(root,b,ch,stop,notify):
    folder=location(root,b,ch)
    if not folder.resolve().is_relative_to(Path(root).resolve()):
        raise ValueError("Thư mục chương không hợp lệ.")
    folder.mkdir(parents=True,exist_ok=True)
    data=record(folder)
    if data and data.get("chapter",{}).get("url")!=ch["url"]:
        raise ValueError("Thư mục này đã chứa chương khác.")
    valid={}
    for key,name in data.get("page_files",{}).items():
        if key.isdigit() and Path(name).name==name and not (folder/name).is_symlink() and QImageReader(str(folder/name)).canRead():
            valid[key]=name
    total=data.get("total",0)
    if total and all(str(n) in valid for n in range(1,total+1)) and data.get("status")=="Hoàn tất":
        notify(total,total)
        return folder
    urls=pages(ch)
    if valid and total!=len(urls):
        raise ValueError("Số trang đã đổi. Đã giữ nguyên bản đang tải.")
    data.update(book=b,chapter=ch,total=len(urls),page_files=valid)
    def persist(status):
        data.update(files=[valid[k] for k in sorted(valid,key=int)],downloaded=len(valid),status=status)
        save(folder,data)
        notify(len(valid),len(urls))
    persist("Đang tải")
    try:
        for n,url in enumerate(urls,1):
            if str(n) in valid:
                continue
            if stop.is_set():
                persist("Đã dừng")
                return folder
            raw=image_bytes(ch,url)
            image=QImage.fromData(raw)
            if image.isNull():
                raise ValueError(f"Trang {n} không phải ảnh hợp lệ.")
            ext="jpg" if raw.startswith(b"\xff\xd8") else "png" if raw.startswith(b"\x89PNG") else "webp" if raw[8:12]==b"WEBP" else "img"
            name=f"{n:04}.{ext}"
            temp=folder/(name+".part")
            temp.write_bytes(raw)
            temp.replace(folder/name)
            valid[str(n)]=name
            persist("Hoàn tất" if len(valid)==len(urls) else "Đang tải")
    except Exception:
        persist("Chưa hoàn tất")
        raise
    return folder


def export(folder, dest):
    with ZipFile(dest,"x") as zipfile:
        for n,page in enumerate(files(folder,record(folder)),1):
            zipfile.write(page,f"{n:04}"+page.suffix)

