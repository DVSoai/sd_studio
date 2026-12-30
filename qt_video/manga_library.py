"""Durable chapter records shared with SD Studio's comic editor."""
import hashlib
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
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
    if tmp.is_symlink():
        raise ValueError("Tệp tạm không hợp lệ.")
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


def roots(*folders):
    result=[]
    for value in folders:
        if not value or not isinstance(value,(Path,str)):
            continue
        try:
            path=Path(value).expanduser()
            if not path.is_absolute():continue
            path=path.resolve()
            if path!=Path(path.anchor) and path not in result:
                result.append(path)
        except (OSError,RuntimeError,ValueError):
            continue
        if len(result)>=128:break
    return result


def owner(folders,folder):
    try:
        path=Path(folder).resolve()
        for root in folders:
            if path!=root and path.is_relative_to(root):
                return root
    except (OSError,RuntimeError,ValueError):
        pass
    return None


def book_key(book):
    return book.get("url") or str((book.get("provider"),book["title"]))


def complete(data,count):
    return bool(count and count==data.get("total") and data.get("status","Hoàn tất")=="Hoàn tất")


def inventory(folders):
    unique={}
    def score(f,d):
        n=len(files(f,d))
        return (complete(d,n),n)
    for root in folders:
        for folder,data in shelf(root):
            ch=data["chapter"]
            key=(book_key(data["book"]),ch.get("url") or str(folder))
            old=unique.get(key)
            if old and score(*old)>=score(folder,data):
                continue
            unique[key]=(folder,data)
    return list(unique.values())


def saved_links(data):
    from ai_api import unprotect
    try:
        urls=json.loads(unprotect(data.get("clone_links","")))
        return urls if isinstance(urls,list) and all(isinstance(x,str) for x in urls) else []
    except (TypeError,ValueError):
        return []


def direct_links(urls):
    from urllib.parse import urlsplit
    from profile_store import protect
    parts=[urlsplit(u) for u in urls]
    if not 1<=len(parts)<=500 or any(u.scheme not in ("https","http") or not u.hostname or u.username is not None for u in parts):
        raise ValueError("Cần từ 1 đến 500 liên kết ảnh HTTP hoặc HTTPS.")
    signature=hashlib.sha256("\n".join(u.path or "/" for u in parts).encode()).hexdigest()
    return dict(source_signature=signature,clone_links=protect(json.dumps(urls)))


def direct_image(url):
    from urllib.request import urlopen
    with urlopen(url,timeout=30) as response:
        content=response.read(32*1024*1024+1)
    if len(content)>32*1024*1024:
        raise ValueError("Ảnh vượt quá 32 MB.")
    return content


def download(root,b,ch,stop,notify,folder=None,links=None):
    root=Path(root).resolve()
    folder=folder or location(root,b,ch)
    if (root==Path(root.anchor) or folder.resolve()==root or not folder.resolve().is_relative_to(root)
            or any(p.is_symlink() or getattr(p,"is_junction",lambda:False)() for p in (folder,folder.parent))):
        raise ValueError("Thư mục chương không hợp lệ.")
    folder.mkdir(parents=True,exist_ok=True)
    data=record(folder)
    if data and data.get("chapter",{}).get("url")!=ch.get("url"):
        raise ValueError("Thư mục này đã chứa chương khác.")
    valid={}
    mapping=data.get("page_files") or {str(n):name for n,name in enumerate(data.get("files",[]),1)}
    if not isinstance(mapping,dict):raise ValueError("Danh sách trang không hợp lệ.")
    for key,name in mapping.items():
        if key.isdigit() and 0<int(key)<=data.get("total",0) and isinstance(name,str) and Path(name).name==name and not (folder/name).is_symlink() and not QImageReader(str(folder/name)).read().isNull():
            valid[key]=name
    total=data.get("total",0)
    if total and all(str(n) in valid for n in range(1,total+1)) and data.get("status")=="Hoàn tất":
        notify(total,total)
        return folder
    legacy="source" not in ch or "url" not in ch
    if legacy:
        dex=data.get("mangadex_chapter")
        urls=links if links is not None else (pages(dict(source=1,url=dex)) if dex else saved_links(data))
        meta=direct_links(urls)
        if valid and data.get("source_signature") and data["source_signature"]!=meta["source_signature"]:
            raise ValueError("Liên kết khác chương đã lưu. Đã giữ nguyên chương.")
        if links is not None:data.pop("mangadex_chapter",None)
        data.update(meta)
    else:
        urls=pages(ch)
        # Ignore changing CDN hosts and expiring query tokens, but never mix different page sets.
        from urllib.parse import urlsplit
        sig=hashlib.sha256("\n".join(urlsplit(u).path for u in urls).encode()).hexdigest()
        if valid and data.get("sd_pages") and sig!=data["sd_pages"]:
            raise ValueError("Thứ tự hoặc nguồn trang đã đổi. Đã giữ bản đang tải.")
        data["sd_pages"]=sig
    if total and total!=len(urls):
        raise ValueError("Số trang đã đổi. Đã giữ nguyên bản đang tải.")
    data.update(book=b,chapter=ch,total=len(urls),page_files=valid)
    def persist(status):
        data.update(files=[valid[k] for k in sorted(valid,key=int)],downloaded=len(valid),status=status)
        save(folder,data)
        notify(len(valid),len(urls))
    persist("Đang tải")
    def transfer(n):
        if stop.is_set():
            return None
        url=urls[n-1]
        raw=direct_image(url) if legacy else image_bytes(ch,url)
        from PySide6.QtCore import QBuffer,QByteArray,QIODevice
        buf=QBuffer()
        buf.setData(QByteArray(raw))
        buf.open(QIODevice.ReadOnly)
        reader=QImageReader(buf)
        size=reader.size()
        if not size.isValid() or size.width()*size.height()>50_000_000 or reader.read().isNull():
            raise ValueError(f"Trang {n} không phải ảnh hợp lệ.")
        return raw

    def store(n,raw):
        import tempfile
        ext="jpg" if raw.startswith(b"\xff\xd8") else "png" if raw.startswith(b"\x89PNG") else "webp" if raw[8:12]==b"WEBP" else "img"
        name=f"{n:04}.{ext}"
        if name in valid.values():
            raise ValueError("Tên ảnh trùng với trang đã tải.")
        with tempfile.NamedTemporaryFile(dir=folder,suffix=".part",delete=False) as tmp:
            temp=Path(tmp.name)
            try:
                tmp.write(raw)
                tmp.close()
                temp.replace(folder/name)
            finally:
                temp.unlink(missing_ok=True)
        valid[str(n)]=name
        persist("Hoàn tất" if len(valid)==len(urls) else "Đang tải")

    missing=iter(n for n in range(1,len(urls)+1) if str(n) not in valid)
    pending={}
    try:
        with ThreadPoolExecutor(max_workers=4,thread_name_prefix="manga") as pool:
            while not stop.is_set():
                while len(pending)<4:
                    n=next(missing,None)
                    if n is None:
                        break
                    pending[pool.submit(transfer,n)]=n
                if not pending:
                    break
                done,_=wait(pending,timeout=.2,return_when=FIRST_COMPLETED)
                for job in done:
                    n=pending.pop(job)
                    raw=job.result()
                    if raw is not None and not stop.is_set():
                        store(n,raw)
            for job in pending:
                job.cancel()
        if len(valid)!=len(urls):persist("Đã dừng")
        elif data["status"]!="Hoàn tất":persist("Hoàn tất")
    except Exception:
        persist("Chưa hoàn tất")
        raise
    return folder


def export(folder, dest):
    import tempfile
    dest=Path(dest)
    pages=files(folder,record(folder))
    if not pages:raise OSError("Chương chưa có trang để xuất.")
    if dest.exists() or dest.is_symlink():raise FileExistsError("Tệp CBZ đã tồn tại, hãy chọn tên khác.")
    with tempfile.NamedTemporaryFile(dir=dest.parent,suffix=".part",delete=False) as tmp:
        partial=Path(tmp.name)
    try:
        with ZipFile(partial,"w") as archive:
            for n,page in enumerate(pages,1):
                archive.write(page,f"{n:04}"+page.suffix)
        partial.rename(dest)
    finally:
        partial.unlink(missing_ok=True)

