"""Write a LayerProject v2 JSON or owner-key RNCX copy. Never overwrite a project."""
from copy import deepcopy
from dataclasses import asdict, replace
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from edit_import import read_project
from effects_engine import evaluate_edge_transition
from project_logo import PRESETS
from timeline_project import MAX_BYTES, VISUAL_KEYS


def _cover(value):
    result = asdict(value)
    result["enabled"] = True
    result["source_spans"] = [[a/1000, b/1000] for a,b in value.source_spans]
    return result


def _exchange_clip(c, project, sizes):
    """Convert SD-only transforms before recording the transition base curves."""
    if not (c.crop or c.motions):
        return c
    from timeline_project import probe
    from timeline_render import crop_rectangles, clip_transform
    if c.crop:
        if c.waveform:
            raise ValueError("Không thể cắt theo tỉ lệ trên lớp sóng âm động.")
        if c.path not in sizes:
            from subprocess import TimeoutExpired
            try:
                sizes[c.path]=probe(Path(c.path))[3:5]
            except TimeoutExpired as exc:
                raise ValueError("Quá thời gian đọc kích thước lớp cần cắt.") from exc
        w,h=sizes[c.path]
        if min(w,h)<=0:
            raise ValueError("Không đọc được kích thước lớp cần cắt.")
        # SD fits the cropped rectangle. LayerItem fits the full frame first,
        # then applies the four fractional insets. Compensate on the scale curve.
        rect,visible=crop_rectangles(c,w,h,project.width,project.height)
        factor=visible.width()/rect.width()/min(project.width/w,project.height/h)
        edges=(rect.left()/w,1-rect.right()/w,rect.top()/h,1-rect.bottom()/h)
        keys=deepcopy(c.keys)
        for point in keys.get("scale",[]):
            point["value"]*=factor
        c=replace(c,crop="",crop_edges=tuple(max(0.,round(n*100,10)) for n in edges),
                  base={**c.base,"scale":c.base_value("scale")*factor},keys=keys)
    if not c.motions:
        return c
    # Preserve editable effects that cannot be represented by five curves in
    # a separate extension. The public layer still has the baked transforms.
    # 224 samples at 30 Hz with a 120-interval cap. Evaluate overlapping
    # animations together and guard their boundaries against extrapolation.
    times=set()
    for m in c.motions:
        steps=max(2,min(120,round(m.duration/1000*30)))
        start=max(0,m.start)
        end=min(c.duration,m.start+m.duration)
        times.update((start,end))
        if start>0:times.add(start-1)
        if end<c.duration:times.add(end+1)
        for i in range(steps+1):
            t=round(m.start+m.duration*i/steps,3)
            if start<=t<=end:times.add(t)
    fields=("x","y","scale","rotation","opacity")
    keys=deepcopy(c.keys)
    curves={k:{pt["time"]:pt for pt in keys.get(k,[])} for k in fields}
    for points in curves.values():
        times.update(t*1000 for t in points if any(m.start<=t*1000<=m.start+m.duration for m in c.motions))
    for t in sorted(times):
        for k,value in zip(fields,clip_transform(c,t),strict=True):
            at=round(t/1000,6)
            curves[k][at]=dict(time=at,value=value,easing="linear")
    for k,points in curves.items():
        keys[k]=[points[t] for t in sorted(points)]
    return replace(c,keys=keys,motions=[])


def _item(c, media):
    row = dict(id=c.id, track_id=c.track, kind=c.kind, path=c.path, start=c.start/1000,
               duration=c.duration/1000, trim_in=c.trim/1000, speed=c.speed, has_audio=c.has_audio,
               keyframes=deepcopy(c.keys), link_group=c.link_group, speaker_gender=c.speaker_gender,
               voiceover_ranges=c.voiceover_ranges, voiceover_source_track_id=c.voiceover_source_track_id,
               subtitle_continues=c.subtitle_continues, editor_subtitle_path=c.editor_subtitle_path,
               audio_tuning=c.audio_tuning)
    row.update({key:c.base_value(key) for key in c.properties if key in VISUAL_KEYS or key=="volume"})
    for key, filters in (("visual_effects", c.filters), ("audio_effects", c.audio_effects)):
        row[key] = [dict(effect_id=name, params=params) for name, params in filters.items()]
    if c.muted and c.has_audio:
        # LayerItem has no per-item mute flag. Silence the entire gain curve
        # and keep the user's editable levels for our own round trip.
        row["sd_muted_gain"] = dict(volume=row["volume"], points=row["keyframes"].pop("volume", []))
        row["volume"] = 0.0
    for key in ("cover","watermark_removal"):
        if getattr(c,key):
            row["subtitle_cover" if key=="cover" else key] = _cover(getattr(c,key))
    if c.waveform:
        row.update(path="rinachi-live-waveform://"+c.id,
                   visualizer=dict(live=True, preset_id=c.waveform.preset, style=c.waveform.style,
                                   audio_item_id=c.waveform.audio_id))
    elif c.kind!="text":
        row["path"] = str(Path(c.path).resolve())
        # A transition can extend past EOF. Intrinsic media duration must
        # not be inflated by timeline padding, trim or playback speed.
        size = media[c.path][1] if c.path in media else c.trim+round(c.duration*c.speed)
        row["source_duration"] = size/1000
    if c.kind in ("video","image"):
        left,right,top,bottom = c.crop_edges
        if max(left+right,top+bottom)>95:
            raise ValueError("Định dạng .rnc cần giữ lại ít nhất 5% chiều rộng và chiều cao.")
        row.update(crop_left=left/100, crop_right=right/100, crop_top=top/100, crop_bottom=bottom/100)
        if c.chroma:
            row.update(chroma_enabled=True, chroma_color=c.chroma["color"],
                       chroma_similarity=c.chroma["threshold"], chroma_blend=c.chroma["softness"])
    if c.kind=="text":
        effects = dict(c.text_effects)
        points = effects.pop("imported_points",False) or c.logo or c.watermark
        factor = 1 if points else .75
        if not points:
            # LayerProject ignores unknown fields. Preserve SD's pixel sizing
            # and unstyled text when opening our own copy again.
            row["sd_pixel_text"]=True
        row["sd_no_style"]=not bool(c.style)
        for point in row["keyframes"].get("font_size",[]):
            point["value"] *= factor
        for key in ("text_stroke","outline_width","glow_blur","glow_intensity"):
            if key in c.base:
                effects[key] = c.base[key]
        row.update(text=c.text, color=c.color, font_family=c.font_family, text_alignment=c.text_align,
                   font_weight=round(c.base_value("font_weight")), font_size=c.base_value("font_size")*factor,
                   text_wrap=c.text_wrap, text_style=c.style or "plain", text_effects=effects)
        if c.logo:
            preset = ("nova","bloom","prism","aura","maison","frame","image")[PRESETS.index(c.logo["preset"])]
            row.update(scale=1.,path=c.logo.get("path",""),watermark=dict(role="project_logo",preset=preset,
                       tagline=c.logo.get("subtitle",""),accent=c.logo.get("color"),size_percent=c.base_value("scale")*100))
        elif c.watermark:
            m=c.watermark
            row["watermark"]=dict(motion=m.motion, period=m.interval, background_enabled=m.background,
                                  background=m.background_color, background_opacity=m.background_opacity,
                                  italic=m.italic, visible=m.visible)
    return row


def _transitions(project, rows):
    clips = {c.id:c for c in project.clips}
    grids = {}
    reserved = {(ident,side):e.duration/2000 for e in project.transitions
                for ident,side in ((e.outgoing,"out"),(e.incoming,"in"))}
    for edge in project.transitions:
        if not edge.paired:
            raise ValueError("Chỉ xuất được chuyển cảnh có hai cạnh chồng theo định dạng .rnc.")
        a,b = clips[edge.outgoing], clips[edge.incoming]
        half = edge.duration/2000
        for c,side in ((a,"out"), (b,"in")):
            data = dict(edge=side, effect_id=edge.effect, params=edge.params, duration=half,
                        pair_duration=half*2, base_keyframes={k:c.keys.get(k,[]) for k in VISUAL_KEYS})
            if side=="in":
                extension = edge.overlap_extension if edge.overlap_extension is not None else a.end+edge.gap-b.start
                data.update(from_item_id=a.id, overlap_extension=extension/1000,
                            timeline_before=dict(start=(a.end+edge.gap)/1000,duration=(b.end-a.end-edge.gap)/1000))
            else:
                data["to_item_id"] = b.id
            rows[c.id]["transition_"+side] = data
            opposite = "out" if side=="in" else "in"
            available = c.duration/1000 - reserved.get((c.id,opposite),0)
            span = min(max(.05,half),max(.05,available))
            count = max(2,min(12,round(span*12)))
            grid = grids.setdefault(c.id,[])
            for index in range(count+1):
                t = index/count
                seconds = span*t if side=="in" else c.duration/1000-span*(1-t)
                grid.append((max(0.,seconds),evaluate_edge_transition(edge.effect,t,side,edge.params)))
    # Sample both edges from the original curves before baking any deltas.
    for ident,grid in grids.items():
        c = clips[ident]
        for name in VISUAL_KEYS:
            neutral = 1 if name in ("opacity","scale","reveal") else 0
            if all(abs(fx.get(name,neutral)-neutral)<=1e-5 for _,fx in grid):
                continue
            points = deepcopy(c.keys.get(name,[]))
            for t,fx in grid:
                original = c.value(name,t*1000)
                delta = fx.get(name,neutral)
                value = fx.get(name,original) if name=="reveal" else original*delta if neutral else original+delta
                # LayerItem.set_keyframe replaces the first nearby point,
                # keeping easing and the unmodified base snapshot.
                t = min(c.duration/1000,t)
                nearby = next((p for p in points if abs(p["time"]-t)<=1/60),None)
                if nearby is None:
                    nearby = dict(easing="linear")
                    points.append(nearby)
                nearby.update(time=round(t,6),value=value)
                points.sort(key=lambda p:p["time"])
            rows[ident]["keyframes"][name] = points


def exchange_data(project):
    project.validate()
    originals={c.id:c for c in project.clips}
    native={edge.incoming:edge for edge in project.transitions if not edge.paired}
    if native:
        project=deepcopy(project)
        for i,edge in enumerate(project.transitions):
            if edge.paired:continue
            b=next(c for c in project.clips if c.id==edge.incoming)
            if edge.centered:
                shift=edge.duration//2
                b.start-=shift
                b.duration+=shift
                project.transitions[i]=replace(edge,paired=True,overlap_extension=shift+edge.gap)
            else:
                # SD legacy overlaps occupy the entire duration. LayerProject
                # expresses the overlap as half of a two-edge pair.
                project.transitions[i]=replace(edge,duration=edge.duration*2,paired=True,
                                               centered=True,overlap_extension=0)
        project.validate()
    if any(c.crop or c.motions for c in project.clips):
        sizes={}
        project=replace(project,clips=[_exchange_clip(c,project,sizes) for c in project.clips])
        project.validate()
    rows = {c.id:_item(c,project.media) for c in project.clips}
    _transitions(project,rows)
    for ident,edge in native.items():
        rows[ident]["transition_in"]["sd_native_edge"]="centered" if edge.centered else "full"
    for ident,original in originals.items():
        if original.motions and (original.watermark or any(m.effect=="blur_in" for m in original.motions)):
            row=rows[ident]
            row["object_effects"]=[dict(effect_id=m.effect,start=m.start/1000,duration=m.duration/1000,
                                        reverse=m.reverse,params=m.params) for m in original.motions]
            row["sd_motion_keys"]={k:v for k,v in original.keys.items() if k in ("x","y","scale","opacity","rotation")}
            if original.crop:
                base=_exchange_clip(replace(original,motions=[]),project,sizes)
                row["sd_motion_keys"]["scale"]=base.keys.get("scale",[])
    tracks = [dict(id=t.id,name=t.name,visible=t.visible,muted=t.muted,locked=t.locked,audio_gain=t.gain)
              for t in reversed(project.tracks)]
    # An unlocked project logo starting at zero is extended to the end by
    # the receiving editor. Only lock its own dedicated track in the copy.
    content_end=max((c.end for c in project.clips if not c.logo),default=0)
    for c in project.clips:
        if c.logo and not c.start and c.end<content_end and not project.find_track(c.track).locked:
            if any(other.track==c.track and other is not c for other in project.clips):
                raise ValueError("Tách logo ngắn sang lớp riêng trước khi xuất .rnc.")
            next(t for t in tracks if t["id"]==c.track)["locked"]=True
    media = {}
    for path,(kind,duration) in project.media.items():
        name=str(Path(path).resolve())
        media[name] = dict(path=name,kind=kind,duration=duration/1000,has_audio=kind=="audio")
    for row in rows.values():
        if "source_duration" in row:
            asset=media.setdefault(row["path"],dict(path=row["path"],kind=row["kind"],duration=0,has_audio=False))
            asset["duration"]=max(asset["duration"],row["source_duration"])
            asset["has_audio"] |= row["has_audio"]
    overlays = {k:_cover(getattr(project,k)) for k in ("subtitle_cover","watermark_removal") if getattr(project,k)}
    return dict(version=2, title=project.name, width=project.width, height=project.height, fps=project.fps,
                sd_exclusive_text_end=not project.imported_layers or project.exclusive_text_end,
                **({"sd_scroll":deepcopy(project.comic_scroll_state)} if project.comic_scroll_state else {}),
                auto_canvas=project.auto_canvas, tracks=tracks, items=list(rows.values()), media=list(media.values()),
                brightness=project.brightness, contrast=project.contrast, saturation=project.saturation,
                subtitles_visible=project.subtitles_visible, video_overlays=overlays)


def has_scaled_mask(project):
    paired={edge.incoming for edge in project.transitions if edge.paired}
    return any(c.kind in ("video","image")
               and (c.crop or c.base_value("scale")!=1 or c.keys.get("scale"))
               and (c.id in paired or c.motions or c.keys.get("opacity") or c.keys.get("reveal"))
               for c in project.clips)


def new_owner_key(path):
    """Generate a separate, portable owner key. Never replace an existing key."""
    key=os.urandom(32)
    with Path(path).open("xb") as stream:
        stream.write(key)
    return key


def write_copy(project, path, *, key=None):
    dest=Path(path)
    if dest.suffix.lower()!=".rnc":
        raise ValueError("Chọn tệp có đuôi .rnc.")
    if dest.exists():
        raise FileExistsError("Hãy chọn tên mới để giữ nguyên dự án cũ.")
    data=exchange_data(project)
    payload=json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(",",":")).encode()
    if len(payload)>MAX_BYTES:
        raise ValueError("Bản sao .rnc vượt giới hạn dung lượng.")
    if key is not None:
        from rnv import encode
        payload=encode(payload,key=key)
        if len(payload)>MAX_BYTES:
            raise ValueError("Bản sao RNCX vượt giới hạn dung lượng.")
    with NamedTemporaryFile(dir=dest.parent,suffix=".rnc",delete=False) as f:
        temp=Path(f.name)
    try:
        temp.write_bytes(payload)
        loaded,warnings=read_project(temp,key_loader=lambda:key)
        if warnings:
            raise ValueError("Không thể chuyển nguyên vẹn " + ", ".join(warnings))
        def spans(p):
            return [(c.id,c.track,c.start,c.duration,c.trim) for c in p.clips]
        expected=deepcopy(project.tracks)
        locked=[]
        for track,row in zip(expected,reversed(data["tracks"]),strict=True):
            if not track.locked and row["locked"]:
                track.locked=True
                locked.append(track.name)
        if spans(project)!=spans(loaded) or expected!=loaded.tracks:
            raise ValueError("Bản sao làm thay đổi mốc hoặc thứ tự lớp.")
        if os.name=="nt":
            temp.rename(dest)
        else:
            os.link(temp,dest)
    finally:
        temp.unlink(missing_ok=True)
    return locked
