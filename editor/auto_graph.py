"""SD Studio Auto. Serializable graph shared by the Qt editor and the worker."""
from datetime import datetime, timedelta
from pathlib import Path
from uuid import uuid4
import json

GROUPS = {
    "KÍCH HOẠT": "start schedule",
    "SD STUDIO · NGUỒN": "library current-project text episodes",
    "SD STUDIO · XỬ LÝ": "stt translate-local tts open-edit translate dub review-ai edit",
    "NGUỒN VÀO": "video folder srt audio project download-urls download-episodes",
    "KẾT XUẤT": "translate-srt convert render save library-save library-last",
    "XUẤT BẢN": "youtube tiktok facebook publish-api",
    "ĐIỀU KHIỂN": "condition done note",
}
NAMES = dict(zip(" ".join(GROUPS.values()).split(),
    ("Bắt đầu|Lịch chạy|Lấy từ Kho video|Dự án đang mở|Soạn văn bản|Chọn bộ và tập|STT · Tạo phụ đề|Dịch cục bộ|TTS · Tạo giọng|Đưa vào Edit|Dịch bằng nguồn AI|Lồng tiếng phim|Review phim AI|Tạo dự án Edit|Video đầu vào|Thư mục video|SRT / TXT đầu vào|Âm thanh đầu vào|Dự án Edit đầu vào|Tải nhiều video|Tải tập đã chọn|Dịch SRT đa ngôn ngữ|Chuyển mã video|Kết xuất dự án Edit|Lưu tệp đầu ra|Lưu video vào Kho|Lấy kết quả vừa lưu từ Kho|Đăng YouTube (Đang phát triển)|Đăng TikTok (Đang phát triển)|Đăng Facebook|Đăng qua API|Điều kiện|Hoàn tất|Ghi chú").split("|"), strict=True))
PUBLISH = GROUPS["XUẤT BẢN"].split()
FILES = dict(video="v",library="v",episodes="v",audio="a",srt="st",project="p",folder="v")
FILES["current-project"]="p"
PORTS = dict(zip("fvsaptc", ["Đầu vào","Video","Phụ đề","Âm thanh","Dự án","Văn bản","Điều kiện"]))
PORTS.update(y="Đúng",n="Sai",e="Tập đã chọn")
IO = {k:("f",v) for k,v in FILES.items()}
IO.update(start=("","f"),schedule=("","f"),note=("",""),text=("f","t"),stt=("vac","s"),
          tts=("tsc","a"),translate=("stc","st"),dub=("vsc","vsapt"),edit=("vsac","p"),
          render=("pc","v"),convert=("vsac","v"),save=("fvsapt","fvsapt"),condition=("fvsapt","yn"),
          done=("fvsapt",""))
IO.update({"download-urls":("f","v"),"download-episodes":("f","v"),"translate-local":("stc","st"),
           "translate-srt":("sc","s"),"review-ai":("vsc","vsapt"),"open-edit":("vsapc","p"),
           "library-save":("vc","v"),"library-last":("v","v")})
IO.update({k:("vc","fv") for k in PUBLISH})
IO.update(episodes=("f","ev"))
IO["download-episodes"]=("ef","v")
CATEGORIES=["Lồng tiếng","Review AI","Phụ đề","Giọng đọc","Dựng và xuất","Tải và lưu","Xuất bản"]
RECIPES=[]
for k,title in zip(PUBLISH[:3],["YouTube","TikTok","Facebook"]):
    if k!="facebook":continue
    RECIPES.append((6,"A–Z · Kho / đĩa → lồng tiếng → Kho → "+title,"video dub render library-save library-last "+k))
for group,k,title in [(0,"dub","lồng tiếng"),(1,"review-ai","review AI")]:
    RECIPES.extend([(group,"Kho video → "+title+" → MP4","library "+k+" render save"),
                    (group,"Thư mục → "+title+" → MP4","folder "+k+" render save"),
                    (group,"Video + SRT → "+("bản nháp review" if group else "dự án lồng tiếng"),"video srt "+k+" save"),
                    (group,"Bộ phim → tải tập → "+title,"episodes download-episodes "+k+" render save")])
RECIPES.extend([
 (2,"Video → STT → SRT/TXT","folder stt save"),
 (2,"Kho video → phụ đề dịch AI","library stt translate save"),
 (2,"Thư mục → phụ đề dịch → gắn vào video","folder stt translate convert save"),
 (2,"Thư mục → dịch phụ đề cục bộ","folder stt translate-local save"),
 (2,"SRT có sẵn → dịch AI → lưu","srt translate save"),
 (2,"Đã có SRT thì dùng lại, thiếu thì STT","folder condition save stt"),
 (3,"Văn bản → giọng cấu hình chung","text tts save"),
 (3,"Nhiều TXT → nhiều tệp giọng","srt tts save"),
 (3,"SRT → tệp giọng đọc","srt tts save"),
 (3,"Văn bản → dịch AI → tạo giọng","text translate tts save"),
 (3,"Văn bản → giọng → đưa vào Edit","text tts open-edit"),
 (4,"Video + SRT → tạo dự án Edit","video srt edit save"),
 (4,"Nhiều dự án → xuất MP4","project render save"),
 (4,"Dự án đang mở → xuất bản chụp","current-project render save"),
 (4,"Thư mục → chuyển mã MP4","folder convert save"),
 (5,"Danh sách URL → tải → lưu","download-urls save"),
 (5,"Bộ phim → tải khoảng tập","episodes download-episodes save")])
for k,name in zip(PUBLISH,["YouTube riêng tư","TikTok chỉ mình tôi","Facebook Reels","API lưu trữ của bạn"]):
    if k in ("youtube","tiktok"):continue
    for source,title in [("video","Từ đĩa"),("library","Từ kho")]:
        RECIPES.append((6,title+" → "+name,source+" "+k))

def uid():
    return uuid4().hex

def node(kind,index):
    options=schedule_options() if kind=="schedule" else {}
    if kind=="facebook":options.update(api_version="v27.0",compose_post_id="")
    if kind=="convert":options.update(quality="Cân bằng",burn_subtitles=False,use_external_audio=True)
    return dict(id=uid(),kind=kind,x=80+420*(index%4),y=80+300*(index//4),inputs={},value="",options=options)

def graph(title="Quy trình mới",recipe=""):
    nodes=[]
    def add(kind,**parents):
        n=node(kind,len(nodes))
        n["inputs"]={port:parent["id"] for port,parent in parents.items()}
        nodes.append(n)
        return n

    begin=add("start")
    if recipe=="folder condition save stt":
        source=add("folder",f=begin)
        test=add("condition",v=source)
        test["value"]="has_subtitles"
        existing=add("save",s=test)
        existing["branches"]={"s":"y"}
        missing=add("stt",v=test)
        missing["branches"]={"v":"n"}
        add("done",s=existing,f=missing)
    elif recipe:
        parent=begin
        video=None
        for k in (recipe+" done").split():
            if k in FILES:
                parent=add(k,f=begin)
                if k in ("video","folder","library"):video=parent
            elif k in ("edit","dub","review-ai","convert") and video and parent["kind"] in ("srt","translate","translate-srt"):
                parent=add(k,v=video,s=parent)
                if k=="convert":parent["options"].update(burn_subtitles=True,use_external_audio=False)
            else:
                common=[p for p in IO[k][0] if p in IO[parent["kind"]][1]]
                port=common[0] if common else "f"
                if k=="save":
                    if parent["kind"] in ("dub","review-ai","edit"):port="p"
                    if parent["kind"]=="translate":port="s"
                if k=="tts" and parent["kind"]=="srt":port="s"
                if k=="done" and parent["kind"] in PUBLISH and parent["kind"]!="publish-api":port="v"
                parent=add(k,**{port:parent})
    return dict(id=uid(),title=title,nodes=nodes,folder="")


def executable_graph(g,trigger_ids=None,stop_at=None):
    """Restrict a run to the selected triggers and optional target's ancestors."""
    from copy import deepcopy
    result=deepcopy(g)
    nodes=ordered(result,False)
    keep=set()
    # Older templates chained subtitle files behind videos, creating a Cartesian product.
    for s in nodes:
        if s["kind"]!="srt" or list(s["inputs"])!=["f"]:continue
        v=next((v for v in nodes if v["id"]==s["inputs"]["f"] and v["kind"] in ("video","folder","library")),None)
        if not v:continue
        uses=[t for t in nodes if s["id"] in t["inputs"].values()]
        if uses and all(t["kind"] in ("edit","dub","review-ai","convert") and len(t["inputs"])==1 for t in uses):
            s["inputs"]=dict(v["inputs"])
            for t in uses:t["inputs"]={"v":v["id"],"s":s["id"]}
    for n in nodes:
        if n["kind"] in ("start","schedule"):
            if trigger_ids is None or n["id"] in trigger_ids:keep.add(n["id"])
        elif keep.intersection(n["inputs"].values()):keep.add(n["id"])
    if stop_at:
        if stop_at not in keep:raise ValueError("Khối được chọn chưa nối vào quy trình đang chạy.")
        required={stop_at}
        for n in reversed(nodes):
            if n["id"] in required:required.update(n["inputs"].values())
        keep.intersection_update(required)
    result["nodes"]=[n for n in nodes if n["id"] in keep]
    for n in result["nodes"]:
        n["inputs"]={p:j for p,j in n["inputs"].items() if j in keep}
    if not any(n["kind"] not in (*FILES,"text","start","schedule","condition","done") for n in result["nodes"]):
        raise ValueError("Nối nguồn dữ liệu với tác vụ cần chạy.")
    return result


def schedule_options():
    return dict(enabled=True,Mode="daily",MinuteOfDay=540,Days=127,Minutes=1,unit="days",
                start_at=datetime.now().isoformat(timespec="seconds"),runs=[])


def legacy(items,title):
    g=graph(title)
    g["nodes"]=[]
    for i,r in enumerate(items):
        n=node(r["Kind"],i)
        n.update(id=r["Id"],x=r.get("X",0),y=r.get("Y",0),value=r.get("Value") or "")
        if r.get("Parent"):n["inputs"]["f"]=r["Parent"]
        for p,v in (r.get("Inputs") or {}).items():
            if v:n["inputs"][next(key for key,s in PORTS.items() if s==p)]=v
        if r.get("CaptionParent"):n["inputs"]["s"]=r["CaptionParent"]
        if n["kind"] in PUBLISH+["review-ai","schedule","translate-local"] and n["value"]:
            n["options"]=json.loads(n["value"])
            n["value"]=""
        if n["kind"] in ("translate","translate-srt") and "|" in n["value"]:
            n["options"]["Target"]=n["value"].split("|")[-1]
        g["nodes"].append(n)
    return g

def ordered(g,validate=True):
    nodes={n["id"]:n for n in g["nodes"]}
    if len(nodes)!=len(g["nodes"]) or len(nodes)>200:raise ValueError("Mã khối trùng hoặc quá 200 khối.")
    if not any(n["kind"] in ("start","schedule") for n in nodes.values()):raise ValueError("Thêm Bắt đầu hoặc Lịch chạy.")
    seen=set()
    result=[]
    types={}
    for i in range(len(nodes)):
        n=next((n for key,n in nodes.items() if key not in seen and all(j in seen for j in n["inputs"].values())),None)
        if n is None:raise ValueError("Có vòng lặp hoặc thiếu khối nguồn.")
        k=n["kind"]
        if k not in IO:raise ValueError("Khối không hỗ trợ · "+str(k))
        seen.add(n["id"])
        if k=="note":continue
        available=set()
        for p,j in n["inputs"].items():
            if j not in types or p not in PORTS:raise ValueError("Dây nối không hợp lệ.")
            if validate and p!="f" and not (p=="c" and nodes[j]["kind"]=="condition") and p not in types[j]:raise ValueError(NAMES[k]+" · Thiếu "+PORTS[p])
            available.update(types[j])
        types[n["id"]]=available.union(IO[k][1])
        if k=="condition":
            types[n["id"]].add("c")
            if n["value"] in ("","srt","has_subtitles"):types[n["id"]].add("s")
        result.append(n)
        if not validate:continue
        if not n["inputs"] and k not in ("start","schedule"):raise ValueError(NAMES[k]+" chưa nối.")
        needs=IO[k][0].replace("c","")
        if needs and "f" not in needs and not available.intersection(needs):raise ValueError(NAMES[k]+" · Thiếu đầu vào phù hợp.")
        value=n["value"].strip()
        if k=="youtube" and n["options"].get("PublishAt"):
            if n["options"].get("Privacy","private")!="private" or datetime.fromisoformat(n["options"]["PublishAt"]).astimezone()<=datetime.now().astimezone():
                raise ValueError("Hẹn đăng YouTube cần thời điểm tương lai và quyền riêng tư.")
        if k=="library-last" and not any(nodes[j]["kind"]=="library-save" for j in n["inputs"].values()):
            raise ValueError("Lưu video vào Kho trước khi lấy kết quả.")
        if k=="episodes" and (n["options"].get("series") or not value or value.startswith("https://") or not Path(value.splitlines()[0]).is_file()):
            o=n["options"]
            if not value or not 1<=int(o.get("first",1))<=int(o.get("last",10))<=10000:
                raise ValueError("Nhập mã hoặc link bộ phim và kiểm tra khoảng tập từ 1 đến 10.000.")
            continue
        if k=="download-episodes" and "e" in available:continue
        if k=="library":
            mode=n["options"].get("selection_mode","selected")
            if mode not in ("filter","selected"):raise ValueError("Cách chọn nguồn Kho không hợp lệ.")
            if mode=="filter":
                if not 1<=int(n["options"].get("limit",10))<=10000:
                    raise ValueError("Số video lấy từ Kho phải từ 1 đến 10.000.")
                continue
            paths=value.splitlines()
            if not 1<=len(paths)<=10000:raise ValueError("Kho video · Chọn từ 1 đến 10.000 tệp.")
            for path in paths:
                if Path(path).suffix.lower()[1:] not in "mp4 mkv mov avi webm ts flv m4v 3gp m2ts mpeg mpg rnv".split() or not Path(path).is_file():
                    raise ValueError("Nguồn đã chọn trong Kho không còn hợp lệ: "+Path(path).name+". Hãy chọn lại.")
        elif k in FILES:
            paths=value.splitlines()
            if not paths or not all(Path(x).is_dir() if k=="folder" else Path(x).is_file() for x in paths):
                raise ValueError(NAMES[k]+" · Chọn lại nguồn trên máy.")
        if k in ("text","download-urls","download-episodes") and not value:raise ValueError(NAMES[k]+" · Chưa nhập nội dung.")
    return result

def next_time(o,now=None):
    now=now or datetime.now()
    mode=o.get("Mode","daily")
    if mode=="interval":
        if o.get("start_at") and not o.get("last_run_at"):
            return datetime.fromisoformat(o["start_at"])
        unit=o.get("unit","minutes")
        if unit not in ("seconds","minutes","hours","days"):raise ValueError("Đơn vị lặp không hợp lệ.")
        start=datetime.fromisoformat(o["last_run_at"]) if o.get("last_run_at") else now
        return start+timedelta(**{unit:max(1,int(o.get("Minutes",60)))})
    if mode=="dates":
        return min((datetime.fromisoformat(t) for t in o["runs"] if datetime.fromisoformat(t)>now),default=None)
    if mode=="once":return datetime.strptime(o["At"],"%Y-%m-%d %H:%M")
    t=now.replace(hour=0,minute=0,second=0,microsecond=0)+timedelta(minutes=o.get("MinuteOfDay",540))
    for i in range(8):
        if t>now and (mode=="daily" or o.get("Days",127)&(1<<((t.weekday()+1)%7))):return t
        t+=timedelta(days=1)
    raise ValueError("Chọn ngày chạy.")

def _schedule_date(value):
    try:
        stamp=datetime.fromisoformat(str(value))
        if stamp.tzinfo is not None:
            stamp=stamp.astimezone().replace(tzinfo=None)
        return stamp
    except (ValueError,TypeError,OverflowError,OSError):
        return None


def plan_time(o,now):
    """Return the first unconsumed trigger, including missed times on the same day."""
    if not o.get("enabled",True):return None
    mode=o.get("Mode","daily")
    if mode=="interval":
        last=_schedule_date(o.get("last_run_at"))
        if last is None:
            return _schedule_date(o.get("start_at")) or now
        return next_time(dict(o,last_run_at=last.isoformat()),now)
    if mode=="dates":
        done=set(o.get("completed_runs",[]))
        return min((stamp for v in o.get("runs",[]) if v not in done
                    and (stamp:=_schedule_date(v)) is not None),default=None)
    if mode in ("daily","weekly"):
        minute=o.get("MinuteOfDay",540)
        today=now.replace(hour=minute//60,minute=minute%60,second=0,microsecond=0)
        matches=mode=="daily" or o.get("Days",127)&(1<<((now.weekday()+1)%7))
        if matches and o.get("last_run_date")!=str(now.date()):return today
    return next_time(o,now)


def mark_schedule(o,now):
    if o.get("Mode")=="interval":
        o["last_run_at"]=now.isoformat(timespec="seconds")
    elif o.get("Mode")=="dates":
        done=set(o.get("completed_runs",[]))
        done.update(v for v in o["runs"] if (stamp:=_schedule_date(v)) is not None and stamp<=now)
        o["completed_runs"]=sorted(done)
    else:
        o["last_run_date"]=str(now.date())


def schedule_key(g):
    """Coordinates, title and last execution stamps are not a new scheduled job."""
    rows=[]
    for node in g["nodes"]:
        if node["kind"]=="note":continue
        row={k:v for k,v in node.items() if k not in ("x","y")}
        if node["kind"]=="schedule":
            row["options"]={k:v for k,v in node["options"].items()
                            if k not in ("last_run_at","last_run_date","completed_runs","last_run")}
        rows.append(row)
    return json.dumps([g.get("folder",""),rows],sort_keys=True,ensure_ascii=False)
