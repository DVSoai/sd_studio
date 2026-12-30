"""Editable comic page assets, panel geometry and safe JSON project interchange."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import shutil
from uuid import uuid4
from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QImage, QImageReader, QPainter

LIMIT=50_000_000


def size_ok(w,h):
    if not 0<w*h<=LIMIT or min(w,h)<=0:
        raise ValueError("Kích thước trang không hợp lệ hoặc vượt 50 triệu điểm ảnh.")


def check_file(root,name):
    if not isinstance(name,str) or not name or Path(name).name!=name or ":" in name:
        raise ValueError("Đường dẫn ảnh không hợp lệ.")
    path=root/name
    if path.is_symlink() or not path.is_file() or path.resolve().parent!=root.resolve():
        raise ValueError("Thiếu ảnh dự án · "+name)
    return path


def dimensions(path):
    reader=QImageReader(str(path))
    size=reader.size()
    if not reader.canRead() or not size.isValid():
        raise ValueError("Ảnh không đọc được · "+path.name)
    size_ok(size.width(),size.height())
    return [size.width(),size.height()]


def rect(bounds):
    x,y,right,bottom=map(round,bounds)
    if right<=x or bottom<=y:raise ValueError("Vị trí lớp không hợp lệ.")
    return [x,y,right-x,bottom-y]


def ensure(page,assets):
    if "panels" not in page:
        w,h=dimensions(check_file(assets,page["image"]))
        page["canvas_size"]=[w,h]
        page["panels"]=[dict(id=uuid4().hex,image=page["image"],rect=[0,0,w,h])]
    for r in page["regions"]:
        if not r.get("panel_id") and page["panels"]:
            r["panel_id"]=page["panels"][0]["id"]


def page_image(page,assets,clean=False):
    w,h=page["canvas_size"]
    size_ok(w,h)
    result=QImage(w,h,QImage.Format_RGB32)
    result.fill(Qt.white)
    painter=QPainter(result)
    try:
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        for panel in page["panels"]:
            if panel.get("hidden"):continue
            clean_layer=clean and panel.get("clean")
            path=check_file(assets,panel["clean"] if clean_layer else panel["image"])
            image=QImage(str(path))
            if image.isNull():raise ValueError("Ảnh hỏng · "+path.name)
            src=QRect(*panel["crop"]) if clean_layer and panel.get("crop") else image.rect()
            painter.drawImage(QRect(*panel["rect"]),image,src)
    finally:
        painter.end()
    return result


def materialize(page,assets):
    """Give OCR, production and thumbnails the same immutable composition."""
    w,h=page["canvas_size"]
    size_ok(w,h)
    if len(page["panels"])>500:raise ValueError("Tối đa 500 lớp ảnh trên một trang.")
    key=hashlib.sha256(json.dumps([page["panels"],w,h],sort_keys=True).encode()).hexdigest()
    for clean in (False,True):
        field="panel_clean" if clean else "image"
        if clean and not any(panel.get("clean") for panel in page["panels"]):
            page.pop(field,None)
            continue
        name=("paper-" if clean else "panels-")+key+".png"
        path=assets/name
        if path.is_symlink():raise ValueError("Tệp ảnh ghép không hợp lệ.")
        if not path.exists():
            tmp=assets/(uuid4().hex+".tmp")
            try:
                if not page_image(page,assets,clean).save(str(tmp),"PNG"):
                    raise OSError("Không lưu được ảnh ghép.")
                tmp.replace(path)
            finally:tmp.unlink(missing_ok=True)
        page[field]=name


def transform_region(region,old,new):
    x,y,w,h=old
    a,b,width,height=new
    sx,sy=width/w,height/h
    def scale(box):
        i,j,r,t=box
        return [round(a+(i-x)*sx),round(b+(j-y)*sy),max(1,round(r*sx)),max(1,round(t*sy))]
    region["rect"]=scale(region["rect"])
    region["lines"]=[scale(box) for box in region.get("lines",[])]
    if region.get("size"):
        region["size"]=max(4,min(300,round(region["size"]*min(sx,sy))))


def move_panel(page,index,new):
    x,y,w,h=new
    width,height=page["canvas_size"]
    size=[max(width,x+w),max(height,y+h)]
    size_ok(*size)
    panel=page["panels"][index]
    for r in page["regions"]:
        if r.get("panel_id")==panel["id"]:
            transform_region(r,panel["rect"],new)
    panel["rect"]=new
    page["canvas_size"]=size


def merge(pages,assets,vertical):
    out=dict(panels=[],regions=[],status="Trang ghép")
    offset=cross=0
    for page in deepcopy(pages):
        ensure(page,assets)
        w,h=page["canvas_size"]
        if page.get("overlay"):
            ow,oh=dimensions(check_file(assets,page["overlay"]))
            page["panels"].append(dict(id=uuid4().hex,image=page["overlay"],rect=[0,0,ow,oh]))
        delta=[0,offset,w,h] if vertical else [offset,0,w,h]
        mapping={}
        for panel in page["panels"]:
            mapping[panel["id"]]=panel["id"]=uuid4().hex
            panel["rect"][0]+=delta[0]
            panel["rect"][1]+=delta[1]
            out["panels"].append(panel)
        for r in page["regions"]:
            r["panel_id"]=mapping.get(r.get("panel_id"),"")
            r.pop("background",None)
            transform_region(r,[0,0,w,h],delta)
            out["regions"].append(r)
        offset+=(h if vertical else w)+20
        cross=max(cross,w if vertical else h)
    out["canvas_size"]=[cross,offset-20] if vertical else [offset-20,cross]
    if len(out["regions"])>2000:raise ValueError("Tối đa 2.000 vùng thoại mỗi trang.")
    materialize(out,assets)
    return out


def read_json(path):
    if path.stat().st_size>16*1024*1024:raise ValueError("Tệp dự án vượt 16 MB.")
    data=json.loads(path.read_text("utf-8-sig"))
    if (not isinstance(data,dict) or not isinstance(data.get("pages"),list) or
        len(data["pages"])>500 or not isinstance(data.get("title"),str) or data.get("version",1)!=1):
        raise ValueError("Tệp dự án không hợp lệ hoặc vượt 500 trang.")
    return data


def valid_rect(value):
    return (isinstance(value,list) and len(value)==4 and all(type(x)==int and abs(x)<=50_000_000 for x in value)
            and min(value[2:])>0)


def validate(data,assets):
    if type(data.get("current",0))!=int:raise ValueError("Chỉ số trang không hợp lệ.")
    if data["format"]!="sd-comic":raise ValueError("Sai định dạng dự án.")
    for page in data["pages"]:
        dimensions(check_file(assets,page["image"]))
        for field in ("overlay","panel_clean"):
            if page.get(field):check_file(assets,page[field])
        if not isinstance(page.get("regions"),list) or len(page["regions"])>2000:raise ValueError("Danh sách vùng thoại không hợp lệ.")
        for r in page["regions"]:
            if (not isinstance(r,dict) or not valid_rect(r.get("rect")) or
                not all(valid_rect(line) for line in r.get("lines",[])) or
                not isinstance(r.get("original"),str) or not isinstance(r.get("translated"),str) or
                not isinstance(r.get("font",""),str) or not isinstance(r.get("align",""),str) or
                not isinstance(r.get("panel_id",""),str) or type(r.get("size",0))!=int or
                not isinstance(r.get("rotation",0),(float,int)) or not -3600<=r.get("rotation",0)<=3600):
                raise ValueError("Dữ liệu vùng thoại bị lỗi.")
        if "panels" in page:
            size_ok(*page["canvas_size"])
            if not isinstance(page["panels"],list) or not page["panels"] or len(page["panels"])>500:raise ValueError("Quá nhiều lớp ảnh.")
            for p in page["panels"]:
                check_file(assets,p["image"])
                if p.get("clean"):check_file(assets,p["clean"])
                if not isinstance(p.get("id"),str) or not valid_rect(p.get("rect")) or ("crop" in p and not valid_rect(p["crop"])):raise ValueError("Lớp ảnh không hợp lệ.")
    return data


def import_project(path,data,parent):
    """Import a plain .rcomic into a new SD project. Never modify the original."""
    if data.get("format")!="rinachi-comic-project":raise ValueError("Sai định dạng dự án.")
    src=path.with_suffix(".assets").resolve()
    parent.mkdir(parents=True,exist_ok=True)
    for n in range(1,10001):
        dst=parent/(path.stem+" - SD"+(f" ({n})" if n>1 else "")+".rcomic")
        assets=dst.with_suffix(".assets")
        if not dst.exists() and not assets.exists():break
    else:raise ValueError("Không tạo được tên dự án.")
    assets.mkdir()
    def asset(value):
        item=(path.parent/value).resolve()
        if not item.is_relative_to(src) or not item.is_file():
            raise ValueError("Thiếu ảnh hoặc đường dẫn nằm ngoài thư mục tài nguyên dự án.")
        dimensions(item)
        name=hashlib.sha256(item.read_bytes()).hexdigest()+item.suffix.lower()
        if not (assets/name).exists():shutil.copyfile(item,assets/name)
        return name
    result=dict(format="sd-comic",version=1,title=data["title"],pages=[],review_scripts={})
    try:
        for rec in data["pages"]:
            name=asset(rec["source"])
            page=dict(id=rec["id"],video_id=rec["id"],image=name,regions=[],processed=rec.get("status")=="Hoàn tất")
            w,h=rec.get("canvas_size") or dimensions(assets/name)
            size_ok(w,h)
            page["canvas_size"]=[w,h]
            page["panels"]=[]
            for p in rec.get("panels") or [dict(id=uuid4().hex,source=rec["source"],bounds=[0,0,w,h])]:
                panel=dict(image=asset(p["source"]),id=p["id"],rect=rect(p["bounds"]),hidden=not p.get("visible",True))
                clean=p.get("clean_source") or rec.get("clean")
                if clean:
                    panel["clean"]=asset(clean)
                    if p.get("clean_crop"):panel["crop"]=rect(p["clean_crop"])
                page["panels"].append(panel)
            if rec.get("retouch"):page["overlay"]=asset(rec["retouch"])
            for r in rec["regions"]:
                box=rect(r["bounds"])
                page["regions"].append(dict(rect=box,lines=[box.copy()],original=r.get("source",""),
                    translated=r.get("text",""),hidden=not r.get("visible",True),size=round(r.get("font_size",18)),
                    color=r.get("color","#000000"),font=r.get("font_family",r.get("font","Arial")),bold=r.get("bold",False),
                    align=r.get("align","center"),imported_style=True,
                    panel_id=r.get("panel_id") or page["panels"][0]["id"],rotation=r.get("rotation",0)))
            panel=page["panels"][0]
            if len(page["panels"])==1 and panel["rect"]==[0,0,w,h] and not panel["hidden"] and panel.get("crop",[0,0,w,h])==[0,0,w,h]:
                page["image"]=panel["image"]
                if panel.get("clean"):page["panel_clean"]=panel["clean"]
            else:materialize(page,assets)
            if page.get("panel_clean"):
                for r in page["regions"]:r["on_clean"]=True
            script=data.get("video_review_scripts",{}).get(rec["id"])
            if script:result["review_scripts"][page["image"]]=script
            result["pages"].append(page)
        validate(result,assets)
        from comic_layers import import_layers
        import_layers(path,data,assets,result)
        serialized=json.dumps(result,ensure_ascii=False,indent=2).encode("utf8")
        if len(serialized)>16*1024*1024:raise ValueError("Dự án sau khi nhập vượt 16 MB.")
        with dst.open("xb") as out:out.write(serialized)
    except Exception:
        shutil.rmtree(assets,ignore_errors=True)
        raise
    return dst,result
