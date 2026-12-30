"""Transfer a comic's local layer assets and its subtitle timing to the SD timeline."""
from pathlib import Path
from copy import deepcopy
import hashlib
import json
import shutil
from uuid import uuid4


def page_file(page):
    key=page.get("video_id") or page["image"]
    return "page-"+hashlib.sha256(key.encode()).hexdigest()[:20]+".png"


def import_layers(source,document,assets,result):
    from edit_import import read_project
    from comic_document import dimensions
    raw=deepcopy(document.get("video_layers"))
    original=source.with_suffix(".assets").resolve()
    copied={}
    def media(value,folder):
        if not isinstance(value,str) or not value or Path(value).anchor.startswith("\\\\"):
            raise ValueError("Đường dẫn phương tiện không hợp lệ.")
        item=(source.parent/value).resolve()
        if not item.is_relative_to(original) or not item.is_file():
            raise ValueError("Thiếu phương tiện trong thư mục .assets · "+Path(value).name)
        if (folder,item) not in copied:
            name="source-"+hashlib.sha256(str(item).encode()).hexdigest()[:24]+item.suffix.lower()
            shutil.copyfile(item,folder/name)
            copied[folder,item]=name
        return copied[folder,item]

    if isinstance(document.get("video"),dict):
        cfg=deepcopy(document["video"])
        for key in ("narration","music","srt"):
            if cfg.get(key):cfg[key]=str(Path(assets.name)/media(cfg[key],assets))
        result["video"]=cfg
    if not raw or not raw.get("items"):return
    if len(raw["items"])>5000:raise ValueError("Quá nhiều đối tượng trong timeline.")
    folder=assets/"production"
    folder.mkdir()
    pages={p["id"]:p for p in result["pages"]}
    mapping=document.get("video_page_items",{})
    staged=set()
    for row in raw["items"]:
        page=pages.get(mapping.get(row["id"]))
        if page and row["kind"]=="image":
            name=page_file(page)
            if name not in staged:
                src=(source.parent/row["path"]).resolve()
                if src.is_relative_to(original) and src.is_file():
                    dimensions(src)
                    shutil.copyfile(src,folder/name)
                else:
                    from types import SimpleNamespace
                    from PySide6.QtGui import QImage
                    from comic_production import bake
                    bake(SimpleNamespace(assets=assets,image=lambda p:QImage(str(assets/p["image"]))),page,folder)
                staged.add(name)
            row["path"]=name
        elif row["kind"]!="text" and not (row.get("visualizer") or {}).get("live"):
            row["path"]=media(row["path"],folder)
        if row.get("editor_subtitle_path"):
            row["editor_subtitle_path"]=str(folder/media(row["editor_subtitle_path"],folder))
    for row in raw.get("media",[]):
        if not row["path"].startswith("rinachi-live-waveform://"):
            row["path"]=media(row["path"],folder)
    descriptor=folder/(uuid4().hex+".json")
    try:
        descriptor.write_text(json.dumps(raw,ensure_ascii=False),"utf8")
        project,warnings=read_project(descriptor)
    finally:
        descriptor.unlink(missing_ok=True)
    project.name=result["title"]
    project.save(folder/"timeline.sd")
    result["video_position"]=max(0,min(project.duration,round(1000*document.get("video_position",0))))
    if warnings:result["video_warnings"]=warnings


def remap_media(project,folder):
    """Reopen a project after moving its .assets directory, including the master WAV."""
    def relocate(value):
        path=Path(value)
        if path.parent.name=="production" and path.name.startswith(("source-","page-","voice-")):
            dest=folder/path.name
            if dest.is_file() and dest.resolve().parent==folder.resolve():return str(dest)
        return value
    for clip in project.clips:
        if clip.path:clip.path=relocate(clip.path)
        if clip.editor_subtitle_path:clip.editor_subtitle_path=relocate(clip.editor_subtitle_path)
        if clip.logo and clip.logo.get("path"):clip.logo["path"]=relocate(clip.logo["path"])
    project.media={relocate(k):v for k,v in project.media.items()}


def page_subtitles(data,project):
    from subtitle_document import Cue
    from comic_production import page_dialogue
    from comic_scroll import scroll_windows
    pages={page_file(p):p for p in data["pages"]}
    windows=scroll_windows(project)
    rows=[]
    for c in sorted(project.clips,key=lambda c:c.start):
        if c.kind!="image" or not project.find_track(c.track).visible:continue
        page=pages.get(Path(c.path).name)
        if not page:continue
        text=data.get("review_scripts",{}).get(page["image"]) or page_dialogue(page)
        text="\n".join(x.strip() for x in text.splitlines() if x.strip())
        if not text:continue
        begin,end=windows.get(c.id,(c.start,c.end))
        edge=project.transition_into(c)
        if edge and edge.centered and edge.paired:
            begin+=edge.gap+edge.duration//2
        rows.append(Cue(begin,end,text))
    if not rows:raise ValueError("Chưa có lời dẫn hoặc lời thoại trên các trang của timeline.")
    return sorted(rows,key=lambda cue:cue.start)


def write_srt(path,data,project):
    from subtitle_document import caption_text
    rows=page_subtitles(data,project)
    path=Path(path)
    tmp=path.with_name("."+uuid4().hex+".tmp")
    try:
        tmp.write_text(caption_text(rows),"utf8")
        tmp.replace(path)
    finally:tmp.unlink(missing_ok=True)
    return len(rows)
