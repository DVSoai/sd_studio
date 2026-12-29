"""Shared layout for the interactive canvas, SRT and timeline export."""
import textwrap
import json
import sys
from pathlib import Path
from functools import lru_cache
from editor_catalog import TITLE_TEMPLATES, TEXT_STYLES
from video_overlays import Watermark


DEFAULT_CAPTION_FONT = "Be Vietnam Pro"


@lru_cache(maxsize=1)
def load_caption_fonts():
    from PySide6.QtGui import QFontDatabase
    root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1] / "assets"))
    for font in sorted((root / "fast-fonts").glob("BeVietnamPro-*.ttf")):
        QFontDatabase.addApplicationFont(str(font))


def template(key):
    t=TITLE_TEMPLATES[key]
    style=TEXT_STYLES[t["text_style"]] | t.get("text_effects",{})
    return dict(template=key,subtitles=True,font=t["font_family"],size=t["font_size"],
                weight=t.get("font_weight",700),color=t["color"],italic=False,
                border=style.get("outline_width",2),outline=style.get("outline","#000000"),
                outlined=True,shadow=style.get("shadow","#000000"),glowColor=style.get("shadow","#b398ff"),
                glow=65 if "glow" in t["text_style"] else 0,background=False,stroke=0)


def caption(clip,c):
    clip.font_family=c.get("font",DEFAULT_CAPTION_FONT)
    clip.text_wrap=False
    clip.color=c.get("color","#ffffff")
    clip.text_align=c.get("align","center")
    clip.style=TITLE_TEMPLATES.get(c.get("template","title"),{}).get("text_style","plain")
    clip.base.update(y=c.get("sy",.86),x=c.get("sx",.5),font_size=c.get("size",33),
                     font_weight=c.get("weight",700),opacity=c.get("opacity",1),
                     rotation=c.get("angle",0),scale=c.get("zoom",1))
    clip.text_effects=dict(fast_points=True,outline=c.get("outline","#000000"),outline_width=c.get("border",2),
        outline_enabled=c.get("outlined",True),line_spacing=c.get("spacing",1),text_stroke=c.get("stroke",0),
        shadow=c.get("shadow","#000000"),glow_intensity=c.get("glow",0),glow_blur=c.get("blur",12),
        glow_color=c.get("glowColor","#b398ff"),background_padding=c.get("padding",12),background_radius=c.get("radius",10))
    for field in ("shadow_dx","shadow_dy","shadow_blur"):
        if field in c:clip.text_effects[field]=c[field]
    if c.get("background") or c.get("italic"):
        clip.watermark=Watermark(italic=c.get("italic",False),background=c.get("background",False),
            background_opacity=c.get("bgAlpha",75)/100,background_color=c.get("bgColor","#0f172a"))
    return clip


def review_cues(path, rows):
    """Repaginate a saved review from its measured takes, including legacy 10-word SRTs."""
    if path.name != "Review-phim.srt":
        return rows
    try:
        script=json.loads(path.with_name(".review-script.json").read_text("utf8"))
        timing=json.loads(path.with_name(".review-timing.json").read_text("utf8"))
        parts=script["words"].strip().split("\n\n")
        start=int(script["start"])
        if not parts or len(parts)!=len(timing) or any(not part.strip() for part in parts):return rows
        cues=[(start+int(t[0]),start+int(t[1]),text) for t,text in zip(timing,parts)]
        if not rows or cues[0][0]!=rows[0][0] or cues[-1][1]!=rows[-1][1]:return rows
        # Do not overwrite manual changes to the subtitle text or timing.
        offset=0
        for left,right,text in cues:
            pos=offset
            while offset<len(rows) and rows[offset][1]<=right:offset+=1
            chunk=rows[pos:offset]
            if not chunk or chunk[0][0]!=left or chunk[-1][1]!=right:return rows
            if " ".join(t for _,_,t in chunk).split()!=text.split():return rows
            words=text.split()
            if len(chunk)>1:
                if len(chunk)!=(len(words)+9)//10:return rows
                for j,(a,b,line) in enumerate(chunk):
                    if line.split()!=words[j*10:j*10+10] or a!=left+round(j*10*(right-left)/len(words)):return rows
                    if j and a!=chunk[j-1][1]:return rows
        return cues if offset==len(rows) else rows
    except (OSError,ValueError,TypeError,KeyError,AttributeError,IndexError,OverflowError):
        return rows


def split_cues(rows,c):
    lines=c.get("lines",1)
    for a,b,text in rows:
        parts=[]
        for line in text.strip().splitlines():
            parts.extend(textwrap.wrap(line,width=c.get("columns",42),break_long_words=False,break_on_hyphens=False) or [""])
        groups=["\n".join(parts[i:i+lines]) for i in range(0,len(parts),lines)]
        total=sum(max(1,len(group)) for group in groups)
        pos=0
        for group in groups:
            start=a+round(pos*(b-a)/total)
            pos+=max(1,len(group))
            end=a+round(pos*(b-a)/total)
            if start<end and group.strip():yield start,end,group


def adjusted(rows,c,limit):
    start,stop,speed=c.get("start",0)*1000,c.get("end",0)*1000,c.get("speed",1)
    for a,b,t in rows:
        begin=max(0,round((a-start)/speed))
        end=round(((min(stop,b) if stop else b)-start)/speed)
        if limit:end=min(end,limit)
        if end>begin:yield begin,end,t


TEXT_PREFIX="project-text-"


def text_rows(c):
    """Retain the old single title until the project is edited."""
    if "projectTexts" in c:
        return c["projectTexts"]
    if not c.get("text","").strip():return []
    return [dict(id="text",text=c["text"],font=c.get("textFont","Segoe UI"),
                 color=c.get("textColor","#ffffff"),size=c.get("textSize",36),
                 sx=c.get("textX",.5),sy=c.get("textY",.15),weight=600,border=0,
                 zoom=c.get("textScale",1),opacity=c.get("textOpacity",1))]


def new_title(key):
    from uuid import uuid4
    spec=TITLE_TEMPLATES[key]
    return template(key)|dict(id=TEXT_PREFIX+uuid4().hex[:12],text=spec["text"],
                              sx=.5,sy=spec.get("y",.5),zoom=1,angle=0,opacity=1,align="center")


def validate_titles(options):
    rows=text_rows(options)
    if not isinstance(rows,list) or len(rows)>24:raise ValueError("Tối đa 24 Text trong dự án.")
    seen=set()
    for row in rows:
        uid=row.get("id") if isinstance(row,dict) else None
        if (not isinstance(uid,str) or not (uid=="text" or uid.startswith(TEXT_PREFIX))
                or uid in seen or not isinstance(row.get("text"),str)):
            raise ValueError("Lớp Text không hợp lệ.")
        seen.add(uid)


def cover_settings(c):
    from video_overlays import SubtitleCover
    return SubtitleCover(tuple(c.get(k,v) for k,v in zip(("cx","cy","cw","ch"),(.1,.76,.8,.16))),
                         c.get("coverMode","blur"),c.get("strength",.7),c.get("rounding",0),
                         c.get("feather",.35),c.get("coverColor","#16121d"),c.get("coverTrack",""))

def decorate(clip,row):
    clip.text=row["text"]
    clip.font_family=row["font"]
    clip.color=row.get("color","#ffffff")
    clip.base.update(row["base"])
    if "logo" in row:
        clip.logo=row["logo"]
        fade_in,fade_out=[min(clip.duration//2,round(row.get(k,0)*1000)) for k in ("brand_in","brand_out")]
        peak=clip.base.get("opacity",1)
        if fade_in:
            clip.set_key("opacity",0,0,"linear")
            clip.set_key("opacity",fade_in,peak,"linear")
        if fade_out:
            clip.set_key("opacity",clip.duration-fade_out,peak,"linear")
            clip.set_key("opacity",clip.duration,0,"linear")
    else:
        clip.watermark=Watermark(**row["settings"])
        clip.id=row["id"]
    return clip


def filter_values(c):
    from effects_engine import effect_controls
    fx=c.get("filter","")
    if not fx:return {}
    return {row[0]:row[-1] for row in effect_controls("video",fx)}|c.get("filter_params",{}).get(fx,{})

def canvas_size(c,w,h):
    if c.get("custom"):return c["width"],c["height"]
    if not w or not h:return w,h
    aspect=c.get("aspect")
    if aspect in ("9:16","16:9","1:1"):
        x,y=map(int,aspect.split(":"))
        factor=max(2,2*round(min(w,h)/min(x,y)/2))
        w,h=x*factor,y*factor
    if c.get("rotation",0)%180==90:w,h=h,w
    return w,h
