"""Offline validation shared by Auto UI and worker."""
from pathlib import Path

MIB=1024*1024

def thumbnail(kind,value):
    from PySide6.QtGui import QImageReader
    path=Path(value)
    limit=10 if kind=="facebook" else 2
    if not path.is_file() or not 0<path.stat().st_size<=limit*MIB:
        raise ValueError(f"Chọn ảnh bìa không rỗng, tối đa {limit} MB.")
    reader=QImageReader(str(path))
    fmt=bytes(reader.format()).lower()
    size=reader.size()
    if fmt not in (b"jpeg",b"jpg",b"png") or size.isEmpty() or size.width()*size.height()>50_000_000 or reader.read().isNull():
        raise ValueError("Ảnh bìa phải là JPG hoặc PNG đọc được, tối đa 50 triệu điểm ảnh.")
    return "image/png" if fmt==b"png" else "image/jpeg"
