"""Batch ordinary Fast Edit captions into a single FFmpeg libass pass."""
from dataclasses import replace
from pathlib import Path
import struct
import sys

from PySide6.QtGui import QColor, QFontMetricsF, QImage, QPainter, QRawFont

HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Caption,Be Vietnam Pro,20,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1

[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
"""


def stamp(ms):
    minutes, ticks = divmod(round(ms / 10), 6000)
    return f"{minutes//60}:{minutes%60:02d}:{ticks//100:02d}.{ticks%100:02d}"


def color(value):
    c = QColor(value)
    return f"&H{c.blue():02X}{c.green():02X}{c.red():02X}&"


def write_track(path, clips, width, height):
    from timeline_render import text_font, text_style
    lines = [HEADER.format(width=width, height=height)]
    for clip in clips:
        # Keep user input out of override blocks. Complex styles stay on Qt.
        if (clip.font_family != "Be Vietnam Pro" or clip.text_align != "center"
                or clip.base_value("opacity") != 1 or clip.base_value("rotation") != 0
                or clip.base_value("scale") != 1 or clip.base_value("text_stroke")
                or clip.base_value("glow_intensity") or clip.duration < 20
                or any(ch in clip.text for ch in "\\{}\n\r\x00")):
            return False
        font = text_font(clip, 0, width)
        face = QRawFont.fromFont(font)
        os2 = bytes(face.fontTable("OS/2"))
        if not face.isValid() or face.familyName() != clip.font_family or len(os2) < 78 or not face.unitsPerEm():
            return False
        ascent, descent = struct.unpack_from(">HH", os2, 74)
        px = face.pixelSize() / face.unitsPerEm()
        size = (ascent + descent) * px
        metrics = QFontMetricsF(font)
        x = clip.base_value("x") * width
        y = clip.base_value("y") * height + (metrics.ascent()-metrics.descent()-(ascent-descent)*px)/2
        # Short lines in the 221 export inherit the 40-unit ASS style's
        # baseline. Compensate only for smaller faces, without a stray glyph.
        y += min(face.pixelSize()*.30, max(0,40-size)/3)
        style = text_style(clip)
        edge = clip.base_value("outline_width") * width / 1280 if style.get("outline_enabled",True) else 0
        if edge:
            edge = max(edge, min(1, clip.base_value("outline_width")/2))
        tags = (rf"\an5\pos({x:.2f},{y:.2f})\fs{size:.4f}\b{font.weight().value}"
                rf"\1c{color(clip.color)}\3c{color(style['outline'])}\4c{color(style['shadow'])}"
                rf"\bord{edge:.3f}\xshad{style.get('shadow_dx',0)}\yshad{style.get('shadow_dy',0)}")
        lines.append(f"Dialogue: 0,{stamp(clip.start)},{stamp(clip.end)},Caption,,0,0,0,,{{{tags}}}{clip.text}\n")
    path.write_text("".join(lines), encoding="utf8")
    return True


def plan(project, filters, offset, directory):
    from timeline_render import draw_clip
    from native_layers import build
    if project.transitions or project.imported_layers or project.subtitle_cover:
        return None
    visible = [c for t in project.tracks if t.visible for c in project.clips if c.track == t.id and c.kind != "audio"]
    if len(visible) < 9 or visible[0].kind != "video":
        return None
    video, text = visible[0], visible[1:]
    if text[0].kind!="text" or video.start or video.duration != project.duration or project.find_track(text[0].track).name != "Phụ đề":
        return None
    if any(c.kind!="text" or not c.text_effects.get("fast_points") or c.keys or c.motions or c.logo
           or c.watermark or c.filters or c.waveform or c.base_value("reveal")!=1 or c.base_value("swirl") for c in text):
        return None
    captions = [c for c in text if c.track==text[0].track]
    titles = text[len(captions):]
    if len(captions)<8 or any(c.start or c.end!=video.end for c in titles):
        return None
    fonts = Path(getattr(sys,"_MEIPASS", Path(__file__).resolve().parents[1]/"assets"))/"fast-fonts"
    track = directory/"captions.ass"
    if not (fonts/"BeVietnamPro-Bold.ttf").is_file() or any("'" in str(p) for p in (fonts,track)):
        return None
    w,h = project.width, project.height
    if not write_track(track,captions,w,h):
        return None
    clips = [video]
    if titles:
        image = QImage(w,h,QImage.Format_RGBA8888)
        image.fill(0)
        with QPainter(image) as painter:
            for c in titles:
                draw_clip(painter,c,0,None,w,h)
        png = directory/"titles.png"
        if not image.save(str(png)):
            return None
        from timeline_project import Clip
        clips.append(Clip("titles",titles[0].track,str(png),"image",video.duration))
    def quoted(path):
        return "'" + path.resolve().as_posix().replace(":",r"\:") + "'"
    subtitle = f"format=yuv444p,ass=filename={quoted(track)}:fontsdir={quoted(fonts)}"
    return build(replace(project,clips=clips), filters, offset, caption_filter=subtitle)
