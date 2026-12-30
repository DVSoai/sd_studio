"""Only explicitly selected raster images can accompany one Web prompt."""
from pathlib import Path
from PySide6.QtGui import QImageReader


def checked_images(paths):
    if not isinstance(paths, (list,tuple)) or len(paths)>4:
        raise ValueError("Mỗi yêu cầu chỉ nhận tối đa 4 ảnh.")
    files=[]
    for raw in paths:
        p=Path(raw)
        if not p.is_absolute() or str(p).startswith("\\\\") or p.suffix.lower() not in (".jpg",".jpeg",".png",".webp"):
            raise ValueError("Chọn ảnh PNG, JPG hoặc WebP trên máy.")
        if not p.is_file() or not 0<p.stat().st_size<=8*1024**2:
            raise ValueError("Ảnh không tồn tại, rỗng hoặc vượt 8 MiB.")
        reader=QImageReader(str(p))
        reader.setDecideFormatFromContent(True)
        if bytes(reader.format()).lower() not in (b"jpeg",b"png",b"webp") or reader.size().isEmpty() or reader.read().isNull():
            raise ValueError("Dữ liệu ảnh đính kèm không hợp lệ.")
        files.append(str(p.resolve()))
    return files


# Check visible previews, not just whether a file picker was opened.
def confirmation_script(files,origin):
    import json
    names=json.dumps([Path(x).name for x in files])
    return """(()=>{
      if(location.origin!==%s)return false;
      const visible=n=>n.getClientRects().length&&getComputedStyle(n).visibility!=='hidden';
      const editor=[...document.querySelectorAll('#prompt-textarea,.ql-editor,[contenteditable=true]')].find(visible);
      const area=editor?.closest('form,input-area-v2,.input-area,fieldset')||editor?.parentElement?.parentElement;
      if(!area || [...area.querySelectorAll('progress,[role=progressbar],[aria-busy=true]')].some(visible))return false;
      const labels=[...area.querySelectorAll('[aria-label],[title],[alt]')].filter(visible)
          .map(n=>[n.getAttribute('aria-label'),n.title,n.alt].join(' ')).join(' ');
      return %s.every(name=>(area.innerText+' '+labels).includes(name))||
             [...area.querySelectorAll('img[src^="blob:"],img[src^="data:image"],[data-testid*=attachment] img')].filter(visible).length>=%d;
    })()"""%(json.dumps(origin),names,len(files))
