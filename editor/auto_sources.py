"""Auto adapters to SD Studio's existing video catalogue and transfer engine."""
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

SITES={
    "Hongguo":("hongguoduanju.com","novelquickapp.com","hongguoshipin.com","hongguo.com","changdunovel.com","hongguoshiju.com"),
    "Huolong":("v.qq.com",),"WeTV":("wetv.vip",),"iQIYI":("iq.com",),
    "DramaBox":("dramaboxdb.com",),"MangoTV":("mgtv.com",),
    "Douyin":("douyin.com","iesdouyin.com"),"BiliBili":("bilibili.com","b23.tv"),
    "Xiaohongshu":("rednote.com","xiaohongshu.com","xhslink.com"),
    "YouTube":("youtube.com","youtu.be"),"Facebook":("facebook.com","fb.watch"),"TikTok":("tiktok.com",)
}

def site(url):
    host=(urlsplit(url).hostname or "").lower().rstrip(".")
    return next((name for name,domains in SITES.items() if any(host==d or host.endswith("."+d) for d in domains)),"")

def query(folder,action,**params):
    from worker_runtime import studio_exe
    exe=studio_exe()
    request=folder/"query.json"
    reply=folder/"reply.json"
    reply.unlink(missing_ok=True)
    request.write_text(json.dumps(dict(action=action,**params)),encoding="utf8")
    proc=subprocess.run([exe,"--qt-video-query",str(request),str(reply)],stdin=subprocess.DEVNULL,
        env=dict(os.environ,SD_STUDIO_QT_VIDEO_TEST_STATE=str(folder)),capture_output=True,
        creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0),timeout=3600 if action=="download-next" else 180)
    if not reply.exists():raise RuntimeError(f"Bộ tải không phản hồi ({proc.returncode}).")
    data=json.loads(reply.read_text("utf-8-sig"))
    if not data.get("ok"):raise ValueError(data.get("error") or "Lỗi xử lý liên kết.")
    return data

def series_id(source,url):
    u=urlsplit(url)
    if not u.scheme and re.fullmatch(r"[\w-]+",url):return url
    params=parse_qs(u.query)
    for k in ("series_id","book_id","r_series"):
        if k in params:return params[k][0]
    patterns={"Hongguo":r"/(?:player|detail|book)/(\d+)","Huolong":r"/cover/(\w+)",
              "MangoTV":r"/b/(\d+)","WeTV":r"/play/([a-z0-9]+)",
              "DramaBox":r"/(?:ep|movie)/(\d+)","iQIYI":r"/album/(?:.*-)?([a-z0-9]+)/?$"}
    m=re.search(patterns[source],u.path)
    if not m:raise ValueError("Không xác định được mã bộ "+source+".")
    return m[1]

def scan(url,source=""):
    source=site(url) or {"hongguo":"Hongguo","huolong":"Huolong","Tự nhận diện":""}.get(source,source)
    with tempfile.TemporaryDirectory(prefix="sd-scan-") as tmp:
        folder=Path(tmp)
        if source in ("Hongguo","Huolong","MangoTV","DramaBox","WeTV","iQIYI"):
            sid=series_id(source,url)
            if not url.startswith("https://"):
                if source=="Hongguo":url="https://hongguoduanju.com/detail?series_id="+sid
                elif source=="Huolong":url="https://v.qq.com/x/cover/"+sid+".html"
                else:raise ValueError("Cần URL bộ phim.")
            rows=query(folder,"episodes",id=sid,source=source,address=url,title=source)["episodes"]
        elif source:
            action={"Douyin":"douyin-page","BiliBili":"bili-page","Xiaohongshu":"xhs-page"}.get(source,"link-page")
            rows=query(folder,action,query=url,scan=True,page=1)["series"]
        else:
            from yt_dlp import YoutubeDL
            if not url.startswith("https://"):raise ValueError("Cần URL HTTPS.")
            with YoutubeDL(dict(extract_flat=True,quiet=True,playlistend=1000)) as client:
                data=client.extract_info(url,download=False)
                rows=data.get("entries",[data])
        result=[]
        for i,r in enumerate(rows,1):
            if not r:continue
            link=r.get("address") or r.get("webpage_url") or r.get("url")
            if not link or not link.startswith("https://"):continue
            result.append(dict(url=link,number=int(r.get("number") or i),title=r.get("title") or f"Tập {i}",
                               duration=round(float(r.get("durationSeconds") or 0))))
        if not result:raise ValueError("Không có tập tải được trong danh sách.")
        return result

def select(rows,spec):
    if not spec.strip():return rows
    lookup={r["number"]:r for r in rows}
    numbers={}
    for part in spec.split(","):
        match=re.fullmatch(r"\s*(\d+)(?:\s*[-–]\s*(\d+))?\s*",part)
        if not match:raise ValueError("Nhập khoảng tập như 1-3, 5.")
        start,end=int(match[1]),int(match[2] or match[1])
        if start<1 or start>end or end-start>=len(rows):raise ValueError("Khoảng tập ngoài danh sách.")
        for i in range(start,end+1):
            if i not in lookup:raise ValueError(f"Không có tập {i}.")
            numbers[i]=lookup[i]
    return list(numbers.values())

def transfer(url,path,quality,duration=0):
    with tempfile.TemporaryDirectory(prefix=".transfer-",dir=path.parent) as tmp:
        folder=Path(tmp).resolve()
        (folder/"download-quality.txt").write_text(quality,encoding="ascii")
        query(folder,"links-plan",text=url,duration=duration)
        query(folder,"download-next",directLinks=True,batch=True,episodeUrls=url)
        jobs=json.loads((folder/"direct-links.json").read_text("utf-8-sig"))
        if not jobs or jobs[0]["Status"]!="Hoàn tất":
            raise RuntimeError((jobs and jobs[0].get("Error")) or "Chưa tải xong video.")
        src=Path(jobs[0]["Path"]).resolve()
        if not src.is_relative_to(folder) or not src.stat().st_size:raise RuntimeError("Đầu ra không hợp lệ.")
        src.rename(path)
        for side in src.parent.glob("*"):
            if side.is_file() and side.suffix.lower() in (".srt",".vtt",".ass"):
                side.rename(path.parent/side.name)
