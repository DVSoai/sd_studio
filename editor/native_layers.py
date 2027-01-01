"""Single-pass FFmpeg compositor for supported SDR video stacks."""
import math
from PySide6.QtGui import QImageReader
from pathlib import Path
from animation_curves import expression, points_for
from timeline_project import probe


def _active(points, duration):
    # Use only for non-negative, linear/hold curves. Include the last endpoint.
    values=points_for(points)
    if not values:
        return "1"
    segments=[]
    start=0.
    prev=values[0]["value"]
    for point in values+[dict(time=duration,value=values[-1]["value"])]:
        stop=min(duration,point["time"])
        if stop>start and max(prev,point["value"])>0.0001:
            if segments and segments[-1][1]==start:
                segments[-1]=(segments[-1][0],stop)
            else:
                segments.append((start,stop))
        start,prev=stop,point["value"]
    return "+".join(f"between(t,{a:.8f},{b:.8f})" for a,b in segments) or "0"


def _shift_fade(points,start):
    # Fade filters see timeline timestamps after setpts, not clip-relative time.
    if len(points)!=2:return None
    a,b=points
    if a.get("easing","linear")!="linear" or "range" in a:return None
    direction={(0,1):"in",(1,0):"out"}.get((a["value"],b["value"]))
    if not direction:return None
    return f"fade=t={direction}:alpha=1:st={start+a['time']:.8f}:d={b['time']-a['time']:.8f}"


def build(project, filters, input_offset=0, *, caption_filter=None):
    width,height,fps=project.width,project.height,project.fps
    if project.transitions or project.color_settings!=(0.,1.,1.):
        return None
    layers=[c for track in project.tracks if track.visible for c in project.clips
            if c.track==track.id and c.kind!="audio" and project.show_clip(c)]
    if not layers or len(layers)>64 or sum(c.kind=="video" for c in layers)>16:return None
    count=(project.duration*fps+999)//1000
    sources={}
    args=[]
    graph=[f"color=c=black:s={width}x{height}:r={fps},format=rgb24[base0]"]
    for i,c in enumerate(layers):
        if (c.kind not in ("video","image") or c.filters or c.motions or c.cover or c.watermark_removal or c.chroma or c.crop
            or any(c.crop_edges) or c.speed!=1 or c.waveform or c.watermark or c.logo
            or any(k not in ("opacity","swirl","reveal") and v for k,v in c.keys.items())
            or any(len(v)>24 or any(p.get("easing","linear") not in ("linear","hold") for p in v)
                   for v in c.keys.values())):
            return None
        still = c.kind == "image"
        if still:
            if c.keys or Path(c.path).suffix.lower() not in (".png",".jpg",".jpeg"):
                return None
            reader = QImageReader(c.path)
            size = reader.size()
            if not size.isValid() or size.isEmpty() or reader.transformation().value:
                return None
            w,h = size.width(),size.height()
        else:
            if c.path not in sources:sources[c.path]=probe(Path(c.path))
            _,_,_,w,h,_=sources[c.path]
        scale=min(width/w,height/h)*c.base_value("scale")
        w,h=round(w*scale),round(h*scale)
        if (not still and (c.start*fps)%1000) or min(w,h)<2 or w*h>width*height*4:return None
        start,end=c.start/1000,c.end/1000
        if still:
            # Overlay repeats this single decoded frame only inside its active range.
            args.extend(["-threads","1","-i",str(Path(c.path).resolve())])
        else:
            args.extend(["-hwaccel","none","-threads","2","-ss",str(c.trim/1000),"-t",str(c.duration/1000),
                     "-i",str(Path(c.path).resolve())])
        def curve(key,t):
            return expression(c.keys.get(key,[]),c.base_value(key),t)
        opacity=points_for(c.keys.get("opacity",[]))
        fade=_shift_fade(opacity,start)
        dynamic=bool(c.keys.get("reveal") or c.base_value("reveal")!=1 or (opacity and not fade))
        rate = "" if still else f"fps={fps},"
        # Match the 221 page canvas. Rounding a portrait to an odd width
        # moves its fine text by half a pixel on the 4:2:0 output grid.
        if still and c.base_value("scale") == 1 and not c.base_value("rotation") and not c.base_value("swirl"):
            sizing = (f"scale={width}:{height}:force_original_aspect_ratio=decrease:force_divisible_by=2,"
                      f"format=rgba,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=black@0,setsar=1")
        else:
            sizing = f"scale={w}:{h},setsar=1,format=rgba"
        chain=f"[{input_offset+i}:V:0]setpts=PTS-STARTPTS,{rate}{sizing}"
        if dynamic:
            reveal=curve("reveal","T")
            alpha=curve("opacity","T") if not fade else "1"
            graph.append(f"nullsrc=s={w}x2:r={fps},format=gray,geq=lum='255*({alpha})*lt(X,W*({reveal}))',scale={w}:{h}:flags=neighbor[mask{i}]")
            graph.append(chain+f"[rgb{i}]")
            chain=f"[rgb{i}][mask{i}]alphamerge=shortest=1"
        elif not fade and c.base_value("opacity")!=1:
            chain+=f",colorchannelmixer=aa={c.base_value('opacity')}"
        swirl=c.keys.get("swirl",[])
        rotation=c.base_value("rotation")
        if swirl or rotation or c.base_value("swirl"):
            side=2*math.ceil(math.hypot(w,h)/2)
            enabled="1" if rotation else _active(swirl,c.duration/1000)
            chain+=f",pad={side}:{side}:(ow-iw)/2:(oh-ih)/2:color=black@0"
            chain+=f",rotate=angle='({rotation}+90*({curve('swirl','t')}))*PI/180':c=black@0:enable='{enabled}'"
        if not still:chain+=f",setpts=PTS-STARTPTS+{start:.8f}/TB"
        if fade:chain+=","+fade
        graph.append(chain+f"[layer{i}]")
        x,y=c.base_value("x")*width,c.base_value("y")*height
        graph.append(f"[base{i}][layer{i}]overlay=x={x}-w/2:y={y}-h/2:format=rgb:"
                     f"enable='gte(t,{start})*lt(t,{end})':eof_action=repeat[base{i+1}]")
        if i == 0 and caption_filter:
            graph[-1]=graph[-1].removesuffix("[base1]")+","+caption_filter+"[base1]"
    graph.append(f"[base{len(layers)}]"+",".join([*filters,"format=yuv420p"])+"[finalv]")
    if len(str(args))>24500:return None
    return args,graph,count


def imported_crossfades(project, filters, offset, directory):
    # Paired crossfades keep the lower clip opaque and fade the upper clip in.
    # Let FFmpeg handle source EOF and the exact stored padding on the frame grid.
    if not project.imported_layers or not project.transitions or project.color_settings != (0.,1.,1.):
        return None
    from project_logo import orbit_image
    from PySide6.QtCore import Qt
    w,h,fps = project.width,project.height,project.fps
    ordered = sorted(project.clips,key=lambda c:c.start)
    layers = [c for t in project.tracks if t.visible
              for c in ordered
              if c.track == t.id and c.kind != 'audio' and project.show_clip(c)]
    if not layers or len(layers)>16:
        return None
    order = {c.id:i for i,c in enumerate(layers)}
    for edge in project.transitions:
        if (not edge.paired or edge.effect != 'crossfade' or edge.overlap_extension is None
                or edge.params.get('curve',1)!=1 or edge.params.get('fade',1)!=1 or edge.params.get('zoom',0)
                or edge.outgoing not in order or edge.incoming not in order or order[edge.outgoing]>=order[edge.incoming]):
            return None
    args = []
    graph = [f'color=c=black:s={w}x{h}:r={fps},format=rgba[base0]']
    for i,c in enumerate(layers):
        if (c.filters or c.motions or c.cover or c.watermark_removal or c.chroma or c.crop
                or any(c.crop_edges) or c.waveform or c.watermark or any(c.keys.values())
                or c.base_value('opacity')!=1 or c.base_value('rotation') or c.base_value('swirl')
                or c.base_value('reveal')!=1):
            return None
        start,end = c.start/1000,c.end/1000
        edge = project.transition_into(c)
        if c.kind=='video':
            # LayerExportWorker scales the padded canvas down to even pixels.
            # The opacity input must have those exact dimensions as well.
            scale=c.base_value("scale")
            fw,fh=(max(2,2*math.trunc(side*scale/2)) for side in (w,h))
            if fw*fh>4*w*h:return None
            args.extend(['-ss',str(c.trim/1000),'-t',str(c.duration*c.speed/1000),'-threads','2','-i',c.path])
            chain=f'[{offset+i}:v]setpts=(PTS-STARTPTS)/{c.speed:.6f},fps={fps}'
            if edge and edge.overlap_extension:
                chain+=f',tpad=stop_mode=clone:stop_duration={edge.overlap_extension/1000:.6f}'
            chain+=f',scale={w}:{h}:force_original_aspect_ratio=decrease,format=rgba,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=black@0,setsar=1'
            if (fw,fh)!=(w,h):
                chain+=f",scale={fw}:{fh},setsar=1"
            if edge:
                # Fade duration may span a fractional number of frames. Evaluate
                # opacity in seconds rather than rounding to FFmpeg fade frames.
                duration = edge.duration / 2000
                _,_,_,sw,sh,_ = probe(Path(c.path))
                if sw*h != sh*w:
                    # Fade the actual alpha of the resized, padded layer. A
                    # solid mask would black out the layers under the bars.
                    graph.append(chain+f',split=2[raw{i}][pad{i}]')
                    graph.append(f"[pad{i}]alphaextract,geq=lum='lum(X,Y)*clip(T/{duration:.6f},0,1)':"
                                 f"interpolation=nearest:enable='lte(t,{duration:.6f})'[alpha{i}]")
                else:
                    graph.append(chain+f'[raw{i}]')
                    graph.append(f"color=c=white:s=16x16:r={fps}:d={c.duration/1000:.6f},format=gray,"
                                 f"geq=lum='255*clip(T/{duration:.6f},0,1)':enable='lte(t,{duration:.6f})',"
                                 f"scale={fw}:{fh}:flags=fast_bilinear[alpha{i}]")
                chain=f'[raw{i}][alpha{i}]alphamerge=shortest=1'
        elif c.kind=='text' and c.logo and c.logo['preset']=='Orbit' and not edge:
            image=orbit_image(c.text,c.font_family,c.logo['subtitle'],c.logo['color'])
            width=max(1,round(w*c.base_value('scale')))
            height=max(1,round(image.height()*width/image.width()))
            if width*height>4*w*h:
                return None
            path=directory/f'logo-{i}.png'
            if not image.scaled(width,height,Qt.IgnoreAspectRatio,Qt.SmoothTransformation).save(str(path)):
                return None
            args.extend(['-loop','1','-framerate','1','-t',str(c.duration/1000+1),'-i',str(path)])
            chain=f'[{offset+i}:v]fps={fps},format=rgba'
        else:
            return None
        graph.append(chain+f',setpts=PTS-STARTPTS+{start:.6f}/TB[layer{i}]')
        x,y=c.base_value('x')*w,c.base_value('y')*h
        graph.append(f"[base{i}][layer{i}]overlay=x={x}-w/2:y={y}-h/2:enable='between(t,{start},{end})':"
                     f"eof_action=pass:repeatlast=0:format=auto[base{i+1}]")
    graph.append(f'[base{len(layers)}]'+','.join([*filters,'format=yuv420p'])+'[finalv]')
    if len(str(args)) > 24500:
        return None
    return args,graph,(project.duration*fps+999)//1000
