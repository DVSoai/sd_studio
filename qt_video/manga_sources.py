"""Public manga catalogues. Resolve temporary page URLs only when downloading."""
import ast
import json
import re
import time
from urllib.parse import urlsplit, urljoin, urlencode
from urllib.request import Request, HTTPRedirectHandler, build_opener
from urllib.error import HTTPError
from bs4 import BeautifulSoup

NAMES = ["Weeb Central", "MangaDex", "MANGA Plus Creators", "MangaTown", "MangaKatana"]
HOSTS = ["weebcentral.com", "mangadex.org", "mangaplus-creators.jp", "www.mangatown.com", "mangakatana.com"]
BASE = ["https://" + x for x in HOSTS]
CDNS = ("planeptune.us", "compsci88.com", "mangahere.org", "mangahere.com", "mangadex.network", "mangadex.org",
        "mangatown.com", "mangakatana.com", "weebcentral.com", "mangaplus-creators.jp")
API = "https://api.mangadex.org"
UUID = r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}"


def checked(url):
    u = urlsplit(url)
    if u.scheme != "https" or u.username or u.password or u.port or not any(
            u.hostname == h or (u.hostname or "").endswith("." + h) for h in CDNS):
        raise ValueError("Liên kết ngoài nguồn truyện được hỗ trợ.")
    return url


class Redirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return super().redirect_request(req, fp, code, msg, headers, checked(newurl))


def fetch(url, referer="", image=False):
    headers = {"User-Agent": "SDStudio/1.0", "Accept-Encoding": "identity",
               "Accept": "image/*" if image else "application/json,text/html;q=0.9,*/*;q=0.5"}
    if referer:
        headers["Referer"] = checked(referer)
    limit = (40 if image else 5) * 1024 * 1024
    request = Request(checked(url), headers=headers)
    opener = build_opener(Redirect)
    for attempt in range(3):
        delay = 2 ** attempt
        try:
            with opener.open(request, timeout=20) as reply:
                checked(reply.geturl())
                data = bytearray()
                while chunk := reply.read(128 * 1024):
                    if len(data) + len(chunk) > limit:
                        raise ValueError("Tệp từ nguồn manga vượt dung lượng cho phép.")
                    data.extend(chunk)
                if data:
                    return bytes(data)
                raise OSError("Nguồn trả tệp trống.")
        except HTTPError as error:
            error.close()
            if error.code in (401, 403):
                raise RuntimeError("Nguồn đang yêu cầu đăng nhập hoặc chặn truy cập. Mở trang nguồn để kiểm tra.") from error
            if error.code == 404:
                raise RuntimeError("Trang/chương này không còn trên nguồn (404).") from error
            if attempt == 2 or (error.code != 429 and error.code < 500):
                raise RuntimeError(f"Nguồn manga trả lỗi HTTP {error.code}.") from error
            try:
                delay = min(30, max(1, float((error.headers or {}).get("Retry-After", delay))))
            except (ValueError, TypeError):
                pass
        except OSError as error:
            if attempt == 2:
                raise RuntimeError("Không kết nối được nguồn manga. Kiểm tra mạng và thử lại.") from error
        time.sleep(delay)


def html(url):
    for delay in (0,1,2):
        time.sleep(delay)
        doc=BeautifulSoup(fetch(url).decode("utf-8", "replace"), "html.parser")
        if doc.find(["article","a","img","select"]):
            return doc
    raise ValueError("Nguồn trả trang trống, hãy thử lại sau.")


def api(url, **params):
    raw = fetch(url + ("?" + urlencode(params, doseq=True) if params else ""))
    try:
        return json.loads(raw)
    except ValueError:
        raise ValueError("Nguồn chưa trả dữ liệu truyện. Hãy thử lại sau.") from None


def text(node, sel):
    x = node.select_one(sel)
    return x.get_text(" ", strip=True) if x else ""


def cover(node):
    img = node.select_one("img")
    if not img:
        return ""
    return (img.get("data-src") or img.get("lazy-src") or img.get("src") or "").replace("http:", "https:")


def book(i, url, title, pic="", author="", genres=None, desc="", status="Đang cập nhật", latest=""):
    return dict(source=i, provider=NAMES[i], url=checked(url), title=title, cover=urljoin(BASE[i],pic) if pic else "",
                author=author or "", genres=genres or [], description=desc or "", status=status,
                latest=latest or "Xem danh sách chương")


def dex(row):
    a = row["attributes"]
    title = a["title"].get("en") or next(iter(a["title"].values()))
    rels = row["relationships"]
    file = next((r["attributes"]["fileName"] for r in rels if r["type"]=="cover_art" and r.get("attributes")), "")
    pic = f"https://uploads.mangadex.org/covers/{row['id']}/{file}.256.jpg" if file else ""
    return book(1, BASE[1]+"/title/"+row["id"], title, pic,
                ", ".join(r["attributes"]["name"] for r in rels if r["type"]=="author" and r.get("attributes")),
                [g["attributes"]["name"]["en"] for g in a["tags"]],
                a["description"].get("vi") or a["description"].get("en"),
                {"completed":"Hoàn thành","hiatus":"Tạm ngưng","cancelled":"Đã ngưng"}.get(a["status"],"Đang cập nhật"))


def direct(i, url):
    if urlsplit(checked(url)).hostname.removeprefix("www.") != HOSTS[i].removeprefix("www."):
        raise ValueError("Hãy chọn đúng nguồn của liên kết.")
    path = urlsplit(url).path
    if i == 1:
        return search(1, path, 1, "en")
    if not re.match([r"/series/[\w-]+", "", r"/(episodes|titles)/[\w-]+", r"/manga/[^/]+",r"/manga/[^/]+"][i],path):
        raise ValueError("Cần đường dẫn đến bộ truyện.")
    if i in (3,4):
        url = BASE[i]+"/manga/"+path.split("/")[2]+("/" if i==3 else "")
    doc = html(url)
    if i==2 and "/episodes/" in path:
        t = json.loads(doc.select_one("[react=viewer]")["data-title"])
        return [creator(t)]
    title = text(doc, "h1") if i!=2 else text(doc, "title").split(" | ")[0]
    img = doc.select_one("meta[property='og:image']")
    if not title:
        raise ValueError("Không đọc được tên truyện.")
    return [book(i,url,title,img["content"] if img else cover(doc))]


def creator(t):
    latest=t.get("latest_episode") or {}
    row=book(2,BASE[2]+"/titles/"+t["contents_id"]+"/",t["title"],t.get("thumbnail") or "",
                (t.get("author") or {}).get("name"),[(t.get("tag") or {}).get("label","")],t.get("description"),
                "Hoàn thành" if t.get("is_completed") or t.get("is_oneshot") else "Đang cập nhật",
                "Chương "+str(latest.get("numbering") or 1))
    if latest.get("contents_id"):
        row["recent"]=dict(source=2,title=row["latest"],url=BASE[2]+"/episodes/"+latest["contents_id"]+"/")
    return row


def dex_catalog(entries):
    rows=[dex(t) for t in entries]
    ids=[t["attributes"].get("latestUploadedChapter") for t in entries]
    keys=list(dict.fromkeys(k for k in ids if k))
    if keys:
        try:
            data=api(API+"/chapter",**{"ids[]":keys,"limit":len(keys)})
            latest={row["id"]:row["attributes"] for row in data["data"]}
            for b,k in zip(rows,ids):
                a=latest.get(k)
                if not a:continue
                title="Chương "+str(a["chapter"]) if a.get("chapter") else "Oneshot"
                b["latest"]=title+" · "+(a.get("translatedLanguage") or "").upper()
                if not a.get("externalUrl") and a.get("pages"):
                    b["recent"]=dict(title=title,url=BASE[1]+"/chapter/"+k,source=1)
        except (OSError,ValueError,KeyError,TypeError):
            pass
    return rows


def search(i, q="", page=1, lang="en"):
    if i not in range(len(NAMES)) or page<1:
        raise ValueError("Nguồn hoặc số trang không hợp lệ.")
    q = q.strip()
    if len(q)>300:
        raise ValueError("Từ khóa quá dài.")
    if q.startswith(("http://","https://")):
        return direct(i,q.replace("http://","https://",1)) if page==1 else []
    base = BASE[i]
    if i==1:
        ident = re.search(UUID,q)
        params = {"includes[]":["cover_art","author"]}
        if ident:
            return [dex(api(API+"/manga/"+ident[0], **params)["data"])] if page==1 else []
        params.update({"limit":20,"offset":20*(page-1),"contentRating[]":["safe","suggestive"],
                       "order[followedCount]":"desc","hasAvailableChapters":"true","availableTranslatedLanguage[]":lang})
        if q:
            params["title"]=q
        return dex_catalog(api(API+"/manga",**params)["data"])
    if i==2 and not q:
        return [creator(t) for t in api(base+"/api/genres/fantasy/titles",s="p7_desc",l="en",page=page)["titles"] if t.get("contents_id") and t.get("latest_episode")]
    if i==0:
        params = dict(limit=32,offset=(page-1)*32,sort="Best Match" if q else "Popularity",order="Descending",
                      official="Any",adult="False",display_mode="Full Display")
        if q:
            params["text"]=q
        path="/search/data?"+urlencode(params)
        sel="article"
    elif i==2:
        if page>1:return []
        path="/keywords?"+urlencode(dict(q=q,l="en"))
        sel=".item-search"
    elif i==3:
        path="/search?"+urlencode(dict(name=q,page=page)) if q else "/directory/"+str(page)+".htm?rating.za"
        sel=".manga_pic_list li"
    else:
        path=("/" if page==1 else f"/page/{page}")+"?"+urlencode(dict(search=q,search_by="book_name"))
        sel="#book_list .item, .list-wrap .item"
    doc=html(base+path)
    if i==4 and not q and not doc.select_one(sel):
        if page>1:
            return []
        sel="#hot_book .item"
    rows={}
    nodes=doc.select(sel)
    # The first Katana search screen includes popular books after the matches.
    if i==4 and q and page==1 and nodes:
        nodes.extend(doc.select("#hot_book .item"))
    for node in nodes:
        if i in (2,3,4) and len(rows)>=40:
            break
        a=node.select_one(['a[href*="/series/"]:not(:has(img))',"","a.title-area",".title a",".title a"][i])
        if not a:
            continue
        title=(a.get("title") if i==3 else None) or a.get_text(" ",strip=True)
        url=urljoin(base,a["href"]).replace("http://","https://")
        pic=cover(node)
        if i==2:
            key=re.search(r"/u/title/([\w-]+)/",pic)
            if key:
                url=base+"/titles/"+key[1]+"/"
        genres=[x.get_text(strip=True) for x in node.select('a[href*="/genre"],a[href*="/directory/0-"],a[href*="/genres/"],.genres a')]
        if i==0:
            tags=node.get_text(" ",strip=True).partition("Tag(s):")[2]
            genres=[x.strip() for x in tags.split(",") if x.strip()]
        rows[url]=book(i,url,title,pic,text(node,".author-name, .author, a[href*='/authors/'], a[href*='?author=']"),genres,
                       text(node,".summary, .description, .summary_content, p.line-clamp-3"),
                       "Hoàn thành" if "Completed" in node.get_text() else "Đang cập nhật",
                       text(node,".new_chapter a, .chapter a"))
        if i in (3,4):
            for recent in node.select('a[href*="/c"]'):
                target=urljoin(base,recent["href"]).replace("http:","https:")
                if target.startswith(url.rstrip("/")+"/c") and recent.get_text(strip=True):
                    rows[url]["latest"]=recent.get_text(strip=True)
                    rows[url]["recent"]=dict(source=i,title=rows[url]["latest"],url=checked(target))
                    break
    return list(rows.values())


def chapters(b, lang="en"):
    i,url=b["source"],b["url"]
    rows={}
    def add(link,title):
        link=checked(urljoin(BASE[i],link).replace("http://","https://"))
        rows[link]=dict(url=link,title=title,source=i,language=lang if i==1 else "en")
    if i==1:
        offset=0
        while offset<20000:
            data=api(API+"/manga/"+url.split("/")[-1]+"/feed", **{"limit":100,"offset":offset,
                     "translatedLanguage[]":lang,"order[chapter]":"asc","order[volume]":"asc","includeFutureUpdates":0,
                     "includeEmptyPages":0,"includeExternalUrl":0,"contentRating[]":["safe","suggestive"]})
            for entry in data["data"]:
                a=entry["attributes"]
                if not a.get("externalUrl") and a.get("pages"):
                    add("/chapter/"+entry["id"],("Chương "+str(a["chapter"]) if a.get("chapter") else "Oneshot")+(" · "+a["title"] if a["title"] else ""))
                    rows[BASE[1]+"/chapter/"+entry["id"]]["pages"]=a["pages"]
            offset+=len(data["data"])
            if not data["data"] or offset>=data["total"]:
                break
            time.sleep(.25)
    else:
        if i==0:
            url="/".join(url.split("/")[:5])+"/full-chapter-list"
        if i==2 and "/episodes/" in url:
            url=direct(i,url)[0]["url"]
        if i==2:
            visited=set()
            while url not in visited and len(visited)<100:
                visited.add(url)
                doc=html(url)
                for a in doc.select('.mod-ct-series a[href*="/episodes/"]'):
                    number=text(a,".number").lstrip("#").lstrip("0") or "0"
                    add(a["href"],"Chương "+number)
                nxt=doc.select_one("a.next[href]")
                if not nxt:break
                nxt=checked(urljoin(url,nxt["href"]))
                if urlsplit(nxt).hostname!=HOSTS[2] or urlsplit(nxt).path!=urlsplit(url).path:
                    raise ValueError("Liên kết phân trang chương không hợp lệ.")
                url=nxt
                time.sleep(.3)
            if rows:
                # Creators and the compact 223 view each reverse once. Preserve source
                # order here so newest-first mirrors the actual desktop presentation.
                return list(rows.values())
        doc=html(url)
        for a in doc.select(['a[href*="/chapters/"]',"",'a[href*="/episodes/"]',".chapter_list a",".chapters a"][i]):
            title=a.get_text(" ",strip=True)
            if i==0:
                title=text(a,"span.grow span") or title.split("Last Read")[0]
            if i==2:
                num=re.search(r"#(\d+)",title)
                if not num:
                    continue
                title="Chương "+str(int(num[1]))
            if i==3 and not re.search(r"/c[\d.]+/?$",a["href"]):
                continue
            add(a["href"],title.strip())
    if not rows:
        raise ValueError("Không có chương công khai với ngôn ngữ này.")
    if i==1:
        return list(reversed(rows.values()))
    return list(rows.values())


def pages(ch):
    i,url=ch["source"],ch["url"]
    if i==0:
        doc=html(url.rstrip("/")+"/images?reading_style=long_strip")
        links=[urljoin(url,a["src"]) for a in doc.select("#chapter-images img[src]") if re.fullmatch(r"Page \d+",a.get("alt",""))]
    elif i==1:
        d=api(API+"/at-home/server/"+url.split("/")[-1],forcePort443="true")
        links=[d["baseUrl"]+"/data/"+d["chapter"]["hash"]+"/"+x for x in d["chapter"]["data"]]
    elif i==2:
        viewer=html(url).select_one("[react=viewer]")
        if not viewer:
            raise ValueError("Chưa có bản đọc công khai.")
        imgs=json.loads(viewer["data-pages"])["pc"]
        links=[p["image_url"] for p in sorted(imgs,key=lambda p:int(p["page_no"]))]
    elif i==3:
        doc=html(url)
        from concurrent.futures import ThreadPoolExecutor
        def collect(doc):
            images=doc.select("#viewer img[src][alt]") or doc.select("img#image[src],img.image[src]")
            if not images:
                raise ValueError("Một trang MangaTown chưa trả ảnh. Hãy chọn tải lại chương.")
            return [checked(urljoin(url,x["src"]).replace("http:","https:")) for x in images]
        links=collect(doc)
        if len(links)==1:
            opts=doc.select("select:not([id]) option[value]") or doc.select("select:not(.chapter_select) option[value]")
            if len(opts)>2000:raise ValueError("Chương MangaTown vượt số trang cho phép.")
            targets=[]
            for opt in opts[1:]:
                dest=urljoin(url,opt["value"]).replace("http:","https:")
                if dest.startswith(url.rstrip("/")+"/") and re.search(r"/\d+\.html$",urlsplit(dest).path):
                    targets.append(dest)
            with ThreadPoolExecutor(4) as pool:
                for n in range(0,len(targets),4):
                    time.sleep(.1)
                    for batch in pool.map(lambda x:collect(html(x)),targets[n:n+4]):
                        links.extend(batch)
    else:
        m=re.search(rb"var\s+thzq\s*=\s*(\[[^;]+?\])\s*;",fetch(url))
        links=ast.literal_eval(m[1].decode()) if m else []
    if not isinstance(links,list) or not 0<len(links)<=2000:
        raise ValueError("Không đọc được danh sách trang.")
    return list(dict.fromkeys(checked(x) for x in links))


def image_bytes(ch,link):
    return fetch(link,ch["url"],True)

