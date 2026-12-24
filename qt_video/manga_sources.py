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
    headers = {"User-Agent": "SDStudio/1.0", "Accept": "*/*"}
    if referer:
        headers["Referer"] = referer
    limit = (32 if image else 12) * 1024 * 1024
    for attempt in range(2):
        try:
            with build_opener(Redirect).open(Request(checked(url), headers=headers), timeout=16) as reply:
                data = reply.read(limit+1)
                if len(data) > limit:
                    raise ValueError("Tệp từ nguồn quá lớn.")
                if not data and not attempt:
                    time.sleep(.6)
                    continue
                return data
        except HTTPError as e:
            if e.code < 500 or attempt:
                raise
        except OSError:
            if attempt:
                raise
        time.sleep(.6)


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
    return (img.get("data-src") or img.get("src") or "").replace("http:", "https:")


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
    return book(2,BASE[2]+"/titles/"+t["contents_id"]+"/",t["title"],t.get("thumbnail") or "",
                (t.get("author") or {}).get("name"),[(t.get("tag") or {}).get("label","")],t.get("description"),
                "Hoàn thành" if t.get("is_completed") else "Đang cập nhật")


def search(i, q="", page=1, lang="en"):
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
        return [dex(t) for t in api(API+"/manga",**params)["data"]]
    if i==2 and not q:
        return [creator(t) for t in api(base+"/api/genres/fantasy/titles",s="p7_desc",l="en",page=page)["titles"]]
    if i==0:
        params = dict(limit=32,offset=(page-1)*32,sort="Best Match" if q else "Popularity",order="Descending",
                      official="Any",adult="False",display_mode="Full Display")
        if q:
            params["text"]=q
        path="/search/data?"+urlencode(params)
        sel="article"
    elif i==2:
        path="/keywords/?"+urlencode(dict(q=q,page=page))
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
        if i==4 and len(rows)>=40:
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
    return list(rows.values())


def chapters(b, lang="en"):
    i,url=b["source"],b["url"]
    rows={}
    def add(link,title):
        link=checked(urljoin(BASE[i],link).replace("http://","https://"))
        rows[link]=dict(url=link,title=title,source=i)
    if i==1:
        offset=0
        while offset<10000:
            data=api(API+"/manga/"+url.split("/")[-1]+"/feed", **{"limit":100,"offset":offset,
                     "translatedLanguage[]":lang,"order[chapter]":"desc","includeFutureUpdates":0,
                     "includeEmptyPages":0,"includeExternalUrl":0,"contentRating[]":["safe","suggestive"]})
            for entry in data["data"]:
                a=entry["attributes"]
                if not a.get("externalUrl") and a.get("pages"):
                    add("/chapter/"+entry["id"],"Chương "+str(a["chapter"] or "—")+(" · "+a["title"] if a["title"] else ""))
            offset+=len(data["data"])
            if not data["data"] or offset>=data["total"]:
                break
            time.sleep(.25)
    else:
        if i==0:
            url="/".join(url.split("/")[:5])+"/full-chapter-list"
        if i==2 and "/episodes/" in url:
            url=direct(i,url)[0]["url"]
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
        opts=doc.select("select:not(.chapter_select) option[value]")
        links=list(dict.fromkeys(urljoin(url,x["value"]) for x in opts if x.get_text(strip=True).isdigit()))
        if not links and doc.select_one("img.image[src]"):
            links=[url]
    else:
        m=re.search(rb"var\s+thzq\s*=\s*(\[[^;]+?\])\s*;",fetch(url))
        links=ast.literal_eval(m[1].decode()) if m else []
    if not isinstance(links,list) or not 0<len(links)<=2000:
        raise ValueError("Không đọc được danh sách trang.")
    return [checked(x) for x in links]


def image_bytes(ch,link):
    if ch["source"]==3:
        img=html(link).select_one("img#image, img.image")
        if not img:
            raise ValueError("Trang thiếu ảnh.")
        link=urljoin(link,img["src"]).replace("http://","https://")
    return fetch(link,ch["url"],True)

