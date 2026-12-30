"""Read a version 1/2 LayerProject into a separate SD project."""
from pathlib import Path
from timeline_project import Clip, Track, TimelineProject, Motion, TEXT_STYLES, MAX_BYTES, new_id
from rnv import decode
from timeline_project import Transition, TRANSITION_NAMES
from video_overlays import SubtitleCover, Watermark
from project_logo import PRESETS
from waveform_presets import Waveform, COLOR_FIELDS, STYLE_LIMITS
import zlib


def ms(seconds):
    return round(float(seconds)*1000)


def local_path(value, folder):
    path = Path(value)
    if not value or path.anchor.startswith("\\\\") or (path.drive and not path.is_absolute()):
        raise ValueError("Dự án cần đường dẫn phương tiện cục bộ.")
    if not path.is_absolute():
        path = (folder / path).resolve()
    if not path.is_file():
        raise ValueError("Thiếu phương tiện trong dự án · " + str(path))
    return str(path)


def cover(raw):
    if not raw or not raw.get("enabled"):
        return None
    x,y,w,h = raw.get("region", SubtitleCover().region)
    spans = sorted((ms(a),ms(b)) for a,b in raw.get("source_spans",[]) if ms(a)<ms(b))
    return SubtitleCover((x,y,min(w,1-x),min(h,1-y)),raw.get("mode","blur"),
                         raw.get("strength",.7),raw.get("rounding",0),min(.35,raw.get("feather",0)),
                         raw.get("color","#16121d"),raw.get("track_id") or "",tuple(spans))


def overlay(c,mark,folder,warnings,image_path):
    if not mark:
        return
    if mark.get("role") == "project_logo":
        preset = mark.get("preset","nova")
        names = dict(zip(("nova","bloom","prism","aura","maison","frame","image"),PRESETS))
        if preset not in names:
            warnings.add("logo.preset")
        c.logo = dict(preset=names.get(preset,PRESETS[0]),subtitle=mark.get("tagline",""),
                      color=mark.get("accent") or "#A48CFF",
                      path=local_path(image_path,folder) if preset=="image" else "")
        c.text = c.text.strip() or "Logo"
        c.base["scale"] = max(.05,min(1,mark.get("size_percent",20)/100*c.base.get("scale",1)))
    else:
        c.watermark = Watermark(mark.get("motion","fixed"),mark.get("period",2),
                                mark.get("background_enabled",False),mark.get("background","#12121c"),
                                mark.get("background_opacity",.35),italic=mark.get("italic",False),
                                visible=mark.get("visible",True))


def import_edges(project,rows,warnings):
    clips = {c.id:c for c in project.clips}
    linked = set()
    for c in project.clips:
        edge = rows[c.id].get("transition_in")
        if not edge:
            continue
        left = clips.get(edge.get("from_item_id"))
        other = rows[left.id].get("transition_out") if left else None
        if not other or other.get("to_item_id")!=c.id or other.get("effect_id")!=edge["effect_id"]:
            raise ValueError("Thiếu cạnh liên kết chuyển cảnh.")
        linked.add(left.id)
        before = edge.get("timeline_before") or {}
        gap = ms(before["start"])-left.end if "start" in before else 0
        end = c.end
        duration = ms(edge["pair_duration"]) if "pair_duration" in edge else ms(edge["duration"]+other["duration"])
        paired = True
        c.start = left.end - (duration // 2 if paired else 0)
        c.duration = end - c.start
        project.transitions.append(Transition(left.id,c.id,edge["effect_id"],duration,
                                              edge.get("params") or {},True,max(0,gap),paired,
                                              ms(edge.get("overlap_extension") or 0)))
    # 221 restores a single base snapshot per clip, preferring the incoming
    # transition. Restoring both would overwrite animation on shared clips.
    for item in project.clips:
        row = rows[item.id]
        parts = [part for part in (row.get("transition_in"), row.get("transition_out")) if part]
        if not parts:
            continue
        for part in parts:
            base = part.get("base_keyframes")
            if not isinstance(base, dict):
                legacy = part.get("keyframes_before")
                base = legacy.get(item.id) if isinstance(legacy, dict) else None
            if isinstance(base, dict):
                break
        else:
            warnings.add("transition.base_keyframes")
            continue
        for key in ("opacity","x","y","scale","rotation","swirl","reveal"):
            item.keys.pop(key,None)
            if base.get(key):
                item.keys[key] = base[key]
    if any(row.get("transition_out") and key not in linked for key,row in rows.items()):
        raise ValueError("Thiếu clip sau chuyển cảnh.")


def legacy_layers(data):
    """Convert the pre-layer project layout before applying the usual v2 checks."""
    if not any(name in data for name in ("clips","texts","overlays","audios")):
        raise ValueError("Dự án phiên bản 1 thiếu danh sách clip.")
    tracks = [dict(id=new_id(),name=f"Layer {i}") for i in range(1,5)]
    items, edges, media, warnings = [], [], [], set()
    cursor = 0
    for clip in data.get("clips",[]):
        kind = clip.get("kind") or "video"
        source = float(clip.get("source_duration") or clip.get("trim_out") or 5)
        start = float(clip.get("trim_in") or 0)
        end = float(clip.get("trim_out") or source)
        speed = max(.1,float(clip.get("speed") or 1))
        duration = max(100,ms((end-start)/speed if kind=="video" else end))
        ident = str(clip.get("id") or new_id())
        fx = clip.get("transition") or "none"
        if items and fx!="none":
            prev = items[-1]
            overlap = min(ms(clip.get("transition_duration") or 0),
                          ms(prev["duration"])-100,duration-100)
            if overlap>0:
                if fx not in TRANSITION_NAMES:
                    warnings.add("transition: "+str(fx))
                    fx="crossfade"
                cursor -= overlap
                edges.append(Transition(prev["id"],ident,fx,overlap))
        items.append(dict(id=ident,track_id=tracks[2]["id"],kind=kind,path=clip["path"],
                          start=cursor/1000,duration=duration/1000,trim_in=start,speed=speed,
                          volume=clip.get("volume",1),has_audio=clip.get("has_audio",kind=="video")))
        media.append(dict(path=clip["path"],kind=kind,duration=source))
        cursor += duration
    for group,layer,seconds in (("overlays",1,5),("texts",0,4),("audios",3,1)):
        for row in data.get(group,[]):
            item=dict(id=str(row.get("id") or new_id()),track_id=tracks[layer]["id"],
                      start=row.get("start") or 0,duration=row.get("duration") or seconds)
            if group=="texts":
                item.update(kind="text",text=row["text"],font_size=int(row.get("size") or 64),
                            color=row.get("color") or "#ffffff",x=row.get("x",.5),y=row.get("y",.75))
            elif group=="overlays":
                item.update(kind=row.get("kind") or "image",path=row["path"],opacity=row.get("opacity",1),
                            scale=row.get("scale") or .3,x=row.get("x",.5),y=row.get("y",.5))
            else:
                item.update(kind="audio",path=row["path"],trim_in=row.get("trim_in") or 0,
                            volume=row.get("volume",.65),has_audio=True)
            items.append(item)
    return dict(data,tracks=tracks,items=items,media=media),edges,warnings


def read_project(path, *, key_file=None, key_loader=None):
    if path.stat().st_size > MAX_BYTES:
        raise ValueError("Tệp dự án vượt quá giới hạn.")
    try:
        data = decode(path.read_bytes(),key_file=key_file,key_loader=key_loader)
        if data.get("kind") == "rinachi-fast-edit":
            raise ValueError("Hãy mở dự án này tại Fast Edit.")
        legacy_edges,legacy_warnings = [],set()
        if data.get("version")==1 and "items" not in data:
            data,legacy_edges,legacy_warnings = legacy_layers(data)
        if data.get("version") not in (1,2) or not isinstance(data.get("items"),list):
            raise ValueError("Không hỗ trợ phiên bản dự án này.")
        project = TimelineProject(data.get("title") or path.stem,imported_layers=True,width=data.get("width",1920),
                                  auto_canvas=data.get("auto_canvas") is True,
                                  height=data.get("height",1080),fps=data.get("fps",30))
        for name in ("brightness","contrast","saturation"):
            if name in data:
                setattr(project,name,data[name])
        for row in reversed(data["tracks"]):
            project.tracks.append(Track(row["id"],row["name"],row.get("visible",True),
                                        row.get("muted",False),row.get("locked",False),row.get("audio_gain",1)))
        warnings = {name for name in ("video_transform","voiceover_cast") if data.get(name)}
        project.transitions.extend(legacy_edges)
        warnings.update(legacy_warnings)
        overlays = data.get("video_overlays") or {}
        project.subtitles_visible = data.get("subtitles_visible", True) is not False
        project.subtitle_cover = cover(overlays.get("subtitle_cover"))
        project.watermark_removal = cover(overlays.get("watermark_removal"))
        rows = {}
        for row in data["items"]:
            kind = row["kind"]
            if not isinstance(row.get("id",""),str) or not isinstance(row.get("track_id"),str):
                raise ValueError("Mã đối tượng không hợp lệ.")
            visual = row.get("visualizer") or {}
            live = visual.get("live") or str(row.get("path","")).startswith("rinachi-live-waveform://")
            if visual and not live:
                warnings.add("visualizer.static")
            source = "" if kind=="text" or live else local_path(row["path"],path.parent)
            c = Clip(row.get("id") or new_id(),row["track_id"],source,kind,ms(row["duration"]),
                     ms(row["start"]),ms(row.get("trim_in",0)),row.get("has_audio",kind=="audio"))
            c.base = {k:row[k] for k in c.properties if k in row}
            if live:
                style = {}
                for k,v in (visual.get("style") or {}).items():
                    if k in COLOR_FIELDS:
                        style[k] = "#" + v.removeprefix("#")
                    elif k in STYLE_LIMITS or k=="background_enabled":
                        style[k] = v
                    else:
                        warnings.add("visualizer.style")
                c.waveform = Waveform(visual["preset_id"],visual.get("audio_item_id",""),style)
                c.waveform.validate()
                c.base.setdefault("scale",visual.get("width_scale",1.35))
                c.base.setdefault("y",.8)
            c.editor_subtitle_path = row.get("editor_subtitle_path") or ""
            c.subtitle_continues = row.get("subtitle_continues",False)
            c.keys = {k:v for k,v in row.get("keyframes",{}).items() if k in c.properties and v}
            if set(row.get("keyframes",{}))-set(c.properties):
                warnings.add("keyframes")
            c.speed = row.get("speed",1)
            c.link_group = row.get("link_group") or ""
            c.speaker_gender = row.get("speaker_gender") or ""
            c.voiceover_source_track_id = row.get("voiceover_source_track_id") or ""
            c.voiceover_ranges = row.get("voiceover_ranges") or []
            if kind=="text":
                c.text = row["text"]
                c.text_wrap = row.get("text_wrap",True)
                c.font_family = row.get("font_family") or "Segoe UI"
                c.color = row.get("color","#ffffff")
                c.text_align = row.get("text_alignment","center")
                style = row.get("text_style","plain")
                if style in TEXT_STYLES:
                    c.style = style
                elif style not in ("plain",""):
                    warnings.add("text_style")
                effects = row.get("text_effects") or {}
                c.text_effects = {k:v for k,v in effects.items() if k in {
                    "outline","glow_color","shadow","background_padding","background_radius","outline_enabled",
                    "line_spacing","outline_width","glow_blur","glow_intensity","shadow_blur","text_stroke"}}
                if "line_spacing" in row:
                    c.text_effects["line_spacing"] = max(.5,min(3.,float(row["line_spacing"])))
                if effects.keys()-c.text_effects.keys():
                    warnings.add("text_effects")
                overlay(c,row.get("watermark"),path.parent,warnings,row.get("path",""))
                if not c.logo and not c.watermark:
                    # LayerItem defaults are points in the 1280-wide design space.
                    c.base.setdefault("font_weight",700)
                    c.base.setdefault("font_size",64)
                    c.text_effects["imported_points"] = True
            if kind=="video":
                c.cover = cover(overlays.get("subtitle_cover",row.get("subtitle_cover")))
                c.watermark_removal = cover(overlays.get("watermark_removal",row.get("watermark_removal")))
            if kind in ("video","image"):
                c.crop_edges = tuple(row.get("crop_"+k,0) for k in ("left","top","right","bottom"))
                if row.get("chroma_enabled"):
                    c.chroma = dict(color=row["chroma_color"],threshold=row["chroma_similarity"],
                                    softness=row["chroma_blend"])
            for field in ("visual_effects","audio_effects"):
                effects = row.get(field) or []
                setattr(c,field,{fx["effect_id"]:fx.get("params",{}) for fx in effects})
            # Rinachi 221 bakes object effects into five property curves. Replaying
            # the same metadata on top would square scale and opacity.
            baked = all(c.keys.get(k) for k in ("opacity","scale","rotation","x","y"))
            for fx in (() if baked else row.get("object_effects") or []):
                c.motions.append(Motion(fx["effect_id"],ms(fx.get("start",0)),ms(fx["duration"]),
                                        fx.get("params",{}),fx.get("reverse",False)))
            if c.has_audio:
                c.audio_tuning = {k:v for k,v in (row.get("audio_tuning") or {}).items()
                                  if k in ("pitch","bass_db","treble_db","fade_in","fade_out")}
            if row.get("logo"):
                warnings.add("logo")
            rows[c.id] = row
            project.clips.append(c)
        # The project logo spans all content, including clips appended
        # after it was created. A locked logo retains its saved range.
        content_end = max((c.end for c in project.clips if not c.logo), default=0)
        for c in project.clips:
            if c.logo and c.start == 0 and c.end < content_end and not project.find_track(c.track).locked:
                c.duration = content_end
        audio_ids = {clip.id for clip in project.clips if clip.has_audio}
        for clip in project.clips:
            if clip.waveform and clip.waveform.audio_id not in audio_ids:
                warnings.add("visualizer.audio_item_id")
        import_edges(project,rows,warnings)
        for clip in project.clips:
            row = rows[clip.id]
            attack,release = (min(clip.duration//2,max(0,ms(row.get(k,0)))) for k in ("fade_in","fade_out"))
            if not (attack or release):
                continue
            if clip.has_audio:
                for key,value in (("fade_in",attack),("fade_out",release)):
                    if value:
                        clip.audio_tuning[key] = min(30,value/1000)
                        if value>30000:
                            warnings.add(key)
            if clip.kind!="audio":
                if clip.keys.get("opacity"):
                    warnings.add("fade.opacity")
                    continue
                alpha = clip.base_value("opacity")
                points = {0:alpha,clip.duration:alpha}
                if attack:
                    points.update({0:0,attack:alpha})
                if release:
                    points.update({clip.duration-release:alpha,clip.duration:0})
                clip.keys["opacity"] = [dict(time=t/1000,value=a,easing="linear") for t,a in sorted(points.items())]
        for row in data.get("media",[]):
            if str(row.get("path","")).startswith("rinachi-live-waveform://"):
                continue
            file = local_path(row["path"],path.parent)
            project.media[file] = [row["kind"],max(1,ms(row.get("duration",1)))]
        project.validate()
        return project, sorted(warnings)
    except (zlib.error, KeyError, TypeError, AttributeError, OverflowError, RecursionError, IndexError) as error:
        raise ValueError("Không đọc được cấu trúc lớp của dự án Rinachi.") from error
