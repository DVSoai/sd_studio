"""Fast Edit canvas and timeline. Coordinates are normalized to the output canvas."""
from pathlib import Path
from math import sin
from bisect import bisect_right
import subprocess,json,wave
from PySide6.QtCore import Qt,QRectF,QPointF,QObject,Signal,QRunnable,QThreadPool,QTimer
from PySide6.QtGui import QColor,QPainter,QPen,QImage,QTransform,QFont,QLinearGradient,QPainterPath
from PySide6.QtWidgets import QWidget,QSizePolicy,QMenu
from timeline_project import Clip,ffmpeg_tool
from timeline_render import clip_transform,draw_clip,title_layout,crop_rectangles
from effects_engine import apply_preview_image_effects
from fast_style import cover_settings,decorate,caption,adjusted,split_cues,text_rows
from subtitle_tracks import parse_srt

LAYERS={"sub":("sx","sy","zoom",.5,.86,1,2),"video":("x","y","scale",.5,.5,1,0),
        "text":("textX","textY","textScale",.5,.15,1,1),"logo":("logoX","logoY","logoScale",.85,.15,.16,3),
        "watermark":("watermarkX","watermarkY","watermarkScale",.5,.08,1,4)}
LABELS={"placeholder":"Text","sub":"Phụ đề","video":"Video","voice":"Âm lồng","music":"Nhạc nền","logo":"Logo","text":"Text","watermark":"Watermark"}


def clamp(n,a=0,b=1):
    return max(a,min(b,n))


def frame_plan(path,offset,duration,virtual=None,count=7):
    """Convert sample times on the trimmed timeline to file-local timestamps."""
    from rnv import source_at
    for i in range(count):
        t=offset+max(0,duration-.05)*(i+.5)/count
        if virtual:
            index,t=source_at(virtual,t)
            yield virtual["sources"][index]["path"],t
        else:yield path,t


class ArtSignals(QObject):
    ready=Signal(object,object)


class Art(QRunnable):
    def __init__(self,key):
        super().__init__()
        self.key=key
        self.signals=ArtSignals()

    def run(self):
        path,offset,duration,plan,kind=self.key
        def read(at,*args,source=path):
            return subprocess.run([ffmpeg_tool("ffmpeg"),"-nostdin","-loglevel","error","-ss",str(at),"-i",source,*args,
                                    "pipe:1"],capture_output=True,timeout=9,creationflags=subprocess.CREATE_NO_WINDOW).stdout
        try:
            values=[]
            for src,t in plan:
                for delta in (0,.25):
                    try:
                        raw=read(max(0,t-delta),"-an","-frames:v","1","-threads","1","-vf",
                                 "scale=192:108:force_original_aspect_ratio=increase,crop=192:108",
                                 "-f","image2pipe","-c:v","png",source=src)
                    except (OSError,subprocess.TimeoutExpired):raw=b""
                    img=QImage.fromData(raw)
                    if not img.isNull():break
                values.append(img)
        except (OSError,ValueError,RuntimeError,subprocess.TimeoutExpired):
            values=[]
        from shiboken6 import isValid
        if isValid(self.signals):self.signals.ready.emit(self.key,values)


class Timeline(QWidget):
    def __init__(self,page):
        super().__init__()
        self.page=page
        self.selected=set()
        self.cues=[]
        self.starts=[]
        self.tasks={}
        self.cache={}
        self.keys={}
        self.signature=None
        self.rawkey=None
        self.raw=[]
        self.setFocusPolicy(Qt.StrongFocus)
        self.enabled_rows=set()
        self.anchor=None
        self.drag_seek=False
        self.setToolTip("Chọn đối tượng · Ctrl/Shift chọn nhiều · Delete để xóa. Sóng âm là hình minh họa.")
        self.setFixedHeight(132)
        self.setStyleSheet("background:#172130")
        self.setAttribute(Qt.WA_StyledBackground)
        self.debounce=QTimer(self,singleShot=True,interval=200)
        self.debounce.timeout.connect(self.artwork)
        self.rows=[]
        self.texts={}

    def reload(self):
        p=self.page
        c=p.options
        r=p.record()
        self.start=round(c.get("start",0)*1000)
        self.stop=round(c.get("end",0)*1000) or p.seek.maximum()
        self.stop=min(self.stop,p.seek.maximum()) if p.seek.maximum()>0 else self.stop
        self.length=max(0,self.stop-self.start)
        self.speed=c.get("speed",1)
        self.folder=Path(r["project"]).parent if r.get("project") else None
        if r.get("artifact",{}).get("done"):self.folder=Path(r["artifact"]["directory"])
        generated=self.folder/"Review-phim.srt" if self.folder else None
        if self.folder and c["mode"]=="voiceover":
            generated=self.folder/("translation.srt" if c.get("translate",True) else "aligned.srt")
            if (self.folder/"spoken.srt").is_file():generated=self.folder/"spoken.srt"
        if self.folder and not generated.is_file() and (self.folder/"aligned.srt").is_file():generated=self.folder/"aligned.srt"
        source=r.get("source")
        path=generated if generated and generated.is_file() else (Path(c["srt"]) if c.get("srt") else Path(source).with_suffix(".srt") if source and not c.get("autoOnly") else None)
        rawkey=(path,source,path.stat().st_mtime_ns if path and path.is_file() else None)
        if rawkey!=self.rawkey:
            self.rawkey=rawkey
            try:
                self.raw=parse_srt(path) if path and path.is_file() else []
                if path and generated==path and c["mode"]!="voiceover":
                    from fast_style import review_cues
                    self.raw=review_cues(path,self.raw)
            except (OSError,ValueError):self.raw=[]
        rows=self.raw if generated==path else adjusted(self.raw,c,round(self.length/self.speed))
        self.cues=list(split_cues(rows,c))
        self.starts=[a for a,_,_ in self.cues]
        self.voice_ms=0
        self.cue_count=len(self.raw)
        audio=None
        if self.folder:
            dub=c["mode"]=="voiceover"
            audio=self.folder/("voice.wav" if dub else "Review-phim.wav")
            try:
                with wave.open(str(audio),"rb") as wav:
                    self.voice_ms=round(1000*wav.getnframes()/wav.getframerate())
            except (wave.Error,OSError,EOFError):pass
            if not dub:
                try:
                    spans=json.loads((self.folder/".review-timing.json").read_text("utf8"))
                    if isinstance(spans,list) and spans:self.cue_count=len(spans)
                except (OSError,ValueError):pass
        self.texts={row["id"]:row for row in text_rows(c)}
        self.marks={row["id"]:row for row in c.get("marks",[])}
        text=list(self.texts) or (["placeholder"] if source and c.get("textSample",True) else [])
        self.rows=text+["sub","video","voice"]
        if c.get("music") and Path(c["music"]).is_file():self.rows.append("music")
        self.enabled_rows=set(self.rows)
        if not source or not c.get("showVideo",True):self.enabled_rows.discard("video")
        if not c.get("subtitles",True) or (self.voice_ms and not self.cues):self.enabled_rows.discard("sub")
        if not self.voice_ms or not c.get("voice",True):self.enabled_rows.discard("voice")
        self.setFixedHeight(30+36*len(self.rows))
        # The logo and marks are edited on the preview, outside the compound tracks.
        live=self.enabled_rows.union(self.marks)
        if c.get("logo") or c.get("brand"):live.add("logo")
        if c.get("watermark"):live.add("watermark")
        self.selected.intersection_update(live)
        if self.anchor not in self.enabled_rows:self.anchor=None
        self.selection_changed()
        sig=(source,self.folder,self.start,self.length,self.speed,c.get("music"),audio,self.voice_ms)
        if sig!=self.signature:
            self.signature=sig
            self.keys.clear()
            self.debounce.start()
        self.update()

    def artwork(self):
        if not self.length:return
        source=self.signature[0]
        if source and source.lower().endswith(".rnv") and not self.page.virtual:return
        if source and Path(source).is_file():
            path,k=source,"video"
            offset,duration=self.start/1000,self.length/1000
            plan=tuple(frame_plan(path,offset,duration,self.page.virtual,7))
            key=(path,offset,duration,plan,k)
            self.keys[k]=key
            if key not in self.cache and key not in self.tasks:
                task=self.tasks[key]=Art(key)
                task.signals.ready.connect(self.received,Qt.QueuedConnection)
                QThreadPool.globalInstance().start(task)
        self.update()

    def received(self,key,images):
        self.tasks.pop(key,None)
        self.cache[key]=images
        if len(self.cache)>24:self.cache.pop(next(iter(self.cache)))
        self.update()

    def words(self):
        if not self.cues:return "Mẫu phụ đề trước khi xử lý"
        t=(self.page.seek.value()-self.start)/self.speed
        i=bisect_right(self.starts,t)-1
        return self.cues[i][2] if i>=0 and t<self.cues[i][1] else ""

    def selection_changed(self):
        if hasattr(self.page,"delete_layer"):
            self.page.delete_layer.setEnabled(bool(self.selected) and not self.page.busy)
        self.page.preview.update()
        self.update()

    def select_all(self):
        self.selected=set(self.enabled_rows)
        self.selection_changed()

    def choose(self,key,multi=False,details=False,extend=False):
        ids=[item for item in self.rows if item in self.enabled_rows]
        if multi:self.selected^={key}
        elif extend and self.anchor in ids and key in ids:
            a,b=sorted((ids.index(self.anchor),ids.index(key)))
            self.selected.update(ids[a:b+1])
        else:self.selected={key}
        self.anchor=key
        self.selection_changed()
        if key not in self.selected:return
        if key in ("video","voice","music"):
            self.page.volume_layer.setCurrentIndex({"video":1,"voice":2,"music":3}[key])
        if key=="placeholder":self.page.inspect(1)
        elif key in self.texts and not multi:
            self.page.inspect(1,key)
        elif key in self.marks:self.page.inspect(4)
        elif details and key in LAYERS:self.page.inspect(LAYERS[key][-1],key=="sub")

    def bar_width(self,k):
        full=max(1,self.width()-106)
        if k not in self.enabled_rows:return full
        ms=self.voice_ms if k=="voice" else self.page.extra_audio[1][0].duration() if k=="music" else 0
        return max(2,full*min(1,ms*self.speed/max(1,self.length))) if ms else full

    def hit_row(self,pt):
        i=int((pt.y()-26)//36)
        if 0<=i<len(self.rows):
            k=self.rows[i]
            if k in self.enabled_rows and pt.x()<=94+self.bar_width(k):return k

    def mousePressEvent(self,e):
        if self.page.busy or e.button()!=Qt.LeftButton:return
        self.setFocus()
        self.drag_seek=True
        self.scrub(e)
        key=self.hit_row(e.position())
        ctrl=bool(e.modifiers()&Qt.ControlModifier)
        if key:self.choose(key,ctrl,extend=bool(e.modifiers()&Qt.ShiftModifier))
        elif not ctrl:
            self.selected.clear()
            self.selection_changed()

    def mouseDoubleClickEvent(self,e):
        key=self.hit_row(e.position())
        if key and e.button()==Qt.LeftButton:self.choose(key,details=True)

    def scrub(self,e):
        if self.length:
            t=clamp((e.position().x()-94)/max(1,self.width()-106))
            self.page.seek_to(min(self.stop-1,round(self.start+self.length*t)))

    def mouseMoveEvent(self,e):
        if self.drag_seek and e.buttons()&Qt.LeftButton:self.scrub(e)

    def mouseReleaseEvent(self,e):
        self.drag_seek=False

    def keyPressEvent(self,e):
        if e.key()==Qt.Key_A and e.modifiers()&Qt.ControlModifier:
            self.page.strip.select_all()
            self.page.strip.update()
            self.update()
            self.page.preview.update()
        elif e.key() in (Qt.Key_Delete,Qt.Key_Backspace):self.page.remove_layer()
        elif e.key()==Qt.Key_Space:self.page.toggle()
        else:super().keyPressEvent(e)

    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(),QColor("#172130"))
        w=max(1,self.width()-106)
        left=94
        def font(size,bold=False):
            p.setFont(QFont("Be Vietnam Pro",size,QFont.DemiBold if bold else QFont.Normal))
        def stamp(ms):
            sec=int(ms/1000)
            return f"{sec//60:02}:{sec%60:02}"
        font(8)
        for i in range(6):
            x=left+w*i/5
            p.setPen(QColor("#acbed8"))
            p.drawText(QRectF(min(x-26,self.width()-52),1,52,18),Qt.AlignCenter,stamp(self.length*i/5/self.speed))
            p.setPen(QColor("#61718a"))
            p.drawLine(QPointF(x,23),QPointF(x,28))
        for i,k in enumerate(self.rows):
            y=26+i*36
            width=self.bar_width(k)
            rect=QRectF(left,y,width,30)
            selected=k in self.selected
            active=k in self.enabled_rows
            sub=k=="sub"
            audio=k in ("voice","music")
            hidden=sub and not self.page.options.get("subtitlesVisible",True)
            accent=QColor("#94A3B8" if hidden else "#C4B5FD" if sub else "#83b5ef" if k=="video" else "#5ce5cd")
            color=QColor("#493365" if sub else "#123f44" if audio else "#283e59" if k=="video" else "#483550")
            gradient=QLinearGradient(rect.topLeft(),rect.bottomLeft())
            gradient.setColorAt(0,QColor("#23293A" if hidden else "#4A347A" if sub else "#155359") if sub or audio else color.lighter(130))
            gradient.setColorAt(1,QColor("#181D2B" if hidden else "#2B1F4D" if sub else "#0B2E33") if sub or audio else color)
            p.setBrush(gradient if active else QColor("#182332"))
            p.setPen(QPen(accent.lighter(120) if selected else accent.darker(155),2 if selected else 1)
                     if active else QPen(QColor("#3a4c65"),1,Qt.DashLine))
            p.drawRoundedRect(rect,7,7)
            if selected:
                p.setBrush(Qt.NoBrush)
                p.setPen(QPen(QColor(155,215,202,45),4))
                p.drawRoundedRect(rect.adjusted(-1,-1,1,1),7,7)
            font(9,selected or active)
            p.setPen(QColor("#f2ecff" if selected else "#a9bcd6"))
            name="Text" if k in self.texts else LABELS[k]
            p.drawText(QRectF(7,y,83,30),Qt.AlignVCenter,name)
            if not active:
                p.setPen(QColor("#93a6c3"))
                p.drawText(rect,Qt.AlignCenter,"Chưa có")
                continue
            p.save()
            clip=QPainterPath()
            clip.addRoundedRect(rect.adjusted(1,1,-1,-1),4,4)
            p.setClipPath(clip)
            art=self.cache.get(self.keys.get(k),[])
            if k=="video" and art:
                for j in range(int(width/65)+1):
                    index=min(len(art)-1,int(j/max(1,width/65)*len(art)))
                    if not art[index].isNull():p.drawImage(QRectF(left+j*65,y+1,65,28),art[index])
                p.restore()
                continue
            label=name
            if sub and not self.cues:label="Mẫu phụ đề"
            if hidden:label+=" · Đang ẩn"
            if k in self.texts:label=self.texts[k]["text"].replace("\n"," ") or name
            hint="1 đối tượng" if audio else "Video gốc" if k=="video" else "Giữ đúng mốc thời gian" if sub and self.cues else "Chọn để chỉnh kiểu chữ"
            value=stamp(min(self.length/self.speed,self.voice_ms if k=="voice" else self.page.extra_audio[1][0].duration())) if audio else f"{self.cue_count} câu" if sub and self.cues else "Mẫu" if k!="video" else stamp(self.length/self.speed)
            icon=QRectF(101,y+8,21,21)
            p.setPen(accent)
            p.setBrush(QColor(255,255,255,16))
            p.drawRoundedRect(icon,5,5)
            font(7,True)
            if audio:
                p.setBrush(Qt.NoBrush)
                p.drawRoundedRect(QRectF(109,y+12,5,8),2,2)
                p.drawArc(QRectF(106,y+12,11,11),180*16,180*16)
                p.drawLine(111,y+23,111,y+26)
                p.drawLine(108,y+26,114,y+26)
            else:p.drawText(icon,Qt.AlignCenter,"CC" if sub else "▶" if k=="video" else "T")
            if width>150:
                badge=QRectF(rect.right()-69,y+6,59,18)
                p.setPen(QColor(255,255,255,65))
                p.setBrush(QColor(255,255,255,17))
                p.drawRoundedRect(badge,5,5)
                p.setPen(accent.lighter(115))
                font(8,True)
                p.drawText(badge,Qt.AlignCenter,value)
            space=max(0,int(width)-(116 if width>150 else 42))
            font(9,True)
            p.setPen(QColor("#f1f2ff"))
            p.drawText(131,y+15,p.fontMetrics().elidedText(label,Qt.ElideRight,space))
            font(7)
            p.setPen(QColor("#a5d3d0" if audio else "#c9b9e2"))
            p.drawText(131,y+26,p.fontMetrics().elidedText(hint,Qt.ElideRight,space))
            if audio and width>150:
                start=left+max(100,min(170,width*.3))
                p.setPen(QPen(QColor("#60e5d0"),1.5,Qt.SolidLine,Qt.RoundCap))
                for j in range(int((rect.right()-75-start)/3)):
                    x=start+j*3
                    h=1.2+5.8*abs(sin(j*.61)*sin(j*.17+.4))
                    p.drawLine(QPointF(x,y+21-h),QPointF(x,y+21+h))
            p.restore()
        x=left+w*clamp((self.page.seek.value()-self.start)/max(1,self.length))
        p.setPen(QPen(QColor("#c09eff"),1.8))
        p.drawLine(QPointF(x,26),QPointF(x,self.height()))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#b491f0"))
        p.drawPolygon([QPointF(x-5,22),QPointF(x+5,22),QPointF(x,29)])
        p.end()


class Preview(QWidget):
    def __init__(self,page):
        super().__init__()
        self.page=page
        self.drag=None
        self.hit={}
        self.image=QImage()
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMinimumSize(180,120)
        self.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Ignored)

    def frame(self,f):
        if f.isValid():
            self.image=f.toImage()
            self.update()

    def paintEvent(self,event):
        p=QPainter(self)
        try:self.render_layers(p)
        finally:p.end()

    def render_layers(self,p):
        p.fillRect(self.rect(),QColor("#0b0d12"))
        c=self.page.options
        r=QRectF(self.rect())
        size=self.image.size()
        from PySide6.QtCore import QSize
        from fast_style import canvas_size,filter_values
        size=QSize(*canvas_size(c,size.width(),size.height()))
        if not size.isEmpty():
            r.setSize(size.scaled(self.size(),Qt.KeepAspectRatio))
            r.moveCenter(QRectF(self.rect()).center())
        self.canvas=r
        self.hit={}
        p.translate(r.topLeft())
        p.setClipRect(QRectF(0,0,r.width(),r.height()))
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        w,h=int(r.width()),int(r.height())
        titles={row["id"]:row for row in text_rows(c)}
        marks={row["id"]:row for row in c.get("marks",[])}
        for k in ("video","sub",*titles,"watermark",*marks,"logo"):
            x,y,s,dx,dy,ds,_=LAYERS["sub" if k in titles else "watermark" if k in marks else k]
            base=dict(x=c.get(x,dx),y=c.get(y,dy),scale=c.get(s,ds))
            clip=Clip(k,"preview","","text",1000,base=base)
            img=None
            if k=="video":
                if self.image.isNull() or not c.get("showVideo",True):continue
                clip.kind="video"
                clip.crop_edges=tuple(c.get("crop",[0]*4))
                clip.crop=c.get("aspect","")
                base["rotation"]=c.get("rotation",0)
                img=self.image
                if c.get("flipX") or c.get("flipY"):img=img.mirrored(bool(c.get("flipX")),bool(c.get("flipY")))
                if c.get("remove_source"):
                    from video_overlays import cover_frame,SubtitleCover
                    img=cover_frame(img,SubtitleCover(**c["remove_source"]))
                if c.get("cover"):
                    from video_overlays import SubtitleCover,cover_frame
                    region=tuple(c.get(key,d) for key,d in zip(("cx","cy","cw","ch"),(.1,.76,.8,.16)))
                    if region[0]+region[2]<=1 and region[1]+region[3]<=1:
                        if not c.get("coverTrack") or (c.get("subtitles",True) and self.page.strip.words()):
                            img=cover_frame(img,cover_settings(c))
                if c.get("filter") or (c.get("brightness",0),c.get("contrast",1),c.get("saturation",1))!=(0,1,1):
                    img=apply_preview_image_effects(img,[{"effect_id":c.get("filter"),"params":filter_values(c)}],c.get("brightness",0),c.get("contrast",1),c.get("saturation",1))
            elif k=="sub":
                if not c.get("subtitles",True) or not c.get("subtitlesVisible",True):continue
                clip.text=self.page.strip.words()
                if not clip.text:continue
                caption(clip,c)
                if not self.page.record() and not self.page.strip.cues:
                    if "size" not in c:clip.base["font_size"]=45
                    if "weight" not in c:clip.base["font_weight"]=600
            elif k in titles:
                clip.text=titles[k]["text"]
                if not clip.text.strip():continue
                caption(clip,titles[k])
            elif k in marks or (k=="logo" and c.get("brand")):
                clip.duration=max(1000,self.page.seek.maximum()+1)
                decorate(clip,marks[k] if k in marks else c["brand"])
                t=self.page.seek.value()
                draw_clip(p,clip,t,lambda *_:None,w,h)
                x1,y1,scale,angle,_=clip_transform(clip,t)
                tr=QTransform().translate(x1*w,y1*h).rotate(angle).scale(scale,scale)
                self.hit[k]=tr.mapRect(title_layout(clip,t,w,h)[1]).translated(r.topLeft())
                continue
            elif not c.get(k):continue
            elif k=="logo":
                clip.kind="image"
                img=QImage(c[k])
                if img.isNull():continue
                base["opacity"]=c.get("logoOpacity",1)
            else:
                clip.text=c[k]
                clip.font_family=c.get(k+"Font","Segoe UI")
                clip.color=c.get(k+"Color","#ffffff")
                base.update(font_size=c.get(k+"Size",36),opacity=c.get(k+"Opacity",1))
            draw_clip(p,clip,0,lambda *_:img,w,h)
            bounds=title_layout(clip,0,w,h)[1] if img is None else crop_rectangles(clip,img.width(),img.height(),w,h)[1]
            tr=QTransform().translate(w*base["x"],h*base["y"]).rotate(base.get("rotation",0)).scale(base["scale"],base["scale"])
            self.hit[k]=tr.mapRect(bounds).translated(r.topLeft())
        p.resetTransform()
        p.setClipping(False)
        for key in self.page.strip.selected:
            if key not in self.hit:continue
            bounds=self.hit[key]
            p.setPen(QPen(QColor("#7de7ff"),1.5))
            p.setBrush(Qt.NoBrush)
            p.drawRect(bounds)
            p.setBrush(Qt.white)
            for pt in self.corners(bounds):p.drawRect(QRectF(pt.x()-5,pt.y()-5,10,10))

    @staticmethod
    def corners(rect):
        return [rect.topLeft(),rect.topRight(),rect.bottomRight(),rect.bottomLeft()]

    def target(self,pt):
        for k in reversed(self.hit):
            if k in self.page.strip.selected:
                for i,q in enumerate(self.corners(self.hit[k])):
                    if (pt-q).manhattanLength()<15:return k,i
        return next(((k,None) for k in reversed(self.hit) if self.hit[k].contains(pt)),(None,None))

    def mousePressEvent(self,e):
        if self.page.busy:return
        pt=e.position()
        k,i=self.target(pt)
        if not k:
            self.page.strip.selected.clear()
            self.page.strip.selection_changed()
            self.update()
            self.page.strip.update()
            return
        self.setFocus()
        self.page.strip.choose(k,details=True)
        if e.button()==Qt.LeftButton:
            self.page.player.pause()
            self.crop=k=="video" and i is not None and bool(e.modifiers()&Qt.AltModifier)
            self.drag=(k,i,pt,self.hit[k],self.page.options.copy())

    def mouseMoveEvent(self,e):
        pt=e.position()
        if not self.drag:
            key,i=self.target(pt)
            self.setCursor((Qt.SizeFDiagCursor if i%2==0 else Qt.SizeBDiagCursor) if i is not None else Qt.SizeAllCursor if key else Qt.ArrowCursor)
            return
        k,i,start,bounds,c=self.drag
        title=next((r for r in text_rows(c) if r["id"]==k),None)
        rows=text_rows(c)
        if title:c=title
        mark=next((m for m in c.get("marks",[]) if m["id"]==k),None)
        native=mark or (c.get("brand") if k=="logo" else None)
        if native:
            config=c
            c=native["base"]
            x,y,s,dx,dy,ds="x","y","scale",.5,.5,1
        else:x,y,s,dx,dy,ds,_=LAYERS["sub" if title else k]
        delta=pt-start
        change={}
        if self.crop:
            edges=list(c.get("crop",[0]*4))
            left=i in (0,3)
            top=i in (0,1)
            for axis,near,distance,extent in [(0,left,delta.x(),bounds.width()),(2,top,delta.y(),bounds.height())]:
                idx=axis if near else axis+1
                amount=(100-edges[axis]-edges[axis+1])*distance/max(extent,1)
                edges[idx]=round(clamp(edges[idx]+amount*(1 if near else -1),0,99-edges[idx^1]),2)
            self.page.options.update(crop=edges)
            self.update()
            return
        if i is not None:
            anchor=self.corners(bounds)[(i+2)%4]
            factor=(pt-anchor).manhattanLength()/max(1,(start-anchor).manhattanLength())
            prev=c.get(s,ds)
            scale=clamp(factor*prev,.05,1 if k=="logo" else 5)
            change[s]=scale
            delta=(bounds.center()-anchor)*(scale/prev-1)
        limits=(-2,3) if title else (0,1)
        change[x]=clamp(c.get(x,dx)+delta.x()/self.canvas.width(),*limits)
        change[y]=clamp(c.get(y,dy)+delta.y()/self.canvas.height(),*limits)
        if native:
            updated=native|dict(base=c|change)
            change={"marks":[updated if r["id"]==k else r for r in config["marks"]]} if mark else {"brand":updated}
        elif title:
            change={"projectTexts":[row|change if row["id"]==k else row for row in rows]}
        self.page.options.update(change)
        self.update()

    def mouseReleaseEvent(self,e):
        if self.drag:
            k,_,_,_,old=self.drag
            self.drag=None
            changes={a:b for a,b in self.page.options.items() if old.get(a)!=b}
            self.page.options.clear()
            self.page.options.update(old)
            if "projectTexts" in changes:self.page.batch_change(changes,1,k)
            elif "marks" in changes:self.page.batch_change(changes,4)
            elif changes:self.page.batch_change(changes,7 if self.crop else LAYERS[k][-1],k=="sub")

    def keyPressEvent(self,e):
        if e.key()==Qt.Key_A and e.modifiers()&Qt.ControlModifier:
            self.page.strip.select_all()
            self.page.strip.update()
            self.update()
            self.page.preview.update()
        elif e.key() in (Qt.Key_Delete,Qt.Key_Backspace):self.page.remove_layer()
        elif e.key()==Qt.Key_Escape and self.drag:
            old=self.drag[-1]
            self.page.options.clear()
            self.page.options.update(old)
            self.drag=None
            self.update()
        else:super().keyPressEvent(e)

    def contextMenuEvent(self,e):
        if self.page.busy:return
        k,_=self.target(e.pos())
        if not k:return
        self.page.strip.choose(k)
        menu=QMenu(self)
        if k=="logo":
            for label,x,y in [("Trên trái",.13,.13),("Trên phải",.87,.13),("Dưới trái",.13,.87),("Dưới phải",.87,.87),("Chính giữa",.5,.5)]:
                menu.addAction(label,lambda checked=False,x=x,y=y:self.page.position_logo(x,y))
        menu.addAction("Xóa đối tượng",self.page.remove_layer)
        menu.exec(e.globalPos())
