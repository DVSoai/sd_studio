"""Plan vertical comic movement on a copy so rejected edits leave the timeline intact."""
from copy import deepcopy
from pathlib import Path
from PySide6.QtGui import QImageReader
from animation_curves import rescale

def plan(project,ids,continuous,up,timing,seconds,speed):
    updated=deepcopy(project)
    clips={c.id:c for c in updated.clips}
    selected=[clips[key] for key in ids]
    if not selected:raise ValueError("Chọn ảnh hoặc layer chứa ảnh.")
    lane=updated.find_track(selected[0].track)
    if lane.locked or any(c.track!=lane.id or c.link_group or c.kind!="image" for c in selected):
        raise ValueError("Chọn ảnh chưa liên kết trên cùng layer đã mở khóa.")
    origin=min(c.start for c in selected)
    length=max(c.end for c in selected)-origin
    rows=[]
    for c in selected:
        size=QImageReader(c.path).size()
        if not size.isValid():raise ValueError("Không đọc được ảnh "+Path(c.path).name)
        height=project.width*size.height()/size.width()
        if height>6*project.height:raise ValueError("Ảnh quá dài. Hãy chia ảnh trước khi cuộn.")
        rows.append((c,height))
    def duration(travel,old):
        if timing=="seconds":return round(seconds*1000)
        if timing=="speed" and travel>0:return max(250,round(travel*1000/speed))
        return old
    def animate(c,height,start,span,y0,y1):
        if span<10:raise ValueError("Thời lượng quá ngắn để cuộn.")
        c.keys=rescale(c.keys,c.duration,span)
        c.start,c.duration=start,span
        c.crop=""
        c.crop_edges=(0,0,0,0)
        for k in ("scale","x","y","rotation"):c.keys.pop(k,None)
        c.base.update(x=.5,y=y0,scale=max(1,height/project.height),rotation=0.)
        c.set_key("y",0,y0,"linear")
        c.set_key("y",span,y1,"linear")
    viewport=project.height
    if continuous and len(rows)>1:
        distance=max(0,sum(h for c,h in rows)-viewport)
        span=duration(distance,length)
        # SD tracks cannot overlap. Reuse a free adjacent lane for the next visible sheet.
        lanes=[(lane,0)]
        top=0
        for c,h in (reversed(rows) if up else rows):
            begin=round(span*max(0,top-viewport)/distance) if distance else 0
            end=round(span*min(distance,top+h)/distance) if distance else span
            def center(t):
                y=(top+h/2-distance*t/span)/viewport
                return 1-y if up else y
            animate(c,h,origin+begin,end-begin,center(begin),center(end))
            idx=next((j for j,(_,until) in enumerate(lanes) if until<=begin),len(lanes))
            if idx==len(lanes):
                extra=updated.add_track(index=updated.tracks.index(lane)+idx)
                extra.name=lane.name+" · Cuộn "+str(idx+1)
                lanes.append((extra,0))
            c.track=lanes[idx][0].id
            lanes[idx]=(lanes[idx][0],end)
            top+=h
    else:
        cursor=origin
        for c,h in rows:
            travel=max(0,h-viewport)
            span=duration(travel,c.duration)
            offset=travel/(2*viewport)*(-1 if up else 1)
            animate(c,h,cursor,span,.5+offset,.5-offset)
            cursor+=span
    updated.validate()
    return updated


def scroll_dialog(video):
    from PySide6.QtWidgets import QDialog,QFormLayout,QComboBox,QDoubleSpinBox,QLabel,QDialogButtonBox
    dialog=QDialog(video)
    dialog.setWindowTitle("Cuộn dọc · ảnh / layer")
    form=QFormLayout(dialog)
    def combo(label,choices):
        box=QComboBox()
        for text,key in choices:box.addItem(text,key)
        form.addRow(label,box)
        return box
    current=video.clip()
    image=current and current.kind=="image"
    scope=combo("Áp dụng cho",[("Ảnh đang chọn","item"),("Cả layer","track")])
    tracks=combo("Layer",[(t.name+(" · đang khóa" if t.locked else ""),t.id) for t in video.project.tracks
                         if any(c.kind=="image" and c.track==t.id for c in video.project.clips)])
    if current and tracks.findData(current.track)>=0:tracks.setCurrentIndex(tracks.findData(current.track))
    if not image:scope.setCurrentIndex(1)
    mode=combo("Chế độ",[("Cuộn liên tục · nối tiếp ảnh","continuous"),("Cuộn riêng từng ảnh","individual")])
    order=combo("Thứ tự ảnh",[("Thứ tự trang / thêm ảnh","pages"),("Thứ tự trên timeline","timeline")])
    direction=combo("Hướng cuộn",[("Cuộn xuống · từ đầu đến cuối","down"),("Cuộn lên · từ cuối về đầu","up")])
    timing=combo("Thời gian",[("Giữ thời lượng timeline","keep"),("Tùy chỉnh thời lượng","seconds"),("Theo tốc độ cuộn","speed")])
    seconds=QDoubleSpinBox()
    seconds.setRange(.25,86400)
    seconds.setValue(current.duration/1000 if image else 8)
    seconds.setSuffix(" giây")
    form.addRow("Thời lượng",seconds)
    speed=QDoubleSpinBox()
    speed.setRange(1,3000)
    speed.setValue(100)
    speed.setSuffix(" px/giây")
    form.addRow("Tốc độ",speed)
    note=QLabel()
    note.setMaximumWidth(470)
    note.setWordWrap(True)
    form.addRow(note)
    buttons=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel)
    buttons.button(QDialogButtonBox.Ok).setText("Áp dụng")
    buttons.button(QDialogButtonBox.Cancel).setText("Hủy")
    form.addRow(buttons)
    def configure():
        whole=scope.currentData()=="track"
        for widget in (tracks,mode,order):widget.setEnabled(whole)
        seconds.setEnabled(timing.currentData()=="seconds")
        speed.setEnabled(timing.currentData()=="speed")
        note.setText(("Ảnh nối tiếp nhau trên các layer liền kề." if whole and not mode.currentIndex() else "Mỗi ảnh cuộn riêng trong khoảng thời gian của ảnh đó.")+" Ảnh được căn vừa chiều rộng, đặt lại cắt/xoay và các keyframe vị trí.")
    def apply():
        rows=[current] if image else []
        if scope.currentIndex():
            rows=[c for c in video.project.clips if c.track==tracks.currentData() and c.kind=="image"]
            pages=video.page_map()
            rows.sort(key=lambda c:c.start if order.currentIndex() else pages.get(Path(c.path).name,len(pages)))
        try:
            updated=plan(video.project,[c.id for c in rows],not mode.currentIndex(),bool(direction.currentIndex()),
                         timing.currentData(),seconds.value(),speed.value())
        except ValueError as exc:
            note.setText(str(exc))
            return
        video.install_project(updated,rows[0].id)
        dialog.accept()
    for box in (scope,mode,tracks,timing):box.currentIndexChanged.connect(configure)
    configure()
    buttons.accepted.connect(apply)
    buttons.rejected.connect(dialog.reject)
    dialog.exec()


def legacy(project,cfg,pages,files,folder):
    """Read an older SD comic's video settings without replacing existing tracks."""
    from timeline_project import Clip,new_id,probe
    from subtitle_document import read_srt
    if not pages:raise ValueError("Thêm trang truyện trước khi nhập timeline cũ.")
    if cfg.get("camera_keys"):raise ValueError("Chưa hỗ trợ nhập đường chuyển động camera cũ.")
    updated=deepcopy(project)
    def media(key):
        path=Path(cfg[key])
        if path.drive.startswith(chr(92)*2):raise ValueError("Chọn tệp trên máy.")
        return (folder/path).resolve(strict=True)
    def ms(key,default=0):return round(1000*float(cfg.get(key,default)))
    for key in ("width","height"):
        if key in cfg:setattr(updated,key,int(cfg[key])//2*2)
    layer=updated.add_track(index=0)
    layer.name="Tranh cũ"
    cues=read_srt(media("srt").read_text("utf-8-sig")) if cfg.get("srt") else []
    audio={}
    for key in ("narration","music"):
        if cfg.get(key):
            path=media(key)
            _,length,sound,*_=probe(path)
            if not sound:raise ValueError("Tệp không có âm thanh.")
            audio[key]=(path,length)
    start=0
    first=new_id()
    for i,(page,path) in enumerate(zip(pages,files,strict=True)):
        overrides=cfg.get("durations",{})
        span=round(float(overrides.get(page.get("id",page["image"]),cfg.get("seconds",5)))*1000)
        if cfg.get("mode")=="voice":
            if len(cues)==len(pages):span=(cues[i+1].start if i+1<len(cues) else cues[i].end)-start
            elif "narration" in audio:span=round(audio["narration"][1]*(i+1)/len(pages))-start
            else:raise ValueError("Cần giọng đọc hoặc một đoạn SRT cho mỗi trang.")
        elif cfg.get("mode")=="speed":
            size=QImageReader(str(path)).size()
            travel=updated.width*size.height()/size.width()-updated.height
            if travel>0:span=max(250,round(1000*travel/float(cfg.get("speed",100))))
        updated.clips.append(Clip(new_id() if i else first,layer.id,str(path),"image",span,start))
        start+=span
    for key,(path,length) in audio.items():
        track=updated.add_track()
        track.name="Giọng đọc cũ" if key=="narration" else "Nhạc nền cũ"
        pos=ms(key+"_start")
        trim=ms(key+"_trim")
        take=min(length-trim,ms(key+"_length") or length)
        limit=min(start,pos+(ms(key+"_span") or start))
        if take<=0 or pos>=limit:raise ValueError("Khoảng âm thanh cũ không hợp lệ.")
        volume=float(cfg.get(key+"_volume",20 if key=="music" else 100))/100
        while pos<limit:
            if len(updated.clips)>=5000:raise ValueError("Quá nhiều đoạn âm thanh.")
            duration=min(take,limit-pos)
            updated.clips.append(Clip(new_id(),track.id,str(path),"audio",duration,pos,trim,True,base={"volume":volume}))
            pos+=duration
            if key!="music" or not cfg.get("music_loop"):break
    updated.validate()
    return updated,first
