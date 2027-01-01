"""Receipts for Auto. A publisher may consume only this item's completed output."""
import json
import hashlib
import os
from pathlib import Path
from uuid import uuid4

from PySide6.QtCore import QLockFile, QSaveFile, QIODevice
from studio_preferences import profile_home, preference


def state():
    root=Path(os.getenv("SD_STUDIO_QT_VIDEO_TEST_STATE",""))
    return root if root.is_absolute() else profile_home()


def stamp(path):
    st=path.stat()
    if not path.is_file() or not st.st_size:
        raise ValueError("Video chưa hoàn chỉnh, chưa ghi vào Kho.")
    return [st.st_size,st.st_mtime_ns]


def read_index(root):
    path=root/"auto-library.json"
    if not path.exists():
        return {}
    rows=json.loads(path.read_text("utf8"))
    if not isinstance(rows,dict) or any(not isinstance(v,dict) for v in rows.values()):
        raise ValueError("Không đọc được danh sách kết quả Auto.")
    return rows


def atomic_json(path,data):
    out=QSaveFile(str(path))
    encoded=json.dumps(data,ensure_ascii=False).encode()
    if not out.open(QIODevice.WriteOnly) or out.write(encoded)!=len(encoded) or not out.commit():
        raise OSError(out.errorString())


def change(root,*,path=None,kind=None,source="",forget=()):
    root.mkdir(parents=True,exist_ok=True)
    guard=QLockFile(str(root/"auto-library.lock"))
    if not guard.tryLock(4000):
        raise ValueError("Kho Auto đang được cập nhật.")
    try:
        rows=read_index(root)
        if path:
            path=Path(path).resolve(strict=True)
            rows[str(path).casefold()]=dict(path=str(path),stamp=stamp(path),kind=kind,source=source)
        for old in forget:
            rows.pop(str(old).casefold(),None)
        atomic_json(root/"auto-library.json",rows)
    finally:
        guard.unlock()


def verified(value):
    path=Path(value).resolve(strict=True)
    row=read_index(state()).get(str(path).casefold(),{})
    if row.get("kind")!="stored" or row.get("stamp")!=stamp(path):
        raise ValueError("Video chưa được ghi nhận hoặc đã thay đổi. Chạy lại bước Lưu video vào Kho.")
    return str(path)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def destination(folder):
    return Path(folder or preference("video-export-folder") or preference("media-library") or state()/"Output"/"Auto")


def store(video,folder,work,key):
    src=Path(video).resolve(strict=True)
    before=stamp(src)
    dest=destination(folder)
    if not dest.is_absolute():
        raise ValueError("Chọn đường dẫn đầy đủ để lưu video.")
    dest.mkdir(parents=True,exist_ok=True)
    dest=dest.resolve()
    token=hashlib.sha256(json.dumps([key,str(src),before,str(dest)]).encode()).hexdigest()[:24]
    record=work/("kho-"+token+".json")
    if record.is_file():
        name=json.loads(record.read_text("utf8"))["name"]
        if Path(name).name!=name or Path(name).suffix.lower()!=src.suffix.lower():
            raise ValueError("Tên tệp Kho không hợp lệ.")
        target=dest/name
    else:
        stem=src.stem[:85]+" - Auto "+token[:8]
        target=dest/(stem+src.suffix)
        i=1
        while target.exists():
            target=dest/(stem+f" ({i})"+src.suffix)
            i+=1
        atomic_json(record,{"name":target.name})
    if target.exists():
        if target.is_symlink() or digest(src)!=digest(target):
            raise ValueError("Tệp đích Kho đã thay đổi. Giữ nguyên tệp, chưa xuất bản.")
    else:
        tmp=dest/("copy-"+uuid4().hex+".part")
        try:
            with src.open("rb") as source,tmp.open("xb") as output:
                while block:=source.read(1024*1024):
                    output.write(block)
            if stamp(src)!=before or tmp.stat().st_size!=before[0]:
                raise ValueError("Video nguồn thay đổi trong lúc lưu Kho.")
            tmp.rename(target)
        finally:
            tmp.unlink(missing_ok=True)
    change(state(),path=target,kind="stored")
    return verified(target)
