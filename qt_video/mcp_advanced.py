"""Assistant operations scoped to the active SD Studio workspace."""
from copy import deepcopy
from pathlib import Path
from threading import Event, Thread
from tempfile import TemporaryDirectory
from uuid import uuid4
import json
import time

from PySide6.QtCore import QTimer


# Only expose controls explicitly registered for the active page.
PAGE_WIDGETS = {
    "TTS": ("speech", dict(voice="voices",language="language",local_model="local",speech_text="editor")),
    "STT": ("recognition", dict(language="language",target="target",provider="provider",seek="seek")),
    "Fast Edit": ("fast_edit", dict(video="queue",apply_all="all",music_level="level",volume="volume")),
    "Phụ đề": ("captions", dict(subtitle_tabs="tabs",cues="table",cue_text="text",font="font_box",
                              font_size="size_box",outline="outline",margin="margin",bold="bold",speed="speed")),
    "Tải manga": ("manga", dict(chapters="tree",books="books",titles="grid",featured="featured",
                              genre="genre",sort="sort",manga_language="lang")),
}
ITEM_WIDGETS = ("video","cues","chapters","books","titles","featured")


def extend(specs, add, plain, choice, number):
    flag = dict(type="boolean")
    val = dict(type=["number","string","boolean"])
    ms = number(0, 86400000)
    job = plain(32)
    def alt(name, note, **fields):
        spec=specs[name]
        schema=spec["inputSchema"]
        if "oneOf" not in schema:
            schema["oneOf"]=[dict(schema)]
            schema["properties"]=dict(schema["properties"])
            schema["required"]=[]
        schema["properties"].update(fields)
        schema["oneOf"].append(dict(type="object",properties=fields,required=list(fields),additionalProperties=False))
        if note:spec["description"]+=". "+note

    alt("transcribe","Thêm model và language (auto/vi/en/zh…) để chạy ngay, trả job_id",
        item=plain(64),model=choice("base","small","medium"),language=plain(12))
    alt("translate","Dịch câu từ job nhận dạng hoặc mảng texts, trả job_id",job_id=job,target=plain(40))
    alt("translate","",texts=dict(type="array",items=plain(4000),minItems=1,maxItems=500),target=plain(40))
    for name in ("job_status","job_cancel"):
        alt(name,"Theo mã tác vụ",job_id=job)
    alt("job_wait","Chờ tối đa 120 giây",job_id=job,seconds=number(0,120))
    alt("app_wait","Chờ theo giây",seconds=number(0,120))
    alt("subtitles_apply","Đặt phụ đề từ nhận dạng vào Phụ đề hoặc Edit Video",job_id=job)
    for translate in (False,True):
        alt("subtitles_apply","",job_id=job,offset_ms=ms,max_lines=number(1,3),
            **({"translation_job_id":job} if translate else {}))
    alt("ui_choices","Tìm theo chuỗi và phân trang",target=specs["ui_choices"]["inputSchema"]["properties"]["target"],
        query=dict(type="string",maxLength=80,minLength=0),offset=number(0,100000))
    controls=choice(*specs["ui_choices"]["inputSchema"]["properties"]["target"]["enum"],
                    "subtitle_tabs","font","books","titles","featured","genre","sort","manga_language")
    for fields in ({},{"query":dict(type="string",maxLength=80,minLength=0)},{"offset":number(0,100000)},
                   {"query":dict(type="string",maxLength=80,minLength=0),"offset":number(0,100000)}):
        alt("ui_choices","" if fields else "Dùng id để đọc tối đa 100 lựa chọn, chỉ số từ 0",id=controls,**fields)
    alt("ui_set","Dùng id và value để nhập nhãn, số, trạng thái hoặc chỉ số từ 0",
        id=choice(*dict.fromkeys(k for _,mapping in PAGE_WIDGETS.values() for k in mapping)),value=val)
    for extra in ({},{"column":number(0,999)}):
        alt("ui_item","" if extra else "Chọn hàng và cột từ 0 trong danh sách, bảng hoặc cây",id=choice(*ITEM_WIDGETS),row=number(0,99999),
            action=choice("select","check","uncheck","double_click"),**extra)
    alt("library_list","Tìm theo tên tệp",kind=choice("video","audio","image","subtitle"),query=plain(120),offset=number(0,100000))
    alt("editor_info","Đọc theo trang",offset=number(0,100000),limit=number(1,200))
    alt("editor_add_text","Đặt mốc và thời lượng trên lớp mới",text=plain(1000),start_ms=ms,duration_ms=number(100,36000000))
    alt("editor_place_media","Chỉ định lớp và thời gian",index=number(),track=number(),start_ms=ms)
    alt("editor_style","Sửa thuộc tính theo clip",index=number(),property=choice(
        "x","y","scale","rotation","opacity","volume","speed","font_size","font_weight","line_spacing",
        "text","color","font_family","text_alignment","crop_left","crop_top","crop_right","crop_bottom",
        "chroma_enabled","chroma_color","fade_in","fade_out"),value=val)
    alt("editor_track","Đặt tên hoặc âm lượng 0–10",track=number(),action=choice("rename","gain"),value=val)
    alt("editor_track","Chỉ gỡ lớp trống",track=number(),action=choice("remove"))
    specs["editor_action"]["inputSchema"]["properties"]["action"]["enum"].extend(
        ["split","delete","subtitles","voiceover","review","export","watermark","subtitle_cover"])
    alt("workflow_add_node","Nối sau ID có sẵn bằng cổng thích hợp",kind=plain(60),after_id=plain(80),config_json=plain(6000))
    alt("workflow_edit_node","Sửa các trường cấu hình được phép",node_id=plain(80),config_json=plain(6000))
    alt("workflow_edit_node","Xóa một khối",node_id=plain(80),delete=flag)
    alt("workflow_load","Nạp đồ thị JSON gồm nodes, edges",workflow_json=plain(100000))
    alt("fast_edit_configure","JSON gồm fps, width, height, format, speed, original, musicVolume, subtitles, start, end",
        config_json=plain(30000),apply_all=flag)
    alt("fast_edit_action","Thao tác với hàng đang chọn",action=choice("start","cancel","export_subtitles","export_narration","reset_config"))
    alt("fast_edit_action","Mở ngăn công cụ hoặc mẫu",action=choice("open_drawer","load_preset"),target=plain(100))
    alt("download_card_action","Thao tác trên thẻ",index=number(),action=choice("episodes","follow","queue","download"))
    add("download_quality","download","Đặt chất lượng tải",True,quality=choice("best","2160","1440","1080","720","540","480","360"))


def begin(g,name,a):
    from mcp_gateway import scrub_text
    if any(j["status"]=="running" for j in g.jobs.values()):
        raise ValueError("Đang xử lý tác vụ AI khác.")
    cancel=Event()
    if name=="transcribe":
        from speech_engine import Audio, LANG, present
        from subtitle_document import read_srt
        source=g.media(a)
        model=a["model"]
        lang="" if a["language"]=="auto" else a["language"]
        owner=g.shell.speech_jobs
        if not a["item"].startswith(("audio-","video-")) or lang not in LANG:
            raise ValueError("Kiểm tra nguồn nhận dạng và ngôn ngữ.")
        if not present(owner.profile.models()/("whisper-"+model)):
            raise ValueError("Chưa cài Whisper "+model+".")
        if owner.queues["recognition"].busy:
            raise ValueError("STT đang xử lý.")
        def work():
            with TemporaryDirectory(prefix="sd-ai-stt-") as tmp:
                p=Path(tmp)/"result.srt"
                audio=Audio(owner.root,owner.profile,cancel,lambda line:progress(str(line)))
                audio.recognize(source,p,lang,model)
                audio.check()
                rows=read_srt(p.read_text("utf-8-sig"))
                if not rows:raise ValueError("Không nhận dạng được câu nào.")
                return rows
    else:
        from ai_api import translate_cues
        api=g.shell.agent.source
        if not api or not all(c.isalpha() or c in " -" for c in a["target"]):
            raise ValueError("Kiểm tra nguồn API và ngôn ngữ dịch.")
        texts=a.get("texts") or [r.text for r in completed(g,a["job_id"],"transcribe")]
        def work():
            lines=[]
            for start in range(0,len(texts),50):
                if cancel.is_set():break
                part=texts[start:start+50]
                values=translate_cues(api,[scrub_text(t) for t in part],"Translate to "+a["target"]+".")
                if len(part)!=len(values) or not all(isinstance(v,str) and v.strip() for v in values):
                    raise ValueError("Bản dịch thiếu câu.")
                lines.extend(values)
                progress(str(len(lines))+" / "+str(len(texts)))
            return lines
    jid=uuid4().hex[:12]
    job=dict(status="running",job_id=jid,kind=name,stop=cancel,result=[],progress="",source=a.get("job_id"))
    g.jobs[jid]=job
    while len(g.jobs)>30:g.jobs.pop(next(iter(g.jobs)))
    def progress(line):
        if not cancel.is_set() and g.jobs.get(jid) is job:
            job["progress"]=scrub_text(line)[:160] if name=="translate" or line.startswith(("Whisper ","CUDA ")) else "Đang nhận dạng…"
    def run():
        try:
            data=work()
            status="completed"
        except Exception:
            data=[]
            status="failed"
        def finish(_):
            if g.jobs.get(jid) is not job:return
            if cancel.is_set():job.update(status="cancelled",result=[],progress="")
            else:job.update(status=status,result=data,progress="" if data else "Không có kết quả. Kiểm tra nguồn và model.")
        try:g.ready.emit(finish,None)
        except RuntimeError:pass
    Thread(target=run,daemon=True).start()
    return dict(status="running",job_id=jid)


def completed(g,jid,kind):
    j=g.jobs.get(jid)
    if not j or j["kind"]!=kind or j["status"]!="completed":
        raise ValueError("Tác vụ không tồn tại hoặc chưa hoàn tất.")
    return j["result"]


def job_control(g,name,a,done,cancelled):
    job=g.jobs.get(a["job_id"])
    if not job:raise ValueError("Không tìm thấy tác vụ AI.")
    if name=="job_cancel" and job["status"]=="running":job["stop"].set()
    end=time.monotonic()+a.get("seconds",0)
    def poll():
        if cancelled():return
        if job["status"]=="running" and time.monotonic()<end:
            QTimer.singleShot(30,g,poll)
            return
        data={k:job[k] for k in ("job_id","status","kind","progress")}
        data["total"]=len(job["result"])
        if job["kind"]=="translate":
            data["translations"]=job["result"][:20]
        else:
            data["segments"]=[dict(start_ms=r.start,end_ms=r.end,text=r.text) for r in job["result"][:20]]
        done(data)
    poll()


def apply_job(g,a,done):
    from subtitle_document import Cue
    rows=completed(g,a["job_id"],"transcribe")
    texts=[r.text for r in rows]
    if "translation_job_id" in a:
        key=a["translation_job_id"]
        texts=completed(g,key,"translate")
        if g.jobs[key]["source"] not in (None,a["job_id"]) or len(texts)!=len(rows):
            raise ValueError("Bản dịch không khớp lượt nhận dạng.")
    offset=a.get("offset_ms",0)
    from auto_subtitles import format_subtitle_cues
    s=g.shell
    width=int(s.profile.read("stt-line-width") or 54)
    data=[(r.start+offset,r.end+offset,t) for r,t in zip(rows,texts)]
    if s.view.get("page")=="Edit Video":
        return g.editor("editor_cues",dict(cues=data,translated="translation_job_id" in a,columns=width,
                                           max_lines=a.get("max_lines",1)),done)
    cues=[Cue(*r) for r in format_subtitle_cues(data,width,max_lines=a.get("max_lines",1))]
    if not cues:raise ValueError("Không có câu hợp lệ.")
    if s.view.get("page")!="Phụ đề":raise ValueError("Hãy mở Phụ đề hoặc Edit Video.")
    s.captions.change(cues,0)
    done(dict(total=len(cues),start_ms=cues[0].start,end_ms=cues[-1].end))

def object_data(text):
    data=json.loads(text)
    if not isinstance(data,dict):raise ValueError("Cần một object JSON.")
    return data


def bounds(value,lo,hi,integer=True):
    if type(value) not in ((int,) if integer else (int,float)) or not lo<=value<=hi:
        raise ValueError(f"Giá trị phải trong khoảng {lo}–{hi}.")
    return value


def fields_for(kind):
    allowed={}
    if kind in ("text","note"):allowed["value"]=4000
    if kind=="library":allowed.update(query=150,limit=(1,10000))
    if kind=="edit":allowed.update(width=(240,7680),height=(240,7680),original_volume=(0,100))
    if kind=="convert":allowed["crf"]=(0,51)
    if kind=="condition":allowed.update(seconds=(1,86400),value=["has_subtitles","has_audio","duration_gte","file_exists","video","audio"])
    if kind.startswith("download-"):allowed["quality"]=["best","2160","1440","1080","720","540","480","360"]
    if kind=="download-episodes":allowed.update(source=["Tự nhận diện","Hongguo","Huolong"],range=160)
    if kind in ("stt","dub","review-ai"):allowed.update(language=10,model=["","base","small","medium"],reuse=bool)
    if kind in ("tts","dub","review-ai"):
        allowed["Engine" if kind=="review-ai" else "engine"]=["","windows","edge","google","capcut","vieneu","chatterbox","piper","kokoro"]
    if kind=="dub":allowed.update(original_volume=(0,100),translate=bool,local=bool)
    if kind.startswith("translate") or kind=="dub":allowed.update(Source=10,Target="vi en zh ja ko th fr de es ru id".split())
    return allowed


def configure_node(n,config):
    allowed=fields_for(n["kind"])
    if not isinstance(config,dict) or set(config)-allowed.keys():raise ValueError("Cấu hình không được phép cho khối này.")
    for k,v in config.items():
        rule=allowed[k]
        if isinstance(rule,tuple):bounds(v,*rule)
        elif isinstance(rule,list):
            if v not in rule:raise ValueError("Giá trị ngoài danh sách.")
        elif rule is bool:
            if type(v)!=bool:raise ValueError("Cần true hoặc false.")
        elif not isinstance(v,str) or len(v)>rule:raise ValueError("Văn bản không hợp lệ.")
        if k=="value":n[k]=v
        else:n["options"][k]=v


def connect(g,src,dst,port=None):
    from auto_graph import IO
    by_id={n["id"]:n for n in g["nodes"]}
    if src not in by_id or dst not in by_id:raise ValueError("Không tìm thấy khối để nối.")
    parent,n=by_id[src],by_id[dst]
    inputs,outputs=IO[n["kind"]][0],IO[parent["kind"]][1]
    if not inputs or not outputs:raise ValueError("Khối không có cổng nối.")
    ports=[v for v in inputs if v in outputs]
    if parent["kind"]=="condition":ports+=["y","n"]
    p=next(iter(ports),"f") if port in (None,"flow") else port
    if p!="f" and p not in ports:raise ValueError("Hai cổng không tương thích.")
    if p in n["inputs"]:raise ValueError("Cổng đã có kết nối.")
    n["inputs"][p]=src


def workflow(w,name,a):
    from auto_graph import IO,graph,node,ordered
    from re import fullmatch
    if w.active:raise ValueError("Quy trình đang chạy.")
    loading=name=="workflow_load"
    if loading:
        obj=object_data(a["workflow_json"])
        title=obj.get("title","Quy trình AI MCP")
        nodes=obj.get("nodes")
        edges=obj.get("edges",[])
        if not isinstance(title,str) or not 1<=len(title.strip())<=100:raise ValueError("Tên quy trình không hợp lệ.")
        if not isinstance(nodes,list) or not 1<=len(nodes)<=200 or not isinstance(edges,list) or len(edges)>1000:
            raise ValueError("Tối đa 200 khối và 1.000 kết nối.")
        g=graph(title)
        g["nodes"]=[]
        for i,row in enumerate(nodes):
            if not isinstance(row,dict):raise ValueError("Thiếu khối.")
            kind=row.get("type",row.get("kind"))
            ident=row.get("id","")
            if not isinstance(ident,str) or not fullmatch(r"[\w-]{1,80}",ident) or kind not in IO or kind=="schedule":
                raise ValueError("Kiểm tra loại và ID khối.")
            n=node(kind,i)
            n["id"]=ident
            for key in ("x","y"):n[key]=round(bounds(row.get(key,n[key]),-100000,100000,False))
            configure_node(n,row.get("config",{}))
            g["nodes"].append(n)
        for edge in edges:
            if not isinstance(edge,dict):raise ValueError("Kết nối không hợp lệ.")
            connect(g,edge.get("from"),edge.get("to"),edge.get("to_port"))
    else:
        if w.stack.currentIndex()!=4 or not w.g:raise ValueError("Hãy mở quy trình trước.")
        g=deepcopy(w.g)
        if name=="workflow_add_node":
            if a["kind"] not in IO or a["kind"] in ("schedule","start"):raise ValueError("Loại khối không hợp lệ.")
            n=node(a["kind"],len(g["nodes"]))
            configure_node(n,object_data(a["config_json"]))
            g["nodes"].append(n)
            connect(g,a["after_id"],n["id"])
        else:
            n=next((x for x in g["nodes"] if x["id"]==a["node_id"]),None)
            if not n or n["kind"] in ("start","schedule"):raise ValueError("Không thể sửa khối này.")
            if a.get("delete"):
                g["nodes"].remove(n)
                for other in g["nodes"]:
                    other["inputs"]={k:v for k,v in other["inputs"].items() if v!=n["id"]}
            else:
                if not a.get("config_json"):raise ValueError("Thiếu cấu hình.")
                configure_node(n,object_data(a["config_json"]))
    ordered(g,False)
    if loading:w.edit(g)
    else:
        w.g=g
        w.commit()
    return dict(executed=False,**workflow_info(w))


def workflow_info(w):
    from auto_graph import IO
    nodes=w.g["nodes"] if w.g and w.stack.currentIndex()==4 else []
    result=[]
    for n in nodes:
        config={k:n["options"][k] for k in fields_for(n["kind"]) if k in n["options"]}
        if n["kind"] in ("note","text"):config["value"]=n["value"][:400]
        result.append(dict(id=n["id"],type=n["kind"],inputs=n["inputs"],config=config))
    return dict(nodes=[n["kind"] for n in nodes],graph=result,
                available=sorted(set(IO)-{"schedule","start"}),busy=bool(w.active),
                options={k:list(fields_for(k)) for k in IO if fields_for(k)})


def fast(f,name,a):
    from fast_edit import TOOLS,DEFAULT
    if not f.path:raise ValueError("Chưa mở dự án Fast Edit.")
    action=a.get("action")
    if action=="cancel":
        if not f.busy:raise ValueError("Fast Edit đang rảnh.")
        f.start_stop()
        return dict(stopping=f.cancelled)
    if f.busy or f.delete_selection is not None:raise ValueError("Fast Edit đang bận.")
    if name=="fast_edit_configure":
        patch=object_data(a["config_json"])
        for key,value in patch.items():
            if key in ("width","height"):
                if bounds(value,64,7680 if key=="width" else 4320)%2:raise ValueError("Kích thước phải chẵn.")
            elif key=="fps":bounds(value,1,120)
            elif key=="speed":bounds(value,.25,4,False)
            elif key in ("original","gain"):bounds(value,0,2,False)
            elif key=="musicVolume":bounds(value,0,100)
            elif key in ("start","end"):bounds(value,0,86400,False)
            elif key=="density":bounds(value,25,100)
            elif key=="kbps":bounds(value,0,150000)
            elif key=="crf":bounds(value,0,51)
            elif key=="output_lufs":bounds(value,-24,-10,False)
            elif key=="resolution" and type(value)==int and value in (0,720,1080,1440,2160):pass
            elif key=="codec" and value in ("","h264","hevc","vp9"):pass
            elif key=="exportSpeed" and value in ("fast","balanced","quality"):pass
            elif key in ("subtitles","voice","showVideo","output_normalize","custom","gpu") and type(value)==bool:pass
            elif key=="format" and value in ("mp4","mkv","mov","webm"):pass
            else:raise ValueError("Thông số Fast Edit không được hỗ trợ.")
        for opts in ([r["options"] for r in f.records] if a["apply_all"] else [])+[f.options]:
            obj=opts|patch
            if obj.get("end") and obj["end"]<=obj.get("start",0):raise ValueError("Khoảng xuất không hợp lệ.")
        f.all.setChecked(a["apply_all"])
        f.batch_change(patch,f.tool)
        f.mark()
    elif action=="open_drawer":
        if a["target"] not in TOOLS:raise ValueError("Chọn một công cụ trong danh sách.")
        f.inspect(TOOLS.index(a["target"]))
    elif action=="load_preset":
        p=presets(f).get(a["target"])
        if not p:raise ValueError("Không tìm thấy mẫu.")
        f.apply(object_data(p.read_text("utf8")))
    elif action=="reset_config":
        f.apply(DEFAULT|{k:v for k,v in f.options.items() if k in ("engine","speaker","rate","mode","modeVoices")})
    elif action=="start":
        if not any(r.get("checked",True) for r in f.records):raise ValueError("Chưa chọn video.")
        f.start_stop()
        if not f.busy:raise ValueError("Chưa bắt đầu xử lý.")
    elif action=="export_subtitles":
        if not f.strip.cues:raise ValueError("Chưa có phụ đề.")
        QTimer.singleShot(0,f,f.save_srt)
        return dict(status="waiting_for_input")
    elif action=="export_narration":
        r=f.record() or {}
        if not r.get("result"):raise ValueError("Chưa có kết quả.")
        wav=Path(r.get("project") or r["result"]).parent/("voice.wav" if r["options"]["mode"]=="voiceover" else "Review-phim.wav")
        if not wav.is_file():raise ValueError("Chưa có giọng đọc.")
        QTimer.singleShot(0,f,lambda:f.mp3(wav))
        return dict(status="waiting_for_input")
    else:raise ValueError("Chưa hỗ trợ thao tác.")
    return dict(busy=f.busy,apply_all=f.all.isChecked(),drawer=TOOLS[f.tool],config=config(f))


def presets(f):
    return {p.stem:p for p in (f.data/"Presets").glob("*.sdtemplate") if not p.is_symlink() and p.stat().st_size<=2**20}


def config(f):
    keys="gain kbps crf output_lufs resolution codec exportSpeed custom gpu mode fps width height speed original musicVolume start end density format subtitles voice showVideo output_normalize"
    return {k:f.options[k] for k in keys.split() if k in f.options}
