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


TRANSITIONS={"crossfade":"Hòa mờ nhẹ","blur_dissolve":"Chồng mờ êm","fade_black":"Mờ đen dịu",
             "flash_white":"Chớp sáng nhẹ","wipe_left":"Quét sang trái","wipe_right":"Quét sang phải",
             "wipe_up":"Mở từ dưới lên","vertical_push":"Đẩy dọc mượt"}


def apply_project(project,action,*,continuous=True,up=False,speed=120,effect="crossfade",duration=400,
                  scope="project",selected=None,timing="speed",seconds=8):
    if action not in ("scroll","clear_scroll","transition","clear_transition"):raise ValueError("Chọn thao tác.")
    updated=deepcopy(project)
    previous=dict(updated.comic_scroll_state.get("images",{}))
    def lane_of(c):
        return previous.get(c.id,{}).get("track",c.track)
    current=next((c for c in updated.clips if c.id==selected and c.kind=="image"),None)
    initial_lane=lane_of(current) if current else None
    if scope not in ("project","track","item") or (scope!="project" and current is None):
        raise ValueError("Chọn một ảnh trên timeline.")
    def targeted(c):
        return scope=="project" or (scope=="track" and lane_of(c)==initial_lane) or c.id==selected
    def images():
        return [c for c in updated.clips if c.kind=="image" and targeted(c) and not updated.find_track(c.track).locked]
    if not images():raise ValueError("Chưa có ảnh trên layer đã mở khóa.")
    if action!="clear_transition" and updated.comic_scroll_state:
        state=updated.comic_scroll_state
        for c in updated.clips:
            if c.id not in state["images"] or not targeted(c):continue
            old=state["images"].pop(c.id)
            if c.link_group or updated.find_track(c.track).locked or updated.find_track(old["track"]).locked:
                raise ValueError("Mở khóa hoặc tách liên kết các ảnh cuộn trước khi thay đổi.")
            for key in ("start","duration","track","keys","base","crop","crop_edges"):
                setattr(c,key,old[key])
        used={c.track for c in updated.clips}
        updated.tracks[:]=[t for t in updated.tracks if t.id not in state["extra"] or t.id in used or t.locked]
        state["extra"]=[t.id for t in updated.tracks if t.id in state["extra"]]
        if not state["images"]:updated.comic_scroll_state={}
        updated.validate()
    if action=="clear_scroll":return updated
    ids={c.id for c in images()}
    for edge in list(updated.transitions):
        if edge.incoming in ids or edge.outgoing in ids:
            clip=next(c for c in updated.clips if c.id==edge.incoming)
            if edge.centered:updated.set_centered_transition(clip,"",0)
            else:updated.set_transition(clip,"",0)
    if action=="clear_transition":
        updated.validate()
        return updated
    lanes=[track.id for track in updated.tracks]
    if action=="scroll":
        if not 1<=speed<=3000:raise ValueError("Tốc độ cuộn phải từ 1 đến 3000 px/giây.")
        if timing not in ("keep","seconds","speed") or (timing=="seconds" and not .25<=seconds<=86400):
            raise ValueError("Thời lượng cuộn không hợp lệ.")
        original={c.id:{k:deepcopy(getattr(c,k)) for k in ("track","duration","start","base","keys","crop","crop_edges")} for c in images()}
    count=0
    for lane in lanes:
        candidates=updated.clips if action=="transition" and scope=="item" else images()
        rows=sorted((c for c in candidates if c.track==lane and c.kind=="image"),key=lambda c:c.start)
        if not rows:continue
        if action=="scroll":
            for c in rows:
                c.visual_effects={}
                c.motions=[]
                c.effect=""
            updated=plan(updated,[c.id for c in rows],continuous and scope!="item",up,timing,seconds,speed)
        else:
            for a,b in zip(rows,rows[1:]):
                if scope=="item" and selected not in (a.id,b.id):continue
                if not 0<=b.start-a.end<=1000 or updated.previous_clip(b)!=a:continue
                updated.set_centered_transition(b,effect,min(duration,a.duration,b.duration))
                count+=1
    if action=="scroll":
        original.update(updated.comic_scroll_state.get("images",{}))
        extra=updated.comic_scroll_state.get("extra",[])+[t.id for t in updated.tracks if t.id not in lanes]
        updated.comic_scroll_state=dict(images=original,extra=extra)
    elif not count:raise ValueError("Cần ít nhất hai ảnh liền nhau trên một layer đã mở khóa.")
    updated.validate()
    return updated


def scroll_dialog(video):
    from PySide6.QtWidgets import QDialog,QVBoxLayout,QFormLayout,QComboBox,QSpinBox,QLabel,QPushButton,QTabWidget,QWidget,QHBoxLayout
    dialog=QDialog(video)
    dialog.setWindowTitle("Cuộn & Chuyển cảnh Manga")
    dialog.setMinimumWidth(520)
    layout=QVBoxLayout(dialog)
    tabs=QTabWidget()
    tabs.tabBar().setDrawBase(False)
    tabs.setUsesScrollButtons(True)
    layout.addWidget(tabs)
    def tab(name):
        page=QWidget()
        tabs.addTab(page,name)
        return QFormLayout(page)
    form=tab("Cuộn dọc")
    from PySide6.QtWidgets import QDoubleSpinBox
    scope=QComboBox()
    scope.addItems(["Cả dự án","Layer đang chọn","Ảnh đang chọn"])
    form.addRow("Phạm vi",scope)
    mode=QComboBox()
    scope.currentIndexChanged.connect(lambda i:mode.setEnabled(i!=2))
    mode.addItems(["Cuộn liền mạch (nối trang)","Cuộn riêng từng trang"])
    form.addRow("Kiểu cuộn",mode)
    direction=QComboBox()
    direction.addItems(["Cuộn xuống","Cuộn lên"])
    form.addRow("Hướng",direction)
    timing=QComboBox()
    timing.addItems(["Theo tốc độ","Thời lượng cố định","Giữ thời lượng"])
    form.addRow("Cách tính",timing)
    seconds=QDoubleSpinBox()
    seconds.setRange(.25,86400)
    seconds.setValue(8)
    seconds.setSuffix(" giây")
    form.addRow("Thời lượng",seconds)
    seconds.setEnabled(False)
    speed=QSpinBox()
    timing.currentIndexChanged.connect(lambda i:(seconds.setEnabled(i==1),speed.setEnabled(i==0)))
    speed.setRange(1,3000)
    speed.setValue(120)
    speed.setSuffix(" px/s")
    form.addRow("Tốc độ",speed)
    presets=QHBoxLayout()
    for label,value in [("Rất chậm",60),("Vừa đọc",120),("Nhanh",220),("Rất nhanh",400)]:
        b=QPushButton(label)
        b.clicked.connect(lambda _,v=value:(timing.setCurrentIndex(0),speed.setValue(v)))
        presets.addWidget(b)
    form.addRow(presets)
    other=tab("Chuyển cảnh nhẹ")
    fx_scope=QComboBox()
    fx_scope.addItems(["Cả dự án","Ảnh đang chọn"])
    other.addRow("Áp dụng cho",fx_scope)
    choice=QComboBox()
    for key,label in TRANSITIONS.items():choice.addItem(label,key)
    other.addRow("Kiểu chuyển cảnh",choice)
    duration=QSpinBox()
    duration.setRange(50,1500)
    duration.setValue(400)
    duration.setSuffix(" ms")
    other.addRow("Thời lượng",duration)
    note=QLabel("Áp dụng cho toàn bộ ảnh chưa khóa. Cuộn thay thế chuyển cảnh và hiệu ứng cũ. Có thể hoàn tác một bước.")
    note.setWordWrap(True)
    layout.addWidget(note)
    buttons=QHBoxLayout()
    layout.addLayout(buttons)
    def commit(clear):
        try:
            action="transition" if tabs.currentIndex() else "scroll"
            selected=video.clip().id if video.clip() else None
            target=("project","item")[fx_scope.currentIndex()] if tabs.currentIndex() else ("project","track","item")[scope.currentIndex()]
            result=apply_project(video.project,("clear_" if clear else "")+action,
                                 scope=target,selected=selected,timing=("speed","seconds","keep")[timing.currentIndex()],seconds=seconds.value(),
                                 continuous=not mode.currentIndex(),up=bool(direction.currentIndex()),
                                 speed=speed.value(),effect=choice.currentData(),duration=duration.value())
            video.install_project(result,selected or next(c.id for c in result.clips if c.kind=="image"))
        except (ValueError,KeyError,StopIteration) as exc:
            note.setText(str(exc) or "Kiểm tra lại các layer ảnh.")
            return
        dialog.accept()
    for label,fn in [("Gỡ hiệu ứng",lambda:commit(True)),("Hủy",dialog.reject),("Áp dụng",lambda:commit(False))]:
        b=QPushButton(label)
        b.clicked.connect(lambda _,f=fn:f())
        buttons.addWidget(b)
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
