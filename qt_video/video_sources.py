"""Python adapters for video discovery, episode lists and media transfers."""
import base64
import math
import json
import os
import re
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Timer
from urllib.parse import urlsplit,parse_qs,urljoin
from uuid import uuid4
import requests
from bs4 import BeautifulSoup
from video_constants import PUBLIC,HONG,CatalogUrl,CoverUrl,SearchUrl

SERIES={"Hongguo":"hongguo","Huolong":"huolong","MangoTV":"mango","WeTV":"wetv",
        "iQIYI":"iqiyi","DramaBox":"dramabox","Anime":"anime","Phim truyền hình":"tv"}
HOSTS={**PUBLIC,"hongguoduanju.com":"Hongguo","qq.com":"Huolong","mgtv.com":"MangoTV",
       **dict.fromkeys(("hongguoshipin.com","novelquickapp.com","changdunovel.com","hongguoshiju.com","hongguo.com"),"Hongguo"),
       "wetv.vip":"WeTV","iq.com":"iQIYI","dramaboxdb.com":"DramaBox","hianime.fm":"Anime",
       "tvmaze.com":"Phim truyền hình","hainanyuyue.com":"Manju","bilibili.com":"BiliBili",
       "b23.tv":"BiliBili","bilibili.tv":"BiliBili","douyin.com":"Douyin","iesdouyin.com":"Douyin",
       "rednote.com":"Xiaohongshu","xiaohongshu.com":"Xiaohongshu","xhslink.com":"Xiaohongshu"}
H="https://hongguoduanju.com"
ALL=dict(slug="",label="Tất cả chủ đề")
FLAGS=subprocess.CREATE_NO_WINDOW


def links(text):
    result={}
    for raw in re.findall(r'https?://[^\s<>"，。]+',text,re.I):
        url=raw.split("#")[0].rstrip(",;")
        u=urlsplit(url)
        if u.hostname and not u.username and u.password is None and "\\" not in u.netloc and len(url)<8192:
            result[url]=None
    if len(result)>500:
        raise ValueError("Mỗi lần thêm tối đa 500 đường dẫn.")
    return list(result)


def platform(url):
    host=urlsplit(url).hostname or ""
    return next((name for domain,name in HOSTS.items() if host==domain or host.endswith("."+domain)),"Video")


def validate(source,id,address,title):
    if (source not in SERIES or not re.fullmatch(r"[\w-]{1,224}",id,re.ASCII) or not title.strip()
            or platform(address)!=source or links(address)!=[address] or id not in address):
        raise ValueError("Thông tin bộ phim không hợp lệ.")


def run(cmd,timeout=70,report=None):
    try:
        return run_once(cmd,timeout,report)
    except ValueError as exc:
        # Each invocation launches a fresh isolated browser. Never retry cancellation,
        # access challenges, private content, or unrelated extractor failures.
        msg=str(exc).casefold()
        if (len(cmd)<2 or Path(str(cmd[1])).name!="xiaohongshu.cjs"
            or any(t in msg for t in ("đã hủy","đã được dừng","cancel","captcha","xác minh",
                                     "runtime_session_invalid","credit","rinachi","private","ẩn mã bài"))
            or not any(t in msg for t in ("nguồn yêu cầu đăng nhập","chưa đăng nhập nguồn",
                "source_login_required","login required","login has expired","phiên khách",
                "nguồn đang từ chối truy cập danh sách video trong phiên hiện tại",
                "kiểm tra yêu cầu đăng nhập trên nguồn","hoặc yêu cầu đăng nhập"))):
            raise
    if report:report("Đang làm mới phiên khách Xiaohongshu và thử lại một lần…")
    return run_once(cmd,timeout,report)


def run_once(cmd,timeout=70,report=None):
    # Restrict bundled helpers to the downloader process. Never modify system PATH.
    exe=Path(cmd[0])
    if exe.name.lower()=="yt-dlp.exe":
        with tempfile.TemporaryDirectory(prefix="sd-link-") as temp:
            from link_profiles import cookie_options
            options=cookie_options(str(cmd[-1]),Path(temp))
            env=os.environ.copy()
            if (exe.parent/"phantomjs.exe").is_file():
                env["PATH"]=str(exe.parent)+os.pathsep+env.get("PATH","")
            return _run([cmd[0],*options,*cmd[1:]],timeout,report,env)
    return _run(cmd,timeout,report,None)


def _run(cmd,timeout,report,env):
    with subprocess.Popen(list(map(str,cmd)),stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT,encoding="utf8",errors="replace",creationflags=FLAGS,env=env) as proc:
        timer=Timer(timeout,proc.kill)
        timer.start()
        output=[]
        try:
            for line in proc.stdout:
                if line.startswith("SD_PROGRESS "):
                    if report:
                        report(line[12:].strip())
                else:
                    output.append(line)
            if proc.wait():
                raise ValueError("".join(output)[-500:].strip() or "Nguồn không phản hồi.")
            return "".join(output)
        finally:
            timer.cancel()
            if proc.poll() is None:
                proc.kill()


def node(release,module,*args):
    folder=release/"HongguoBridge"
    return [folder/"node.exe",folder/(module+".cjs"),*args]


def file_query(release,module,*args):
    with tempfile.TemporaryDirectory() as d:
        out=Path(d)/"response.json"
        run(node(release,module,*args,out))
        return json.loads(out.read_text("utf-8-sig"))


def ytdlp(release):
    return [release.parents[1]/"tools"/"yt-dlp.exe","--ignore-config","--no-warnings"]


def get(url,**params):
    res=requests.get(url,params=params,headers={"User-Agent":"Mozilla/5.0","Referer":"https://www.mgtv.com/"},timeout=22)
    res.raise_for_status()
    return res.json()["data"]


def post(url,**data):
    res=requests.post(url,json=data,headers={"User-Agent":"Mozilla/5.0","Referer":"https://v.qq.com/","Origin":"https://v.qq.com"},timeout=25)
    res.raise_for_status()
    obj=res.json()
    return obj.get("data") or obj


def covers(ids):
    return post(CoverUrl,cids=ids,appid="10001")["cover_infos"]


def mango_episodes(id,address):
    rows={}
    for page in range(1,101):
        data=get("https://pcweb.api.mgtv.com/episode/list",video_id=Path(address).stem,page=page,size=50)
        for item in data["list"]:
            vid=str(item["video_id"])
            if str(item["isIntact"])!="1" or str(item["clip_id"])!=id or vid in rows or not vid.isdigit():
                continue
            duration=0
            for part in (item.get("time") or "").split(":"):
                duration=duration*60+int(part or 0)
            rows[vid]=dict(address=f"https://www.mgtv.com/b/{id}/{vid}.html",number=len(rows)+1,
                           title=item["t3"],durationSeconds=duration,vip=str(item.get("isvip"))=="1")
        if page>=int(data["total_page"]):
            break
    return list(rows.values())


def hongguo_tag_page(root,read,rows,more,topics,page):
    """Keep source order and reuse the next public page for sparse tag results."""
    from profile_store import atomic
    import time
    cache=root/"catalog-v1"/"hongguo-comic-reversal.json"
    cursor=2
    found={item["id"]:item for item in rows}
    if page>1:
        try:
            if 0<=time.time()-cache.stat().st_mtime<600 and cache.stat().st_size<2097152:
                data=json.loads(cache.read_text("utf8"))
                if data["head"]==list(found):
                    found.update((x["id"],x) for x in data["items"])
                    cursor=int(data["next"])
                    more=bool(data["more"])
        except (OSError,ValueError,KeyError,TypeError):pass
    head=[x["id"] for x in rows]
    start=(page-1)*16
    deadline=time.monotonic()+54
    with ThreadPoolExecutor(3) as pool:
        for _ in range(10):
            if not more or len(found)>=start+16 or time.monotonic()>deadline:break
            for result,more in pool.map(read,range(cursor,cursor+3)):
                cursor+=1
                for x in result:
                    found.setdefault(x["id"],x)
                if not more:break
    items=list(found.values())
    try:
        cache.parent.mkdir(exist_ok=True,parents=True)
        atomic(cache,json.dumps(dict(head=head,next=cursor,items=items,more=more)).encode())
    except OSError:pass
    if more and len(items)<=start:
        raise ValueError("Chưa đủ dữ liệu cho trang này. Hãy thử tải lại.")
    return dict(series=items[start:start+16],topics=list(topics.values()),hasNext=more or len(items)>start+16)


def hongguo_web_episodes(sid):
    """Use only public, numbered links published on the series detail page."""
    if not re.fullmatch(r"[0-9]{8,24}",sid):
        raise ValueError("Mã bộ phim Hồng quả không hợp lệ.")
    response=requests.get(H+"/detail",params={"series_id":sid},timeout=25)
    response.raise_for_status()
    html=response.content.decode("utf8","replace")
    source=html.replace('\\"','"')
    count=re.search(r'"accessible_episode_cnt"\s*:\s*(\d+)',source)
    limit=int(count[1]) if count else None
    ids=re.search(r'"vid_list"\s*:\s*\[([^\]]*)\]',source)
    order=re.findall(r"""["'](\d{1,19})["']""",ids[1]) if ids else []
    rows={}
    seen=set()
    for link in BeautifulSoup(html,"html.parser").select("a[href]"):
        address=urljoin(H+"/",link["href"])
        match=re.fullmatch(re.escape(H+"/player/"+sid)+r"(?:/([0-9]+))?/?",address)
        if not match or address in seen:
            continue
        vid=match[1]
        label=link.get_text(" ",strip=True)+" "+link.get("aria-label","")
        index=re.search(r"第\s*(\d+)\s*集",label)
        if vid and order and vid not in order:
            continue
        number=order.index(vid)+1 if vid and order else int(index[1]) if index else len(rows)+1
        if number<1 or (limit is not None and number>limit):
            continue
        seen.add(address)
        rows.setdefault(number,dict(number=number,address=address,title=link.get_text(strip=True),
                                    durationSeconds=0,requireFull=False))
    return [rows[key] for key in sorted(rows)]


def hongguo_public_mp4(player):
    if not re.fullmatch(re.escape(H)+r"/player/[0-9]{8,24}(?:/[0-9]+)?/?",player):
        raise ValueError("Cần liên kết phát công khai của Hồng quả.")
    response=requests.get(player,timeout=25)
    response.raise_for_status()
    doc=BeautifulSoup(response.content,"html.parser",from_encoding="utf8")
    for item in doc.select('meta[property="og:video"],video[src],video source[src]'):
        url=urljoin(H+"/",item.get("content") or item.get("src") or "")
        if url.startswith(H+"/") and urlsplit(url).path.lower().endswith(".mp4"):
            return url
    raise ValueError("Tập này chưa có MP4 công khai trên web Hồng quả.")


def hongguo(release,root,q,cat,topic,page):
    if q:
        match=re.search(r"(?:^|series_id=|/player/)(\d{8,24})(?:$|[/?&#\s])",q)
        if match:
            info=file_query(release,"hongguo-bridge","list",match[1])
            return dict(series=[dict(id=match[1],title=info["title"],episodes=info["total"],cover="",address=H+"/detail?series_id="+match[1])],hasNext=False,topics=[])
        # The search adapter keeps the provider cursor and deduplicated IDs beside
        # its response. Preserve that directory between page requests.
        if len(q)>80 or page>50:
            raise ValueError("Hongguo hỗ trợ tối đa 80 ký tự và 50 trang.")
        output=root/("search-"+uuid4().hex+".json")
        try:
            run(node(release,"search",base64.b64encode(q.encode()).decode(),page,output))
            data=json.loads(output.read_text("utf-8-sig"))
        finally:
            output.unlink(missing_ok=True)
        return dict(series=[dict(**x,address=H+"/detail?series_id="+str(x["id"]),episodes=x["count"]) for x in data["rows"]],
                    topics=[],hasNext=data["more"])
    cache_root=root
    root="/category/"+["comic-drama","real-drama","ai-drama"][cat]
    by_tag=topic=="tag:反转" and cat==0
    if topic and not by_tag and not re.fullmatch(r"[a-z0-9-]+",topic):
        raise ValueError("Chủ đề Hồng Quả không hợp lệ.")
    path=root+("/"+topic if topic and not by_tag else "")
    topics={"":ALL}
    def read(n):
        response=requests.get(H+path,params={"page":n} if n>1 else {},timeout=20)
        response.raise_for_status()
        soup=BeautifulSoup(response.content.decode(),"html.parser")
        rows={}
        for a in soup.select("a[href]"):
            href=a["href"]
            if n==1 and href.startswith(root+"/"):
                slug=href.split("/")[-1]
                label=a.get_text(strip=True)
                if re.fullmatch(r"[a-z0-9-]+",slug):
                    topics[slug]=dict(slug=slug,label=HONG.get(label,label))
                    if cat==0 and label=="年代":
                        topics["tag:反转"]=dict(slug="tag:反转",label="反转")
            if not re.fullmatch(r"/detail\?series_id=\d{8,24}",href):
                continue
            # The public site rotates CSS class names. Tags are text spans in each card.
            tags=list(dict.fromkeys(s.get_text(strip=True) for s in a.select("span") if s.get_text(strip=True)))
            if by_tag and "反转" not in tags:continue
            title=a.select_one('p[class*="pc-title-"]')
            img=next((x for x in a.select("img") if x.get("alt") or "novel-pic" in x.get("src","")), {})
            name=title.text if title else img.get("alt","")
            if not name:
                # Lazy thumbnails may only have a play icon with empty alt text.
                name=next((p.get_text(strip=True) for p in reversed(a.select("p"))
                           if p.get_text(strip=True) and not re.search(r"\d+集",p.get_text(strip=True))),"")
            if not name:
                continue
            count=a.select_one('p[class*="pc-episode-"]')
            rows[href]=dict(id=href.split("=")[1],title=name,address=H+href,
                cover=img.get("data-src") or img.get("src") or "",episodes=int((re.findall(r"\d+","" if not count else count.text) or re.findall(r"(\d+)集",a.text) or [0])[0]),
                tags=tags)
        return list(rows.values()),bool(soup.find("a",href=path+"?page="+str(n+1)))
    rows,more=read(1)
    if by_tag:
        return hongguo_tag_page(cache_root,read,rows,more,topics,page)
    n,start=divmod((page-1)*16,max(1,len(rows)))
    if n:
        rows,more=read(n+1)
    rows=rows[start:]
    while more and 0<len(rows)<16:
        n+=1
        extra,more=read(n+1)
        if not extra:
            break
        rows+=extra
    return dict(series=rows[:16],topics=list(topics.values()),hasNext=more or len(rows)>16)


def huolong(q,genre,page,root=None,refresh=False):
    rows={}
    more=False
    def add(id,item):
        vids=item.get("video_ids") or [item.get("first_vid","")]
        if id in rows or not item.get("title") or not re.fullmatch("[a-zA-Z0-9]{15}",id):
            return
        rows[id]=dict(id=id,title=item["title"],episodes=len(item.get("video_ids",[])),
                      cover=item.get("new_pic_vt") or item.get("new_pic_hz") or item.get("big_horizontal_pic_url",""),
                      address=f"https://m.manju.v.qq.com/z/kairos/share/index.html?cid={id}&vid={vids[0]}")
    if q:
        direct=re.search(r"(?:^|cid=|/cover/)([a-zA-Z0-9]{15})(?:$|[/?&#\s])",q)
        def collect(x):
            if isinstance(x,dict):
                doc=x.get("doc") or {}
                if str(doc.get("dataType"))=="2" and doc.get("id"):
                    yield doc["id"]
                for v in x.values():
                    yield from collect(v)
            if isinstance(x,list):
                for v in x:
                    yield from collect(v)
        def norm(s):
            return re.sub(r"\W","",s.casefold())
        import hashlib,time
        from profile_store import atomic
        cache = root/"catalog-v1"/("huolong-"+hashlib.sha256(q.encode()).hexdigest()+".json") if root else None
        cursor,seen,more = 0,set(),True
        if cache and page>1 and not refresh:
            try:
                if 0<=time.time()-cache.stat().st_mtime<600 and cache.stat().st_size<2097152:
                    saved=json.loads(cache.read_text("utf8"))
                    prior={r["id"]:r for r in saved["rows"]}
                    cursor,seen,more=int(saved["cursor"]),set(saved["ids"]),bool(saved["more"])
                    rows.update(prior)
            except (OSError,KeyError,TypeError,ValueError):
                pass
        for n in range(cursor,min(cursor+10,100)):
            if not more or len(rows)>=page*16:
                break
            try:
                ids=[direct[1]] if direct else list(dict.fromkeys(collect(post(SearchUrl,query=q,pagenum=n,pagesize=30,
                    pageIndex=0,queryFrom=3 if n else 0,filterValue="",version="26022601",clientType=2,uuid=uuid4().hex,
                    retry=0,featureList=["DEFAULT_FEFEATURE","PC_SHORT_VIDEOS_WATERFALL","PC_WANT_EPISODE_V2","PC_WANT_EPISODE","RECOMMEND_AI_QUERY"]))))[:30]
                fresh=[cid for cid in ids if cid not in seen]
                details=covers(fresh) if fresh else {}
            except (OSError,RuntimeError,ValueError):
                if len(rows)<=(page-1)*16:raise
                break
            cursor=n+1
            seen.update(ids)
            more=bool(fresh) and not direct and cursor<100
            for cid in fresh:
                x=details.get(cid,{})
                if x.get("video_ids") and (direct or norm(q) in norm(x.get("title","")) and "11882" in str(x.get("category_map"))):
                    add(cid,x)
        if cache and not direct:
            try:
                cache.parent.mkdir(parents=True,exist_ok=True)
                atomic(cache,json.dumps(dict(rows=list(rows.values()),ids=sorted(seen),cursor=cursor,more=more)).encode())
            except OSError:pass

    else:
        body=dict(page_params=dict(page_id="channel_list",page_type="operation",channel_id="120178",
                                   filter_params="itype="+str(genre) if genre else ""))
        for _ in range(20):
            data=post(CatalogUrl,**body)
            for card in data["modules"]["normal"]["cards"]:
                for poster in card.get("children_list",{}).get("poster_card",{}).get("cards",[]):
                    item=poster["params"]
                    add(item.get("cid",""),item)
            more=bool(data.get("has_next_page") and data.get("page_context") and data["page_context"]!=body.get("page_context"))
            if not more or len(rows)>=page*16:
                break
            body["page_context"]=data["page_context"]
    part=list(rows.values())[page*16-16:page*16]
    missing=[x["id"] for x in part if not x["episodes"]]
    if missing:
        details=covers(missing)
        for id in missing:
            vids=details.get(id,{}).get("video_ids") or []
            rows[id]["episodes"]=len(vids)
            if vids and re.fullmatch("[A-Za-z0-9]{11}",vids[0]):
                rows[id]["address"]=f"https://m.manju.v.qq.com/z/kairos/share/index.html?cid={id}&vid={vids[0]}"
    return dict(series=part,hasNext=more or len(rows)>page*16)


def mango(q,cat,topic,page,scan):
    if q:
        from mango_search import mango_search
        return mango_search(q,page)
    from platform_catalog import browse
    return browse("MangoTV",cat,topic,page)


class Catalog:
    def __init__(self,release,root,translate,scan):
        self.hongguo_web=False
        self.release,self.root,self.translate,self.scan=release,root,translate,scan
        self.cache=root/"title-translations.json" if os.getenv("SD_STUDIO_QT_VIDEO_TEST_STATE") else root.parent/"SD Studio"/"Downloads"/"state"/"title-translations.json"

    def read(self,module,*args):
        try:return json.loads(run(node(self.release,module,*args),90))
        except ValueError as e:
            if module=="dramabox" and args[0]=="episodes":
                from drama225 import remember_404
                remember_404(self.root,args[1],e)
            raise

    def episodes(self,source,id,address,title):
        validate(source,id,address,title)
        if source=="Hongguo" and self.hongguo_web:
            rows=hongguo_web_episodes(id)
        elif source=="Hongguo":
            data=file_query(self.release,"hongguo-bridge","list",id)
            rows=[dict(number=int(e["index"]),title=e.get("title"),address=f"{H}/player/{id}/{e['id']}",
                       durationSeconds=e["duration"],requireFull=True) for e in data["episodes"] if not e.get("locked")]
        elif source=="Huolong":
            rows=[dict(number=i,address=f"https://v.qq.com/x/cover/{id}/{vid}.html",requireFull=True)
                  for i,vid in enumerate(dict.fromkeys(covers([id])[id]["video_ids"]),1)]
        elif source=="MangoTV":
            rows=mango_episodes(id,address)
        elif source=="iQIYI" and parse_qs(urlsplit(address).query).get("r_single")==["1"]:
            rows=[dict(number=1,title=title,address=f"https://www.iq.com/play/{id}?r_series={id}",durationSeconds=0)]
        else:
            extra=["dub" if address.endswith("mode=dub") else "sub"] if source=="Anime" else []
            rows=self.read(SERIES[source],"episodes",id,*extra)
            if source=="WeTV" and len(rows)>=30:
                from platform_catalog import wetv_complete
                try:rows=wetv_complete(id,rows)
                except requests.RequestException:pass
        for e in rows:
            if platform(e["address"])!=source or id not in e["address"]:
                raise ValueError("Địa chỉ tập không hợp lệ.")
            if not e.get("title"):
                e["title"]=f"Tập {e['number']} · {title}"
            e.setdefault("durationSeconds",0)
        if not rows:
            raise ValueError("Nguồn chưa trả danh sách tập.")
        return rows

    def scan_links(self,q):
        if q.startswith("ytsearch:") and q[9:].strip():
            q=f"ytsearch{min(self.scan,50)}:"+q[9:].strip()
            source="YouTube"
        elif links(q)!=[q] or platform(q)=="Video":
            raise ValueError("Liên kết kênh không được hỗ trợ.")
        else:source=platform(q)
        if source=="Facebook" and re.search(r"/(?:videos|reels)/?$",q.split("?")[0]):
            from link_profiles import cookie_options
            with tempfile.TemporaryDirectory(prefix="sd-fb-") as temp:
                profile=cookie_options(q,Path(temp))
                text=run(node(self.release,"facebook",q.split("?")[0],self.scan,*profile),100)
        else:
            text=run(ytdlp(self.release)+["--yes-playlist","--flat-playlist","--playlist-end",self.scan,"-j","--",q],150)
        rows=[]
        for line in text.splitlines():
            item=json.loads(line)
            url=item.get("webpage_url") or item.get("url","")
            if links(url)==[url] and platform(url)==source and not any(row["address"]==url for row in rows):
                rows.append(dict(id=item["id"],address=url,title=item.get("title") or url,
                            cover=item.get("thumbnail") or next((t["url"] for t in item.get("thumbnails") or [] if t.get("url")),""),author=item.get("uploader",""),
                            duration=int(item.get("duration") or 0),badge=platform(url),source=platform(url)))
        return dict(series=rows,hasNext=False)

    def query(self,r):
        import hashlib,time
        from profile_store import atomic
        self.cache_hit=False
        action=r["action"]
        episodes=action=="episodes"
        drama=action=="dramabox-page" or (episodes and r.get("source")=="DramaBox")
        if drama and episodes:
            from drama225 import load
            if load(self.root).get(str(r.get("id")),("",True))[1] is None:
                raise ValueError("Phim DramaBox đã chuyển hoặc gỡ (404).")
        if not (episodes or action in {v+"-page" for v in SERIES.values()} or action in ("hongguo-page","huolong-page","mango-page")) or r.get("scan"):
            return self.fetch(r)
        # Only cache catalogue metadata, never signed stream resolutions or login fields.
        request={k:r[k] for k in ("action","source","id","address","title","query","category","page","topic","translate","genre") if k in r}
        if action in ("mango-page","wetv-page","iqiyi-page","hongguo-page","huolong-page"):request["search_revision"]=224
        if drama:request["drama_revision"]=226
        if episodes and self.hongguo_web and r.get("source")=="Hongguo":request["public_web"]=True
        if action=="mango-page":request["episode_labels"]=1
        if action in ("wetv-page","iqiyi-page"):request["native_batches"]=2
        key=hashlib.sha256(json.dumps([request,self.scan,self.translate],sort_keys=True).encode()).hexdigest()
        directory=self.root/"catalog-v1"
        path=directory/(key+".json")
        field="episodes" if episodes else "series"
        try:
            if not r.get("refresh") and 0<=time.time()-path.stat().st_mtime<(300 if episodes else 600) and path.stat().st_size<=2097152:
                obj=json.loads(path.read_text("utf8"))
                if isinstance(obj,dict) and isinstance(obj.get(field),list) and obj[field] and all(isinstance(x,dict) for x in obj[field]):
                    self.cache_hit=True
                    if drama and not episodes:
                        from drama225 import hydrate
                        obj[field]=hydrate(self.root,obj[field],lambda key:self.read("dramabox","cover",key))
                    return obj
        except (OSError,ValueError):pass
        obj=self.fetch(r)
        if obj.get(field):
            try:
                data=json.dumps(obj,ensure_ascii=False).encode()
                if len(data)<=2097152 and not any(k in data.lower() for k in (b"token=",b"signature=",b"cookie",b"authorization",b".m3u8")):
                    directory.mkdir(parents=True,exist_ok=True)
                    atomic(path,data)
                    prune_catalog(self.root)
            except OSError:pass
        return obj

    def fetch(self,r):
        from translation_engine import google
        from profile_store import atomic
        a=r["action"]
        q=(r.get("query") or "").strip()
        if a=="episodes":
            return dict(episodes=self.episodes(r["source"],r["id"],r["address"],r["title"]))
        if a=="translate-search" or a=="huolong-page" and q and r.get("translate"):
            from catalog_search import chinese_query
            q=chinese_query(q,google)
            if a=="translate-search":
                return dict(query=q)
        try:
            cache=json.loads(self.cache.read_text("utf-8-sig"))
        except (OSError,ValueError):
            cache={}
        if q and not q.startswith(("http://","https://")):
            from catalog_search import folded
            target=folded(q)
            q=next((k for k,v in cache.items() if isinstance(v,str) and folded(v)==target),q)
        cat,page,topic=int(r.get("category",0)),int(r.get("page",1)),r.get("topic") or ""
        if not 1<=page<=1000 or not 0<=cat<=99:
            raise ValueError("Trang hoặc thể loại không hợp lệ.")
        source=next((s for s,m in SERIES.items() if m+"-page"==a),r.get("source",""))
        if a=="source-page":
            a={"Douyin":"douyin-page","Xiaohongshu":"xhs-page","BiliBili":"bili-page"}.get(source,a)
        if a=="hongguo-page":
            data=hongguo(self.release,self.root,q,cat,topic,page)
        elif a=="huolong-page":
            data=huolong(q,r.get("genre",""),page,self.root,r.get("refresh",False))
        elif a=="mango-page":
            if q.startswith(("https://","http://")):
                u=urlsplit(q)
                match=re.fullmatch(r"/b/(\d+)/(\d+)\.html/?",u.path)
                if not match or platform(q)!="MangoTV":
                    raise ValueError("Dán liên kết tập MangoTV dạng /b/mã-bộ/mã-tập.html.")
                sid,vid=match.groups()
                address=f"https://www.mgtv.com/b/{sid}/{vid}.html"
                episodes=mango_episodes(sid,address)
                if not episodes:raise ValueError("Không tìm thấy tập trong bộ MangoTV.")
                title=re.split(r"\s+第?\d+集",episodes[0]["title"] or "")[0] or "MangoTV "+sid
                data=dict(series=[dict(id=sid,address=address,title=title,cover="",episodes=len(episodes))],hasNext=False)
                q=""
            else:data=mango(q,cat,topic,page,self.scan)
        elif a=="iqiyi-page" and q:
            from platform_catalog import iqiyi_search
            data=iqiyi_search(q,page)
        elif a in ("wetv-page","iqiyi-page") and not q:
            from platform_catalog import browse
            data=browse(source,cat,topic,page)
        elif a=="link-page":
            data=self.scan_links(q)
        elif a in ("xhs-page","douyin-page"):
            source="Douyin" if a=="douyin-page" else "Xiaohongshu"
            skip=int(r.get("skip",0))
            count=min(self.scan-skip,16 if source=="Xiaohongshu" else self.scan if q else 12 if cat else 6)
            if count<=0:
                raise ValueError("Đã đạt giới hạn quét.")
            data=self.read(source.lower(),"browse",q or "-",cat,count,skip)
        elif a=="bili-page":
            source="BiliBili"
            mode,arg="category",cat
            if re.fullmatch(r"BV\w+",q):
                q="https://www.bilibili.com/video/"+q
            if q:
                mode,arg="search",q
                if q.startswith(("http://","https://")):
                    if platform(q)!=source:
                        raise ValueError("Hãy nhập liên kết BiliBili.")
                    if urlsplit(q).hostname=="space.bilibili.com":
                        mode="channel-batch" if r.get("scan") else "channel"
                        arg="https://space.bilibili.com/"+urlsplit(q).path.split("/")[1]+"/video"
                    else:
                        mode="scan" if r.get("scan") else "video"
            try:
                data=self.read("bilibili",mode,arg,page,self.scan)
            except ValueError:
                if not mode.startswith("channel"):
                    raise
                offset=16*(page-1)
                text=run(ytdlp(self.release)+["--yes-playlist","--flat-playlist","--playlist-items",
                    f"{offset+1}:{min(offset+16,self.scan)}","-j","--",arg],45)
                ids=re.findall(r"BV[a-zA-Z0-9]{10}",text)
                if not ids:
                    raise
                data=self.read("bilibili","ids",",".join(dict.fromkeys(ids)),page,self.scan)
            data["direct"]=mode=="video"
        elif a=="source-page" and source in ("Facebook","TikTok"):
            from public_discovery import search_social
            data=search_social(source,q,self.scan)
        elif a=="source-page" and source in ("Internet Archive","Wikimedia Commons"):
            data=public_archive(source,q,page)
        elif source in SERIES:
            data=self.read(SERIES[source],"browse",cat,page,topic,q)
            if source=="DramaBox":
                from drama225 import hydrate
                data["series"]=hydrate(self.root,data["series"],lambda key:self.read("dramabox","cover",key))
        else:
            raise ValueError("Nguồn chưa được hỗ trợ.")
        if q and a in ("mango-page","iqiyi-page","wetv-page"):
            from platform_catalog import filters
            try:
                data["topics"]=[ALL]+[dict(slug=k,label=k) for k in filters(source,0)]
            except (requests.RequestException,ValueError,KeyError,TypeError,AttributeError):
                data["genreError"]="Chưa tải được chủ đề. Hãy chọn lại thể loại để thử lại."
        rows=data["series"]
        for x in rows:
            x.setdefault("source",source)
            x.setdefault("original",x["title"])
            if source in ("Hongguo","Huolong"):
                x["badge"]=f"{x['episodes']} tập" if x.get("episodes") else ""
            elif source in ("WeTV","iQIYI") and x.get("episodes"):
                x["badge"]=f"{source} · {x['episodes']} tập"
            else:x.setdefault("badge",f"{x['episodes']} tập" if source in ("Anime","Phim truyền hình") and x.get("episodes") else source)
        if self.translate and source!="DramaBox":
            missing=list(dict.fromkeys(x["title"] for x in rows if x["title"] not in cache and x["title"]))
            if missing:
                try:
                    translated=google(missing,"vi",True)
                    if len(translated)==len(missing):
                        cache.update(zip(missing,translated))
                        self.cache.parent.mkdir(exist_ok=True,parents=True)
                        atomic(self.cache,json.dumps(cache,ensure_ascii=False).encode())
                except Exception:
                    pass
            for x in rows:
                x["title"]=cache.get(x["title"]) or x["title"]
        return data


def prune_catalog(root):
    directory=root/"catalog-v1"
    try:
        entries=sorted(directory.glob("*.json"),key=lambda p:p.stat().st_mtime,reverse=True)
        try:budget=max(1,min(4096,int((root/"catalog-cache-mb.txt").read_text("utf-8-sig"))))*1048576
        except (ValueError,OSError):budget=200*1048576
        used=0
        for i,entry in enumerate(entries):
            used+=entry.stat().st_size
            if i>=128 or used>budget:entry.unlink(missing_ok=True)
    except OSError:
        pass


def direct_mp4(url,dest,result,report):
    """Resume only when the server confirms the exact version and range."""
    import hashlib,time
    from profile_store import atomic
    key=hashlib.sha256((url+"\n"+dest.name).encode()).hexdigest()[:32]
    part=dest.with_name(".sd-"+key+".part")
    meta=part.with_suffix(".resume")
    if part.is_symlink() or meta.is_symlink():raise ValueError("Tệp tải tạm không hợp lệ.")
    try:
        state=json.loads(meta.read_text("utf8"))
        tag=state["etag"]
        size=int(state["size"])
        offset=part.stat().st_size
        if not isinstance(tag,str) or not tag.startswith('"') or not 0<offset<size:offset=0
    except (OSError,ValueError,KeyError,TypeError):
        offset=0
    for _ in range(2):
        headers={"Accept-Encoding":"identity"}
        if offset:headers.update({"Range":f"bytes={offset}-","If-Range":tag})
        with requests.get(url,headers=headers,stream=True,timeout=(15,60)) as res:
            if res.status_code==416 and offset:
                offset=0
                continue
            res.raise_for_status()
            if res.status_code==206:
                if not offset or res.headers.get("ETag")!=tag or res.headers.get("Content-Range")!=f"bytes {offset}-{size-1}/{size}":
                    if not offset:raise ValueError("Máy chủ trả sai phạm vi video.")
                    offset=0
                    continue
            elif res.status_code==200:
                offset=0
                size=int(res.headers.get("Content-Length",0)) if res.headers.get("Content-Encoding","identity")=="identity" else 0
                tag=res.headers.get("ETag","")
            else:raise ValueError("Phản hồi tải video không hợp lệ.")
            start=last=time.monotonic()
            with part.open("ab" if offset else "wb") as out:
                if not offset:atomic(meta,json.dumps(dict(size=size,etag=tag)).encode())
                for chunk in res.iter_content(262144):
                    out.write(chunk)
                    now=time.monotonic()
                    if now-last>.25:
                        report(f"{out.tell()*100//size if size else 0} {out.tell()} {int((out.tell()-offset)/(now-start))}")
                        last=now
                if size and out.tell()!=size:raise ValueError("Tệp tải chưa đủ dữ liệu.")
            part.replace(result)
            meta.unlink(missing_ok=True)
            return
    raise ValueError("Không thể tải tiếp. Hãy thử lại.")

def drama_mp4(url, result, report):
    """Transfer an unlocked public MP4. HLS keeps the yt-dlp path."""
    import time
    headers = {"Referer": "https://www.dramaboxdb.com/",
               "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
               "Accept-Encoding": "identity"}
    with requests.get(url, headers=headers, stream=True, timeout=30) as response:
        response.raise_for_status()
        total = int(response.headers.get("Content-Length") or 0)
        previous = 0
        tick = time.monotonic()
        with result.open("xb") as output:
            for block in response.iter_content(131072):
                output.write(block)
                now = time.monotonic()
                elapsed = now - tick
                if elapsed >= .2:
                    count = output.tell()
                    speed = (count-previous)/elapsed
                    eta = int((total-count)/speed) if total > count and speed > 0 else "NA"
                    report(f"drama {count} {total} NA {speed} {eta}")
                    previous, tick = count, now
            if total and output.tell() != total:
                raise ValueError("Tệp DramaBox chưa đủ dữ liệu.")


def fragment_folder(job):
    import hashlib
    target=Path(job["Path"])
    tag=json.dumps([target.name,job["Url"],job.get("Quality") or "best"])
    return target.parent/(".sd-fragments-"+hashlib.sha256(tag.encode()).hexdigest()[:32])


def clear_fragments(job):
    folder=fragment_folder(job)
    if not folder.is_dir() or folder.is_symlink() or os.path.isjunction(folder):return
    for entry in folder.iterdir():
        if entry.is_file() and (entry.name=="manifest.sha256" or re.fullmatch(r"result[.][A-Za-z0-9_.-]+",entry.name)):
            entry.unlink(missing_ok=True)
    try:folder.rmdir()
    except OSError:pass


def fragment_options(job,media_url):
    """Only resume a finite media playlist with an unchanged segment list."""
    import hashlib
    if not urlsplit(media_url).path.lower().endswith(".m3u8") or platform(job["Url"])=="Manju":return []
    try:
        with requests.get(media_url,stream=True,timeout=(5,10)) as response:
            response.raise_for_status()
            body=bytearray()
            for chunk in response.iter_content(65536):
                body.extend(chunk)
                if len(body)>4194304:return []
            if not body.startswith(b"#EXTM3U") or b"#EXT-X-ENDLIST" not in body or b"#EXT-X-STREAM-INF" in body:return []
            digest=hashlib.sha256(response.url.encode()+b"\n"+body).hexdigest()
    except requests.RequestException:return []
    folder=fragment_folder(job)
    if folder.is_symlink() or os.path.isjunction(folder):raise ValueError("Thư mục tải tiếp không hợp lệ.")
    marker=folder/"manifest.sha256"
    if folder.exists():
        if any(p.is_symlink() or not p.is_file() or p.stat().st_nlink!=1 for p in folder.iterdir()):
            raise ValueError("Tệp tải tiếp không hợp lệ.")
        if not marker.exists() or marker.read_bytes()!=digest.encode():
            clear_fragments(job)
        else:
            # Never reuse a final file left over after a failed validation.
            for p in folder.glob("result.*"):
                if not p.name.endswith((".part",".ytdl")):p.unlink()
                elif p.name.endswith(".part") and not p.with_suffix(".ytdl").is_file():p.unlink()
                elif p.name.endswith(".ytdl") and not p.with_suffix(".part").is_file():p.unlink()
    folder.mkdir(exist_ok=True)
    marker.write_bytes(digest.encode())
    return ["--continue","--hls-prefer-native","--paths","temp:"+str(folder)]


def transfer(release,j,report):
    url,dest=j["Url"],Path(j["Path"])
    source=platform(url)
    quality=str(j.get("Quality") or "best").removesuffix("p")
    height=int(quality) if quality.isdigit() else 0
    expected=float(j.get("ExpectedSeconds") or 0)
    if dest.suffix.lower()!=".mp4" or dest.exists():
        raise ValueError("Đích MP4 không hợp lệ hoặc đã tồn tại.")
    dest.parent.mkdir(parents=True,exist_ok=True)
    u=urlsplit(url)
    with tempfile.TemporaryDirectory(prefix=".sd-",dir=dest.parent) as stage:
        result=Path(stage)/"result.mp4"
        if source=="Video" and u.path.lower().endswith(".mp4"):
            direct_mp4(url,dest,result,report)
        elif source=="Hongguo" and j.get("PublicWeb"):
            direct_mp4(hongguo_public_mp4(url),dest,result,report)
        elif source=="Hongguo":
            vid=u.path.rstrip("/").split("/")[-1]
            run(node(release,"hongguo-bridge",vid,result,expected,height),600,report)
        elif source in ("Douyin","Xiaohongshu","Phim truyền hình"):
            if source=="Phim truyền hình":
                query=parse_qs(u.query)
                cmd=node(release,"tv","download",u.path.split("/")[-1],query["season"][0],query["episode"][0],quality,stage)
            else:
                cmd=node(release,source.lower(),"download",url,quality,stage)
            result_text=run(cmd,1800,report)
            duration=re.search(r"SD_DURATION ([0-9.]+)",result_text)
            if not duration:
                raise ValueError("Không xác định được thời lượng video.")
            expected=float(duration[1])
        else:
            opts=ytdlp(release)+["--abort-on-unavailable-fragments","--no-playlist"]
            fmt="bv*+ba/b"
            if source=="Huolong":
                opts+=["--no-geo-bypass"]
            if source=="Manju":
                from public_discovery import manju_info
                media=manju_info(url)
                expected=media.get("duration") or expected
                url,referer=media["url"],media["referer"]
                opts+=["--referer",referer]
            if source=="MangoTV":
                if not expected:
                    expected=next((x["durationSeconds"] for x in mango_episodes(u.path.split("/")[2],url)
                                   if x["address"]==url.split("?")[0]),0)
                if not expected:
                    raise ValueError("Không xác định được thời lượng gốc của tập MangoTV.")
                if height:
                    fmt="/".join([f"b[format_note*={n}P]" for n in (2160,1440,1080,720,576,540,480,360,270) if n<=height]+["b"])
            if source=="WeTV":
                opts+=["--plugin-dirs",release/"VideoPlugins"]
            if source in ("WeTV","iQIYI"):
                opts+=["--concurrent-fragments","4"]
            if source in ("Anime","DramaBox"):
                if source=="Anime":
                    query=parse_qs(u.query)
                    cmd=node(release,"anime","player",query["ep"][0],query["mode"][0])
                    opts+=["--referer","https://zokoanime.video/"]
                else:
                    m=re.fullmatch(r"/vi/ep/(\d+)_[^/]+/(\d+).*",u.path)
                    cmd=node(release,"dramabox","media",m[1],m[2])
                    opts+=["--referer","https://www.dramaboxdb.com/"]
                media=json.loads(run(cmd))
                if media.get("blocked"):
                    raise ValueError("DramaBox đã chặn hoặc gỡ nội dung này tại khu vực Việt Nam.")
                if media.get("noStream"):
                    raise ValueError("DramaBox đánh dấu tập đã mở khóa nhưng không cung cấp luồng MP4/HLS công khai.")
                if media.get("vip"):
                    raise ValueError("Tập này yêu cầu VIP/mở khóa trên ứng dụng DramaBox.")
                if not media.get("url"):
                    raise ValueError("Tập chưa có luồng phát công khai.")
                url=media["url"]
                expected=media.get("duration") or expected
            if source=="DramaBox" and media.get("direct"):
                drama_mp4(url,result,report)
            else:
                from transfer_metrics import DRAMA_PROGRESS
                resume=fragment_options(j,url)
                try:
                    run(opts+resume+["--ffmpeg-location",release/"HongguoBridge","--newline","--progress","--progress-delta","0.25",
                          "--progress-template",DRAMA_PROGRESS if source=="DramaBox" else "download:SD_PROGRESS %(progress._percent_str)s %(progress._speed_str)s",
                          "-f",fmt,"-S",(f"res:{height}" if height else "res")+",vcodec:h264,acodec:aac","--merge-output-format","mp4",
                          "--remux-video","mp4","--paths",stage,"--output","result.%(ext)s","--",url],1800,report)
                except ValueError as exc:
                    if source=="Huolong" and re.search("not available in your (country|region|area)|geo.?restrict(ed|ion)|region.?restricted|仅限中国大陆|您所在区域暂无此内容版权|所在地区无法播放",str(exc),re.I):
                        from huolong_region import RegionError
                        raise RegionError() from exc
                    if source!="BiliBili" or not re.search("unable to download video data|requested format is not available|fragment .*not found|connection reset|timed out|incomplete read",str(exc),re.I):
                        raise
                    bili_public(url,quality,result)
        info=json.loads(run([release/"HongguoBridge"/"ffprobe.exe","-v","error","-select_streams","v:0",
                             "-show_entries","stream=duration,width,height:format=duration","-of","json",result],30))
        if not info["streams"]:
            raise ValueError("Không có luồng hình ảnh.")
        video=info["streams"][0]
        length=video.get("duration")
        if length in (None,"","N/A"):
            length=(info.get("format") or {}).get("duration")
        try:
            actual=float(length)
        except (TypeError,ValueError):
            raise ValueError("Không xác định được thời lượng video đã tải.") from None
        warning=""
        if not math.isfinite(actual) or actual<=0:
            raise ValueError("Không xác định được thời lượng video đã tải.")
        if source=="Manju":
            if actual+max(.8,min(3,expected*.02))<expected:
                warning=f"Nguồn trả video {actual:.1f} giây, metadata ghi {expected:.1f} giây. Đã lưu đúng video nguồn cung cấp."
        elif actual+min(3,expected*.02)<expected:
            raise ValueError(f"Video tải chưa đủ thời lượng ({actual:.1f}/{expected:.1f} giây).")
        result.rename(dest)
        try:clear_fragments(j)
        except OSError:pass
        actual=min(video["width"],video["height"])
        quality_note=f"Chất lượng thực tế {actual}p" if height and actual<height else ""
        return "\n".join(filter(None,(warning,quality_note)))


def public_archive(source,q,page):
    from urllib.parse import quote
    def read(url,**params):
        res=requests.get(url,params=params,headers={"User-Agent":"SDStudio/1.0 (video library)"},timeout=25)
        res.raise_for_status()
        return res.json()
    def card(url,name,image):
        return dict(id=url,address=url,title=name,cover=image,episodes=1)
    if source=="Wikimedia Commons":
        data=read("https://commons.wikimedia.org/w/api.php",action="query",format="json",formatversion=2,
            generator="search",gsrnamespace=6,gsrlimit=16,gsroffset=(page-1)*16,gsrsearch=(q or "nature")+" filetype:video",
            prop="imageinfo",iiprop="url|mime|mediatype|size",iiurlwidth=320)
        rows=[card(x["url"],p["title"].removeprefix("File:"),x.get("thumburl",""))
              for p in data.get("query",{}).get("pages",[]) for x in p.get("imageinfo",[]) if x["mime"].startswith("video/")]
        return dict(series=rows,hasNext="continue" in data)
    params={"fl[]":["identifier","title"],"rows":8,"page":page,"output":"json",
            "q":"mediatype:movies AND NOT access-restricted-item:true AND "+(json.dumps(q,ensure_ascii=False) if q else "collection:prelinger")}
    if not q:
        params["sort[]"]="downloads desc"
    data=read("https://archive.org/advancedsearch.php",**params)["response"]
    def metadata(doc):
        id=quote(doc["identifier"],safe="")
        item=read("https://archive.org/metadata/"+id)
        if item.get("is_dark") or item.get("metadata",{}).get("access-restricted-item"):
            return
        files=[x["name"] for x in item.get("files",[]) if not x.get("private") and
               x["name"].lower().endswith((".mp4",".webm",".mov",".mkv")) and ".." not in x["name"].split("/")]
        if files:
            path=min(files,key=lambda s:not s.endswith(".mp4"))
            return card("https://archive.org/download/"+id+"/"+quote(path),doc.get("title",id),"https://archive.org/services/img/"+id)
    with ThreadPoolExecutor(4) as pool:
        return dict(series=list(filter(None,pool.map(metadata,data["docs"]))),hasNext=page*8<data["numFound"])


def bili_public(url,quality,path):
    u=urlsplit(url)
    bvid=u.path.strip("/").split("/")[-1]
    if not re.fullmatch("BV[a-zA-Z0-9]{10}",bvid):
        raise ValueError("Không xác định được mã video.")
    n=int(parse_qs(u.query).get("p",["1"])[0])
    api="https://api.bilibili.com/x/"
    cid=get(api+"web-interface/view",bvid=bvid)["pages"][n-1]["cid"]
    items=get(api+"player/playurl",bvid=bvid,cid=cid,platform="html5",fnval=1,qn=16 if quality=="360" else 32)["durl"]
    media=urlsplit(items[0]["url"])
    if (len(items)!=1 or media.scheme!="https" or not media.path.endswith(".mp4") or
        not (media.hostname.endswith((".bilivideo.cn",".bilivideo.com")) or media.hostname=="upos-hz-mirrorakam.akamaized.net")):
        raise ValueError("Không có MP4 công khai phù hợp.")
    with requests.get(media.geturl(),headers={"Referer":"https://www.bilibili.com/"},timeout=45,stream=True) as res:
        res.raise_for_status()
        with path.open("wb") as f:
            for chunk in res.iter_content(262144):
                f.write(chunk)
    if items[0].get("size") and int(items[0]["size"])!=path.stat().st_size:
        raise ValueError("Tệp MP4 chưa đủ dữ liệu.")
