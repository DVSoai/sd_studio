"""Hỏa Long availability. Only explicit geographic denials are remembered."""
import re
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit, parse_qs

LABEL = "Giới hạn khu vực"
MESSAGE = "Hỏa Long giới hạn nội dung này tại khu vực hiện tại. SD Studio không thể tải hoặc thêm vào hàng đợi."
CID = re.compile("[A-Za-z0-9]{15}")
VID = re.compile("[A-Za-z0-9]{11}")


class RegionError(ValueError):
    def __init__(self):
        super().__init__(LABEL + ". " + MESSAGE)


def reference(address):
    url = urlsplit(address)
    if url.scheme != "https" or url.username is not None or url.port not in (None, 443):
        return "", ""
    if url.hostname == "v.qq.com":
        match = re.fullmatch(r"/x/cover/([A-Za-z0-9]{15})(?:/([A-Za-z0-9]{11}))?\.html", url.path)
        if match:
            return match[1], match[2] or ""
    if url.hostname == "m.manju.v.qq.com" and url.path == "/z/kairos/share/index.html":
        query = parse_qs(url.query)
        cid, vid = (query.get(k, [""])[0] for k in ("cid", "vid"))
        if CID.fullmatch(cid) and (not vid or VID.fullmatch(vid)):
            return cid, vid
    return "", ""


def probe(pair):
    """One HD metadata request per series, never fetch the media or change location."""
    from yt_dlp import YoutubeDL
    from yt_dlp.utils import ExtractorError, GeoRestrictedError
    cid, vid = pair
    try:
        opts = dict(quiet=True, no_warnings=True, geo_bypass=False, socket_timeout=6,
                    retries=0, extractor_retries=0, cachedir=False)
        with YoutubeDL(opts) as client:
            extractor = client.get_info_extractor("VQQVideo")
            link = f"https://v.qq.com/x/cover/{cid}/{vid}.html"
            data = extractor._get_video_api_response(link, vid, cid, "srt", "hls", "hd")
            extractor._check_api_response(data)
            if (data.get("vl") or {}).get("vi"):
                return False
    except GeoRestrictedError:
        return True
    except (ExtractorError, OSError, AttributeError, ValueError, TypeError, KeyError):
        pass
    return None


class RegionStore:
    def __init__(self, root):
        self.folder = root / "huolong-region"

    def status(self, cid, vid):
        path = self.folder / cid / vid
        try:
            if 0 <= time.time() - path.stat().st_mtime < 3600:
                value = path.read_bytes()
                return {b"1": True, b"0": False}.get(value)
        except OSError:
            pass
        return None

    def record(self, url, denied):
        from profile_store import atomic
        cid, vid = reference(url)
        if cid and vid and denied is not None:
            try:
                folder = self.folder / cid
                folder.mkdir(parents=True, exist_ok=True)
                atomic(folder / vid, b"1" if denied else b"0")
            except OSError:
                pass

    def blocked(self, cid):
        if not CID.fullmatch(cid):
            return set()
        try:
            return {p.name for p in (self.folder / cid).iterdir()
                    if VID.fullmatch(p.name) and self.status(cid, p.name)}
        except OSError:
            return set()

    def guard(self, url, whole=False):
        cid, vid = reference(url)
        if cid and (self.blocked(cid) if whole or not vid else self.status(cid, vid)):
            raise RegionError()

    def page(self, catalog, request):
        # The Qt page keeps the next raw offset. Unused rows must not disappear
        # when a second source page supplies the last few cards in this page.
        cursor = request.get("regionCursor") or {}
        raw = int(cursor.get("raw", request.get("page", 1)))
        offset = int(cursor.get("offset", 0))
        seen = set(cursor.get("seen", []))
        cards = []
        excluded = 0
        for _ in range(4):
            data = catalog.query(dict(request, page=raw))
            batch = data["series"][offset:]
            if not batch and not data.get("hasNext"):
                return dict(series=cards, regionExcluded=excluded, hasNext=False)
            filtered = self.filter_page(dict(series=batch), request.get("refresh", False))
            allowed = {row["id"] for row in filtered["series"]}
            for pos, row in enumerate(batch, offset):
                cid = row["id"]
                if cid in seen:
                    continue
                if cid not in allowed:
                    excluded += 1
                    continue
                if len(cards) == 16:
                    return dict(series=cards, regionExcluded=excluded, hasNext=True,
                                regionCursor=dict(raw=raw, offset=pos, seen=sorted(seen)))
                seen.add(cid)
                cards.append(row)
            if not data.get("hasNext"):
                return dict(series=cards, regionExcluded=excluded, hasNext=False)
            raw += 1
            offset = 0
            if len(cards) == 16:
                break
        return dict(series=cards, regionExcluded=excluded, hasNext=True,
                    regionCursor=dict(raw=raw, offset=offset, seen=sorted(seen)))

    def filter_page(self, result, refresh=False):
        cards = result.get("series", [])
        pairs = {reference(row["address"]): row for row in cards}
        missing = [cid for cid, vid in pairs if cid and not vid]
        if missing:
            from video_sources import covers
            try:
                data = covers(missing)
            except (OSError, RuntimeError, ValueError, KeyError):
                data = {}
            for cid in missing:
                ids = data.get(cid, {}).get("video_ids") or []
                if ids and VID.fullmatch(str(ids[0])):
                    row = pairs.pop((cid, ""))
                    pairs[cid, ids[0]] = row
        pending = [(cid, vid) for cid, vid in pairs if cid and vid and
                   (refresh or (not self.blocked(cid) and self.status(cid, vid) is None))]
        denied = set()
        if pending:
            with ThreadPoolExecutor(max_workers=8) as pool:
                for (cid, vid), state in zip(pending, pool.map(probe, pending)):
                    self.record(f"https://v.qq.com/x/cover/{cid}/{vid}.html", state)
                    if state:
                        denied.add(cid)
        denied.update(cid for cid, _ in pairs if cid and self.blocked(cid))
        allowed = [row for row in cards if row["id"] not in denied]
        return dict(result, series=allowed, regionExcluded=len(cards)-len(allowed))
