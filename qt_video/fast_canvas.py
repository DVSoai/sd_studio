"""Fast Edit canvas and timeline. Coordinates are normalized to the output canvas."""
from pathlib import Path
from bisect import bisect_right
import subprocess
from PySide6.QtCore import Qt,QRectF,QPointF,QObject,Signal,QRunnable,QThreadPool,QTimer
from PySide6.QtGui import QColor,QPainter,QPen,QImage,QTransform,QFont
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


def frame_plan(path,offset,duration,virtual=None):
    """Convert sample times on the trimmed timeline to file-local timestamps."""
    from rnv import source_at
    for i in range(7):
        t=offset+max(0,duration-.05)*(i+.5)/7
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
            if kind=="video":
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
            else:
                pcm=read(0,"-t",str(min(86400,duration)),"-vn","-ac","1","-ar","400","-f","u8")
                step=max(1,len(pcm)//640)
                values=[max(abs(min(block)-128),abs(max(block)-128)) for block in (pcm[i:i+step] for i in range(0,len(pcm),step))]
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
        self.setToolTip("Kéo trên thước để tua · Ctrl để chọn nhiều lớp · Delete để xóa")
        self.setFixedHeight(132)
        self.setStyleSheet("background:#131b29")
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
        if self.folder and not generated.is_file() and (self.folder/"aligned.srt").is_file():generated=self.folder/"aligned.srt"
        source=r.get("source")
        path=generated if generated and generated.is_file() else (Path(c["srt"]) if c.get("srt") else Path(source).with_suffix(".srt") if source and not c.get("autoOnly") else None)
        rawkey=(path,source,path.stat().st_mtime_ns if path and path.is_file() else None)
        if rawkey!=self.rawkey:
            self.rawkey=rawkey
            try:self.raw=parse_srt(path) if path and path.is_file() else []
            except (OSError,ValueError):self.raw=[]
        rows=self.raw if generated==path else adjusted(self.raw,c,round(self.length/self.speed))
        self.cues=list(split_cues(rows,c))
        self.starts=[a for a,_,_ in self.cues]
        self.texts={row["id"]:row for row in text_rows(c)}
        self.marks={row["id"]:row for row in c.get("marks",[])}
        self.rows=[*self.texts,"sub","video","voice"]+[key for key in ("logo","watermark","music") if c.get(key) or (key=="logo" and c.get("brand"))]+list(self.marks)
        self.setFixedHeight(22+36*len(self.rows))
        self.selected.intersection_update(self.rows)
        sig=(source,self.folder,self.start,self.length,self.speed,c.get("music"))
        if sig!=self.signature:
            self.signature=sig
            self.keys.clear()
            self.debounce.start()
        self.update()

    def artwork(self):
        if not self.length:return
        source,folder,_,_,_,music=self.signature
        if source and source.lower().endswith(".rnv") and not self.page.virtual:return
        paths={"video":source,"music":music}
        if folder:paths["voice"]=str(folder/("voice.wav" if self.page.options["mode"]=="voiceover" else "Review-phim.wav"))
        for k,path in paths.items():
            if not path or not Path(path).is_file():continue
            offset=self.start/1000 if k=="video" else 0
            duration=self.length/1000/(1 if k=="video" else self.speed)
            plan=tuple(frame_plan(path,offset,duration,self.page.virtual)) if k=="video" else ()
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

    def choose(self,key,multi=False,details=False):
        self.selected=self.selected^{key} if multi else {key}
        self.page.preview.update()
        self.update()
        if key=="placeholder":self.page.inspect(1)
        elif key in self.texts and not multi:
            self.page.inspect(1,key)
        elif key in self.marks:self.page.inspect(4)
        elif details and key in LAYERS:self.page.inspect(LAYERS[key][-1],key=="sub")

    def mousePressEvent(self,e):
        if self.page.busy:return
        self.setFocus()
        i=int((e.position().y()-22)//36)
        if 0<=i<len(self.rows):self.choose(self.rows[i],bool(e.modifiers()&Qt.ControlModifier))
        if i<0:self.scrub(e)
        elif i<len(self.rows) and self.rows[i]=="sub" and self.cues:self.scrub(e)

    def mouseDoubleClickEvent(self,e):
        i=int((e.position().y()-22)//36)
        if 0<=i<len(self.rows):self.choose(self.rows[i],details=True)

    def scrub(self,e):
        t=clamp((e.position().x()-92)/max(1,self.width()-100))
        self.page.seek_to(round(self.start+self.length*t))

    def mouseMoveEvent(self,e):
        if e.buttons()&Qt.LeftButton:self.scrub(e)

    def keyPressEvent(self,e):
        if e.key()==Qt.Key_A and e.modifiers()&Qt.ControlModifier:
            self.page.strip.selected=set(self.page.strip.rows)-{"placeholder"}
            self.page.strip.update()
            self.update()
            self.page.preview.update()
        elif e.key() in (Qt.Key_Delete,Qt.Key_Backspace):self.page.remove_layer()
        elif e.key()==Qt.Key_Space:self.page.toggle()
        else:super().keyPressEvent(e)

    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w=self.width()-100
        c=self.page.options
        p.setPen(QColor("#adbed6"))
        for i in range(6):
            t=round(i*self.length/5000/self.speed)
            label=f"{t//60:02}:{t%60:02}"
            p.drawText(int(92+i*w/5)-(32 if i==5 else 12),15,label)
        for i,k in enumerate(self.rows):
            y=24+i*36
            selected=k in self.selected
            p.setPen(QColor("white" if selected else "#a5b7d0"))
            p.drawText(5,y+20,f"Text {i+1}" if k in self.texts else f"Dấu {list(self.marks).index(k)+1}" if k in self.marks else LABELS[k])
            rect=QRectF(92,y,w,31)
            art=self.cache.get(self.keys.get(k),[])
            active={"sub":c.get("subtitles",True),"video":bool(self.page.record()) and c.get("showVideo",True),"voice":bool(self.folder) and c.get("voice",True)}.get(k,True)
            p.setBrush(QColor(("#583d7b" if k=="sub" else "#203a51") if active else "#182233"))
            p.setPen(QPen(QColor("#dfcbff" if selected else "#35465c"),2 if selected else 1))
            if not active:p.setPen(QPen(QColor("#364660"),1,Qt.DashLine))
            p.drawRoundedRect(rect,6,6)
            p.save()
            p.setClipRect(rect.adjusted(2,2,-2,-2))
            if k in self.marks:
                p.setPen(QColor("#93e2dd"))
                p.drawText(100,y+20,self.marks[k]["text"][:90])
            elif k in self.texts:
                p.fillRect(rect,QColor("#543b59"))
                p.setPen(QColor("#f6edff"))
                p.drawText(100,y+20,"T    "+self.texts[k]["text"].replace("\n"," ")[:85])
            elif k=="sub" and not self.cues and active:
                p.setPen(QColor("#a78ac5"))
                p.setBrush(QColor("#674d82"))
                p.drawRoundedRect(QRectF(99,y+6,22,20),5,5)
                badge=QRectF(rect.right()-69,y+6,60,18)
                p.drawRoundedRect(badge,5,5)
                p.setPen(QColor("#f6edff"))
                font=p.font()
                font.setPixelSize(10)
                p.setFont(font)
                p.drawText(QRectF(99,y+6,22,20),Qt.AlignCenter,"CC")
                p.drawText(129,y+26,"Chọn để chỉnh kiểu chữ")
                font.setPixelSize(12)
                font.setBold(True)
                p.setFont(font)
                p.drawText(129,y+15,"Mẫu phụ đề")
                p.drawText(badge,Qt.AlignCenter,"Mẫu")
            elif not active:
                p.setPen(QColor("#9caac1"))
                p.drawText(rect,Qt.AlignCenter,"Chưa có" if k!="sub" else "Đã tắt")
            elif art and k=="video":
                for j,img in enumerate(art):p.drawImage(QRectF(93+j*w/7,y,w/7,31),img)
            elif art:
                p.setPen(QColor("#6fe4d1"))
                for j,v in enumerate(art):
                    x=93+round(j*w/len(art))
                    h=min(14,round(v*.28))
                    p.drawLine(x,y+15-h,x,y+15+h)
            elif k=="sub":
                p.setPen(QColor("#ddc7ff"))
                for a,b,_ in self.cues:
                    x=92+round(a*self.speed*w/max(1,self.length))
                    p.drawLine(x,y+22,x+max(1,round((b-a)*self.speed*w/max(1,self.length))-2),y+22)
                text=f"CC    Phụ đề · {len(self.cues)} câu" if self.cues else "CC    Mẫu phụ đề  ·  Chọn để chỉnh kiểu chữ"
                p.drawText(100,y+17,text)
            else:
                p.setPen(Qt.white)
                p.drawText(100,y+19,Path(self.page.record().get("source","")).name if k=="video" else c.get(k,"") if k!="voice" else "Âm lồng")
            p.restore()
        x=92+round(w*clamp((self.page.seek.value()-self.start)/max(1,self.length)))
        p.setPen(QPen(QColor("#bf9ef4"),2))
        p.drawLine(x,20,x,self.height())
        p.setBrush(QColor("#bf9ef4"))
        p.drawPolygon([QPointF(x-4,20),QPointF(x+4,20),QPointF(x,25)])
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
                if not c.get("subtitles",True):continue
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
            self.page.strip.selected=set(self.page.strip.rows)-{"placeholder"}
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
