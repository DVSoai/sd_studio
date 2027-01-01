"""Ordered, short-lived catalogue windows. Never persist media URLs or session state here."""
from collections import OrderedDict
import hashlib
import time

SOURCES = ("Hongguo","Huolong","MangoTV","WeTV","iQIYI","DramaBox","Anime","Phim truyền hình")


def count_key(row):
    return row.get("source"), str(row.get("id")), ("dub" if "?mode=dub" in (row.get("address") or "") else "sub")


def confirmed_counts(root, request, data):
    """Cache only the count from an actual episode listing, never the list's signed URLs."""
    from profile_store import atomic
    folder = root/"catalog-v1"
    def path(row):
        key = hashlib.sha256(repr(count_key(row)).encode()).hexdigest()
        return folder/("count-"+key+".json")
    if request["action"] == "episodes":
        rows = data.get("episodes")
        if rows and request.get("id"):
            try:
                folder.mkdir(parents=True,exist_ok=True)
                atomic(path(request),str(len(rows)).encode())
            except OSError:
                pass
        return data
    for row in data.get("series",()):
        if not row.get("id") or row.get("source") not in SOURCES:
            continue
        try:
            file = path(row)
            info = file.stat()
            if 0 <= time.time()-info.st_mtime < 300 and info.st_size <= 8:
                apply_count(row,int(file.read_text("ascii")))
        except (OSError,ValueError):
            pass
    return data


def apply_count(row, count):
    if count <= 0:
        return
    row.setdefault("listedCount",row.get("episodes"))
    row["episodes"] = row["confirmedCount"] = count
    row["badge"] = badge(row)


def badge(row):
    source = row.get("source","")
    original = row.get("badge") or ""
    if row.get("link_card") or source not in SOURCES:
        return original
    prefix = "" if source in ("Hongguo","Huolong") else source+" · "
    confirmed = row.get("confirmedCount")
    if confirmed:
        listed = row.get("listedCount")
        if source == "Hongguo" and str(listed).isdigit() and int(listed)>confirmed:
            return f"{confirmed}/{listed} tập"
        return f"{prefix}{confirmed} tập"
    if row.get("candidateCount"):
        return f"{prefix}{row['candidateCount']} mục"
    if not prefix or not original or original.endswith(" · 0 tập") or original=="0 tập":
        n = row.get("episodes")
        return f"{prefix}{n} tập" if n and str(n)!="0" else prefix.rstrip(" ·")
    return original


def count_hint(row):
    notes = []
    if row.get("candidateCount"):
        notes.append(f"Tìm thấy {row['candidateCount']} mục.")
        if row.get("specialCount"):
            notes.append(f"{row['specialCount']} ngoại truyện.")
        if row.get("bonusCount"):
            notes.append(f"{row['bonusCount']} video bổ sung.")
    if row.get("confirmedCount"):
        kind = "tập chính" if row.get("source")=="MangoTV" else "tập trong danh sách"
        notes.append(f"Đã xác nhận {row['confirmedCount']} {kind}.")
    return " ".join(notes)


class Window:
    """Commit only after a complete display page. Failed reads never advance the cursor."""
    def __init__(self):
        self.created = time.monotonic()
        self.pages = []
        self.seen = set()
        self.tail = []
        self.raw = 1
        self.region = None
        self.current = 1

    def read(self, request):
        index = request["page"]
        if index > len(self.pages)+1:
            # An expired context cannot use its old raw offset.
            index = request["page"] = 1
        if index <= len(self.pages):
            self.current = index
            return dict(self.pages[index-1],memoryHit=True)
        raw, region = self.raw, self.region
        cards = list(self.tail)
        pending = set()
        excluded = 0
        metadata = {}
        more = True
        for _ in range(4):
            result = yield dict(request,page=raw,regionCursor=region)
            if not result.get("ok"):
                if not cards:
                    return result
                metadata.update(ok=True,partialError=result.get("error") or "Chưa tải được trang tiếp theo.")
                break
            raw += 1
            region = result.get("regionCursor")
            excluded += result.get("regionExcluded",0)
            metadata.update({k:v for k,v in result.items() if k!="series" and (v or k not in metadata)})
            for row in result["series"]:
                uid = str(row.get("id") or row.get("address") or "")
                if uid and uid not in self.seen and uid not in pending:
                    cards.append(row)
                    pending.add(uid)
            more = bool(result.get("hasNext"))
            if len(cards)>=16 or not more:
                break
        if not cards and more and not self.pages:
            return dict(ok=False,error="Chưa lấy được danh mục khả dụng. Hãy thử lại.")
        if not cards and self.pages:
            if more:
                self.raw,self.region = raw,region
            if not more:
                self.pages[-1]["hasNext"] = False
            self.current=len(self.pages)
            return dict(self.pages[-1],displayPage=self.current,retryPage=more)
        answer = dict(metadata,series=cards[:16],hasNext=more or len(cards)>16,regionExcluded=excluded)
        if cards:
            self.raw, self.region, self.tail = raw, region, cards[16:]
            self.seen.update(pending)
            self.pages.append(answer)
            self.current = len(self.pages)
        return dict(answer,displayPage=index)


class History:
    def __init__(self):
        self.entries = OrderedDict()
        self.active = None

    def select(self, request, variant):
        key = (variant,tuple((k,v) for k,v in sorted(request.items()) if k not in ("page","regionCursor","refresh")))
        window = self.entries.pop(key,None)
        if not window or request.get("refresh") or time.monotonic()-window.created >= 600:
            window = Window()
        elif self.active != key and request["page"]==1:
            request["page"] = window.current
        self.active = key
        self.entries[key] = window
        while len(self.entries)>10:
            self.entries.popitem(last=False)
        return window
