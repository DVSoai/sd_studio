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
    if not 1<=speed<=3000 or not .25<=seconds<=604800 or timing not in ("keep","speed","seconds"):
        raise ValueError("Thời lượng hoặc tốc độ cuộn không hợp lệ.")
    if len(set(ids))!=len(selected):raise ValueError("Đối tượng ảnh bị trùng.")
    rows=[]
    scales={}
    for c in selected:
        size=QImageReader(c.path).size()
        if not size.isValid():raise ValueError("Không đọc được ảnh "+Path(c.path).name)
        width=project.width+2
        height=max(2,int(width*size.height()/size.width()/2)*2)
        scales[c.id]=width/size.width()/min(project.width/size.width(),project.height/size.height())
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
        c.base.update(x=.5,y=y0,scale=scales[c.id],rotation=0.)
        c.set_key("y",0,y0,"linear")
        c.set_key("y",span,y1,"linear")
    viewport=project.height
    if continuous and len(rows)>1:
        distance=max(0,sum(h for c,h in rows)-viewport)
        span=duration(distance,length)
        # SD tracks cannot overlap. Reuse a free adjacent lane for the next visible sheet.
        lanes=[(lane,0)]
        top=0
        padding=max(0,(viewport-sum(h for _,h in rows))/2)
        for c,h in (reversed(rows) if up else rows):
            begin=round(span*max(0,top-viewport)/distance) if distance else 0
            end=round(span*min(distance,top+h)/distance) if distance else span
            if end-begin<min(100,span):
                end=min(span,begin+100)
                begin=max(0,end-100)
            def center(t):
                y=(padding+top+h/2-distance*t/span)/viewport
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
            animate(c,h,c.start if timing=="keep" else cursor,span,.5+offset,.5-offset)
            cursor=c.end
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
    if scope=="track" and not current:initial_lane=selected if any(t.id==selected for t in updated.tracks) else None
    if scope not in ("project","track","item") or (scope!="project" and initial_lane is None):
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
    # Undo paired extensions from right to left. The next image may already
    # extend into the last 200 ms of the current page.
    starts={c.id:c.start for c in updated.clips}
    for edge in sorted(updated.transitions,key=lambda e:starts[e.incoming],reverse=True):
        if edge.incoming in ids or edge.outgoing in ids:
            clip=next(c for c in updated.clips if c.id==edge.incoming)
            if edge.centered and edge.paired:
                # Restoring the incoming cut only shrinks this interval. A
                # following transition outside the scope must remain intact.
                offset=edge.gap+edge.duration//2
                clip.start+=offset
                clip.duration-=offset
                updated.transitions.remove(edge)
            elif edge.centered:updated.set_centered_transition(clip,"",0)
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
                if scope=="item" and (b.id!=selected or updated.find_track(b.track).locked):continue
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


def scroll_windows(project):
    """Use the moment the page boundary crosses the centre of the frame for captions."""
    groups={}
    state=project.comic_scroll_state.get("images",{})
    for c in project.clips:
        if c.id in state:groups.setdefault(state[c.id]["track"],[]).append(c)
    result={}
    for clips in groups.values():
        clips.sort(key=lambda c:c.start)
        for a,b in zip(clips,clips[1:]):
            if a.end<=b.start:continue
            mid=(a.end+b.start)//2
            result[a.id]=(result.get(a.id,(a.start,))[0],mid)
            result[b.id]=(mid,b.end)
    return result


def scroll_dialog(video,index=0):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import (QDialog,QVBoxLayout,QComboBox,QSpinBox,QLabel,QPushButton,
        QTabWidget,QWidget,QHBoxLayout,QDoubleSpinBox,QButtonGroup,QGridLayout,QFrame,QSlider)
    from comic_production import comic_icon
    d=QDialog(video)
    d.setWindowTitle("Cuộn & Chuyển cảnh · Sản xuất Video Manga")
    d.resize(690,620)
    d.setStyleSheet("""
    QDialog {background:#0e131e;color:#f0f4ff}
    QLabel {background:transparent;color:#d7e1ef}
    QFrame#card {background:#172137;border:1px solid #2b3851;border-radius:10px}
    QTabWidget::pane {background:#111a2a;border:1px solid #29364c;border-radius:12px}
    QTabBar::tab {background:#192337;color:#b8c4dd;padding:10px 22px;margin-right:6px;border-top-left-radius:8px;border-top-right-radius:8px}
    QTabBar::tab:selected,QPushButton:checked,QPushButton#primary {background:#5957e8;color:white;border:1px solid #898eff}
    QPushButton {padding:5px 11px;min-height:24px}
    QPushButton:disabled {color:#778199;background:#121a29}
    QComboBox,QDoubleSpinBox,QSpinBox{background:#0b1220;border:1px solid #34415c;border-radius:6px;color:#eff4ff;padding:5px;min-height:23px}
    QLabel#note {background:#1a2946;border:1px solid #374e7b;border-radius:7px;padding:9px 14px}
    """)
    outer=QVBoxLayout(d)
    outer.setContentsMargins(18,16,18,14)
    title=QLabel("Cuộn & Chuyển cảnh Manga")
    title.setStyleSheet("font: bold 16px 'Segoe UI'")
    outer.addWidget(title)
    sub=QLabel("Tùy chỉnh tốc độ cuộn mượt cho từng trang hoặc cả dự án, kèm chuyển cảnh nhẹ bằng tiếng Việt.")
    sub.setStyleSheet("color:#a4b1cd")
    outer.addWidget(sub)
    tabs=QTabWidget()
    tabs.tabBar().setDrawBase(False)
    outer.addWidget(tabs,1)
    def tab(text):
        pane=QWidget()
        tabs.addTab(pane,text)
        v=QVBoxLayout(pane)
        v.setContentsMargins(14,16,14,14)
        v.setSpacing(10)
        return v
    def card(v):
        panel=QFrame()
        panel.setObjectName("card")
        v.addWidget(panel)
        body=QVBoxLayout(panel)
        body.setContentsMargins(14,10,14,10)
        return body
    def button(text,fn,icon=""):
        b=QPushButton(text)
        b.setAutoDefault(False)
        if icon:b.setIcon(comic_icon(icon))
        b.clicked.connect(lambda _=False:fn())
        return b
    def radio(layout,names):
        g=QButtonGroup(d)
        for i,name in enumerate(names):
            b=QPushButton(name)
            b.setCheckable(True)
            b.setAutoDefault(False)
            g.addButton(b,i)
            layout.addWidget(b)
        g.button(0).setChecked(True)
        layout.addStretch()
        return g
    def candidates():
        return [c for c in video.project.clips if c.kind=="image" and not video.project.find_track(c.track).locked]
    def scopes(body,scroll):
        panel=card(body)
        panel.addWidget(QLabel("Phạm vi áp dụng" if scroll else "Áp dụng cho"))
        row=QHBoxLayout()
        panel.addLayout(row)
        names=[f"Cả dự án ({len(candidates())} ảnh)"]+(["Cả layer"] if scroll else [])+["Ảnh đang chọn"]
        group=radio(row,names)
        group.buttons()[-1].setEnabled(video.clip() in candidates())
        if scroll:group.button(1).setEnabled(bool(video.track() and not video.track().locked))
        return group
    sc=tab("Cuộn dọc")
    scope=scopes(sc,True)
    body=card(sc)
    body.addWidget(QLabel("Tốc độ & Kiểu cuộn"))
    presets=QHBoxLayout()
    body.addLayout(presets)
    presets.addWidget(QLabel("Mức nhanh"))
    speed=QSpinBox()
    speed.setRange(1,3000)
    speed.setValue(120)
    speed.setSuffix(" px/giây")
    speed.setFixedWidth(122)
    slider=QSlider(Qt.Horizontal)
    slider.setRange(1,1000)
    slider.setValue(120)
    slider.valueChanged.connect(speed.setValue)
    def sync_speed(v):
        slider.blockSignals(True)
        slider.setValue(v)
        slider.blockSignals(False)
    speed.valueChanged.connect(sync_speed)
    for label,val in [("Rất chậm",60),("Vừa đọc",120),("Nhanh",220),("Rất nhanh",400)]:
        presets.addWidget(button(f"{label} · {val}",lambda x=val:(timing.setCurrentIndex(0),speed.setValue(x))))
    presets.addStretch()
    row=QHBoxLayout()
    body.addLayout(row)
    row.addWidget(QLabel("Tốc độ tùy ý"))
    row.addWidget(slider,1)
    row.addWidget(speed)
    grid=QGridLayout()
    body.addLayout(grid)
    def combo(names):
        b=QComboBox()
        b.addItems(names)
        return b
    mode=combo(["Cuộn liền mạch (nối trang)","Cuộn riêng từng trang"])
    direction=combo(["Cuộn xuống (đầu → cuối)","Cuộn lên (cuối → đầu)"])
    timing=combo(["Theo tốc độ tùy ý (px/giây)","Theo thời lượng cố định","Giữ thời lượng timeline"])
    seconds=QDoubleSpinBox()
    seconds.setRange(.25,86400)
    seconds.setValue(8)
    seconds.setSuffix(" giây")
    for j,(name,w) in enumerate([("Kiểu cuộn",mode),("Hướng cuộn",direction),("Cách tính giờ",timing),("Thời lượng",seconds)]):
        grid.addWidget(QLabel(name),j//2,j%2*2)
        grid.addWidget(w,j//2,j%2*2+1)
        grid.setColumnStretch(j%2*2+1,1)
    def badge(layout):
        status=QLabel()
        status.setWordWrap(True)
        status.setObjectName("note")
        layout.addWidget(status)
        return status
    note=badge(sc)
    def update(*_):
        kind=scope.checkedId()
        mode.setEnabled(kind!=2)
        seconds.setEnabled(timing.currentIndex()==1)
        for w in (slider,speed):w.setEnabled(timing.currentIndex()==0)
        rows=[c for c in candidates() if not kind or (kind==1 and c.track==video.track_id) or (kind==2 and c==video.clip())]
        desc=["Cả dự án","Layer đang chọn","Ảnh đang chọn"][kind]+f" ({len(rows)} ảnh)"
        if timing.currentIndex()==0:
            groups={}
            for c in rows:
                size=QImageReader(c.path).size()
                height=max(2,int((video.project.width+2)*size.height()/max(1,size.width())/2)*2)
                key=c.id if mode.currentIndex() or kind==2 else c.track
                groups[key]=groups.get(key,0)+height
            sec=round(sum(max(.25,(h-video.project.height)/speed.value()) for h in groups.values()))
            mins,remainder=divmod(sec,60)
            desc+=f" · Tốc độ {speed.value()} px/giây · Ước tính ~{mins} phút {remainder:02} giây"
        elif timing.currentIndex()==1:desc+=f" · Thời lượng cố định {seconds.value():.1f} giây"
        else:desc+=" · Giữ nguyên độ dài hiện tại trên timeline"
        note.setText(desc)
    scope.idClicked.connect(update)
    timing.currentIndexChanged.connect(update)
    mode.currentIndexChanged.connect(update)
    speed.valueChanged.connect(update)
    seconds.valueChanged.connect(update)
    update()
    fx=tab("Chuyển cảnh nhẹ")
    fxscope=scopes(fx,False)
    group=QButtonGroup(d)
    cards=QGridLayout()
    fx.addLayout(cards)
    descriptions=["Hai trang chuyển vào nhau êm ái, tự nhiên","Chuyển trang mềm mại, không gắt mắt",
                  "Tối nhẹ qua nền đen rồi mở trang mới","Chớp sáng ngắn tạo điểm nhấn chuyển cảnh",
                  "Trang mới mở dần từ phải sang trái","Trang mới mở dần từ trái sang phải",
                  "Trang mới vuốt nhẹ từ dưới lên trên","Trang mới đẩy trang cũ theo chiều đọc truyện"]
    for j,(name,detail) in enumerate(zip(TRANSITIONS.values(),descriptions)):
        b=QPushButton(name+"\n"+detail)
        b.setCheckable(True)
        b.setMinimumHeight(58)
        b.setAutoDefault(False)
        group.addButton(b,j)
        cards.addWidget(b,j//2,j%2)
    group.button(0).setChecked(True)
    status=badge(fx)
    def show_choice(i):
        status.setText("Đang chọn "+list(TRANSITIONS.values())[i]+" · Bấm Áp dụng chuyển cảnh để gắn vào timeline.")
    group.idClicked.connect(show_choice)
    show_choice(0)
    def commit(clear):
        is_fx=tabs.currentIndex()==1
        message=status if is_fx else note
        try:
            action="transition" if is_fx else "scroll"
            target=("project","item")[fxscope.checkedId()] if is_fx else ("project","track","item")[scope.checkedId()]
            selected=video.clip().id if video.clip() else None
            result=apply_project(video.project,("clear_" if clear else "")+action,
                scope=target,selected=selected or video.track_id,timing=("speed","seconds","keep")[timing.currentIndex()],
                seconds=seconds.value(),continuous=not mode.currentIndex(),up=bool(direction.currentIndex()),
                speed=speed.value(),effect=list(TRANSITIONS)[group.checkedId()])
            video.install_project(result,selected or next(c.id for c in result.clips if c.kind=="image"))
            message.setText(("Đã gỡ " if clear else "Đã áp dụng ")+("chuyển cảnh" if is_fx else "cuộn dọc")+" · Ctrl+Z để hoàn tác.")
        except (ValueError,KeyError,StopIteration) as exc:message.setText(str(exc) or "Kiểm tra lại các layer ảnh.")
    for layout,label in ((sc,"cuộn"),(fx,"chuyển cảnh")):
        row=QHBoxLayout()
        row.addWidget(button("Gỡ "+label,lambda:commit(True),"delete"))
        row.addStretch()
        apply=button("Áp dụng "+label,lambda:commit(False),"overlay")
        apply.setObjectName("primary")
        row.addWidget(apply)
        layout.addLayout(row)
    tabs.setCurrentIndex(index)
    outer.addWidget(button("Đóng",d.accept),0,Qt.AlignRight)
    d.exec()


def legacy(project,cfg,pages,files,folder):
    """Read an older SD comic's video settings without replacing existing tracks."""
    from timeline_project import Clip,new_id,probe
    from subtitle_document import read_srt
    if not pages:raise ValueError("Thêm trang truyện trước khi nhập timeline cũ.")
    cameras=cfg.get("camera_keys") or {}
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
    groups=None
    if cfg.get("mode")=="voice":
        counts=[max(1,sum(not r.get("hidden") for r in page.get("regions",[]))) for page in pages]
        weights=[max(1,sum(len(r.get("translated") or r.get("original","")) for r in page.get("regions",[]) if not r.get("hidden"))) for page in pages]
        voice=audio.get("narration",(None,0))[1]-ms("narration_trim")
        if "narration" in audio and voice<=0:raise ValueError("Đoạn giọng đọc nằm ngoài tệp.")
        voice=min(voice,ms("narration_length") or voice,ms("narration_span") or voice)
        total=ms("narration_start")+voice if voice>0 else 0
        if cues:
            if len(cues)==len(pages):counts=[1]*len(pages)
            if sum(counts)!=len(cues):raise ValueError("SRT cần một câu mỗi trang hoặc mỗi vùng thoại.")
            shift=ms("narration_start")-ms("narration_trim")
            if cues[0].start+shift<ms("narration_start"):raise ValueError("Điểm cắt âm thanh bỏ mất câu SRT.")
            if total and cues[-1].end+shift>total+150:raise ValueError("SRT dài hơn giọng đọc.")
            total=total or cues[-1].end+shift
            groups=[cues[sum(counts[:j])].start+shift for j in range(len(counts))]+[total]
        if not total:raise ValueError("Cần giọng đọc hoặc SRT để căn thời lượng.")
    start=0
    first=new_id()
    for i,(page,path) in enumerate(zip(pages,files,strict=True)):
        overrides=cfg.get("durations",{})
        span=round(float(overrides.get(page.get("id",page["image"]),cfg.get("seconds",5)))*1000)
        if cfg.get("mode")=="voice":
            end=groups[i+1] if groups else round(total*sum(weights[:i+1])/sum(weights))
            span=end-start
        elif cfg.get("mode")=="speed":
            size=QImageReader(str(path)).size()
            travel=updated.width*size.height()/size.width()-updated.height
            span=max(1000,round(1000*(travel/max(1,float(cfg.get("speed",100)))+1)))
        if span<10:raise ValueError("Thời lượng trang quá ngắn.")
        clip=Clip(new_id() if i else first,layer.id,str(path),"image",span,start)
        points=cameras.get(page.get("id",page["image"]))
        if points:
            if len(points)>512:raise ValueError("Mỗi trang tối đa 512 mốc camera.")
            size=QImageReader(str(path)).size()
            if not size.isValid():raise ValueError("Không đọc được kích thước trang.")
            ratio=updated.width*size.height()/size.width()/updated.height
            clip.base.update(x=.5,scale=max(1,ratio))
            last=-1
            for t,y in points:
                if not 0<=t<=1 or not 0<=y<=1 or t<=last:raise ValueError("Mốc camera không hợp lệ.")
                last=t
                clip.set_key("y",round(span*t),.5+(.5-y)*max(0,ratio-1),"ease_in_out")
        updated.clips.append(clip)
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
