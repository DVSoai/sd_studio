"""Public catalogue pages. Keep provider cursors separate from the 16-card UI."""
import json
import re
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4
import requests
from bs4 import BeautifulSoup
from video_constants import MANGO

CHANNELS={"MangoTV":(2,3,50),"WeTV":(2,1,3),"iQIYI":(2,1,4)}
WETV="https://wetv.vip/api/explorar"
MGT="https://pianku.api.mgtv.com/rider/"
GENRE="main_genre_id,sub_genre_id"
LABELS={
    "romance":"Tình cảm","fantasy":"Kỳ ảo","comedy":"Hài","action":"Hành động","horror":"Kinh dị",
    "suspense":"Giật gân","mystery":"Bí ẩn","youth":"Thanh xuân","costume":"Cổ trang","urban":"Đô thị",
    "sweet love":"Tình yêu ngọt ngào","marriage":"Hôn nhân","drama":"Chính kịch","family":"Gia đình",
    "friendship":"Tình bạn","crime":"Tội phạm","war":"Chiến tranh","novel adaptation":"Chuyển thể tiểu thuyết",
    "contemporary":"Đương đại","ancient":"Cổ đại","sci-fi":"Khoa học viễn tưởng","thriller":"Giật gân",
    "revenge":"Báo thù","reality":"Thực tế","wuxia":"Kiếm hiệp","adventure":"Phiêu lưu",
    "animation":"Hoạt hình","police & criminal":"Cảnh sát và tội phạm","gangster":"Xã hội đen",
    "martial arts":"Võ thuật","vitality-themed":"Nhiệt huyết","inspiring":"Truyền cảm hứng",
    "comics adaptation":"Chuyển thể truyện tranh","school":"Học đường"}
WE_LABELS={"period costumes":"Cổ trang","feature film":"Phim truyện","romance":"Lãng mạn",
           "comedy":"Phim hài","suspense":"Hồi hộp","modern":"Hiện đại","idol":"Thần tượng",
           "music":"Âm nhạc","child":"Thiếu nhi"}

def fetch(url,**params):
    reply=requests.get(url,params=params,headers={"User-Agent":"Mozilla/5.0","Accept-Language":"en-US,en"},timeout=15)
    reply.raise_for_status()
    if url.endswith("film-library"):
        node=BeautifulSoup(reply.content,"html.parser").select_one("script#__NEXT_DATA__")
        if not node:raise ValueError("Chưa đọc được danh mục iQIYI.")
        return json.loads(node.string)["props"]["initialState"]["filmLibrary"]["labelfilter"]
    return reply.json()


def options(source,channel):
    if source=="MangoTV":
        data=fetch(MGT+"config/channel/v1",channelId=channel,allowedRC=1,platform="pcweb",_support=10000000)
        tags=next((x["items"] for x in data["data"]["listItems"] if x["eName"]=="kind"),[])
        return [(x["tagId"],x["tagName"]) for x in tags if x["tagId"]!="a1"]
    if source=="WeTV":
        data=fetch(WETV,first_category=channel,pageCtx="from=0&size=1")
        tags=next((x["options"] for x in data.get("filters",[]) if x["key"]==GENRE),[])
        return [(x["value"],x["name"]) for x in tags if x.get("value") and str(x["value"])!="0"]
    groups=fetch("https://www.iq.com/film-library",chnid=channel)
    tags=next((x["children"] for x in groups if str(x["id"])==str(channel)),[])
    return [(x["type"],x["labelName"]) for g in tags if g["classify"]=="Category"
            for x in g.get("labelArr",[]) if x.get("type")]


def filters(source,category):
    channels=CHANNELS[source]
    if category:channels=[channels[category-1]]
    labels=LABELS|WE_LABELS if source=="WeTV" else LABELS
    grouped={}
    with ThreadPoolExecutor(len(channels)) as pool:
        for channel,entries in zip(channels,pool.map(lambda ch:options(source,ch),channels)):
            for value,name in entries:
                name=name.strip()
                label=MANGO.get(name,labels.get(name.casefold(),name))
                if label:grouped.setdefault(label,{})[channel]=str(value)
    return grouped


def read_batch(source,ch,tag,pos):
    rows=[]
    def add(key,title,address,cover,story,episodes=0,badge=""):
        if key and title:
            rows.append(dict(id=key,title=title,address=address,cover=(cover or "").replace("http:","https:"),
                             story=story or "",episodes=episodes,badge=badge or source))
    if source=="WeTV":
        args={"pageCtx":pos}
        if ch:args["first_category"]=ch
        if tag:args[GENRE]=tag
        data=fetch(WETV,**args)
        for x in data["items"]:
            key=str(x.get("id") or "")
            if re.fullmatch("[a-z0-9]+",key):
                add(key,x.get("title"),"https://wetv.vip/en/play/"+key,x.get("imageUrl"),x.get("subtitle"))
        return rows,data.get("pageCtx") if data.get("hasNextPage") else None,0
    if source=="MangoTV":
        data=fetch(MGT+"list/pcweb/v3",channelId=ch,platform="pcweb",pn=pos,pc=32,hudong=1,
                   _support=10000000,kind=tag or "a1",area="a1",year="all",sort="all",chargeInfo="all")["data"]
        for x in data["hitDocs"]:
            key,vid=str(x.get("clipId") or ""),str(x.get("playPartId") or "")
            if not key.isdigit() or not vid.isdigit() or vid=="0":continue
            info=x.get("updateInfo") or ""
            add(key,x.get("title"),f"https://www.mgtv.com/b/{key}/{vid}.html",x.get("imgV") or x.get("img"),
                x.get("story"),int((re.findall(r"\d+",info) or [0])[0]),"MangoTV · "+info if info else "MangoTV")
        return rows,pos+1 if data["hitDocs"] and data.get("hasMore") else None,int(data.get("totalHits") or 0)
    data=fetch("https://pcw-api.iq.com/api/albumList",deviceId=uuid4().hex,platformId=3,langCode="en_us",
               modeCode="vn",pn=pos,ps=20,chnId=ch,tagValues=tag+",s11" if tag else "s11",pspUid="",pspStatus=-1)["data"]
    total=int(data.get("total") or 0)
    for x in data["epg"]:
        key=str(x.get("qipuIdStr") or "")
        if not re.fullmatch("[a-z0-9]+",key):continue
        cover=x.get("albumPic") or (x.get("imgDTO") or {}).get("img") or x.get("albumWebpPic")
        add(key,x.get("name"),"https://www.iq.com/album/"+key,cover,x.get("desc"),x.get("total") or x.get("order") or 0)
    more=pos*20<total if total else len(data["epg"])>=20
    return rows,pos+1 if data["epg"] and more else None,total


def browse(source,category,topic,page):
    if not 0<=category<=3:raise ValueError("Thể loại không hợp lệ.")
    error=""
    try:groups=filters(source,category)
    except (requests.RequestException,ValueError,KeyError,TypeError,AttributeError):
        groups={}
        error="Chưa tải được chủ đề. Hãy chọn lại thể loại để thử lại."
    channels=CHANNELS[source]
    if category:channels=[channels[category-1]]
    elif source=="WeTV":channels=[0]
    routes=groups.get(topic) if topic else dict.fromkeys(channels,"")
    if not routes:raise ValueError(error or "Chủ đề không còn trong danh mục. Hãy chọn lại thể loại.")
    start="from=0&size=30" if source=="WeTV" else 1
    queue=[(ch,tag,start) for ch,tag in routes.items()]
    seen=set()
    items={}
    total=0
    for _ in range(page+8):
        if not queue or len(items)>=page*16:break
        cursor=queue.pop(0)
        if cursor in seen:continue
        seen.add(cursor)
        rows,following,count=read_batch(source,*cursor)
        if category:total=count
        for row in rows:items.setdefault(row["id"],row)
        next_cursor=(*cursor[:2],following)
        if following and next_cursor not in seen:queue.append(next_cursor)
    return dict(series=list(items.values())[(page-1)*16:page*16],hasNext=bool(queue) or len(items)>page*16,
                total=total,topics=[dict(slug="",label="Tất cả chủ đề")]+[dict(slug=k,label=k) for k in groups],
                genreError=error)


def iqiyi_search(query,page):
    """Apply the channel filter before slicing the provider's 30-result batches."""
    items={}
    more=True
    for pn in range(1,page+9):
        result=fetch("https://pcw-api.iq.com/api/search2",pn=pn,ps=30,intentPn=1,intentPs=50,
                     chnId=0,dataType="1;should,2;should",platformId=3,modeCode="vn",langCode="en_us",
                     deviceId=uuid4().hex,isVip="false",pspUid="",pspStatus=-1,key=query[:200])
        data=result.get("data") or {}
        if str(result.get("code"))!="0" or not isinstance(data.get("epg"),list):
            raise ValueError("iQIYI chưa trả dữ liệu tìm kiếm hợp lệ.")
        for row in data["epg"]:
            key=str(row.get("qipuIdStr") or "")
            if not re.fullmatch("[a-z0-9]{6,24}",key) or str(row.get("chnId")) not in ("2","1","4"):continue
            title=BeautifulSoup(row.get("name") or "","html.parser").get_text().strip()
            if not title:continue
            image=row.get("imgDTO") or {}
            cover=row.get("albumPic") or image.get("img") or row.get("albumWebpPic") or image.get("imgWebp85") or ""
            count=str(row.get("total") or row.get("order") or "0")
            single=not bool(row.get("albumId"))
            address="https://www.iq.com/album/"+key+("?r_single=1" if single else "")
            items.setdefault(key,dict(id=key,title=title,address=address,
                episodes=int(count) if count.isdigit() else 0,cover=cover.replace("http:","https:"),
                story=row.get("desc") or "",single_video=single))
        more=bool(data["epg"]) and pn*30<int(data.get("docs") or data.get("total") or 0)
        if len(items)>=page*16 or not more:break
    return dict(series=list(items.values())[(page-1)*16:page*16],hasNext=len(items)>page*16 or more)


def wetv_episode_ids(body,key):
    """Read long text records referenced by the public WeTV play page."""
    payload=[]
    for match in re.finditer(r'self\.__next_f\.push\((\[1,.*?\])\)</script>',body,re.S):
        try:payload.append(json.loads(match[1])[1])
        except (IndexError,ValueError):continue
    stream="".join(payload)
    for album in re.finditer(r'"id":"'+re.escape(key)+r'"[^{}]{0,512}"video_ids_country":"\$([0-9a-f]+)"',stream):
        header=re.search(r'(?<![0-9a-f])'+album[1]+r':T([0-9a-f]{1,6}),',stream)
        if not header:continue
        length=int(header[1],16)
        text=stream[header.end():header.end()+length]
        if len(text)==length and re.fullmatch(r"[a-z0-9]{8,24}(?:,[a-z0-9]{8,24}){1,4999}",text):
            return list(dict.fromkeys(text.split(",")))
    return []


def wetv_complete(key,rows):
    response=requests.get("https://wetv.vip/en/play/"+key,headers={"Accept-Language":"en-US,en"},timeout=15)
    response.raise_for_status()
    ids=wetv_episode_ids(response.text,key)
    known={x["address"].split("?")[0].split("/")[-1]:x for x in rows}
    if len(ids)<=len(rows) or not set(known).issubset(ids):return rows
    return [dict(known.get(vid,{}),number=i,address=f"https://wetv.vip/en/play/{key}/{vid}")
            for i,vid in enumerate(ids,1)]
