"""Public search pages and Manju share metadata. No browser state or script execution."""
import json
import re
from html import unescape
from urllib.parse import urljoin,urlsplit,quote,unquote
from bs4 import BeautifulSoup
import requests


def read_page(url,source):
    from video_sources import platform
    for _ in range(5):
        u=urlsplit(url)
        if u.scheme!="https" or u.username or u.password or u.port not in (None,443) or platform(url)!=source:
            raise ValueError("Đường dẫn trang công khai không hợp lệ.")
        from link_profiles import site_cookies
        cookies=site_cookies(url) if source in ("Facebook","TikTok") else None
        with requests.get(url,headers={"User-Agent":"Mozilla/5.0"},cookies=cookies,
                          stream=True,timeout=(8,18),allow_redirects=False) as response:
            response.raise_for_status()
            if response.is_redirect:
                url=urljoin(url,response.headers["location"])
                continue
            raw=bytearray()
            for block in response.iter_content(65536):
                raw.extend(block)
                if len(raw)>8*1024*1024:raise ValueError("Nội dung trang quá lớn.")
            return BeautifulSoup(raw.decode("utf8","replace"),"html.parser"),url
    raise ValueError("Trang chuyển hướng quá nhiều lần.")


_STATE=re.compile(r"(?:window\.)?(?:_ROUTER_DATA|_SSR_HYDRATED_DATA|__INITIAL_STATE__)\s*=\s*")
_JS_TOKEN=re.compile(r'"(?:\\.|[^"\\])*"|\bundefined\b')


def embedded(doc):
    decoder=json.JSONDecoder()
    stack=[]
    for script in doc.find_all("script",limit=250):
        text=unescape(script.string or "").strip()
        if script.get("id")=="RENDER_DATA" or text[:3].lower() in ("%7b","%5b"):
            text=unquote(text).strip()
        if text.startswith(("{","[")):
            try:
                stack.append(json.loads(text.rstrip(";")))
                continue
            except (ValueError,RecursionError):pass
        positions=[m.end() for m in _STATE.finditer(text)]
        if not positions and text.startswith("window.") and "=" in text:
            positions=[text.index("=")+1]
        if positions:
            # Preserve offsets and strings when normalizing JavaScript undefined.
            text=_JS_TOKEN.sub(lambda m:"null     " if m[0]=="undefined" else m[0],text)
            for offset in reversed(positions[:32]):
                try:stack.append(decoder.raw_decode(text,re.compile(r"\s*").match(text,offset).end())[0])
                except (ValueError,RecursionError):continue
    stack=[(item,0) for item in reversed(stack)]
    for _ in range(20000):
        if not stack:return
        value,depth=stack.pop()
        if isinstance(value,dict):yield value
        if depth<16 and isinstance(value,(dict,list)):
            stack.extend((v,depth+1) for v in (value.values() if isinstance(value,dict) else value))


def search_social(source,q,limit):
    from video_sources import platform
    target={"Facebook":"https://www.facebook.com/search/videos/?q=","TikTok":"https://www.tiktok.com/search/video?q="}[source]+quote(q,safe="")
    doc,base=read_page(target,source)
    rows={}
    def add(href,title):
        address=urljoin(base,href).split("?")[0].split("#")[0]
        m=re.search(r"/(?:video|videos|reel)/(\d+)(?:/|$)",address)
        if m and platform(address)==source and urlsplit(address).scheme=="https" and len(rows)<limit:
            rows.setdefault(m[1],dict(id=address,address=address,title=str(title or source+" "+m[1])[:180],cover="",source=source))
    for anchor in doc.select("a[href]"):add(anchor["href"],anchor.get_text(" ",strip=True) or anchor.get("aria-label"))
    for node in embedded(doc):
        if source=="TikTok" and isinstance(node.get("author"),dict) and node.get("video"):
            user=node["author"].get("uniqueId")
            if user:add(f"/@{quote(user,safe='')}/video/{node.get('id')}",node.get("desc"))
        for field in ("permalink_url","shareUrl","url"):
            href=node.get(field)
            if isinstance(href,str) and "/video" in href:add(href,node.get("title"))
    if not rows:raise ValueError(f"{source} không trả video công khai cho từ khóa này. Hãy thử liên kết video hoặc kênh.")
    return dict(series=list(rows.values()),hasNext=False)


def episode_seconds(meta):
    import math
    if not isinstance(meta,dict):
        return 0
    try:
        seconds = float(meta["duration_ms"])/1000 if meta.get("duration_ms") is not None else float(meta.get("duration") or 0)
    except (ValueError, TypeError, OverflowError):
        return 0
    return seconds if math.isfinite(seconds) and seconds>0 else 0


def manju_info(url):
    doc,base=read_page(url,"Manju")
    for node in embedded(doc):
        series=node.get("series_data")
        if not isinstance(series,dict):continue
        raw=node.get("play_url") or series.get("play_url")
        if not raw:continue
        status=node.get("BaseResp") or {}
        if not isinstance(status,dict) or status.get("StatusCode",0)!=0 or node.get("locked") or series.get("locked"):
            raise ValueError("Mạn kịch chưa cung cấp video trong link chia sẻ này.")
        identity=node.get("used_chapter_id") or series.get("used_chapter_id") or series.get("series_id")
        if not identity:raise ValueError("Trang chia sẻ Mạn kịch thiếu mã tập.")
        media=raw.strip() if isinstance(raw,str) else ""
        if media.startswith("//"):media="https:"+media
        if media.startswith("http://"):media="https://"+media[7:]
        u=urlsplit(media)
        if u.scheme!="https" or u.username is not None or u.password is not None or u.port not in (None,443):break
        if any(u.hostname==h or (u.hostname or "").endswith("."+h) for h in ("hainanyuyue.com","douyinvod.com","bytevod.com","bytecdn.cn","pstatp.com","zjcdn.com","volcvod.com")):
            meta=node.get("video_meta") or series.get("video_meta") or {}
            height=str(meta.get("height","")) if isinstance(meta,dict) else ""
            return dict(url=media,referer=base,id=str(identity),duration=episode_seconds(meta) or episode_seconds(node),
                        title=str(series.get("series_name") or series.get("title") or identity),
                        height=int(height) if height.isascii() and height.isdigit() and len(height)<=5 else 0)
        break
    raise ValueError("Mạn kịch chưa cung cấp luồng phát công khai cho tập này.")


def manju(url):
    info=manju_info(url)
    return info["url"],info["referer"]
