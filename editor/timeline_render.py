from export_journal import current, Journal, ExportProcessError
from concurrent.futures import CancelledError
from contextlib import ExitStack, contextmanager
from dataclasses import replace
from errno import EINVAL, EPIPE
from functools import lru_cache
from hashlib import file_digest
import json
from math import ceil, hypot, isfinite, pi, sin
import os
from pathlib import Path
import subprocess
from tempfile import NamedTemporaryFile, TemporaryDirectory, TemporaryFile
from uuid import uuid4
from time import monotonic

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QImage, QImageReader, QPainter, QPainterPath, QPen, QTextLayout, QTextOption

from animation_curves import expression
from editor_catalog import TEXT_STYLES
from effects_engine import MOTION_EFFECTS, apply_preview_image_effects, build_audio_filter_chain, ease, evaluate_object_effect, evaluate_transition
from export_options import ExportOptions
from project import seconds
from project_logo import logo_bounds, paint_logo
from timeline_project import CROP_RATIOS, DEFAULTS, ffmpeg_tool, probe, property_value
from video_overlays import chroma_frame, cover_frame, watermark_position
from waveform_audio import SpectrumCache, spectrum_for
from waveform_presets import waveform_image

EXPORT_FORMATS = {
    ".mp4": ("MP4 · tương thích rộng (*.mp4)", ("libx264", "-preset", "veryfast"), "aac"),
    ".mov": ("MOV · biên tập (*.mov)", ("libx264", "-preset", "veryfast"), "aac"),
    ".mkv": ("MKV · linh hoạt (*.mkv)", ("libx264", "-preset", "veryfast"), "aac"),
    ".webm": ("WebM · web (*.webm)", ("libvpx-vp9", "-b:v", "0", "-deadline", "good", "-cpu-used", "4"), "libopus"),
}


def load_image(path):
    reader = QImageReader(path)
    reader.setAutoTransform(True)
    return reader.read()


def source_video_frame(path, position, *, full=False):
    result = subprocess.run([
        ffmpeg_tool("ffmpeg"), "-v", "error", "-ss", seconds(position), "-i", path,
        "-map", "0:V:0", "-frames:v", "1", *([] if full else ["-vf", "scale=w='min(960,iw)':h=-1"]),
        "-f", "image2pipe", "-c:v", "png", "pipe:1",
    ], capture_output=True, timeout=6, creationflags=subprocess.CREATE_NO_WINDOW)
    return QImage.fromData(result.stdout)


def apply_filter(clip, image, show_cover=True):
    if clip.watermark_removal is not None:image=cover_frame(image,clip.watermark_removal)
    if clip.cover is not None and show_cover:
        image = cover_frame(image, clip.cover)
    if clip.chroma is not None:
        image = chroma_frame(image, clip.chroma)
    if not clip.filters:
        return image
    return apply_preview_image_effects(image, [{"effect_id": key, "params": params}
                                                for key, params in clip.filters.items()], max_width=None)


def waveform_frame(project, clip, position, analyzer):
    spectrum = spectrum_for(project, clip.waveform, position, analyzer)
    return apply_filter(clip, waveform_image(clip.waveform, spectrum))


def text_font(clip, local, width):
    fast = clip.text_effects.get("fast_points")
    if fast:
        from fast_style import load_caption_fonts
        load_caption_fonts()
    font = QFont(clip.font_family)
    if clip.watermark is not None:
        font.setItalic(clip.watermark.italic)
    nominal=round(property_value(clip, "font_size", local) * width / 1280)
    if fast or clip.text_effects.get("imported_points"):
        # Use 96 dpi points, independent of the desktop display scale.
        font.setPixelSize(round(max(12,nominal)*96/72))
    else:
        font.setPixelSize(max(1,nominal))
    font.setWeight(QFont.Weight(round(property_value(clip, "font_weight", local) / 100) * 100))
    return font


def text_style(clip):
    return TEXT_STYLES.get(clip.style, {}) | clip.text_effects


def title_layout(clip, local, width, height):
    font = text_font(clip, local, width)
    if clip.logo is not None:
        box = logo_bounds(width)
        return font, box, box, 0, []
    metrics = QFontMetricsF(font)
    extent = QRectF(-width * .45, 0, width * .9, height * 10)
    flags = Qt.AlignmentFlag.AlignHCenter.value | Qt.TextFlag.TextWrapAnywhere.value
    bounds = metrics.boundingRect(extent, flags, clip.text)
    spacing = clip.text_effects.get("line_spacing", 1)
    lines = []
    if not clip.text_wrap:
        lines = [(s,metrics.horizontalAdvance(s)) for s in clip.text.split("\n")]
        bounds.setWidth(max(advance for _,advance in lines))
        bounds.setHeight(metrics.height() + (len(lines)-1)*metrics.lineSpacing()*spacing)
    elif spacing != 1:
        option = QTextOption()
        option.setWrapMode(QTextOption.WrapMode.WrapAnywhere)
        for paragraph in clip.text.split("\n"):
            utf16 = paragraph.encode("utf-16-le")
            layout = QTextLayout(paragraph, font)
            layout.setTextOption(option)
            layout.beginLayout()
            line = layout.createLine()
            while line.isValid():
                line.setLineWidth(extent.width())
                start = line.textStart() * 2
                text = utf16[start:start + line.textLength() * 2].decode("utf-16-le")
                lines.append((text, line.naturalTextWidth()))
                line = layout.createLine()
            layout.endLayout()
            if not paragraph:
                lines.append(("", 0))
        bounds.setWidth(max((advance for _, advance in lines), default=1))
        bounds.setHeight(metrics.height() + max(0, len(lines) - 1) * metrics.lineSpacing() * spacing)
    return font, QRectF(-bounds.width() / 2, -bounds.height() / 2, bounds.width(), bounds.height()), extent, flags, lines


def paint_text(painter, clip, local, width, height):
    if clip.logo is not None:
        paint_logo(painter, logo_bounds(width), clip.logo, clip.text, clip.font_family)
        return
    font, bounds, extent, flags, lines = title_layout(clip, local, width, height)
    factor = width / 1280
    painter.setFont(font)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
    flags = Qt.AlignmentFlag.AlignHCenter.value | Qt.TextFlag.TextWrapAnywhere.value
    extent = QRectF(-width * .45, 0, width * .9, height * 10)
    bounds = painter.boundingRect(extent, flags, clip.text)
    align = {"left": Qt.AlignmentFlag.AlignLeft, "right": Qt.AlignmentFlag.AlignRight}
    if clip.text_align in align:
        line_width = min(width * .9, max(1, bounds.width()))
        extent.setLeft(-line_width / 2)
        extent.setWidth(line_width)
        flags = align[clip.text_align].value | Qt.TextFlag.TextWrapAnywhere.value
    extent.translate(0, -bounds.height() / 2)
    if lines:
        bounds=title_layout(clip,local,width,height)[1]
        metrics = QFontMetricsF(font)
        line_step = metrics.lineSpacing() * clip.text_effects.get("line_spacing",1)
        baseline = bounds.top() + metrics.ascent()
        def draw_text(dx=0, dy=0):
            for index, (line, advance) in enumerate(lines):
                left = {"left": bounds.left(), "right": bounds.right() - advance}.get(clip.text_align, -advance / 2)
                painter.drawText(QPointF(left + dx, baseline + index * line_step + dy), line)
    else:
        def draw_text(dx=0, dy=0):
            painter.drawText(extent.translated(dx, dy), flags, clip.text)

    if (clip.text_effects.get("imported_points") and clip.style == "plain"
            and not lines and "\n" not in clip.text and bounds.width() < width * .86
            and not property_value(clip, "glow_intensity", local)
            and not property_value(clip, "text_stroke", local)):
        # 221 rasterizes a centered text path into a transparent overlay.
        metrics = QFontMetricsF(font)
        path = QPainterPath()
        path.addText(-metrics.horizontalAdvance(clip.text) / 2,
                     metrics.ascent() - metrics.lineSpacing()/2, font, clip.text)
        style = text_style(clip)
        shadow = style.get("shadow_blur",0)
        painter.setRenderHint(QPainter.Antialiasing)
        if shadow > 0:
            color = QColor(style.get("shadow", "#000000"))
            color.setAlpha(150)
            pen = QPen(color, max(1., shadow * factor * 1.5))
            pen.setJoinStyle(Qt.RoundJoin)
            painter.strokePath(path.translated(style.get("shadow_dx",0),style.get("shadow_dy",2)), pen)
        outline = property_value(clip,"outline_width",local) if style.get("outline_enabled",True) else 0
        painter.setPen(QPen(QColor(style.get("outline","#090A0E")),outline * factor,
                            Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin) if outline else Qt.NoPen)
        painter.setBrush(QColor(clip.color))
        painter.drawPath(path)
        return
    if clip.watermark is not None and clip.watermark.background:
        color = QColor(clip.watermark.background_color)
        color.setAlphaF(clip.watermark.background_opacity)
        style_padding=clip.text_effects.get("background_padding",9)
        inset = style_padding * factor
        radius = clip.text_effects.get("background_radius",style_padding) * factor
        background = QRectF(-bounds.width() / 2, -bounds.height() / 2, bounds.width(), bounds.height())
        background.adjust(-inset, -inset / 2, inset, inset / 2)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color)
        painter.drawRoundedRect(background, radius, radius)
    style = text_style(clip)
    intensity = property_value(clip, "glow_intensity", local)
    if intensity:
        glow = QColor(style.get("glow_color", "#B398FF"))
        glow.setAlphaF(intensity / 500)
        painter.setPen(glow)
        radius = property_value(clip, "glow_blur", local) * factor * .35
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, 1), (1, -1), (-1, -1)):
            draw_text(dx * radius, dy * radius)
    painter.setPen(QColor(style.get("shadow", "#20222a")))
    draw_text(style.get("shadow_dx", 1) * factor, style.get("shadow_dy", 1) * factor)
    outline = property_value(clip, "outline_width", local) if style.get("outline_enabled", True) else 0
    weight = property_value(clip, "text_stroke", local)
    for size, color in ((outline + weight if outline else 0, style.get("outline", "#090A0E")), (weight, clip.color)):
        if size:
            painter.setPen(QColor(color))
            stroke = size * factor
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                draw_text(dx * stroke, dy * stroke)
    painter.setPen(QColor(clip.color))
    draw_text()


def clip_transform(clip, local, motion=(0, 0, 1, 0, 1)):
    x, y, scale, rotation, opacity = (
        property_value(clip, key, local) for key in ("x", "y", "scale", "rotation", "opacity"))
    if clip.watermark is not None:
        x, y = watermark_position(clip.id, clip.watermark, local, x, y)
        if not clip.watermark.visible:
            opacity = 0.
    dx, dy, zoom, angle, alpha = motion
    for animation in clip.motions:
        offset = local - animation.start
        if 0 <= offset <= animation.duration:
            progress = offset / animation.duration
            values = evaluate_object_effect(animation.effect, 1 - progress if animation.reverse else progress,
                                            animation.params)
            dx, dy = dx + values["x"], dy + values["y"]
            zoom, alpha = zoom * values["scale"], alpha * values["opacity"]
            angle += values["rotation"]
    return x + dx, y + dy, scale * zoom, rotation + angle, opacity * alpha


def crop_rectangles(clip, source_width, source_height, width, height):
    left, right, top, bottom = (value / 100 for value in clip.crop_edges)
    sw = source_width * (1 - left - right)
    sh = source_height * (1 - top - bottom)
    aspect = CROP_RATIOS[clip.crop]
    crop_w, crop_h = (min(sw, sh * aspect), min(sh, sw / aspect)) if aspect else (sw, sh)
    source = QRectF(source_width * left + (sw - crop_w) / 2,
                    source_height * top + (sh - crop_h) / 2, crop_w, crop_h)
    base_w, base_h = (crop_w, crop_h) if aspect else (source_width, source_height)
    ratio = min(width / base_w, height / base_h)
    visible = QRectF(-crop_w * ratio / 2, -crop_h * ratio / 2, crop_w * ratio, crop_h * ratio)
    return source, visible


def focus_in(image, strength):
    if image is None or image.isNull() or strength<=0:
        return image
    return apply_preview_image_effects(image,[dict(effect_id="gaussian_blur",
        params={"radius":max(.1,9*strength)})],max_width=None)


def fitted_even_size(sw, sh, width, height, scale):
    """FFmpeg scale: even bounding box, decrease aspect, force_divisible_by=2."""
    w,h=max(2,int(width*scale/2)*2),max(2,int(height*scale/2)*2)
    # Round the limiting dimension to a multiple of two, ties upward.
    return (max(2,min(w,((h*sw+sh)//(2*sh))*2)),
            max(2,min(h,((w*sh+sw)//(2*sw))*2)))


def overlay_center(x, y, width, height, rotating):
    # FFmpeg overlay truncates the top-left coordinates towards zero,
    # including negative offsets when rotate expands the transparent canvas.
    if rotating:
        width=height=2*ceil(hypot(width,height)/2)
    return int(x-width/2)+width/2,int(y-height/2)+height/2


def draw_clip(painter, clip, position, frame_at, width, height, motion=(0, 0, 1, 0, 1), *, still_fps=None):
    if clip.kind == "audio":
        return
    local = position - clip.start
    x, y, scale, rotation, opacity = clip_transform(clip, local, motion)
    if (still_fps and clip.kind=="image" and not clip.motions
            and (clip.keys.get("rotation") or clip.keys.get("scale"))):
        # Scale and rotate run before setpts=PTS-STARTPTS+start/TB.
        # FFmpeg truncates the floating-point PTS. For example at 30 fps
        # 66.600000/TB becomes 1997, even though the overlay starts at 1998.
        # Keep x/y on the output clock, preserving fractional preview seeks.
        origin=int((clip.start/1000)/(1./still_fps))
        frame=round(position*still_fps/1000)
        source_ms=max(0,frame-origin)*1000/still_fps
        if clip.keys.get("rotation"):
            rotation=property_value(clip,"rotation",source_ms)
        if clip.keys.get("scale"):
            scale=property_value(clip,"scale",source_ms)
    reveal=property_value(clip,"reveal",local)
    if opacity<=0.0001 or reveal<=0.0001:
        return
    rotation+=90*property_value(clip,"swirl",local)
    still_rect=None
    painter.save()
    try:
        if (still_fps and clip.kind=="image" and (clip.keys.get("scale") or clip.keys.get("rotation"))
                and (not rotation or clip.keys.get("rotation")) and not clip.crop and not any(clip.crop_edges)
                and not clip.motions and not clip.waveform):
            # Uncropped layers are fitted before transparent padding. Padding
            # around the centre does not stretch the inner image a second time.
            frame=frame_at(clip,local)
            if frame is None or frame.isNull():return
            w,h=fitted_even_size(frame.width(),frame.height(),width,height,scale)
            if clip.keys.get("scale"):
                pad_w=max(w,2*ceil(h*width/(2*height)))
                pad_h=max(h,2*ceil(w*height/(2*width)))
            else:
                pad_w=max(2,int(width*scale/2)*2)
                pad_h=max(2,int(height*scale/2)*2)
            painter.translate(*overlay_center(x*width,y*height,pad_w,pad_h,bool(clip.keys.get("rotation"))))
            painter.rotate(rotation)
            still_rect=QRectF(-w/2,-h/2,w,h)
        else:
            painter.translate(x * width, y * height)
            painter.rotate(rotation)
            painter.scale(scale, scale)
        painter.setOpacity(opacity)
        if clip.kind == "text":
            if reveal<1:
                painter.setClipRect(QRectF(-width/2,-height/2,width*reveal,height),Qt.IntersectClip)
            if clip.logo and clip.logo["preset"] == "Orbit" and not rotation and not clip.keys.get("scale") and 0 < scale <= 1:
                from project_logo import orbit_image
                src = orbit_image(clip.text,clip.font_family,clip.logo["subtitle"],clip.logo["color"])
                w = max(1,round(width*scale))
                h = max(1,round(src.height()*w/src.width()))
                image = src.scaled(w,h,Qt.IgnoreAspectRatio,Qt.SmoothTransformation)
                painter.scale(1/scale,1/scale)
                painter.drawImage(QPointF(int(x*width-w/2)-x*width,int(y*height-h/2)-y*height),image)
            else:
                paint_text(painter, clip, local, width, height)
        else:
            if still_rect is None:
                frame = frame_at(clip, local)
            if frame is None or frame.isNull():
                return
            for anim in clip.motions:
                if anim.start<=local<anim.start+anim.duration and anim.effect=="blur_in":
                    t = (local-anim.start)/anim.duration
                    intensity = anim.params.get("intensity",1)
                    intensity *= t if anim.reverse else 1-t
                    frame = focus_in(frame,min(1,intensity))
            if still_rect is not None:
                source,visible=QRectF(frame.rect()),still_rect
            else:
                source,visible=crop_rectangles(clip,frame.width(),frame.height(),width,height)
            if reveal<1:
                painter.setClipRect(QRectF(visible.x(),visible.y(),visible.width()*reveal,visible.height()),Qt.IntersectClip)
            painter.drawImage(visible, frame, source)
    finally:
        painter.restore()


def wipe_path(direction, t, width, height):
    path = QPainterPath()
    rects = {
        "left": QRectF(width * (1 - t), 0, width * t, height),
        "right": QRectF(0, 0, width * t, height),
        "up": QRectF(0, height * (1 - t), width, height * t),
        "down": QRectF(0, 0, width, height * t),
        "split_wipe": QRectF(width * (1 - t) / 2, 0, width * t, height),
    }
    if direction in rects:
        path.addRect(rects[direction])
    elif direction == "diagonal_wipe":
        path.moveTo(0, 0)
        path.lineTo(2 * t * width, 0)
        path.lineTo(0, 2 * t * height)
        path.closeSubpath()
    else:
        radius = hypot(width, height) * .5
        center = QPointF(width / 2, height / 2)
        if direction == "iris_out":
            ellipse = QPainterPath()
            ellipse.addEllipse(center, radius * (1 - t), radius * (1 - t))
            path.addRect(QRectF(0, 0, width, height))
            path = path.subtracted(ellipse)
        else:
            path.addEllipse(center, radius * t, radius * t)
    return path


def sampled_edge(edge, side, progress):
    """Match 221's edge keyframe grid instead of easing the whole pair twice."""
    from effects_engine import evaluate_edge_transition
    samples = edge.sample_count()
    t = max(0., min(1., progress)) * samples
    lo = min(samples - 1, int(t))
    a = evaluate_edge_transition(edge.effect, lo / samples, side, edge.params)
    b = evaluate_edge_transition(edge.effect, (lo + 1) / samples, side, edge.params)
    return {k: v + (b[k] - v) * (t - lo) for k, v in a.items()}


@lru_cache(maxsize=1)
def iris_radius():
    import numpy as np
    yy,xx = np.ogrid[:90,:160]
    return np.hypot((xx-80)/80,(yy-45)/45)*.70710678


def iris_in_frame(layer, reveal, swirl):
    """221 export uses a fixed-canvas rotate and a separate 160x90 reveal mask."""
    import numpy as np
    w,h = layer.width(),layer.height()
    image = QImage(w,h,QImage.Format_ARGB32_Premultiplied)
    image.fill(Qt.black)
    painter = QPainter(image)
    try:
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        painter.translate(w/2,h/2)
        painter.setCompositionMode(QPainter.CompositionMode_Source)
        painter.rotate(90*swirl)
        painter.drawImage(QPointF(-w/2,-h/2),layer)
    finally:
        painter.end()
    mask = np.clip((reveal-iris_radius())*45+.5,0,1)
    pixels = (mask*255).astype(np.uint8)
    grey = QImage(pixels.data,160,90,160,QImage.Format_Grayscale8)
    image.setAlphaChannel(grey.scaled(w,h,Qt.IgnoreAspectRatio,Qt.SmoothTransformation))
    return image


def legacy_whip_offsets(project):
    """Source frames before 221 enables rotate still use its diagonal overlay origin."""
    if not project.imported_layers:
        return {}
    clips = {c.id: c for c in project.clips}
    fades = {e.incoming for e in project.transitions if e.paired and e.effect == "parallax"}
    result = {}
    for edge in project.transitions:
        c = clips.get(edge.outgoing)
        if not (edge.paired and edge.effect in ("whip_left", "whip_right")
                and c and c.kind in ("video", "image") and c.id in fades
                and not any(c.keys.get(k) for k in ("rotation", "scale", "x", "y"))
                and not c.base_value("rotation") and c.base_value("scale") == 1
                and not c.motions and not c.crop and not any(c.crop_edges)):
            continue
        # Rotation starts 40 ms before the first non-neutral interval, in
        # stream-local time. Its input PTS is truncated to a whole frame.
        start = c.start * project.fps // 1000
        active = (c.duration - edge.duration // 2 - 40) * project.fps
        result[c.id] = start + max(0, (active + 999) // 1000)
    return result


def draw_pair(painter, outgoing, incoming, edge, position, frame_at, width, height, progress,
              *, export_fps=None):
    from effects_engine import REVEAL_TRANSITIONS
    for clip, side in ((outgoing, "out"), (incoming, "in")):
        state = sampled_edge(edge, side, progress)
        if export_fps and edge.effect in ("whip_left", "whip_right") and clip.kind in ("image", "video"):
            # FFmpeg evaluates rotate on input PTS and overlay on output PTS.
            # overlay truncates its top-left coordinate after subtracting half
            # the rotated canvas, even when the result is negative.
            half = ceil(hypot(width, height) / 2)
            x = property_value(clip, "x", position - clip.start) * width
            state["x"] = (int(x + state["x"] * width - half) + half - x) / width
            fraction = (clip.start * export_fps % 1000) / export_fps
            state["rotation"] = sampled_edge(edge, side, progress + fraction / (edge.duration // 2))["rotation"]
        motion = tuple(state[k] for k in ("x","y","scale","rotation","opacity"))
        if side == "in" and edge.effect in REVEAL_TRANSITIONS:
            mode = {"slide_left":"wipe_left", "slide_right":"wipe_right", "slide_up":"wipe_up",
                    "slide_down":"wipe_down", "vertical_push":"wipe_up"}.get(edge.effect,edge.effect)
            layer = QImage(width,height,QImage.Format_ARGB32_Premultiplied)
            layer.fill(Qt.transparent)
            blend = QPainter(layer)
            try:
                blend.setRenderHint(QPainter.SmoothPixmapTransform)
                draw_clip(blend,clip,position,frame_at,width,height,motion)
            finally:
                blend.end()
            if mode == "iris_in":
                layer = iris_in_frame(layer,state["reveal"],state.get("swirl",0))
            else:
                layer = apply_preview_image_effects(layer, [], max_width=None,
                    reveal_mode=mode, reveal_amount=state["reveal"], swirl_amount=state.get("swirl",0))
            painter.drawImage(0,0,layer)
        else:
            draw_clip(painter,clip,position,frame_at,width,height,motion)


def transition_overlay(edge, progress, preview):
    t = min(1.,max(0.,progress))
    if preview:
        curve = min(3.,max(.3,edge.params.get("curve",1.)))
        amount = sin(pi * t**curve)**2
    else:
        amount = 1-abs(2*t-1)
    white = edge.effect=="flash_white"
    return amount*(.92 if white else 1.), "white" if white else "black"


def draw_transition(painter, outgoing, incoming, edge, position, frame_at, width, height, fps=None, *, exporting=False):
    start, finish = edge.bounds(incoming)
    # Overlay movement uses continuous time. Alpha masks instead count frames
    # from the incoming stream, which can start half a frame before the cut.
    origin = start
    if fps and edge.paired and edge.effect not in {"push_left","push_right","whip_left","whip_right"}:
        origin = (start * fps // 1000) * 1000 / fps
    if edge.paired:
        return draw_pair(painter, outgoing, incoming, edge, position, frame_at, width, height,
                         min(1.,max(0.,(position-origin)/(finish-start))), export_fps=fps if exporting else None)
    progress = min(1, max(0, (position - origin) / (finish-start))) ** edge.params.get("curve", 1)
    frame = evaluate_transition(edge.effect, progress, "linear" if edge.paired else "smooth")
    zoom = edge.params.get("zoom", 0) * sin(pi * frame.progress)
    fade = edge.params.get("fade", 1)
    out_motion = (frame.outgoing_x, frame.outgoing_y, frame.outgoing_scale + zoom,
                  frame.outgoing_rotation, frame.outgoing_opacity ** fade)
    in_motion = (frame.incoming_x, frame.incoming_y, frame.incoming_scale + zoom,
                 frame.incoming_rotation, frame.incoming_opacity ** fade)
    if edge.effect in {effect.id for effect in MOTION_EFFECTS}:
        motion = evaluate_object_effect(edge.effect, progress, edge.params)
        in_motion = (motion["x"], motion["y"], motion["scale"] + zoom, motion["rotation"],
                     frame.incoming_opacity ** fade)
    wipe = frame.wipe if frame.wipe != "parallax" else ""
    if edge.effect in {"split_wipe", "diagonal_wipe"}:
        wipe = edge.effect
    if edge.effect.startswith("slide_"):
        wipe = edge.effect.removeprefix("slide_")
    if edge.centered and edge.effect in {"iris_in", "iris_out"}:
        twist = edge.params.get("twist_degrees", 360) * (1 - frame.progress)
        in_motion = (*in_motion[:3], twist, in_motion[4])
    outgoing_time = min(outgoing.end - 1, max(position, outgoing.start))
    incoming_time = min(incoming.end - 1, max(position, incoming.start))
    if wipe:
        draw_clip(painter, outgoing, outgoing_time, frame_at, width, height, (*out_motion[:4], 1))
        painter.save()
        try:
            painter.setClipPath(wipe_path(wipe, frame.progress, width, height))
            draw_clip(painter, incoming, incoming_time, frame_at, width, height, (*in_motion[:4], 1))
        finally:
            painter.restore()
        return
    layer = QImage(width, height, QImage.Format.Format_ARGB32_Premultiplied)
    layer.fill(Qt.GlobalColor.black if edge.effect == "fade_black" else Qt.GlobalColor.transparent)
    blend = QPainter(layer)
    render_frame = frame_at
    if edge.effect=="blur_in":
        def render_frame(clip,local):
            return focus_in(frame_at(clip,local),sin(pi*frame.progress))
    elif edge.effect == "blur_dissolve":
        def render_frame(clip, local):
            image = frame_at(clip, local)
            if image is None or image.isNull():
                return image
            radius = 13 * frame.progress * (1 - frame.progress)
            return apply_preview_image_effects(image, [{"effect_id": "gaussian_blur", "params": {"radius": radius}}],max_width=None)
    try:
        blend.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        draw_clip(blend, outgoing, outgoing_time, render_frame, width, height, out_motion)
        if frame.outgoing_opacity < 1 and frame.incoming_opacity < 1 and edge.effect != "fade_black":
            blend.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
        draw_clip(blend, incoming, incoming_time, render_frame, width, height, in_motion)
        if edge.effect == "flash_white":
            flash = QColor("#ffffff")
            flash.setAlphaF(max(0, 1 - 5 * abs(frame.progress - .5)))
            blend.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
            blend.fillRect(0, 0, width, height, flash)
    finally:
        blend.end()
    painter.drawImage(0, 0, layer)


def mask_expired(project, clip, position):
    """Imported opacity/reveal masks end at their own EOF (alphamerge shortest=1)."""
    if clip.kind not in ("image","video") or not project.imported_layers:
        return False
    fps = project.fps
    # setpts truncates the offset, while color=d emits ceil(duration * fps) frames.
    end = clip.start*fps//1000 + (max(50,clip.duration)*fps+999)//1000
    if position*fps + 1e-6 < end*1000:
        return False
    from effects_engine import REVEAL_TRANSITIONS, evaluate_edge_transition
    edge = project.transition_into(clip)
    if not edge or not edge.paired:
        return False
    return (edge.effect in REVEAL_TRANSITIONS
            or evaluate_edge_transition(edge.effect,0,"in",edge.params)["opacity"] < 1)


def past_overlap_source(project, clip, position):
    if clip.kind != "video" or not project.imported_layers:
        return False
    edge = project.transition_into(clip)
    # Unpaired overlays have no tpad. Holding their last decoded frame
    # past EOF hides the underlying track until the nominal clip end.
    padding = (edge.overlap_extension or 0) if edge else 0
    media = project.media.get(clip.path)
    if not media or media[0] != "video" or media[1] <= 1:
        return False
    # FFmpeg rounds the speed-adjusted source and tpad separately.
    frames = int(max(0, media[1] - clip.trim) * project.fps / (1000 * clip.speed) + .5)
    frames += (padding * project.fps + 500) // 1000
    return (position - clip.start) * project.fps + 1e-6 >= frames * 1000


def compose(project, position, frame_at, resolution=None, *, preview=False, legacy_offsets=None):
    width, height = resolution or (project.width, project.height)
    canvas = QImage(width, height, QImage.Format.Format_RGBA8888)
    canvas.fill(0xff000000)
    painter = QPainter(canvas)
    try:
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        overlays = []
        for track, clips, edge in project.presentation_tracks(position, exporting=not preview):
            if not track.visible:
                continue
            if project.imported_layers:
                clips = [c for c in clips if not past_overlap_source(project, c, position)
                         and (preview or not mask_expired(project,c,position))]
                if not clips:
                    continue
            # LayerExportWorker uses inclusive between(t,start,end) on looped
            # stills. On a frame-aligned cut the old image can remain beneath
            # the new one. FFmpeg evaluates t as PTS * av_q2d(time_base),
            # which can be one ULP earlier than the decimal start time.
            if (project.imported_layers and not preview and len(clips) == 1
                    and clips[0].kind == "image" and position == clips[0].start
                    and position and (clips[0].start * project.fps) % 1000 == 0
                    and not project.transition_into(clips[0])):
                incoming = clips[0]
                previous = project.previous_clip(incoming)
                if (previous and previous.kind == "image" and previous.end == incoming.start
                        # A paired incoming mask ends at its own EOF (shortest=1).
                        and not project.transition_into(previous)
                        and not project.transition_from(previous)):
                    pts = incoming.start * project.fps // 1000
                    clock = pts * (1.0 / project.fps)
                    if clock <= previous.end / 1000:
                        draw_clip(painter, previous, position, frame_at, width, height, still_fps=project.fps)
                    if clock < incoming.start / 1000:
                        continue
            if legacy_offsets and not preview and round(position * project.fps / 1000) < legacy_offsets.get(clips[-1].id, 0):
                # With rotate disabled the overlay still uses the diagonal
                # origin. alphamerge replaces alpha on the entire padded frame.
                # Blend once so the preceding layer remains visible during entry.
                incoming = clips[-1]
                if len(clips) == 2:
                    draw_clip(painter, clips[0], position, frame_at, width, height)
                entry = project.transition_into(incoming)
                start, end = entry.bounds(incoming)
                origin = (start * project.fps // 1000) * 1000 / project.fps
                alpha = sampled_edge(entry, "in", (position - origin) / (end-start))["opacity"]
                layer = QImage(width, height, QImage.Format.Format_ARGB32_Premultiplied)
                layer.fill(Qt.black)
                blend = QPainter(layer)
                try:
                    half = ceil(hypot(width, height) / 2)
                    blend.translate(width/2 - half, height/2 - half)
                    blend.setRenderHint(QPainter.SmoothPixmapTransform)
                    draw_clip(blend, incoming, position, frame_at, width, height)
                finally:
                    blend.end()
                painter.save()
                painter.setOpacity(alpha)
                painter.drawImage(0, 0, layer)
                painter.restore()
                continue
            if len(clips) == 2:
                outgoing, incoming = clips
                if edge.paired and edge.effect in ("fade_black","flash_white"):
                    left,right=edge.bounds(incoming)
                    if not preview:
                        # The overlay source starts at a truncated PTS. FFmpeg
                        # rounds each fade half independently to whole frames.
                        span=min(right,project.duration)-left
                        half_frames=max(1,int(max(20,span/2)*project.fps/1000+.5))
                        left=(left*project.fps//1000)*1000/project.fps
                        right=left+2*half_frames*1000/project.fps
                    overlays.append(transition_overlay(edge,(position-left)/max(1,right-left),preview))
                draw_transition(painter, outgoing, incoming, edge, position, frame_at, width, height, project.fps, exporting=not preview)
            else:
                draw_clip(painter, clips[0], position, frame_at, width, height,
                          still_fps=project.fps if project.imported_layers and not preview else None)
        # 221 overlays the completed composite, including text on higher tracks.
        for amount, name in ([max(overlays)] if preview and overlays else overlays):
            color=QColor(name)
            color.setAlphaF(amount)
            painter.fillRect(0,0,width,height,color)
    finally:
        painter.end()
    if project.color_settings != (0., 1., 1.):
        return apply_preview_image_effects(canvas, (), *project.color_settings, max_width=None)
    return canvas


def fade_envelopes(project, clip):
    entering = project.transition_into(clip)
    leaving = project.transition_from(clip)
    if entering:
        yield (0, max(1, (entering.duration + 1)//2) if entering.centered else entering.duration, 0, 1)
    if leaving:
        length = max(1, leaving.duration//2 - leaving.gap) if leaving.centered else leaving.duration
        yield (clip.duration - length, clip.duration, 1, 0)


def transition_gain(project, clip, local):
    gain = 1.
    for start, end, first, last in fade_envelopes(project, clip):
        gain *= first + (last - first) * ease((local - start) / (end - start))
    return gain


def clip_audio_filters(clip, mix_rate=48000, *, export_gain=None, layer_mp3=False):
    duration = seconds(clip.duration)
    effects = build_audio_filter_chain(list(clip.audio_effects), clip.duration / 1000,
                                       params=clip.audio_effects, tuning=clip.audio_tuning)
    rate = []
    # The 221 video renderer also runs atempo on 1x narration before trimming.
    # Standalone WAV previews and layer MP3 retain their own timing.
    pcm_voice = clip.kind == "audio" and Path(clip.path).suffix.lower() == ".wav"
    if clip.speed != 1 or (export_gain is not None and not (layer_mp3 and pcm_voice)):
        speed = clip.speed
        if speed < .5:
            rate.append("atempo=0.5")
            speed *= 2
        elif speed > 2:
            rate.append("atempo=2")
            speed /= 2
        rate.append(f"atempo={speed:.6f}")
    time_filters = ",".join(rate) + "," if rate else ""
    clip_seconds = clip.duration / 1000
    fades = []
    fade_in = min(clip_seconds, clip.audio_tuning.get("fade_in", 0))
    fade_out = min(clip_seconds, clip.audio_tuning.get("fade_out", 0))
    if fade_in:
        fades.append(f"afade=t=in:st=0:d={fade_in:.3f}")
    if fade_out:
        fades.append(f"afade=t=out:st={clip_seconds - fade_out:.3f}:d={fade_out:.3f}")
    if layer_mp3:
        return (f"aresample={mix_rate},aformat=sample_fmts=fltp:channel_layouts=stereo,"
                f"{time_filters}asetpts=PTS-STARTPTS,volume='{export_gain}':eval=frame,{effects}"
                + "".join(f",{fade}" for fade in fades))
    if export_gain is not None:
        return (f"{time_filters}atrim=duration={duration},asetpts=PTS-STARTPTS"
                + "".join(f",{fade}" for fade in fades)
                + f",volume='{export_gain}':eval=frame,{effects},aresample={mix_rate},aformat=channel_layouts=stereo")
    return (f"asetpts=PTS-STARTPTS,aresample=44100,aformat=channel_layouts=stereo,{time_filters}{effects},"
            f"aresample={mix_rate},apad=whole_dur={duration},atrim=duration={duration}"
            + "".join(f",{fade}" for fade in fades))


@contextmanager
def ffmpeg_process(executable, args, stdin=None, stdout=None):
    job = current.get()
    track = job is not None and args[-1] != "pipe:1"
    read_stats = track and stdout is None
    if read_stats:
        args = ["-progress", "pipe:1", "-nostats", *args]
        stdout = subprocess.PIPE
    from system_limits import configure_encoder, ffmpeg_environment
    with TemporaryFile() as errors:
        process = subprocess.Popen([executable, "-hide_banner", "-loglevel", "error", "-nostdin", *args],
                                   stdin=stdin, stdout=stdout, stderr=errors,
                                   creationflags=subprocess.CREATE_NO_WINDOW,env=ffmpeg_environment())
        configure_encoder(process)
        finish = job.monitor(process, read_stats) if track else None
        try:
            yield process
        finally:
            if process.poll() is None:
                process.kill()
            process.wait()
            try:
                if finish:
                    finish()
            finally:
                for stream in (process.stdin, process.stdout):
                    if stream is not None:
                        try:
                            stream.close()
                        except OSError as error:
                            if error.errno not in (EINVAL, EPIPE):
                                raise

        # A caller that consumes the stream to EOF or closes stdin checks the status here.
        if process.returncode and not getattr(process, "partial_read", False):
            errors.seek(0)
            detail = errors.read().decode("utf-8", "replace").strip() or "FFmpeg gặp lỗi."
            if track:
                raise ExportProcessError(process.returncode, detail, job.frames, job.out_time)
            raise RuntimeError(detail)


def export_filter_chain(clip):
    if not clip.filters or clip.cover or clip.watermark_removal or clip.chroma:
        return ""
    from effects_engine import build_video_filter_chain
    return build_video_filter_chain(list(clip.filters),clip.filters)


def export_still(executable,clip,source):
    chain = export_filter_chain(clip)
    if not chain:
        return apply_filter(clip,source)
    w,h = source.width(),source.height()
    raw = source.convertToFormat(QImage.Format_RGBA8888)
    result = subprocess.run([executable,"-v","error","-filter_threads","1",
        "-f","rawvideo","-pix_fmt","rgba","-s",f"{w}x{h}","-i","pipe:0",
        "-vf",chain,"-frames:v","1","-f","rawvideo","-pix_fmt","rgba","pipe:1"],
        input=bytes(raw.constBits()),capture_output=True,timeout=60,creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode or len(result.stdout)!=w*h*4:
        raise RuntimeError(result.stderr.decode("utf8","replace")[-600:] or "Thiếu khung hình sau khi lọc.")
    out = QImage(result.stdout,w,h,w*4,QImage.Format_RGBA8888).copy()
    if source.hasAlphaChannel():
        import numpy as np
        np.frombuffer(out.bits(),np.uint8)[3::4] = np.frombuffer(raw.constBits(),np.uint8)[3::4]
    return out


class TemporalStill:
    """One FFmpeg stream per active image with time-dependent noise."""
    def __init__(self, executable, project, clip, stack):
        image=load_image(clip.path)
        if image.isNull():
            raise RuntimeError(f"Không đọc được ảnh {Path(clip.path).name}.")
        raw=image.convertToFormat(QImage.Format_RGBA8888)
        self.width,self.height=raw.width(),raw.height()
        self.fps=project.fps
        self.index=-1
        self.frame=None
        self.alpha=bytes(raw.constBits())[3::4] if image.hasAlphaChannel() else None
        self.count=max(1,ceil(clip.duration*self.fps/1000))
        self.process=stack.enter_context(ffmpeg_process(executable,[
            "-filter_threads","1","-f","rawvideo","-pix_fmt","rgba",
            "-s",f"{self.width}x{self.height}","-framerate",str(self.fps),"-i","pipe:0",
            "-vf",f"loop=loop={self.count-1}:size=1:start=0,"+export_filter_chain(clip),
            "-frames:v",str(self.count),
            "-f","rawvideo","-threads","1","-pix_fmt","rgba","pipe:1",
        ],stdin=subprocess.PIPE,stdout=subprocess.PIPE))
        self.process.partial_read=True
        stack.callback(self.close)
        self.process.stdin.write(raw.constBits())
        self.process.stdin.close()

    def close(self):
        # A Windows PATH entry may launch a child encoder via a wrapper.
        # Reap the whole owned tree if the consumer stopped before EOF.
        if self.process.poll() is not None:
            return
        if self.index+1>=self.count:
            try:
                self.process.wait(timeout=1)
                return
            except subprocess.TimeoutExpired:
                pass
        if os.name=="nt" and self.process.poll() is None:
            try:
                subprocess.run(["taskkill.exe","/T","/F","/PID",str(self.process.pid)],
                               capture_output=True,timeout=5,creationflags=subprocess.CREATE_NO_WINDOW)
            except (OSError,subprocess.TimeoutExpired):
                pass

    def read(self, local_ms, cover_active=True):
        target=min(self.count-1,max(0,int(local_ms*self.fps/1000+1e-6)))
        size=self.width*self.height*4
        while self.index<target:
            pixels=self.process.stdout.read(size)
            if len(pixels)!=size:
                raise RuntimeError("Thiếu khung hình sau khi tạo hiệu ứng hạt.")
            self.index+=1
            if self.index==target:
                self.frame=QImage(pixels,self.width,self.height,self.width*4,QImage.Format_RGBA8888).copy()
                if self.alpha is not None:
                    self.frame.bits()[3::4]=self.alpha
        return self.frame


class Decoder:
    def __init__(self, executable, project, clip, stack):
        from timeline_project import probe
        _, _, _, width, height, _ = probe(Path(clip.path))
        scale = min(1.0, project.width / width, project.height / height)
        self.width, self.height = max(1, round(width * scale)), max(1, round(height * scale))
        if (project.imported_layers and not clip.crop and not any(clip.crop_edges)
                and not clip.keys.get("scale") and not clip.motions and not clip.visual_effects
                and not clip.cover and not clip.watermark_removal
                and not project.transition_into(clip) and not project.transition_from(clip)
                and .05 <= clip.base_value("scale") < 1):
            # Avoid downscaling twice when rendering a static picture-in-picture.
            k = clip.base_value("scale")
            box_w, box_h = (max(2, int(d*k/2)*2) for d in (project.width,project.height))
            fit = min(1., box_w/width, box_h/height)
            self.width, self.height = (max(2,int(round(d*fit))//2*2) for d in (width,height))
        self.clip, self.index, self.image = clip, -1, None
        self.raw, self.cover_active = None, None
        self.fps = project.fps
        self.chain = export_filter_chain(clip)
        filters = f"setpts=PTS-STARTPTS,fps={self.fps},scale={self.width}:{self.height}"
        if self.chain:
            filters += "," + self.chain
        self.process = stack.enter_context(ffmpeg_process(executable, [
            "-ss", seconds(clip.trim), "-hwaccel", "none",
            "-threads", str(export_threads(project,decoder=True)), "-i", clip.path, "-map", "0:V:0", "-an",
            "-filter_threads", "1", "-vf", filters,
            "-pix_fmt", "rgba", "-f", "rawvideo", "-threads", "1", "pipe:1",
        ], stdout=subprocess.PIPE))
        self.process.partial_read = True
        self.frame_size = self.width * self.height * 4

    def read(self, local_ms, cover_active=True):
        index = int(local_ms * self.fps / 1000 + 1e-6)
        while self.index < index:
            pixels = self.process.stdout.read(self.frame_size)
            if len(pixels) != self.frame_size:
                self.process.wait()
                if self.raw is None or self.process.returncode:
                    raise RuntimeError(f"Không giải mã được khung hình từ {Path(self.clip.path).name}.")
                self.index = index
                break
            self.index += 1
            image = QImage(pixels, self.width, self.height, self.width * 4, QImage.Format.Format_RGBA8888)
            self.raw = image.copy()
            self.image = None
        if self.raw is not None and (self.image is None or cover_active != self.cover_active):
            self.image = self.raw if self.chain else apply_filter(self.clip, self.raw, cover_active)
            self.cover_active = cover_active
        return self.image


def stream_composite(executable, project, command, cancel, first=0, last=None):
    decoders, stills = {}, {}
    offsets = getattr(current.get(), "legacy_offsets", None)
    spectrum = SpectrumCache()

    def frame_at(clip, local):
        if clip.waveform is not None:
            return waveform_frame(project, clip, clip.start + local, spectrum)
        temporal=(clip.kind=="image" and ("film_grain" in clip.filters or "vhs" in clip.filters)
                  and bool(export_filter_chain(clip)))
        if clip.kind == "image" and not temporal:
            if clip.id not in stills:
                source = load_image(clip.path)
                if source.isNull():
                    raise RuntimeError(f"Không đọc được ảnh {Path(clip.path).name}.")
                stills[clip.id] = export_still(executable,clip,source)
            return stills[clip.id]
        if clip.id not in decoders:
            stack = ExitStack()
            try:
                factory=TemporalStill if temporal else Decoder
                decoders[clip.id] = (factory(executable, project, clip, stack), stack)
            except BaseException:
                stack.close()
                raise
        cover_active = clip.cover is None or clip.cover.active_at(project, clip.start + local, clip)
        # Keep fractional frame times until Decoder.read selects the frame.
        return decoders[clip.id][0].read(local * clip.speed, cover_active)

    count = (project.duration * project.fps + 999) // 1000
    with ffmpeg_process(executable, command, stdin=subprocess.PIPE) as encoder:
        try:
            for index in range(first, count if last is None else last):
                if cancel and cancel.is_set():
                    raise CancelledError("Đã hủy xuất video.")
                position = index * 1000 / project.fps
                active_ids = {clip.id for track, clips, _ in project.presentation_tracks(position)
                              if track.visible for clip in clips}
                for clip_id in decoders.keys() - active_ids:
                    decoders.pop(clip_id)[1].close()
                for clip_id in stills.keys() - active_ids:
                    del stills[clip_id]
                canvas = compose(project, position, frame_at, legacy_offsets=offsets)
                encoder.stdin.write(canvas.constBits())
            encoder.stdin.close()
            encoder.wait()
        except OSError as error:
            if error.errno not in (EINVAL, EPIPE):
                raise
            try:
                encoder.wait(timeout=3)
            except subprocess.TimeoutExpired:
                raise error
            if not encoder.returncode:
                raise
        finally:
            for _, stack in decoders.values():
                stack.close()


def metadata_args(target, source_index, export_id, *, direct=False):
    source = str(source_index)
    flags = ["-map_metadata", source, "-map_chapters", source]
    if source_index < 0:
        flags += ["-map_metadata:s", "-1"]
    if target.suffix.lower() in {".mp4", ".mov"}:
        # 221 fragments direct exports, so AAC priming is reported consistently.
        # Plain stream-copy exports retain faststart.
        mux = "+frag_keyframe+delay_moov+default_base_moof" if direct else "+faststart"
        if export_id or source_index >= 0:
            mux += "+use_metadata_tags"
        flags += ["-movflags", mux]
        if direct:
            flags += ["-frag_duration", "5000000", "-frag_size", "16777216"]
    elif direct and target.suffix.lower() in {".mkv", ".webm"}:
        flags += ["-cluster_size_limit", "4194304", "-cluster_time_limit", "5000"]
    if export_id:
        flags += ["-metadata", f"rinachi_export_uuid={export_id}"]
    return flags


@lru_cache(maxsize=4)
def available_filters(executable):
    result = subprocess.run([executable, "-hide_banner", "-filters"], capture_output=True, text=True,
                            encoding="utf-8", errors="replace", creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:
        raise RuntimeError("Không đọc được danh sách bộ lọc FFmpeg.")
    return frozenset(parts[1] for row in result.stdout.splitlines()
                     if len(parts := row.split()) >= 3 and "->" in parts[2])


def has_rubberband(executable):
    return "rubberband" in available_filters(executable)


def preflight(executable,project,audible,options,picture):
    import re
    chains = list(picture)
    chains.extend(export_filter_chain(clip) for clip in project.clips
                  if clip.kind in ("image","video") and project.find_track(clip.track).visible)
    source = next((clip for clip in audible if clip.kind=="video"),None)
    if source is not None:
        chains.append(source_audio_filters(executable,source,options,44100))
    if audible and options.normalize_output:
        chains.append("loudnorm")
    required = {name for chain in chains for name in re.findall(r"(?:^|,)([a-zA-Z0-9_]+)(?==|,|$)",chain)}
    if required:
        missing = required - available_filters(executable)
        if missing:
            raise ValueError("FFmpeg thiếu bộ xử lý: " + ", ".join(sorted(missing)))


def source_audio_filters(executable, clip, options, mix_rate):
    filters = []
    pitch = options.pitch
    if pitch and options.pitch_method == "rubberband" and has_rubberband(executable):
        formant = "preserved" if options.preserve_formants else "shifted"
        filters.append(f"rubberband=tempo=1:pitch={2 ** (pitch / 12):.9f}:formant={formant}:pitchq=quality:channels=together")
        pitch = 0
    basic = {"pitch": pitch, "bass_db": options.bass_db, "treble_db": options.treble_db}
    if any(basic.values()):
        filters.extend(("aresample=44100", build_audio_filter_chain([], clip.duration / 1000, tuning=basic)))
    filters.append(f"aresample={mix_rate}")
    if options.mid_gain:
        filters.append(f"equalizer=f={options.mid_frequency}:t=q:w={options.mid_q}:g={options.mid_gain}")
    if options.highpass:
        filters.append(f"highpass=f={options.highpass}")
    if options.lowpass:
        filters.append(f"lowpass=f={options.lowpass}")
    if options.deess:
        filters.append(f"deesser=i={options.deess}:m=.5:f=.5")
    if options.compression_ratio > 1:
        filters.append(f"acompressor=threshold=-18dB:ratio={options.compression_ratio}:attack=20:release=250")
    if options.stereo_width == 0:
        filters.append("pan=stereo|c0=.5*c0+.5*c1|c1=.5*c0+.5*c1")
    elif options.stereo_width != 1:
        filters.append(f"stereotools=slev={options.stereo_width}")
    if options.source_peak:
        filters.append(f"alimiter=limit={10 ** (options.source_peak / 20):.8f}:level=disabled:latency=1")
    return ",".join(filters)


def loudness_filter(executable, mix, options):
    target = f"loudnorm=I={options.target_lufs}:TP={options.target_peak}:LRA={options.target_lra}"
    result = subprocess.run([executable, "-hide_banner", "-nostdin", "-nostats", "-v", "info", "-i", str(mix),
                             "-af", target + ":print_format=json", "-f", "null", "-"],
                            capture_output=True, encoding="utf-8", errors="replace",
                            creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:
        raise RuntimeError(result.stderr.strip())
    start, end = result.stderr.rfind("{"), result.stderr.rfind("}")
    if not 0 <= start < end:
        raise RuntimeError("FFmpeg không trả về thông số chuẩn hóa âm lượng.")
    stats = json.loads(result.stderr[start:end + 1])
    measures = {"measured_I": "input_i", "measured_TP": "input_tp", "measured_LRA": "input_lra",
                "measured_thresh": "input_thresh", "offset": "target_offset"}
    # A silent or ungated mix cannot be normalized against finite measurements.
    if not all(isfinite(float(stats[key])) for key in measures.values()):
        return []
    measured = "".join(f":{name}={stats[key]}" for name, key in measures.items())
    return ["-af", target + measured + ":linear=true"]


def _disk_mix(executable, clips, chains, inputs, directory, rate, duration, cancelled):
    import numpy as np
    job = current.get()
    block = 524288
    if job:
        job.log(f"Disk audio mix | {len(clips)} clips | s16le | block <= {block} bytes")
    size = round(duration * rate / 1000) * 4
    dest = directory / "audio-mix.pcm"
    part = directory / "audio-piece.pcm"
    with dest.open("w+b") as output:
        output.truncate(size)
        for n, (clip, chain, source) in enumerate(zip(clips, chains, inputs, strict=True), 1):
            if cancelled is not None and cancelled.is_set():
                raise CancelledError("Đã hủy trộn âm thanh.")
            if job and (n % 10 == 1 or n == len(clips)):
                job.audio_step("Chuẩn bị âm thanh ·", n, len(clips))
            args = ["-y", *source, "-map", "0:a:0", "-af", chain, "-ac", "2",
                    "-ar", str(rate), "-f", "s16le", str(part)]
            with ffmpeg_process(executable, args) as child:
                while child.poll() is None:
                    if cancelled is None:
                        child.wait()
                    elif cancelled.wait(.1):
                        raise CancelledError("Đã hủy trộn âm thanh.")
            pos = round(clip.start * rate / 1000) * 4
            with part.open("rb") as audio:
                while pos < size:
                    if cancelled is not None and cancelled.is_set():
                        raise CancelledError("Đã hủy trộn âm thanh.")
                    data = audio.read(min(block, size-pos))
                    if not data:
                        break
                    output.seek(pos)
                    before = output.read(len(data))
                    if len(before) != len(data) or len(data) % 4:
                        raise RuntimeError("Dữ liệu PCM không đủ mẫu.")
                    samples = np.frombuffer(before, "<i2").astype(np.int32)
                    samples += np.frombuffer(data, "<i2")
                    output.seek(pos)
                    output.write(samples.clip(-32768,32767).astype("<i2").tobytes())
                    pos += len(data)
            part.unlink()
    return ["-f","s16le","-ar",str(rate),"-ac","2","-i",str(dest)]


def audio_mix_graph(executable, project, audible, graph, options, mix_rate, first_input, *, layer_mp3=False, cancelled=None):
    inputs, filters = [], []
    sources, chains = [], []
    for index, clip in enumerate(audible, first_input):
        source = ["-ss", seconds(clip.trim), "-t", seconds(clip.source_length), "-i", clip.path]
        sources.append(source)
        inputs.extend(source)
        gain = expression(clip.keys.get("volume", []), clip.base.get("volume", DEFAULTS["volume"]))
        gain = f"clip({gain},0,2)"
        for start, end, first, last in fade_envelopes(project, clip):
            envelope = expression([{"time": start / 1000, "value": first, "easing": "ease_in_out"},
                                   {"time": end / 1000, "value": last}], first)
            gain = f"({gain})*({envelope})"
        tuning = ""
        layer_gain = project.find_track(clip.track).gain
        if clip.kind == "video":
            layer_gain *= options.source_gain / 100
            tuning = "," + source_audio_filters(executable, clip, options, mix_rate)
        # Time-stretch and pitch filters can return a different sample count or timestamps.
        # Rebuild the clock before applying a sample-accurate delay on the timeline.
        clip_samples = round(clip.duration * mix_rate / 1000)
        start_samples = round(clip.start * mix_rate / 1000)
        clip_filters = clip_audio_filters(clip, mix_rate, export_gain=gain, layer_mp3=layer_mp3)
        job = current.get()
        if job:
            job.log(f"Filter âm thanh | {clip.kind} | {Path(clip.path).name} | volume={layer_gain*clip.base_value('volume'):.2f} | effects={str(clip.audio_effects) if clip.audio_effects else 'không'}")
            job.audio_step("Đã dựng filter âm thanh", index-first_input+1, len(audible))
        gain_filter = f"volume={layer_gain:.6f},"
        if layer_mp3:
            # The original MP3 procedure materializes each clip as 16-bit PCM before mixing.
            clip_filters += f",{gain_filter}aformat=sample_fmts=s16"
            gain_filter = ""
        chain = (f"{clip_filters}{tuning},apad=whole_len={clip_samples},"
                 f"atrim=end_sample={clip_samples},asetpts=N/SR/TB,{gain_filter}").rstrip(",")
        chains.append(chain)
        filters.append(f"[{index}:a:0]{chain},adelay={start_samples}S:all=1[a{index}]")
    packed = (len(audible) >= 24 or len(subprocess.list2cmdline(inputs).encode("utf-16-le")) > 46000
              or (not layer_mp3 and (len(audible) > 1 or audible[0].start != 0)))
    if packed:
        inputs = _disk_mix(executable, audible, chains, sources, graph.parent, mix_rate,
                           project.duration, cancelled)
        filters.clear()
        labels = f"[{first_input}:a:0]"
    else:
        labels = "".join(f"[a{i}]" for i in range(first_input, first_input + len(audible)))
    if layer_mp3:
        # Standalone MP3 uses a different ceiling and compensates limiter delay.
        mix = labels if packed else f"{labels}amix=inputs={len(audible)}:normalize=0,"
        filters.append(f"{mix}alimiter=limit=0.98:level=disabled:latency=1,"
                       f"apad=whole_dur={seconds(project.duration)},asetpts=N/SR/TB[out]")
    else:
        # Match 221 compact_audio. The first input of amix owns the timeline clock,
        # including gaps before narration, between clips and after the last sample.
        if packed:
            filters.append(f"{labels}anull[packed_audio]")
            labels = "[packed_audio]"
        silence = first_input + inputs.count("-i")
        duration = f"{project.duration / 1000:.6f}"
        inputs.extend(["-f", "lavfi", "-t", duration, "-i",
                       f"anullsrc=channel_layout=stereo:sample_rate={mix_rate}"])
        filters.append(f"[{silence}:a:0]atrim=duration={duration},asetpts=PTS-STARTPTS[silence]")
        count = 2 if packed else len(audible) + 1
        filters.append(f"[silence]{labels}amix=inputs={count}:duration=first:dropout_transition=0:"
                       "normalize=0,alimiter=limit=0.95:level=disabled[out]")
    graph.write_text(";\n".join(filters), encoding="ascii")
    return inputs


def direct_audio(executable, project, audible, directory, audio_codec, options, cancel):
    if not audible:
        if project.imported_layers and not options.mute_source and audio_codec == "aac":
            return (["-f","lavfi","-t",seconds(project.duration),"-i","anullsrc=channel_layout=stereo:sample_rate=44100"],
                    [],["-map","0:a:0","-c:a",audio_codec,"-ar",str(options.sample_rate or 44100),
                        "-ac",str(options.channels or 2),"-b:a",f"{options.audio_kbps or 192}k"])
        return [], [], ["-an"]
    rate = 44100  # Timeline mixing rate. The requested encoding rate is applied after mixing.
    graph = directory / "audio.txt"
    inputs = audio_mix_graph(executable, project, audible, graph, options, rate, 0, cancelled=cancel)
    channels = ["-ac", str(options.channels)] if options.channels else []
    flags = ["-map", "[out]", "-c:a", audio_codec, "-b:a", f"{options.audio_kbps or 192}k", *channels]
    flags += ["-ar", str(options.sample_rate or (44100 if project.imported_layers and audio_codec == "aac" else 48000))]
    if not options.normalize_output:
        return inputs, graph.read_text("ascii").split(";\n"), flags
    # Loudness analysis needs the entire mixed signal, but never an encoded video.
    mixed = directory / "mixed.w64"
    with ffmpeg_process(executable, [
        "-y", *inputs, "-/filter_complex", str(graph), "-map", "[out]", *channels,
        "-c:a", "pcm_s16le", "-t", seconds(project.duration), str(mixed),
    ]) as child:
        child.wait()
    normalizer = loudness_filter(executable, mixed, options)
    return ["-i", str(mixed)], ["[0:a:0]" + (normalizer[-1] if normalizer else "anull") + "[out]"], flags


def export_threads(project, *, decoder=False):
    from system_limits import cpu_budget
    _, cpu, _ = cpu_budget()
    usable = 512 * 1024**2
    if os.name == "nt":
        import ctypes
        memory = (ctypes.c_ulonglong * 8)()
        memory[0] = ctypes.sizeof(memory)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(memory)):
            usable = max(256 * 1024**2, memory[2] - max(1024**3, int(memory[1] * .08)))
    frame = project.width * project.height * 4
    videos = min(3, max(1, sum(c.kind=="video" for c in project.clips)))
    minimum = 2 if cpu >= 4 else 1
    if decoder:
        return max(minimum,min(6,max(2,cpu//videos),max(2,int(usable*.25)//(frame*10*videos))))
    budget = int(usable * .45)
    filters = max(minimum, min(cpu, (budget - frame * (videos * 3 + 8)) // (3 * frame)))
    threads = max(minimum, min(cpu, budget // (10 * frame)))
    return filters, threads


def direct_export(executable, project, result, directory, audio, encoders, picture_filters,
                  source, export_id, notify, cancel):
    from native_layers import build
    audio_inputs, audio_graph, audio_flags = audio
    offset = audio_inputs.count("-i")
    filters, threads = export_threads(project)
    job = current.get()
    from native_layers import imported_crossfades
    plan = imported_crossfades(project, picture_filters, offset, directory) or build(project, picture_filters, offset)
    from export_windows import intervals, render_windows
    from fast_ass import plan as caption_plan
    captions = None if plan else caption_plan(project, picture_filters, offset, directory)
    if captions:
        plan=captions
        job.log("Fast Edit · Phụ đề ASS và lớp chữ tĩnh · Direct 1-Pass")
    windows = [] if captions else intervals(project, [*audio_inputs, *(plan[0] if plan else [])])
    if windows:
        inputs = render_windows(job, project, windows, executable, directory, stream_composite, notify)
        filters_video = [f"setpts=N/({project.fps}*TB)", *picture_filters, "format=yuv420p"]
        plan = inputs, [f"[{offset}:v:0]" + ",".join(filters_video) + "[finalv]"], windows[-1][1]
    script = directory / "filters.txt"
    for native in ([True] if windows else [True, False] if plan else [False]):
        if native:
            visual_inputs, graph, count = plan
        else:
            visual_inputs = ["-f", "rawvideo", "-pix_fmt", "rgba", "-video_size",
                             f"{project.width}x{project.height}", "-framerate", str(project.fps), "-i", "pipe:0"]
            graph = [f"[{offset}:v:0]" + ",".join([*picture_filters, "format=yuv420p"]) + "[finalv]"]
            count = (project.duration * project.fps + 999) // 1000
        branches = [*graph, *audio_graph]
        combined = ";\n".join(branches)
        script.write_text(combined, encoding="utf8")
        job.log(f"Lưu filter graph ra tệp | {len(combined):,} ký tự | {script.name}")
        inputs = [*audio_inputs, *visual_inputs]
        source_index = inputs.count("-i") if source else -1
        if source:
            inputs.extend(["-i", source])
        for encoder in encoders:
            command = ["-y", "-filter_threads", str(filters), "-filter_complex_threads", str(filters),
                       *inputs, "-/filter_complex", str(script), "-map", "[finalv]", *audio_flags,
                       "-t", f"{project.duration / 1000:.6f}", "-r", str(project.fps),
                       "-threads:v", str(threads), "-c:v", *encoder, "-pix_fmt", encoder_pixel_format(encoder),
                       *metadata_args(result, source_index, export_id, direct=True), "-max_muxing_queue_size", "256",
                       "-max_interleave_delta", "1000000", str(result)]
            if len(subprocess.list2cmdline([executable, *command]).encode("utf-16-le")) >= 65400:
                if native and not windows:
                    break
                raise RuntimeError("Dòng lệnh xuất quá dài. Hãy chia timeline thành các đoạn nhỏ.")
            mode = "FFmpeg" if native else "Qt + FFmpeg"
            notify(1, max(15, job.pct), mode + " · " + encoder[0])
            job.log(f"{'Window export' if windows else 'Direct 1-Pass'} | {len(branches)} nhánh | encoder={encoder[0]} | "
                    f"filter_threads={filters} | encode_threads={threads}")
            job.last_percent = 14
            job.last_detail = monotonic()
            job.direct = True
            job.frames = 0
            try:
                if native:
                    with ffmpeg_process(executable, command) as child:
                        child.wait()
                else:
                    stream_composite(executable, project, command, cancel)
                if abs(job.frames - count) > 1 or not job.frames:
                    raise RuntimeError(f"FFmpeg xuất {job.frames}/{count} khung hình.")
                return
            except (OSError, RuntimeError, subprocess.SubprocessError) as error:
                if isinstance(error, TimeoutError) or ((windows or not native) and encoder is encoders[-1]):
                    raise
                job.log(f"Thử phương án dự phòng sau lỗi {mode} {encoder[0]} | {str(error)[:500]}")
            finally:
                job.direct = False


def export_layer_mp3(project, track_id, target, cancelled):
    project.validate()
    track = project.find_track(track_id)
    audible = [clip for clip in project.clips if clip.track == track_id and clip.kind == "audio" and clip.has_audio and not clip.muted
               and track and track.visible and not track.muted and track.gain > 0]
    if not audible:
        raise ValueError("Layer đã chọn không có âm thanh đang bật.")
    if target.exists():
        raise FileExistsError("Tệp MP3 đã tồn tại. Chọn tên khác.")
    executable = ffmpeg_tool("ffmpeg")
    with NamedTemporaryFile(prefix=".rinachi-mp3-", suffix=".mp3", dir=target.parent, delete=False) as file:
        temporary = Path(file.name)
    try:
        with TemporaryDirectory(prefix=".rinachi-mp3-", dir=target.parent, ignore_cleanup_errors=True) as folder:
            graph = Path(folder) / "audio.txt"
            inputs = audio_mix_graph(executable, project, audible, graph, ExportOptions(), 44100, 0, layer_mp3=True, cancelled=cancelled)
            args = ["-y", *inputs, "-/filter_complex", str(graph), "-map", "[out]", "-t", seconds(project.duration),
                    "-c:a", "libmp3lame", "-b:a", "192k", "-ar", "44100", str(temporary)]
            with ffmpeg_process(executable, args) as process:
                while process.poll() is None:
                    if cancelled.wait(.05):
                        raise RuntimeError("Đã hủy xuất MP3.")
        if cancelled.is_set():
            raise RuntimeError("Đã hủy xuất MP3.")
        os.rename(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)
    return target



def encoding_args(suffix, options):
    codec = options.effective_codec(suffix)
    if codec == "vp9":
        args = ["libvpx-vp9", "-deadline", "good", "-cpu-used", "4"]
    elif codec == "hevc":
        args = ["libx265", "-preset", "veryfast", "-x265-params", "log-level=error"]
        if suffix in (".mp4", ".mov"):
            args += ["-tag:v", "hvc1"]
    else:
        args = ["libx264", "-preset", "veryfast"]
    speed=getattr(options,"speed_preset","balanced")
    if "-preset" in args:args[args.index("-preset")+1]={"fast":"ultrafast","quality":"medium"}.get(speed,"veryfast")
    if "-cpu-used" in args:args[args.index("-cpu-used")+1]={"fast":"6","quality":"2"}.get(speed,"4")
    if options.rate_control == "bitrate":
        args += ["-b:v", f"{options.video_kbps}k"]
    else:
        crf = options.crf + 8 if codec == "vp9" and options.rate_control == "legacy" else options.crf
        args += (["-b:v", "0"] if codec == "vp9" else []) + ["-crf", str(crf)]
    return args


def encoder_pixel_format(encoder):
    return "nv12" if encoder[0] == "h264_qsv" else "yuv420p"


def available_gpu_encoder(executable, project, suffix, options):
    codec = options.effective_codec(suffix)
    if options.rate_control != "bitrate" and options.crf == 0:
        return None  # Hardware quality scales cannot represent a lossless CRF 0.
    providers = ("qsv",) if codec == "vp9" else ("nvenc", "qsv", "amf")
    for provider in providers:
        args = [f"{codec}_{provider}"]
        speed=getattr(options,"speed_preset","balanced")
        if codec == "h264":
            flags = {
                "nvenc": {"fast": ["-preset", "p2"], "balanced": ["-preset", "p4"],
                          "quality": ["-preset", "p6", "-tune", "hq"]},
                "qsv": {"fast": ["-preset", "veryfast"], "balanced": ["-preset", "faster"],
                        "quality": ["-preset", "slow"]},
                "amf": {"fast": ["-quality", "speed"], "balanced": ["-quality", "balanced"],
                        "quality": ["-quality", "quality"]},
            }[provider]
            args.extend(flags.get(speed, flags["balanced"]))
            args.extend(["-bf", "0"])
            if provider == "qsv":
                args.extend(["-look_ahead", "0"])
        elif speed in ("fast","quality"):
            option,fast,quality={"qsv":("-preset","veryfast","slow"),"nvenc":("-preset","p1","p6"),"amf":("-quality","speed","quality")}[provider]
            args.extend([option,fast if speed=="fast" else quality])
        if options.rate_control == "bitrate":
            args += (["-rc", "vbr"] if provider in ("nvenc", "amf") else []) + ["-b:v", f"{options.video_kbps}k"]
        elif provider == "nvenc":
            args += ["-rc", "vbr", "-b:v", "0", "-cq", str(max(1, options.crf))]
        elif provider == "qsv":
            args += ["-global_quality", str(max(1, options.crf))]
        else:
            args += ["-rc", "cqp", "-qp_i", str(options.crf), "-qp_p", str(options.crf)]
        if codec == "hevc" and suffix in (".mp4", ".mov"):
            args += ["-tag:v", "hvc1"]
        try:
            result = subprocess.run([
                executable, "-nostdin", "-v", "error", "-f", "lavfi", "-i",
                f"color=size={project.width}x{project.height}:rate={project.fps}", "-frames:v", "1",
                "-pix_fmt", encoder_pixel_format(args), "-c:v", *args, "-f", "null", "-",
            ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=4, creationflags=subprocess.CREATE_NO_WINDOW)
            if result.returncode == 0:
                return args
        except (OSError, subprocess.TimeoutExpired):
            continue
    return None


def copy_source(project):
    if len(project.clips) != 1:
        raise ValueError("Đóng gói nguyên bản cần một clip video nguyên vẹn và không có lớp phủ.")
    clip = project.clips[0]
    track = project.find_track(clip.track)
    if (project.color_settings != (0., 1., 1.) or clip.kind != "video" or not track.visible or track.muted or track.gain != 1
            or clip.start != 0 or clip.trim != 0 or clip.speed != 1 or clip.keys or clip.filters or clip.motions
            or clip.effect or clip.watermark_removal or clip.cover or clip.chroma or clip.crop or any(clip.crop_edges)
            or clip.audio_effects or clip.audio_tuning or clip.muted
            or any(value != DEFAULTS.get(key) for key, value in clip.base.items())):
        raise ValueError("Clip đã chỉnh sửa. Hãy chọn Mã hóa lại timeline.")
    _, duration, has_audio, _, _, _ = probe(Path(clip.path))
    if clip.duration != duration or has_audio != clip.has_audio:
        raise ValueError("Clip đã cắt hoặc tách tiếng. Hãy chọn Mã hóa lại timeline.")
    return clip.path


def remux_video(executable, video, target, source, export_id, include_audio=False):
    use_extra_source = source and source != video
    args = ["-y", "-i", video]
    if use_extra_source:
        args += ["-i", source]
    maps = ["-map", "0:v:0"] + (["-map", "0:a:0?"] if include_audio else [])
    with ffmpeg_process(executable, [
        *args, *maps, "-c", "copy", *metadata_args(target, 1 if use_extra_source else 0 if source else -1, export_id),
        str(target),
    ]) as process:
        process.wait()


def export_timeline(project, destination, options=None, *, update=None, cancel=None, journal=False):
    job = Journal(update if journal else None, cancel, destination, project.duration)
    if update and not journal:
        job.progress_callback = lambda pct: update(1, pct, "")
    from export_windows import release_windows
    success = False
    token = current.set(job)
    try:
        job.log(f"Bắt đầu xuất {job.format} | {len(project.tracks)} layer | {len(project.clips)} clip")
        output = _export_timeline(project, destination, options, update=update, cancel=cancel)
        success = True
        return output
    except Exception as error:
        job.log(f"WORKER FAILED | {type(error).__name__}: {error}")
        raise
    finally:
        current.reset(token)
        release_windows(job, success)


def _export_timeline(project, destination, options=None, *, update=None, cancel=None):
    def notify(stage, percent, message=""):
        if cancel is not None and cancel.is_set():
            raise CancelledError("Đã hủy xuất video.")
        job = current.get()
        if job:
            job.pct = percent
        if update is not None:
            update(stage, percent, message)

    notify(0, 5, "Đang kiểm tra dự án, layer và media.")
    project.validate()
    options = options or ExportOptions()
    suffix = destination.suffix.lower()
    options.validate(suffix)
    width, height = options.size(project.width, project.height)
    project = replace(project, width=width, height=height, fps=options.fps or project.fps)
    if options.legacy_whip_canvas:
        job = current.get()
        job.legacy_offsets = legacy_whip_offsets(project)
        if job.legacy_offsets:
            job.log("Tương thích 221 · Giữ vị trí khung xoay cũ trước Whip Pan")
    if not project.clips:
        raise ValueError("Thêm media trước khi xuất video.")
    if destination.exists():
        raise FileExistsError("Hãy chọn tên tệp xuất mới.")
    report = destination.with_suffix(destination.suffix + ".checksums.txt")
    if options.checksums and report.exists():
        raise FileExistsError("Báo cáo checksum đã tồn tại. Hãy chọn tên xuất mới.")
    for clip in project.clips:
        if clip.kind != "text" and clip.waveform is None and not Path(clip.path).is_file():
            raise FileNotFoundError(f"Không tìm thấy {Path(clip.path).name}")
    executable = ffmpeg_tool("ffmpeg")
    audio_codec = EXPORT_FORMATS[suffix][2]
    audible = [clip for clip in project.clips if clip.has_audio and not clip.muted and not project.find_track(clip.track).muted and project.find_track(clip.track).visible
               and not (clip.kind == "video" and (options.mute_source or options.source_gain == 0))]
    source = None if options.strip_metadata else next(
        (clip.path for clip in sorted(project.clips, key=lambda clip: clip.start) if clip.kind == "video"), None)
    export_id = str(uuid4()) if options.write_uuid else None
    original = copy_source(project) if options.mode == "copy" else None
    hardware = (available_gpu_encoder(executable, project, suffix, options)
                if options.prefer_gpu and not original else None)
    video_args = encoding_args(suffix, options)
    picture_filters = options.picture_filters(project.width, project.height)
    if not original:
        preflight(executable,project,audible,options,picture_filters)

    # Reserve the output beside the destination so Windows gives it the destination folder's ACL.
    with NamedTemporaryFile(prefix=".rinachi-", suffix=suffix, dir=destination.parent, delete=False) as file:
        result = Path(file.name)
    try:
        with TemporaryDirectory(prefix=".rinachi-", dir=destination.parent, ignore_cleanup_errors=True) as folder:
            directory = Path(folder)
            if original:
                notify(2, 94, "Đang đóng gói video nguyên bản.")
                remux_video(executable, original, result, source, export_id, include_audio=True)
            else:
                audio = direct_audio(executable, project, audible, directory, audio_codec, options, cancel)
                notify(1, 15, "Đang kết xuất các layer")
                encoders = [hardware, video_args] if hardware else [video_args]
                direct_export(executable, project, result, directory, audio, encoders, picture_filters,
                              source, export_id, notify, cancel)
            notify(2, 98, "Đang lưu tệp đầu ra.")
            if options.checksums:
                with result.open("rb") as file:
                    sha256 = file_digest(file, "sha256").hexdigest()
                    file.seek(0)
                    md5 = file_digest(file, "md5").hexdigest()
                staged_report = directory / "checksums.txt"
                staged_report.write_text(f"Tệp: {destination.name}\nUUID: {export_id or '—'}\n"
                                         f"SHA-256: {sha256}\nMD5: {md5}\n", encoding="utf-8")
            notify(2, 99)
            os.rename(result, destination)
            if options.checksums:
                try:
                    os.rename(staged_report, report)
                except OSError:
                    destination.unlink()
                    raise
    finally:
        result.unlink(missing_ok=True)
