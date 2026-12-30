"""Public MangoTV search results in an isolated, short-lived guest session."""
from pathlib import Path
import json
import time
import re
import tempfile
from websocket import WebSocketTimeoutException
from urllib.parse import urlsplit, parse_qs, urlencode, urljoin
from bs4 import BeautifulSoup


class SearchTimeout(ValueError):
    pass


def search_response(tab,query,page,seconds=25):
    # Listen only for the search page's public result for this exact term and page.
    deadline=time.monotonic()+seconds
    pending=set()
    while time.monotonic()<deadline:
        tab.socket.settimeout(2)
        try:
            event=json.loads(tab.socket.recv())
        except (TimeoutError, WebSocketTimeoutException):
            continue
        params=event.get("params",{})
        key=params.get("requestId")
        if event.get("method")=="Network.responseReceived":
            response=params.get("response",{})
            u=urlsplit(response.get("url",""))
            args=parse_qs(u.query)
            if (u.scheme=="https" and u.hostname=="mobileso.bz.mgtv.com" and u.path=="/pc/search/v2"
                    and args.get("q")==[query] and args.get("pn",["1"])==[str(page)]):
                if response.get("status")!=200:
                    raise ValueError("MangoTV chưa cung cấp kết quả cho phiên khách.")
                pending.add(key)
        if key in pending and event.get("method")=="Network.loadingFinished":
            tab.socket.settimeout(6)
            result=tab.call("Network.getResponseBody",requestId=key)
            text=result.get("body","")
            if result.get("base64Encoded"):
                import base64
                text=base64.b64decode(text).decode("utf8")
            payload=json.loads(text)
            if str(payload.get("code")) in ("0","200") and isinstance(payload.get("data"),dict):
                return payload["data"]
            raise ValueError("MangoTV chưa trả dữ liệu tìm kiếm hợp lệ.")
    raise SearchTimeout("MangoTV chưa trả dữ liệu tìm kiếm trong thời gian chờ.")


def search_page(tab,query,page):
    try:
        return search_response(tab,query,page)
    except SearchTimeout:
        # A slow guest page can fail to finish its first load. Retry once in place.
        if page!=1:raise
        tab.socket.settimeout(8)
        tab.call("Page.reload",ignoreCache=True)
        return search_response(tab,query,page)


def mango_search(query,page):
    from web_sessions import browser,Connection
    query=query.strip()[:200]
    rows={}
    more=False
    with tempfile.TemporaryDirectory(prefix="sd-mango-",ignore_cleanup_errors=True) as tmp:
        with browser(Path(tmp)) as (host,control):
            target=control.call("Target.createTarget",url="about:blank")["targetId"]
            tab=Connection("ws://"+host+"/devtools/page/"+target)
            try:
                tab.call("Network.enable")
                tab.call("Page.navigate",url="https://so.mgtv.com/so?"+urlencode(dict(k=query)))
                for n in range(1,min(20,8*page)+1):
                    try:data=search_page(tab,query,n)
                    except ValueError:
                        if n==1:raise
                        break
                    for row in mango_cards(data):
                        rows.setdefault(row["id"],row)
                    more=bool(data.get("hasMore")) and n<20
                    if not more or len(rows)>=16*page or n>=8*page:break
                    end=time.monotonic()+8
                    while time.monotonic()<end:
                        result=tab.call("Runtime.evaluate",expression="""(()=>{
                            if(location.origin!=='https://so.mgtv.com')return false;
                            const buttons=[...document.querySelectorAll('.hitv_page-jump')].filter(x=>x.offsetWidth);
                            const next=buttons.find(x=>x.innerText.trim()==='%d')||buttons.find(x=>x.querySelector('.hitv-arr-right'));
                            if(!next)return false;
                            next.click();return true;
                        })()"""%(n+1))
                        if result["result"].get("value"):break
                        time.sleep(.2)
                    else:break
            finally:
                tab.socket.close()
    return dict(series=list(rows.values())[(page-1)*16:page*16],
                hasNext=len(rows)>page*16 or (len(rows)>=page*16 and more))


def mango_cards(data):
    for block in data.get("contents") or ():
        if block.get("type") not in ("serial","movie"):continue
        value=block.get("data") or {}
        title=BeautifulSoup(value.get("title") or "","html.parser").get_text("",strip=False).strip()
        if not title:continue
        for src in value.get("sourceList") or ():
            u=urlsplit(urljoin("https://www.mgtv.com/",src.get("url") or ""))
            match=re.fullmatch(r"/b/(\d+)/(\d+)\.html",u.path)
            if u.hostname not in ("www.mgtv.com","w.mgtv.com") or not match:continue
            cover=urljoin("https://www.mgtv.com/",value.get("pic") or "")
            if urlsplit(cover).scheme!="https":cover=""
            count=len(src.get("videoList") or ())
            yield dict(id=match[1],address="https://www.mgtv.com"+u.path,title=title,
                       cover=cover,story=value.get("story") or "",episodes=count,
                       badge=f"MangoTV · {count} tập")
            break
