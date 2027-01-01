"""Public MangoTV search results in an isolated, short-lived guest session."""
from pathlib import Path
import json
import os
from websocket import WebSocketException
import time
import re
import tempfile
from websocket import WebSocketTimeoutException
from urllib.parse import urlsplit, parse_qs, urlencode, urljoin
from bs4 import BeautifulSoup


def check_cancel():
    flag=os.environ.get("SD_MANGO_CANCEL")
    if flag and Path(flag).is_file():
        raise ValueError("Đã dừng tìm kiếm MangoTV.")


class SearchTimeout(ValueError):
    pass


def search_response(tab,query,page,seconds=25):
    # Listen only for the search page's public result for this exact term and page.
    deadline=time.monotonic()+seconds
    pending=set()
    while time.monotonic()<deadline:
        check_cancel()
        tab.socket.settimeout(.4)
        try:
            raw=tab.socket.recv()
            if not raw:
                raise ValueError("Trình duyệt khách MangoTV đã đóng trước khi có kết quả.")
            event=json.loads(raw)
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
        if key in pending and event.get("method")=="Network.loadingFailed":
            raise ValueError("Kết nối đến MangoTV bị gián đoạn. Hãy thử lại.")
        if key in pending and event.get("method")=="Network.loadingFinished":
            tab.socket.settimeout(6)
            result=tab.call("Network.getResponseBody",requestId=key)
            text=result.get("body","")
            if result.get("base64Encoded"):
                import base64
                text=base64.b64decode(text).decode("utf8")
            payload=json.loads(text)
            if str(payload.get("code")) in ("0","200") and isinstance(payload.get("data"),dict):
                data=payload["data"]
                if isinstance(data.get("contents"),list):
                    return data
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
    check_cancel()
    try:
        return _guest_search(query,page)
    except (WebSocketException,ConnectionError,TimeoutError) as error:
        raise ValueError("Mất kết nối trình duyệt khách MangoTV. Hãy thử lại.") from error
    except (json.JSONDecodeError,KeyError,TypeError,AttributeError) as error:
        raise ValueError("Dữ liệu tìm kiếm MangoTV không hợp lệ.") from error


def _guest_search(query,page):
    from web_sessions import browser,Connection
    query=query.strip()[:200]
    rows={}
    more=False
    with tempfile.TemporaryDirectory(prefix="sd-mango-",dir=os.environ.get("SD_MANGO_TEMP"),ignore_cleanup_errors=True) as tmp:
        with browser(Path(tmp),check_cancel=check_cancel) as (host,control):
            check_cancel()
            target=control.call("Target.createTarget",url="about:blank")["targetId"]
            tab=Connection("ws://"+host+"/devtools/page/"+target)
            try:
                tab.call("Network.enable")
                tab.call("Page.navigate",url="https://so.mgtv.com/so?"+urlencode(dict(k=query)))
                for n in range(1,min(20,8*page)+1):
                    check_cancel()
                    data=search_page(tab,query,n)
                    for row in mango_cards(data):
                        rows.setdefault(row["id"],row)
                    more=str(data.get("hasMore")).lower() in ("1","true") and n<20
                    if not more or len(rows)>=16*page or n>=8*page:break
                    end=time.monotonic()+8
                    while time.monotonic()<end:
                        check_cancel()
                        result=tab.call("Runtime.evaluate",expression="""(()=>{
                            if(location.origin!=='https://so.mgtv.com')return false;
                            const buttons=[...document.querySelectorAll('.hitv_page-jump')].filter(x=>x.offsetWidth);
                            const next=buttons.find(x=>x.innerText.trim()==='%d')||buttons.find(x=>x.querySelector('.hitv-arr-right'));
                            if(!next)return false;
                            next.click();return true;
                        })()"""%(n+1))
                        if result["result"].get("value"):break
                        time.sleep(.2)
                    else:raise ValueError("Chưa chuyển được trang tìm kiếm MangoTV. Hãy thử lại.")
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
            videos=src.get("videoList") or ()
            count=len(videos)
            titles=[str(v.get("title","")).strip() for v in videos if isinstance(v,dict)]
            extras=sum(t.startswith("番外") for t in titles)
            bonuses=sum(t.startswith("彩蛋") for t in titles)
            yield dict(id=match[1],address="https://www.mgtv.com"+u.path,title=title,
                       cover=cover,story=value.get("story") or "",episodes=count,
                       candidateCount=count,specialCount=extras,bonusCount=bonuses,
                       badge=f"MangoTV · {count} mục" if count else "MangoTV")
            break
