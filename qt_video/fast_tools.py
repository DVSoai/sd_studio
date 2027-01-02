"""Fast Edit native tool adapters. Dialog state stays private until Apply."""
from pathlib import Path
from types import SimpleNamespace
from dataclasses import asdict
from uuid import uuid4
from PySide6.QtCore import Qt,QUrl,QSize,QTimer,QObject,QRunnable,Signal,QThreadPool
from PySide6.QtGui import QIcon,QImage,QPixmap,QDesktopServices
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QLabel,QListWidget,QListWidgetItem,
    QLineEdit,QPushButton,QMessageBox,QFileDialog,QInputDialog,QComboBox)
import json,os,subprocess
from fast_style import cover_settings,decorate
from timeline_project import Clip,ffmpeg_tool
from studio_preferences import preference

class MediaSignal(QObject):
    loaded=Signal(str,dict,QImage)

class Metadata(QRunnable):
    def __init__(self,path):
        super().__init__()
        self.path=path
        self.signals=MediaSignal()
    def run(self):
        image=QImage()
        meta={}
        try:
            path=self.path
            if path.lower().endswith(".rnv"):
                from rnv import load
                data=load(Path(path))
                path=data["sources"][0]["path"]
                meta["ms"]=round(data["duration"]*1000)
            def run(name,*args):
                return subprocess.check_output([ffmpeg_tool(name),"-v","error",*args],timeout=15,
                        stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
            obj=json.loads(run("ffprobe","-show_entries","stream=width,height,codec_type:stream_side_data=rotation:stream_tags=rotate:format=duration","-of","json",path))
            v=next(x for x in obj["streams"] if x["codec_type"]=="video")
            meta.setdefault("ms",round(float(obj["format"]["duration"])*1000))
            turn=next((x["rotation"] for x in v.get("side_data_list",[]) if "rotation" in x),v.get("tags",{}).get("rotate",0))
            if int(float(turn))%180==90:v["width"],v["height"]=v["height"],v["width"]
            meta.update(width=v["width"],height=v["height"],audio=any(x["codec_type"]=="audio" for x in obj["streams"]))
            image=QImage.fromData(run("ffmpeg","-i",path,"-frames:v","1","-threads","1","-vf","scale=112:64:force_original_aspect_ratio=increase,crop=112:64","-f","image2pipe","-c:v","png","-"))
        except (OSError,ValueError,KeyError,StopIteration,subprocess.SubprocessError):pass
        self.signals.loaded.emit(self.path,meta,image)

class Tools:
    def metadata(self,path):
        if not Path(path).is_file() or path in self.scanning:return
        if path in self.thumbs:
            self.meta_ready(path,*self.thumbs[path])
            return
        task=Metadata(path)
        task.signals.loaded.connect(self.meta_ready,Qt.QueuedConnection)
        self.scanning[path]=task
        self.scan_pool.start(task)

    def meta_ready(self,path,meta,image):
        self.scanning.pop(path,None)
        if not meta:return
        if len(self.thumbs)>100:self.thumbs.pop(next(iter(self.thumbs)))
        self.thumbs[path]=(meta,image)
        for j,r in enumerate(self.records):
            if r["source"]!=path:continue
            r.update(meta)
            it=self.queue.item(j)
            if it and not image.isNull():
                thumb=image.scaled(48,54,Qt.KeepAspectRatioByExpanding,Qt.SmoothTransformation)
                it.setIcon(QIcon(QPixmap.fromImage(thumb.copy((thumb.width()-48)//2,0,48,54))))
            self.label(j)
        self.total()
        if self.record().get("source")==path:self.show_info();self.summary()

    def switch_mode(self,mode):
        c=self.options
        if c["mode"]==mode:return
        store=dict(c.get("modeVoices",{}))
        keys=("speaker","rate","engine","language","model")
        store[c["mode"]]={k:c.get(k,100 if k=="rate" else "") for k in keys}
        self.batch_change(dict(mode=mode,modeVoices=store,**(self.speech_defaults(mode)|store.get(mode,{}))),0)

    def speech_defaults(self,mode):
        dub=mode=="voiceover"
        engine=preference("voiceover-engine" if dub else "review-voice-engine")
        key="voiceover-local-voice" if engine in ("piper","kokoro","chatterbox","vieneu") else "voiceover-online-voice-"+engine
        voice=preference(key if dub else "review-voice-id").split("\t")[0]
        try:rate=int(preference("voiceover-speed","100")) if dub else int(preference("review-rate","100"))
        except ValueError:rate=100
        default=dict(speaker=voice,engine=engine,rate=max(50,min(200 if dub else 150,rate)),model=preference("stt-model"),language=preference("stt-language","auto"))
        from studio_preferences import dubbing_number
        extra=dict(density=dubbing_number("review-density",25,100,100)) if not dub else dict(
            gap=dubbing_number("voiceover-gap-ms",0,1000,500),gender=preference("voiceover-cast")=="1",
            target=preference("voiceover-target-language","vi"),local=preference("voiceover-translation")=="local",
            translate=preference("voiceover-translation")!="none")
        return default|extra

    def preferences_changed(self):
        if self.busy or not self.path:return
        saved=self.speech_snapshot
        latest={key:self.speech_defaults(key) for key in self.modes}
        self.speech_snapshot=latest
        synced=preference("video-export-folder")
        changed=False
        if synced and self.output.text()!=synced:
            self.output.setText(synced)
            changed=True
        for rec in [*self.records,dict(options=self.new_options)]:
            c=rec["options"]
            for mode,values in latest.items():
                updates={k:v for k,v in values.items() if v!=saved[mode].get(k)}
                if mode in c.get("modeVoices",{}):c["modeVoices"][mode].update(updates)
                if c["mode"]!=mode or not updates:continue
                if not changed:self.remember()
                changed=True
                c.update(updates)
                for key in ("artifact","project","result","error","state","waiting_for_ai"):rec.pop(key,None)
        if changed:
            if not self.records:self.options=self.new_options.copy()
            self.refresh(self.index)
            self.mark()

    def overlay_dialog(self,kind,index=None):
        from overlay_dialogs import CoverDialog,WatermarkDialog
        from project_logo import ProjectLogoDialog
        c=self.options
        frame=self.preview.image
        duration=max(1000,self.seek.maximum())
        def clip(row):
            return decorate(Clip("sample","","","text",duration),row) if row else None
        if kind=="logo":
            dlg=ProjectLogoDialog(self,frame,self.path.stem if self.path else "SD Studio",clip(c.get("brand")))
            if dlg.exec():
                text,font,logo,base=dlg.values()
                brand=c.get("brand") or {}
                self.batch_change(dict(brand=brand|dict(text=text,font=font,logo=logo,base=brand.get("base",{})|base),logo=""),3)
        elif kind=="remove_source":
            from video_overlays import SubtitleCover
            initial=c.get("remove_source") or dict(region=(.04,.05,.18,.09),mode="reconstruct",strength=1)
            dlg=CoverDialog(self,SubtitleCover(**initial),frame,Path(self.record().get("source","")).name,[])
            dlg.setWindowTitle("Xóa watermark gốc · Chọn vùng cần phục hồi")
            for label in dlg.findChildren(QLabel):
                label.setText(label.text().replace("Che Sub","Xóa watermark gốc").replace("phụ đề","watermark"))
            dlg.enabled.setText("Bật xóa watermark gốc")
            if dlg.exec():
                self.change("remove_source",None if dlg.remove_requested or not dlg.enabled.isChecked() else asdict(dlg.config()),True)
        elif kind=="cover":
            dlg=CoverDialog(self,cover_settings(c),frame,Path(self.record().get("source","")).name,[SimpleNamespace(name="Phụ đề",id="sub")])
            if dlg.exec():
                if dlg.remove_requested:return self.change("cover",False,True)
                v=dlg.config()
                x,y,w,h=v.region
                self.batch_change(dict(cover=True,coverMode=v.mode,strength=v.strength,cx=x,cy=y,cw=w,ch=h,
                    feather=v.feather,rounding=v.rounding,coverColor=v.color,coverTrack=v.track_id),5)
        else:
            rows=list(c.get("marks",[]))
            if index is None and len(rows)>=24:return self.warn("Tối đa 24 watermark.")
            old=rows[index] if index is not None else None
            dlg=WatermarkDialog(self,clip(old),duration,frame)
            if dlg.exec():
                if getattr(dlg,"remove_requested",False):
                    if old:rows.pop(index)
                    return self.batch_change(dict(marks=rows),4)
                text,font,color=dlg.values()
                if not text:return self.warn("Hãy nhập chữ watermark.")
                row=dict(id=old["id"] if old else uuid4().hex,text=text,font=font,color=color,
                         base=dlg.layout_values(),settings=asdict(dlg.config()))
                if index is None:rows.append(row)
                else:rows[index]=row
                self.batch_change(dict(marks=rows),4)

    def preset_library(self):
        folder=self.data/"Presets"
        dlg=QDialog(self)
        dlg.setWindowTitle("Kho mẫu Fast Edit")
        dlg.resize(800,580)
        layout=QVBoxLayout(dlg)
        query=QLineEdit(placeholderText="Tìm mẫu...")
        layout.addWidget(query)
        items=QListWidget()
        layout.addWidget(items)
        from PySide6.QtCore import QSize
        items.setViewMode(QListWidget.IconMode)
        items.setMovement(QListWidget.Static)
        items.setGridSize(QSize(240,136))
        items.setIconSize(QSize(210,82))
        info=QLabel(wordWrap=True)
        info.setTextFormat(Qt.PlainText)
        layout.addWidget(info)
        def refresh():
            items.clear()
            for p in sorted(folder.glob("*.sdtemplate")):
                if query.text().casefold() not in p.stem.casefold():continue
                try:
                    v=json.loads(p.read_text("utf8"))
                    if not isinstance(v,dict) or v.get("mode") not in self.modes:continue
                    item=QListWidgetItem(p.stem+"    ·    "+self.modes[v["mode"]].text())
                    item.setData(Qt.UserRole,(str(p),v))
                    from PySide6.QtGui import QFont,QColor
                    item.setFont(QFont(v.get("font","Segoe UI"),12))
                    item.setForeground(QColor(v.get("color","#ffffff")))
                    from PySide6.QtGui import QPixmap,QPainter,QIcon
                    thumb=QPixmap(210,82)
                    thumb.fill(QColor("#1a253d"))
                    with QPainter(thumb) as painter:
                        painter.setFont(item.font())
                        painter.setPen(item.foreground().color())
                        painter.drawText(thumb.rect(),Qt.AlignCenter,"Mẫu phụ đề")
                    item.setIcon(QIcon(thumb))
                    items.addItem(item)
                except (ValueError,TypeError,OSError):continue
            items.setCurrentRow(0)
            describe()
        def current():
            return items.currentItem().data(Qt.UserRole) if items.currentItem() else (None,{})
        def describe():
            p,c=current()
            info.setText(f"{c.get('format','mp4').upper()} · {c.get('fps',30)} FPS · {c.get('font','Segoe UI')} · {c.get('filter') or 'Nguyên bản'} · {len(c.get('projectTexts',[]))} Text" if p else "Chưa có mẫu phù hợp.")
            if p:
                info.setText(info.text()+f"\nGiọng {c.get('engine','Theo thiết lập')} · {c.get('speaker','Mặc định')} · {c.get('rate',100)}% · Phụ đề {c.get('size',36)} px\n{c.get('codec','Tự động')} · {c.get('resolution') or 'Gốc'} · {c.get('exportSpeed','balanced')} · {len(c.get('marks',[]))} watermark")
        def use():
            p,c=current()
            if p:
                self.all.setChecked(True)
                try:self.apply(c|dict(presetName=Path(p).stem))
                except (ValueError,TypeError) as e:return self.warn(e)
                dlg.accept()
        def delete():
            p,_=current()
            if p and (folder/"default.txt").exists() and Path((folder/"default.txt").read_text("utf8"))==Path(p):return self.warn("Hãy đặt mẫu khác làm mặc định trước khi xóa.")
            if p and QMessageBox.question(dlg,"Kho mẫu","Xóa mẫu "+Path(p).stem+"?")==QMessageBox.Yes:
                try:Path(p).unlink()
                except OSError as e:self.warn(e)
                refresh()
        def default():
            p,_=current()
            if p:
                (folder/"default.txt").write_text(p,"utf8")
                info.setText("Mặc định · "+Path(p).stem)
        buttons=QHBoxLayout()
        layout.addLayout(buttons)
        for label,fn in [("Mở từ tệp",lambda:(dlg.accept(),self.preset())),("Đặt mặc định",default),("Xóa",delete),("Đóng",dlg.reject),("Áp dụng",use)]:
            buttons.addWidget(self.btn(label,fn,primary=label=="Áp dụng"))
        items.currentRowChanged.connect(lambda _:describe())
        items.itemDoubleClicked.connect(lambda _:use())
        query.textChanged.connect(lambda _:refresh())
        refresh()
        dlg.exec()

    def result_dialog(self):
        rows=[self.records[i] for i in self.batch]
        def success(r):
            return bool(r.get("result")) and not r.get("error") and Path(r["result"]).is_file()
        count=sum(map(success,rows))
        dlg=QDialog(self)
        dlg.setWindowTitle("Fast Edit · Kết quả")
        dlg.resize(700,420)
        dlg.setStyleSheet("QDialog{background:#0e121b} QListWidget{background:transparent;border:0;color:#eff3ff;outline:none} QListWidget::item{padding:0px 2px;margin:0;height:16px;border-radius:8px} QListWidget::item:selected{background:#202343;color:white}")
        layout=QVBoxLayout(dlg)
        layout.setContentsMargins(11,11,11,11)
        layout.setSpacing(7)
        header=QLabel("Xử lý hoàn tất" if count==len(rows) else "Đã dừng xử lý" if self.cancelled else "Có mục chưa hoàn tất")
        header.setStyleSheet("font-size:21px;font-weight:600")
        layout.addWidget(header)
        layout.addWidget(QLabel(f"{count} video đã xuất · {len(rows)-count} mục chưa hoàn tất"))
        choices=QListWidget()
        choices.setStyleSheet("QListWidget{padding:0} QListWidget::item{padding:0px 2px;height:16px;margin:0}")
        layout.addWidget(choices,1)
        for row in rows:
            valid=success(row)
            error=row.get("error") or row.get("state") or "Chưa xử lý"
            path=row["result"] if valid else row["source"]
            item=QListWidgetItem(Path(path).name if valid else "Chưa hoàn tất · "+Path(path).name+" · "+str(error).splitlines()[0][:100])
            item.setData(Qt.UserRole,path if valid else "")
            item.setToolTip(path if valid else str(error))
            if not valid:
                from PySide6.QtGui import QColor
                item.setForeground(QColor("#ffad99"))
            choices.addItem(item)
        def view():
            dlg.accept()
            from PySide6.QtWidgets import QApplication
            path=choices.currentItem().data(Qt.UserRole) if choices.currentItem() else ""
            command=getattr(QApplication.instance(),"desktop_command",None)
            if command:command("Kho video "+path if path else "Kho video")
            elif path:QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(path).parent)))
            else:self.warn("Hãy mở Kho từ cửa sổ chính.")
        def play():
            path=choices.currentItem().data(Qt.UserRole)
            if path:
                from rnv_player import play_video
                play_video(dlg,path)
        actions=QHBoxLayout()
        layout.addLayout(actions)
        play_btn=self.btn("Phát video",play,"play-dark")
        for button in (play_btn,self.btn("Xem trong Kho",view,"import-dark",True),self.btn("Đóng",dlg.accept)):
            button.setFixedHeight(32)
            actions.addWidget(button,1)
        choices.currentItemChanged.connect(lambda item,*_:play_btn.setEnabled(bool(item and item.data(Qt.UserRole))))
        choices.itemDoubleClicked.connect(lambda *_:play())
        choices.setCurrentRow(next((i for i,r in enumerate(rows) if success(r)),0))
        dlg.exec()

    def sync_sound(self,*_):
        if not hasattr(self,"volume"):return
        from PySide6.QtMultimedia import QMediaPlayer
        c=self.options
        master=self.master_volume/100
        self.audio.setVolume(min(1,master*c.get("original",.3)) if c.get("showVideo",True) else 0)
        r=self.record()
        directory=r.get("artifact",{}).get("directory")
        if not directory and r.get("project"):directory=str(Path(r["project"]).parent)
        speech=Path(directory)/("voice.wav" if c["mode"]=="voiceover" else "Review-phim.wav") if directory and c.get("voice",True) else None
        speed=c.get("speed",1)
        if self.player.playbackRate()!=speed:self.player.setPlaybackRate(speed)
        now=round((self.player.position()+self.offset-c.get("start",0)*1000)/speed)
        sources=((speech,c.get("gain",1)),(c.get("music"),c.get("musicVolume",25)/100))
        for j,((player,out),(path,level)) in enumerate(zip(self.extra_audio,sources)):
            url=QUrl.fromLocalFile(str(path)) if path and Path(path).is_file() else QUrl()
            if player.source()!=url:
                player.stop()
                player.setSource(url)
                player.setLoops(QMediaPlayer.Infinite if j else 1)
            out.setVolume(min(1,master*level))
            if url.isEmpty():continue
            if not self.player.isPlaying() or now<0 or (not j and player.duration() and now>=player.duration()):
                if player.isPlaying():player.pause()
                continue
            position=now%player.duration() if j and player.duration() else now
            if abs(player.position()-position)>180:player.setPosition(position)
            if not player.isPlaying():player.play()

from PySide6.QtCore import QPointF,QRectF
from PySide6.QtGui import QPainter,QPen,QColor,QPolygonF
from PySide6.QtWidgets import QWidget

class StageGraph(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumHeight(170)
        self.setMaximumHeight(310)
        self.setStage(0,"voiceover",False)

    def setStage(self,value,mode,reused):
        self.value=value
        self.reused=reused
        self.names=["Phụ đề nguồn",{"voiceover":"Dịch lời thoại","review":"Review","review_summary":"Review tóm tắt"}[mode],
                    "Tạo âm lồng","Áp dụng mẫu","Render video","Lưu vào Kho"]
        self.update()

    bounds=(0,17,29,40,45,99,100)

    def weighted(self):
        # Source 2%, STT 20%, writing 20%, speech 27%, apply 1%, encode 29%, save 1%.
        weights=(0,0,0,1,2,99,100) if self.reused else (2,22,42,69,70,99,100)
        for i,(a,b) in enumerate(zip(self.bounds,self.bounds[1:])):
            if self.value<b:return weights[i]+(weights[i+1]-weights[i])*max(0,self.value-a)/(b-a)
        return 100

    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r=min(30,self.width()/27,self.height()/9)
        centers=[QPointF(57+i*(self.width()-114)/5,r+23+(i%2)*(self.height()-2*r-100)) for i in range(6)]
        for a,b in zip(centers,centers[1:]):
            vec=b-a
            u=vec/(vec.x()**2+vec.y()**2)**.5
            pt=b-u*(r+10)
            v=QPointF(-u.y(),u.x())*4
            p.setPen(QPen(QColor("#67748b"),1.5,Qt.DashLine))
            p.drawLine(a+u*(r+8),pt)
            p.setBrush(QColor("#67748b"))
            p.setPen(Qt.NoPen)
            p.drawPolygon(QPolygonF([pt,pt-u*10+v,pt-u*10-v]))
        bounds=self.bounds
        for i,c in enumerate(centers):
            percent=max(0,min(100,round((self.value-bounds[i])*100/(bounds[i+1]-bounds[i]))))
            skipped=i<3 and self.reused
            active=bounds[i]<=self.value<bounds[i+1]
            color="#64748a" if skipped or not active and percent==0 else ("#77e3cb","#98beff","#d8b9fb","#d8b9fb","#77e3cb","#98beff")[i]
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#1c2332"))
            p.drawEllipse(c,r+7,r+7)
            p.setPen(QPen(QColor(color),4))
            p.setBrush(QColor("#151f30"))
            p.drawEllipse(c,r,r)
            if active and not skipped:
                p.drawArc(QRectF(c.x()-r-7,c.y()-r-7,2*r+14,2*r+14),90*16,-round(57.6*percent))
            def label(y,text,col):
                p.setPen(QColor(col))
                p.drawText(QRectF(c.x()-57,c.y()+y-9,114,18),Qt.AlignCenter,text)
            f=p.font();f.setPixelSize(15);f.setBold(True);p.setFont(f)
            if percent==100 and not skipped:
                p.setPen(QPen(QColor(color),2.6))
                p.drawPolyline(QPolygonF([c+QPointF(-r*.38,0),c+QPointF(-r*.08,r*.28),c+QPointF(r*.42,-r*.29)]))
            else:
                label(0,"–" if skipped else f"{percent}%" if active else str(i+1),color)
            f.setPixelSize(12);f.setBold(False);p.setFont(f)
            label(r+19,self.names[i],"#f0f2ff")
            label(r+38,"Bỏ qua" if skipped else "Hoàn tất" if percent==100 else "Đang chạy" if active else "Chờ","#77e3cb" if not skipped and (active or percent==100) else "#a2afc1")
        p.end()
