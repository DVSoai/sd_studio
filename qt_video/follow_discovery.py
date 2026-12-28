"""Look up related seasons without treating a similar title as a match."""
import html
import json
import re
import unicodedata
import requests
from video_sources import SERIES,validate


def split_title(text):
    title=unicodedata.normalize("NFKC",text).strip()
    m=re.search(r"(?i)(?:\s*[-:·(]?\s*(?:phần|mùa|season|part|s)\s*(\d{1,3}|III|II|IV|V|I)|第?([一二三四五六七八九十\d]+)[季部篇]|(?<=\D)([2-9]))\s*\)?$",title)
    if not m:return title,1
    n=next(x for x in m.groups() if x).upper()
    if n.isdigit():number=int(n)
    elif n in ("I","II","III","IV","V"):number=("I","II","III","IV","V").index(n)+1
    else:
        def digit(v):return "零一二三四五六七八九".find(v) if v else 0
        left,sep,right=n.partition("十")
        number=(digit(left) or 1)*10+digit(right) if sep else digit(left)
    return title[:m.start()].strip(" -:·"),number


def discover(catalog,source,key,row):
    original=row.get("Original") or row["Title"]
    result={}
    linked=[]
    try:
        if source=="Hongguo" and str(key).isdigit():
            r=requests.get("https://hongguoduanju.com/detail",params={"series_id":key},timeout=8)
            r.raise_for_status()
            text=html.unescape(r.text).replace('\\"','"')
            title=re.search(r'<title[^>]*>([^<]+)',text,re.I)
            if title:
                name=re.split(r"_高清|_在线|_红果| - ",title[1])[0].strip()
                if name and name not in ("红果短剧","红果"):original=name
            marker=re.search(r'"relatedDramas"\s*:\s*\[',text)
            if marker:
                try:
                    items=json.JSONDecoder().raw_decode(text,marker.end()-1)[0]
                except ValueError:
                    items=[]
                for item in items[:60]:
                    if not isinstance(item,dict):continue
                    sid=str(item.get("series_id") or "")
                    title=item.get("series_name")
                    if not re.fullmatch(r"[0-9]{8,24}",sid) or not isinstance(title,str):continue
                    count=str(item.get("episode_cnt") or 0)
                    if count=="0":
                        match=re.search(r"[0-9]{1,6}",str(item.get("episode_right_text") or ""))
                        if match:count=match[0]
                    linked.append(dict(id=sid,title=title,cover=item.get("series_cover") or "",
                        episodes=int(count) if re.fullmatch(r"[0-9]{1,6}",count) else 0,
                        address="https://hongguoduanju.com/detail?series_id="+sid))
            status=re.search(r'"series_status"\s*:\s*([012])\b',text)
            if status:result["completion"]="✓ Hoàn tất" if status[1]=="1" else "Đang phát"
            score=re.search(r'"(?:series_score|score)"\s*:\s*"?([1-9](?:\.\d+)?)"?[,}]',text)
            if score:result["score"]=score[1]
        elif source=="Phim truyền hình" and str(key).isdigit():
            r=requests.get("https://api.tvmaze.com/shows/"+str(key),timeout=8)
            r.raise_for_status()
            data=r.json()
            original=data.get("name") or original
            if data.get("status") in ("Ended","Running"):result["completion"]="✓ Hoàn tất" if data["status"]=="Ended" else "Đang phát"
            result["score"]=data.get("rating",{}).get("average")
    except (requests.RequestException,ValueError):pass
    result["original"]=original
    base,part=split_title(original)
    def norm(s):return re.sub(r"[\W_]+","",s.casefold())
    if len(norm(base))<3:return result
    def search(query):
        try:
            return catalog.query(dict(action=SERIES[source]+"-page",query=query,page=1,translate=False))["series"][:30]
        except (ValueError,KeyError,RuntimeError,OSError):
            return []

    found={}
    used={str(key)}
    def merge(rows,expected=None):
        for item in rows:
            sid=str(item.get("id") or "")
            if not sid or sid in used:continue
            title=item.get("original") or item.get("title") or ""
            name,n=split_title(title)
            if norm(name)!=norm(base) or n==part or n<1 or n in found:continue
            if expected is not None and n!=expected:continue
            try:validate(source,sid,item["address"],title)
            except (ValueError,KeyError):continue
            used.add(sid)
            found[n]=dict(source=source,id=sid,title=item["title"],address=item["address"],
                          cover=item.get("cover",""),episodes=item.get("episodes",0),part=n)

    merge(linked)
    merge(search(base))
    if source=="Hongguo":
        result["part"]=part
        # Recommendations are truncated. Preserve previously matched seasons
        # and bound exact-name probes even for malformed season numbers.
        merge(row.get("Details",{}).get("related",[]))
        if original.endswith("季") and 1<part<=99:
            digits="零一二三四五六七八九"
            missing=[i for i in range(1,part) if i not in found]
            for i in missing[:5]:
                tens,ones=divmod(i,10)
                number=((digits[tens] if tens>1 else "")+"十" if tens else "")+(digits[ones] if ones else "")
                merge(search(base+("第"+number+"季" if i>1 else "")),i)
    if found:result["related"]=[found[n] for n in sorted(found)]
    return result
