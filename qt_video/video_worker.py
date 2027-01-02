"""Video requests run in a separate Python process. JSON stays compatible with older workspaces."""
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from threading import RLock
from urllib.parse import urlsplit
from uuid import uuid4

from profile_store import atomic
from huolong_region import RegionStore, RegionError
from video_sources import Catalog, platform, validate, transfer, links, SERIES

DONE, ERROR, WAIT, BUSY, STOP = "Hoàn tất", "Lỗi", "Đang chờ", "Đang tải", "Đã dừng"
QUALITY = {"best":"Cao nhất nền tảng cung cấp","2160":"4K · 2160p","1440":"2K · 1440p",
           "1080":"Full HD · 1080p","720":"HD · 720p","540":"540p","480":"SD · 480p","360":"360p"}
JOBS, DIRECT, PENDING = "film-queue.json", "direct-links.json", "hongguo-series-queue.json"


def state_folder():
    test = Path(os.getenv("SD_STUDIO_QT_VIDEO_TEST_STATE", ""))
    from studio_preferences import profile_home
    return test if test.is_absolute() else profile_home()


def clean(value):
    return re.sub(r'[\x00-\x1f<>:"/\\|?*]', "_", value.strip())[:76].rstrip(". ") or "Video"


def series_path(root,source,title,sid,suffix,web=False):
    """Keep platform and identifier even when the Windows path needs shortening."""
    def component(value,n):
        text=clean(value)[:n].rstrip(". ") or "Video"
        return "_"+text if re.match(r"^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(\.|$)",text,re.I) else text
    base=root/component(source,32)
    identifier=f" [{sid}]" if re.fullmatch(r"[\w-]{1,40}",sid,re.ASCII) else ""
    if web:identifier=" · Bản web"+identifier
    room=226-len(str(base).encode("utf-16-le"))//2-len(identifier+suffix)
    if room<10:raise ValueError("Thư mục tải quá dài. Hãy chọn đường dẫn ngắn hơn.")
    size=min(76,room//2)
    while size>1 and len(title[:size].encode("utf-16-le"))>room:size-=1
    label=component(title,size)
    return base/(label+identifier)/(label+suffix+".mp4")


def title(j):
    return re.sub(r" - (?:Tập \d+(?: - Xem trước)?|S\d+E\d+ \[\d+\])$", "", Path(j["Path"]).stem)


def group(j):
    if j.get("GroupKey"):
        return j["GroupKey"]
    url = j["Url"]
    name = platform(url)
    u = urlsplit(url)
    parts = u.path.split("/")
    if name in ("Hongguo","Anime","Phim truyền hình","MangoTV") and len(parts)>2:
        return name+":"+parts[2]
    if name in ("Huolong","WeTV","DramaBox") and len(parts)>3:
        return name+":"+(parts[3].split("_")[0] if name=="DramaBox" else parts[3])
    if name=="iQIYI":
        return name+":"+(u.query[9:] if u.query.startswith("r_series=") else parts[-1].split("-")[-1])
    if title(j)!=Path(j["Path"]).stem:
        return name+":"+title(j)
    return "Video:"+url


def key(s):
    return (s.get("Source") or "Hongguo")+":"+s["SeriesId"]


def occupied(pending, jobs):
    return {key(s) for s in pending} | {group(j) for j in jobs if j["Status"]!=DONE}


def limit(pending, jobs):
    if len(occupied(pending,jobs))>5:
        raise ValueError("Hàng đợi đã đủ 5 vị trí.")


def public(j):
    return dict(url=j["Url"],path=j["Path"],status=j["Status"],error=j.get("Error") or "")


@contextmanager
def lease(root, read):
    import _winapi
    for attempt in range(14):
        try:
            handle = _winapi.CreateFile(str(root/"film-queue.lock"),0xc0000000,0,0,4,128,0)
            break
        except OSError as exc:
            if exc.winerror!=32:
                raise
            if read:
                yield False
                return
            if attempt==13:
                raise ValueError("Hàng đợi đang được xử lý. Vui lòng chờ tập hiện tại.") from exc
            time.sleep(.04)
    try:
        yield True
    finally:
        _winapi.CloseHandle(handle)


class Worker:
    def __init__(self, release, response):
        self.root = state_folder()
        self.root.mkdir(parents=True,exist_ok=True)
        self.response = response
        self.release = release
        self.lock = RLock()
        self.parallel = self.number("video-parallel",3,10)
        self.scan = self.number("video-scan-limit",100,500)
        self.translate = self.setting("video-translate-titles")!="0"
        quality = self.setting("download-quality").lower().rstrip("p")
        self.quality = quality if quality in QUALITY else "best"
        folder = Path(self.setting("video-download"))
        self.output = folder if folder.is_absolute() else self.root/"Output"
        self.region = RegionStore(self.root)
        self.web = self.setting("hongguo-public-web")=="1"
        self.other_queue = {}
        self.catalog = Catalog(release,self.root,self.translate,self.scan)

    def setting(self, key):
        path = self.root/(key+".txt")
        return path.read_text("utf-8-sig").strip() if path.is_file() else ""

    def number(self, key, default, maximum):
        try:
            return min(maximum,max(1,int(self.setting(key))))
        except ValueError:
            return default

    def append(self, name, text):
        try:
            with self.lock, (self.root/name).open("a",encoding="utf8") as f:
                f.write(text+"\n")
        except OSError:
            pass

    def log(self, text):
        self.append("video-download-log.txt",datetime.now().strftime("%H:%M:%S · ")+text)

    def progress(self, url, text):
        from transfer_metrics import progress_event
        self.append(str(self.response)+".progress",json.dumps(progress_event(url,text)))

    def save(self, name, rows):
        # Keep the other provider's entries intact when clearing or rewriting this queue.
        if name in (JOBS,PENDING):
            rows=rows+self.other_queue.get(name,[])
        data = json.dumps(rows,ensure_ascii=False,separators=(",",":")).encode()
        if len(data)>(10 if name in (JOBS,DIRECT) else 1)*1048576:
            raise ValueError("Danh sách quá lớn.")
        atomic(self.root/name,data)

    def load(self, name, recover=True):
        path = self.root/name
        if not path.exists():
            return []
        if path.stat().st_size>(10 if name in (JOBS,DIRECT) else 1)*1048576:
            raise ValueError("Danh sách quá lớn.")
        rows = json.loads(path.read_text("utf-8-sig"))
        if not isinstance(rows,list) or not all(isinstance(j,dict) for j in rows):
            raise ValueError("Dữ liệu không hợp lệ.")
        if name in (JOBS,PENDING):
            visible,hidden=[],[]
            for entry in rows:
                source=platform(entry["Url"]) if name==JOBS else entry.get("Source") or "Hongguo"
                separate=source=="Hongguo" and bool(entry.get("PublicWeb"))!=self.web
                (hidden if separate else visible).append(entry)
            self.other_queue[name]=hidden
            rows=visible
        if name in (JOBS,DIRECT):
            changed = False
            for j in rows:
                file = Path(j["Path"])
                if not file.is_absolute() or links(j["Url"])!=[j["Url"]]:
                    raise ValueError("Mục tải không hợp lệ.")
                if j["Status"]==BUSY and recover:
                    j.update(Status=DONE if file.is_file() and file.stat().st_size else STOP,Error="")
                    changed = True
                if j["Status"]==DONE and not file.is_file():
                    j.update(Status=ERROR,Error="Tệp đã tải không còn trên ổ đĩa. Có thể tải lại.")
                    changed = True
            if changed and recover:
                self.save(name,rows)
        return rows

    def request(self,r):
        a = r["action"]
        # Following a series always checks the full catalogue, even in web download mode.
        self.catalog.hongguo_web = self.web and (a=="episodes" or a.startswith("queue"))
        if a=="download-settings":
            return dict(quality=self.quality,parallel=self.parallel,scanLimit=self.scan,translateTitles=self.translate,hongguoWeb=self.web,
                        qualities=[dict(id=k,label=v) for k,v in QUALITY.items()])
        if a=="download-settings-save":
            p,n = int(r["parallel"]),int(r["scanLimit"])
            web=r.get("hongguoWeb",self.web)
            if not isinstance(web,bool) or not 1<=p<=10 or not 1<=n<=500 or r["quality"] not in QUALITY or not isinstance(r["translateTitles"],bool):
                raise ValueError("Cấu hình tải không hợp lệ.")
            for k,v in {"download-quality":r["quality"],"video-parallel":p,"video-scan-limit":n,
                        "video-translate-titles":int(r["translateTitles"]),"hongguo-public-web":int(web)}.items():
                atomic(self.root/(k+".txt"),str(v).encode())
            return {}
        if a=="log":
            path=self.root/"video-download-log.txt"
            if not path.is_file():return dict(lines=[])
            with path.open("rb") as f:
                offset=max(0,os.fstat(f.fileno()).st_size-1048576)
                f.seek(offset)
                if offset:f.readline(1048576)
                return dict(lines=f.read(1048576).decode("utf-8-sig","replace").splitlines()[-1000:])
        if a.endswith("-page") or a in ("translate-search","episodes"):
            self.log("Đang lấy danh sách video…")
            if a=="episodes" and r.get("source")=="Huolong":
                self.region.guard(r["address"],whole=True)
            from catalog_pages import confirmed_counts
            data=self.region.page(self.catalog,r) if a=="huolong-page" else self.catalog.query(r)
            if a=="episodes" or a.endswith("-page") and a not in ("source-page","link-page","douyin-page","bili-page","xhs-page"):
                if a=="episodes" and self.web and r.get("source")=="Hongguo":
                    data["publicWeb"]=True
                else:
                    confirmed_counts(self.catalog.root,r,data)
                data["cacheHit"]=getattr(self.catalog,"cache_hit",False)
            if a=="huolong-page":
                if data["regionExcluded"]:
                    self.log(f"Hỏa Long · Giới hạn khu vực · {data['regionExcluded']} bộ")
            self.log(f"{a} · {len(data.get('series',data.get('episodes',[])))} mục")
            return data
        if a=="follow-list":
            return dict(series=[dict(item,source=source) for source in SERIES
                                for item in self.favorite(dict(action="favorites",source=source))["series"]])
        if a in ("follow-updates","follow-seen"):
            with lease(self.root,a=="follow-updates"):
                updates=[]
                for source,slug in SERIES.items():
                    name=slug+"-favorites.json"
                    rows=self.load(name)
                    changed=False
                    for item in rows:
                        sid=item.get("SeriesId") or item.get("Id")
                        for event in item.get("Updates",[]):
                            if a=="follow-seen" and (not r.get("key") or r["key"]==event["key"]):
                                event["seen"]=True
                                changed=True
                            updates.append({**event,"source":source,"id":sid,"title":item["Title"],"address":item["Address"],**event.get("related",{})})
                    if changed:self.save(name,rows)
                return dict(updates=sorted(updates,key=lambda x:x["time"],reverse=True))
        if a=="follow-refresh":
            source=r["source"]
            name=SERIES[source]+"-favorites.json"
            field="SeriesId" if source=="Hongguo" else "Id"
            def find(rows):
                match=next((s for s in rows if s[field]==r["id"]),None)
                if not match:raise ValueError("Phim đã bỏ theo dõi.")
                return match
            before=find(self.load(name))
            # Never keep the queue locked while waiting for a remote catalogue.
            episodes=self.catalog.query(dict(action="episodes",refresh=True,source=source,
                id=r["id"],address=before["Address"],title=before["Title"]))["episodes"]
            if not episodes:raise ValueError("Nguồn chưa trả danh sách tập.")
            ids=sorted({str(e.get("season") or 1)+":"+str(e.get("episode") or e["number"]) for e in episodes})
            seasons=len({key.split(":")[0] for key in ids})
            metadata={}
            if r.get("discover"):
                from follow_discovery import discover
                metadata=discover(Catalog(self.release,self.root,False,self.scan),source,r["id"],before)
            with lease(self.root,False):
                rows=self.load(name)
                item=find(rows)
                if item.get("Followed")!=before.get("Followed"):raise ValueError("Danh sách theo dõi đã thay đổi.")
                added=len(set(ids)-set(item["EpisodeIds"])) if item.get("EpisodeIds") else max(0,len(ids)-int(item.get("Episodes") or len(ids)))
                previous=item.get("Details",{})
                details={**previous,**metadata}
                if "related" in metadata:
                    old={x["id"] for x in previous.get("related",[])}
                    if "related" in previous:
                        for related in metadata["related"]:
                            if related["id"] not in old:
                                event=dict(key=uuid4().hex,added=related.get("episodes") or 0,time=time.time(),seen=False,related=related)
                                item["Updates"]=(item.get("Updates",[])+[event])[-20:]
                if r.get("discover"):
                    details.setdefault("related",[])
                    item["Details"]=details
                    item["Original"]=details["original"]
                if added:
                    events=item.get("Updates",[])[-19:]
                    events.append(dict(key=uuid4().hex,added=added,time=time.time(),seen=False))
                    item["Updates"]=events
                item.update(Episodes=len(ids),EpisodeIds=ids,Seasons=seasons)
                self.save(name,rows)
            return dict(episodes=len(ids),seasons=seasons,added=added,**details)
        if a=="links-validate":
            urls=links(r["text"])
            if not urls:
                raise ValueError("Không tìm thấy đường dẫn HTTP(S).")
            skipped=0
            allowed=[]
            for url in urls:
                try:self.region.guard(url)
                except RegionError:skipped+=1
                else:allowed.append(url)
            if not allowed:raise RegionError()
            urls=allowed
            names={platform(url) for url in urls[:self.scan]}
            folder=self.output
            if len(names)==1:
                source=names.pop()
                folder/= "Mạn kịch" if source=="Manju" else source
            return dict(links=urls[:self.scan],regionExcluded=skipped,omitted=max(0,len(urls)-self.scan),quality=self.quality,folder=str(folder))
        if a=="manju-summary":
            msg=f"Đã tải {r['done']} video vào Kho video · {r['failed']} lỗi."
            self.log(msg)
            return dict(message=msg)
        if a=="manju-link":
            url=r["url"]
            if platform(url)!="Manju" or links(url)!=[url] or urlsplit(url).scheme!="https" or urlsplit(url).port not in (None,443):
                raise ValueError("Nhập link chia sẻ HTTPS của Mạn kịch.")
            file=self.output/"Mạn kịch"/(datetime.now().strftime("Video %Y%m%d-%H%M%S-")+uuid4().hex[:8]+".mp4")
            j=self.job(url,file)
            if r.get("quality") in QUALITY:
                j["Quality"]=r["quality"]
            self.progress(url,"start")
            warning=self.fetch(j)
            return dict(path=str(file),warning=warning)
        if a=="follow-remove":
            with lease(self.root,False):
                selected={(e["source"],str(e["id"])) for e in r["items"]}
                for source in {name for name,_ in selected}:
                    name=SERIES[source]+"-favorites.json"
                    rows=self.load(name)
                    keep=[e for e in rows if (source,str(e.get("SeriesId") or e.get("Id"))) not in selected]
                    if len(rows)!=len(keep):self.save(name,keep)
            return {}
        with lease(self.root,a=="queue") as recover:
            if a in ("favorites","favorite-toggle"):
                return self.favorite(r)
            if a=="download-next":
                return self.batch(r)
            return self.queue(r,recover)

    def favorite(self,r):
        source=r["source"]
        name=SERIES[source]+"-favorites.json"
        rows=self.load(name)
        field="SeriesId" if source=="Hongguo" else "Id"
        if r["action"]=="favorites":
            return dict(series=[dict(id=s[field],title=s["Title"],original=s.get("Original",""),address=s["Address"],cover=s.get("Cover"),
                                     **{k:v for k,v in s.get("Details",{}).items() if k in ("completion","score","related","part")},
                                     episodes=s.get("Episodes",0),seasons=s.get("Seasons",1),followed=s.get("Followed",0)) for s in rows])
        prev=next((s for s in rows if s[field]==r["id"]),None)
        if prev:
            rows.remove(prev)
        elif not r.get("removeOnly"):
            validate(source,r["id"],r["address"],r["title"])
            rows.append({field:r["id"],"Title":r["title"],"Original":r.get("original",""),"Cover":r.get("cover",""),"Address":r["address"],
                         "Episodes":int(r.get("episodes") or 0),"Followed":621355968000000000+time.time_ns()//100})
        self.save(name,rows)
        return dict(added=not prev and not r.get("removeOnly"),count=len(rows))

    def job(self,url,path,seconds=0,group_key=""):
        return dict(Url=url,Path=str(path),ExpectedSeconds=float(seconds or 0),GroupKey=group_key,
                    Status=WAIT,Quality=self.quality,PublicWeb=self.web and platform(url)=="Hongguo",
                    RequireFull=bool(group_key) or platform(url)=="Hongguo",Error="")

    def plan(self,s,jobs):
        source=s.get("Source") or "Hongguo"
        if source=="Huolong":self.region.guard(s["Address"],whole=True)
        rows=self.catalog.episodes(source,s["SeriesId"],s["Address"],s["Title"])
        numbers=set(s.get("Numbers") or [])
        if not rows or numbers.difference(e["number"] for e in rows):
            raise ValueError("Danh sách tập đã thay đổi. Vui lòng chọn lại.")
        seen={j["Url"] for j in jobs}
        used={Path(j["Path"]) for j in jobs}
        additions=[]
        for e in rows:
            n,url=e["number"],e["address"]
            if url in seen or numbers and n not in numbers:
                continue
            name=clean(s["Title"])
            if source=="Anime":
                name+=" [Dub]" if url.endswith("mode=dub") else " [Sub]"
            suffix=f" - Tập {n:03}"
            if source=="Phim truyền hình":
                m=re.search(r"season=(\d+)&episode=(\d+)",url)
                suffix=f" - S{int(m[1]):02}E{int(m[2]):02} [{s['SeriesId']}]"
            file=series_path(self.output,source,name,s["SeriesId"],suffix,self.web and source=="Hongguo")
            if file in used or file.exists():
                continue
            used.add(file)
            seen.add(url)
            additions.append(self.job(url,file,e.get("durationSeconds"),key(s)))
        return additions

    def queue(self,r,recover):
        a=r["action"]
        pending=self.load(PENDING)
        jobs=self.load(JOBS,recover)
        if a=="queue":
            return dict(positionCount=len(occupied(pending,jobs)),
                series=[dict(id=s["SeriesId"],title=s["Title"],cover=s.get("Cover"),address=s["Address"],
                             source=s.get("Source"),numbers=s.get("Numbers")) for s in pending],
                jobs=[dict(**public(j),quality=j.get("Quality"),source=platform(j["Url"]),
                           groupKey=group(j),groupTitle=title(j)) for j in jobs])
        if a in ("links-add","links-plan"):
            return self.link_plan(r,pending,jobs)
        target=r.get("source","Hongguo")+":"+r.get("id","")
        selected=[s for s in pending if key(s)==target]
        if a=="queue-add":
            if r["source"]=="Huolong":self.region.guard(r["address"],whole=True)
            validate(r["source"],r["id"],r["address"],r["title"])
            nums=list(dict.fromkeys(int(n) for n in r.get("numbers") or []))
            if any(not 1<=n<=10000 for n in nums):
                raise ValueError("Số tập không hợp lệ.")
            s=dict(Source=None if r["source"]=="Hongguo" else r["source"],Title=r["title"],SeriesId=r["id"],
                   Numbers=nums,Address=r["address"],Cover=r.get("cover",""),PublicWeb=self.web and r["source"]=="Hongguo")
            limit(pending+[s],jobs)
            if selected:
                if r.get("direct"):
                    old=selected[0].get("Numbers")
                    s["Numbers"]=sorted(set(old+nums)) if old and nums else []
                pending[pending.index(selected[0])]=s
            elif any(group(j)==target for j in jobs):
                extra=self.plan(s,jobs)
                limit(pending,jobs+extra)
                self.save(JOBS,jobs+extra)
                return dict(added=len(extra),message=f"Đã thêm {len(extra)} tập mới.")
            else:
                pending.append(s)
            self.save(PENDING,pending)
            return dict(count=len(pending),message="Đã thêm vào hàng đợi: "+s["Title"])
        if a=="queue-remove":
            for s in selected:
                pending.remove(s)
            self.save(PENDING,pending)
            return dict(removed=len(selected),count=len(pending))
        if a=="queue-plan":
            errors=[]
            planned=0
            for s in selected if r.get("id") else pending.copy():
                try:
                    extra=self.plan(s,jobs)
                except Exception as exc:
                    errors.append(s["Title"]+": "+str(exc))
                    continue
                jobs.extend(extra)
                planned+=len(extra)
                pending.remove(s)
            self.save(JOBS,jobs)
            self.save(PENDING,pending)
            folders={Path(j["Path"]).parent for j in jobs if group(j)==target}
            folder=next(iter(folders)) if len(folders)==1 else self.output
            return dict(planned=planned,existing=[public(j) for j in jobs if group(j)==target and j["Status"] in (DONE,ERROR)],
                        parallel=self.parallel,quality=self.quality,folder=str(folder),errors=errors,remaining=len(pending))
        prior_jobs=jobs.copy()
        if a=="queue-clear":
            self.save(PENDING,[])
            jobs.clear()
        elif a=="queue-remove-group":
            jobs=[j for j in jobs if group(j)!=r["groupKey"]]
        elif a in ("queue-retry","queue-remove-job"):
            j=next((j for j in jobs if j["Url"]==r["url"] and j["Path"]==r["path"]),None)
            if not j:
                raise ValueError("Không tìm thấy tác vụ tải.")
            if a=="queue-retry":
                if j["Status"] not in (STOP,ERROR):
                    raise ValueError("Tác vụ chưa thể thử lại.")
                j.update(Status=WAIT,Error="")
            else:
                jobs.remove(j)
        else:
            raise ValueError("Lệnh video không hợp lệ.")
        self.save(JOBS,jobs)
        from video_sources import clear_fragments
        retained={id(job) for job in jobs}
        for removed in prior_jobs:
            if id(removed) not in retained and removed.get("Path") and removed.get("Url"):
                try:clear_fragments(removed)
                except OSError:pass
        return dict(count=len(jobs))

    def link_plan(self,r,pending,jobs):
        urls=links(r["text"])
        if not urls:
            raise ValueError("Không tìm thấy đường dẫn HTTP(S).")
        if len(urls)>self.scan:
            raise ValueError("Vượt giới hạn quét đã đặt.")
        enqueue=r["action"]=="links-add" or r.get("enqueue")
        history=self.load(DIRECT)
        known={j["Url"] for j in history+jobs if j["Status"]==DONE}
        used={Path(j["Path"]) for j in jobs+history}
        extra=[]
        for i,url in enumerate(urls,1):
            self.region.guard(url)
            if url in known:
                continue
            if enqueue and any(j["Url"]==url for j in jobs):
                raise ValueError("Video đã có trong hàng đợi.")
            name=platform(url)
            if r.get("output"):
                path=Path(r["output"])
                if len(urls)>1:
                    path/=f"Video - {i:03}.mp4"
                if not path.is_absolute() or path.suffix.lower()!=".mp4" or path in used or path.exists():
                    raise ValueError("Đường dẫn MP4 không hợp lệ hoặc đã tồn tại.")
            else:
                token=urlsplit(url).path.rstrip("/").split("/")[-1].split(".")[0]
                if not re.fullmatch(r"[\w-]{6,40}",token):
                    token=uuid4().hex[:12]
                label=clean((r.get("title") if len(urls)==1 else "") or name)
                if r["action"]=="links-add" and name=="BiliBili":
                    part=re.search(r"[?&]p=(\d+)",url)
                    token+="-p"+(part[1] if part else "1")
                path=self.output/name/f"{label} [{token}].mp4"
                if path in used or path.exists():
                    path=path.with_stem(path.stem+"-"+uuid4().hex[:8])
            used.add(path)
            extra.append(self.job(url,path,r.get("duration") if len(urls)==1 else 0))
        if not extra:
            return dict(added=0,items=[])
        if enqueue:
            limit(pending,jobs+extra)
            self.save(JOBS,jobs+extra)
        else:
            self.save(DIRECT,[j for j in history if j["Status"]==DONE]+extra)
        return dict(added=len(extra),quality=self.quality,parallel=self.parallel,
                    platforms=list(dict.fromkeys(platform(j["Url"]) for j in extra)),
                    folder=str(Path(extra[0]["Path"]).parent if len(extra)==1 else self.output),
                    items=[dict(url=j["Url"],path=j["Path"]) for j in extra])

    def fetch(self,j):
        url=j["Url"]
        self.region.guard(url)
        try:
            warning=transfer(self.release,j,lambda text:self.progress(url,text))
        except RegionError:
            self.region.record(url,True)
            raise
        if platform(url)=="Huolong":self.region.record(url,False)
        self.append("video-history.txt",j["Path"])
        self.log("Đã tải "+Path(j["Path"]).name)
        return warning

    def batch(self,r):
        name=DIRECT if r.get("directLinks") else JOBS
        jobs=self.load(name)
        urls=set((r.get("episodeUrls") or "").splitlines())
        paths=set((r.get("outputPaths") or "").splitlines())
        retry=r.get("retryPath")
        ready=[j for j in jobs if (not r.get("groupKey") or group(j)==r["groupKey"])
               and (not urls or j["Url"] in urls) and (not paths or j["Path"] in paths)
               and (j["Status"]==ERROR and j["Path"]==retry if retry else j["Status"] in (STOP,WAIT))]
        ready.sort(key=lambda j:j["Status"]!=STOP)
        selected=ready[:self.parallel if r.get("batch") else 1]
        if not selected:
            return dict(ok=True,items=[],skipped=True,remaining=0,message="Không còn video chờ tải.")
        for j in selected:
            if Path(j["Path"]).exists():
                j.update(Status=ERROR,Error="Tệp đã tồn tại.")
            else:
                # A queued item retains its own selection, including explicit best.
                quality=str(j.get("Quality") or "").lower().removesuffix("p")
                j["Quality"]=quality if quality in QUALITY else self.quality
                j.update(Status=BUSY,Error="")
                self.progress(j["Url"],"start")
        self.save(name,jobs)

        def download(j):
            if j["Status"]!=BUSY:
                return ""
            warning=error=""
            try:
                warning=self.fetch(j)
            except Exception as exc:
                error=str(exc)[:700] or "Tải thất bại."
                self.log(error)
            with self.lock:
                j.update(Status=ERROR if error else DONE,Error=error)
                self.save(name,jobs)
                self.progress(j["Url"],j["Status"])
            return warning

        with ThreadPoolExecutor(len(selected)) as pool:
            warnings=list(pool.map(download,selected))
        errors=[j["Error"] for j in selected if j["Error"]]
        return dict(ok=not errors,items=list(map(public,selected)),remaining=len(ready)-len(selected),
                    error="\n".join(errors),warning="\n".join(filter(None,warnings)),
                    message=f"Đã tải {len(selected)-len(errors)} video · {len(errors)} lỗi.")


def bind_children():
    # Keep media subprocesses in the worker lifetime when Qt cancels a query.
    import ctypes as c
    from ctypes import wintypes as w
    k=c.WinDLL("kernel32",use_last_error=True)
    k.CreateJobObjectW.restype=w.HANDLE
    k.SetInformationJobObject.argtypes=[w.HANDLE,c.c_int,c.c_void_p,w.DWORD]
    k.AssignProcessToJobObject.argtypes=[w.HANDLE,w.HANDLE]
    k.CloseHandle.argtypes=[w.HANDLE]
    handle=k.CreateJobObjectW(None,None)
    if handle:
        # JOBOBJECT_EXTENDED_LIMIT_INFORMATION, BasicLimitInformation.LimitFlags
        info=c.create_string_buffer(144 if c.sizeof(w.HANDLE)==8 else 112)
        c.c_uint32.from_buffer(info,16).value=0x2000
        if not k.SetInformationJobObject(handle,9,info,len(info)) or not k.AssignProcessToJobObject(handle,-1):
            k.CloseHandle(handle)


def execute(release,request,response):
    try:
        bind_children()
        if request.stat().st_size>10485760:
            raise ValueError("Yêu cầu quá lớn.")
        r=json.loads(request.read_text("utf-8-sig"))
        result={"ok":True,**Worker(release,response).request(r)}
    except Exception as exc:
        result=dict(ok=False,error=str(exc) or type(exc).__name__)
    try:
        atomic(response,json.dumps(result,ensure_ascii=False).encode())
    except OSError:
        # A discarded Qt query may have already removed its reply directory.
        # A windowed worker must never leave a blocking crash dialog behind.
        return 0 if not response.parent.is_dir() else 1
    return 0
