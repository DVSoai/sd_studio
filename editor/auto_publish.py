"""Manual publishing. No credentials in graph, event logs or workflow receipts."""
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import re
import time
from urllib.parse import urlparse
import requests

from auto_cover import MIB,thumbnail
TIKTOK="https://open.tiktokapis.com/v2/post/publish/"
SESSIONS="SD Studio Auto YouTube uploads"


def endpoint(url,hosts):
    u=urlparse(url)
    if u.scheme!="https" or not u.hostname or u.username or u.password or u.port not in (None,443):
        raise ValueError("URL tải lên phải dùng HTTPS.")
    if hosts and not any(u.hostname==host or u.hostname.endswith("."+host) for host in hosts):
        raise ValueError("Máy chủ nhận video không thuộc nhà cung cấp.")
    return url


def request(method,url,*,partial=False,**kw):
    try:
        r=requests.request(method,url,allow_redirects=False,timeout=(15,180),**kw)
    except requests.RequestException:
        raise RuntimeError("Gián đoạn kết nối. Kiểm tra trạng thái video trước khi thử lại.") from None
    if not (200<=r.status_code<300 or partial and r.status_code==308):
        raise RuntimeError(f"Dịch vụ xuất bản trả HTTP {r.status_code}.")
    return r


def cover_ms(o,path):
    if o.get("cover_time_seconds") is None:return None
    from timeline_project import probe
    ms=round(float(o["cover_time_seconds"])*1000)
    if not 0<=ms<probe(path)[1]:
        raise ValueError("Thời điểm ảnh bìa TikTok phải nằm trong thời lượng video.")
    return ms


def validate(kind,o,path):
    if not path.is_file() or not path.stat().st_size:raise ValueError("Tệp video rỗng hoặc không còn tồn tại.")
    if kind in ("youtube","facebook") and o.get("thumbnail_path"):
        thumbnail(kind,o["thumbnail_path"])
    if kind=="youtube" and o.get("PublishAt"):
        stamp=datetime.fromisoformat(o["PublishAt"]).astimezone(timezone.utc)
        if stamp<=datetime.now(timezone.utc) or o.get("Privacy","private")!="private":
            raise ValueError("Lịch YouTube cần thời điểm tương lai và chế độ riêng tư.")
    if kind=="tiktok":
        if path.suffix.lower() not in (".mp4",".mov",".webm"):raise ValueError("TikTok nhận MP4, MOV hoặc WebM.")
        cover_ms(o,path)
    if kind=="facebook":
        if not re.fullmatch(r"v\d+\.\d+",o.get("api_version","v27.0")):raise ValueError("Phiên bản Graph API phải có dạng v27.0.")
        if not re.fullmatch(r"\d+",o.get("Target","")):raise ValueError("Page ID phải là số.")


def yt_cover(auth,vid,cover,notify):
    until=time.monotonic()+180
    while True:
        items=request("GET","https://www.googleapis.com/youtube/v3/videos",headers=auth,
                      params={"part":"processingDetails,status","id":vid}).json().get("items")
        if not items:raise RuntimeError("Không đọc được trạng thái video.")
        state=items[0].get("processingDetails",{}).get("processingStatus")
        status=items[0].get("status",{}).get("uploadStatus")
        if state in ("failed","terminated") or status in ("failed","rejected","deleted"):
            raise RuntimeError("YouTube không xử lý được video.")
        if state=="succeeded" or status=="processed":break
        if time.monotonic()>=until:raise RuntimeError("Video còn đang xử lý sau 3 phút.")
        notify("YouTube · chờ xử lý video trước khi đặt ảnh bìa…",99)
        time.sleep(10)
    mime,body=cover
    result=request("POST","https://www.googleapis.com/upload/youtube/v3/thumbnails/set",
                   params={"uploadType":"media","videoId":vid},headers={**auth,"Content-Type":mime},data=body)
    if not result.json().get("items"):raise RuntimeError("Chưa xác nhận ảnh bìa.")


def yt_session(folder,digest):
    if not folder:return None
    return hashlib.sha256((str(Path(folder).resolve())+"|"+digest).encode()).hexdigest()


def session_url(folder,digest):
    import keyring
    name=yt_session(folder,digest)
    if name:
        url=keyring.get_password(SESSIONS,name)
        if url:return endpoint(url,["googleapis.com"])


def youtube(auth,path,metadata,cover,notify,folder,digest,resume):
    import keyring
    size=path.stat().st_size
    name=yt_session(folder,digest)
    url=session_url(folder,digest) if name else None
    if resume and not url:raise RuntimeError("Thiếu phiên tiếp tục. Kiểm tra kênh, không tự đăng lại.")
    if not url:
        r=request("POST","https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
                  json=metadata,headers={**auth,"X-Upload-Content-Length":str(size),"X-Upload-Content-Type":"video/*"})
        url=endpoint(r.headers.get("Location",""),["googleapis.com"])
        if name:keyring.set_password(SESSIONS,name,url)
        query=False
    else:query=True
    start=0
    with path.open("rb") as stream:
        while True:
            if query:
                block=b""
                span=f"bytes */{size}"
            else:
                stream.seek(start)
                block=stream.read(min(8*MIB,size-start))
                if not block:raise RuntimeError("Phiên chưa xác nhận hoàn tất video.")
                span=f"bytes {start}-{start+len(block)-1}/{size}"
            r=request("PUT",url,partial=True,data=block,headers={**auth,"Content-Type":"video/*",
                      "Content-Length":str(len(block)),"Content-Range":span})
            if r.status_code in (200,201):
                vid=r.json().get("id")
                if not vid:raise RuntimeError("YouTube chưa trả mã video. Kiểm tra kênh trước khi tiếp tục.")
                break
            if r.status_code!=308:raise RuntimeError("Trạng thái phiên tải không hợp lệ.")
            match=re.fullmatch(r"bytes=0-(\d+)",r.headers.get("Range",""))
            offset=int(match[1])+1 if match else 0
            if offset>=size or not query and not start<offset<=start+len(block):
                raise RuntimeError("Không xác định được vị trí tiếp tục tải YouTube.")
            start=offset
            query=False
            notify(f"YouTube · đã gửi {start:,}/{size:,} byte",int(100*start/size))
    if name:keyring.delete_password(SESSIONS,name)
    link="https://youtu.be/"+vid
    notify("Đã tải video · "+link,99)
    if cover:
        try:yt_cover(auth,vid,cover,notify)
        except Exception as e:
            raise RuntimeError(f"Video đã tải lên {link}. Chưa đặt được ảnh bìa ({e}). Không tải lại video.") from None
    return link


def tik_api(auth,action,payload):
    result=request("POST",TIKTOK+action+"/",headers=auth,json=payload).json()
    error=result.get("error") or {}
    if error.get("code") not in (None,"ok"):
        raise RuntimeError("TikTok · "+str(error["code"])[:60])
    return result["data"]


def tiktok_chunks(size):
    if size<=0:raise ValueError("Video rỗng.")
    chunk=size if size<=64*MIB else 10*MIB
    return chunk,size//chunk


def tiktok(auth,path,o,title,notify):
    creator=tik_api(auth,"creator_info/query",{})
    privacy=o.get("Privacy","SELF_ONLY")
    if privacy not in creator.get("privacy_level_options",[]):raise ValueError("Quyền xem không được tài khoản TikTok hỗ trợ.")
    post=dict(title=title[:2200],privacy_level=privacy)
    for feature in ("comment","duet","stitch"):
        post["disable_"+feature]=bool(o.get("disable_"+feature,True) or creator.get(feature+"_disabled"))
    for key in ("brand_content_toggle","brand_organic_toggle","is_aigc"):post[key]=bool(o.get(key))
    ms=cover_ms(o,path)
    if ms is not None:post["video_cover_timestamp_ms"]=ms
    size=path.stat().st_size
    chunk,count=tiktok_chunks(size)
    source=dict(source="FILE_UPLOAD",video_size=size,chunk_size=chunk,total_chunk_count=count)
    init=tik_api(auth,"video/init",dict(post_info=post,source_info=source))
    server=endpoint(init["upload_url"],["tiktokapis.com","tiktok.com"])
    pid=init.get("publish_id")
    if not pid:raise RuntimeError("TikTok chưa trả mã phiên.")
    mime={".mp4":"video/mp4",".mov":"video/quicktime",".webm":"video/webm"}[path.suffix.lower()]
    with path.open("rb") as stream:
        for i in range(count):
            start=stream.tell()
            length=chunk if i<count-1 else size-start
            block=stream.read(length)
            if len(block)!=length:raise RuntimeError("Video thay đổi trong khi gửi.")
            request("PUT",server,data=block,headers={"Content-Type":mime,"Content-Length":str(length),
                    "Content-Range":f"bytes {start}-{stream.tell()-1}/{size}"})
            notify(f"TikTok · khối {i+1}/{count} · {pid}",int(99*stream.tell()/size))
    for attempt in range(24):
        data=tik_api(auth,"status/fetch",{"publish_id":pid})
        status=data.get("status")
        if status=="FAILED":raise RuntimeError("TikTok · "+str(data.get("fail_reason","Không đăng được video."))[:100])
        if status=="PUBLISH_COMPLETE":
            posts=data.get("publicaly_available_post_id") or data.get("publicly_available_post_id")
            ids=", ".join(map(str,posts)) if isinstance(posts,list) else str(posts or "")
            return ("TikTok · Đã đăng · "+ids if ids else "TikTok · Đã xử lý xong")+" · "+pid
        if status=="SEND_TO_USER_INBOX":return "TikTok · Cần hoàn tất trong hộp thư · "+pid
        notify("TikTok · đang xử lý · "+pid,99)
        if attempt<23:time.sleep(5)
    return "TikTok đã nhận video, đang xử lý · "+pid+". Kiểm tra trước khi đăng lại."


def facebook(auth,token,path,o,title,desc,cover,notify):
    graph="https://graph.facebook.com/"+o.get("api_version","v27.0")+"/"
    url=graph+o["Target"]+"/video_reels"
    init=request("POST",url,headers=auth,json={"upload_phase":"start"}).json()
    server=endpoint(init["upload_url"],["rupload.facebook.com"])
    vid=str(init["video_id"])
    with path.open("rb") as video:
        sent=request("POST",server,headers={"Authorization":"OAuth "+token,"offset":"0","file_size":str(path.stat().st_size)},data=video)
    if not sent.json().get("success"):raise RuntimeError("Facebook chưa xác nhận nhận video "+vid)
    notify("Facebook · đã gửi Reel "+vid,90)
    if cover:
        mime,body=cover
        try:
            result=request("POST",graph+vid+"/thumbnails",headers=auth,data={"is_preferred":"true"},
                           files={"source":("cover."+("png" if mime=="image/png" else "jpg"),body,mime)})
            if not result.json().get("success"):raise RuntimeError()
        except Exception:
            raise RuntimeError(f"Facebook đã nhận {vid}. Chưa xuất bản vì không đặt được ảnh bìa. Kiểm tra video trước khi đăng lại.") from None
    result=request("POST",url,headers=auth,json=dict(upload_phase="finish",video_id=vid,
                   video_state=o.get("Privacy","DRAFT"),title=title,description=desc)).json()
    if not result.get("success"):raise RuntimeError("Facebook chưa xác nhận.")
    return "Facebook · "+o.get("Privacy","DRAFT")+" · "+vid


def upload(kind,o,path,token,*,notify=lambda *_:None,folder=None,digest="",resume=False):
    if not token:raise ValueError("Cần access token.")
    validate(kind,o,path)
    auth={"Authorization":"Bearer "+token}
    title=(o.get("Title") or "{filename}").replace("{filename}",path.stem)
    from auto_content import compose_description
    desc=compose_description((o.get("Description") or "").replace("{filename}",path.stem),o.get("hashtags"))
    cover=None
    if kind in ("youtube","facebook") and o.get("thumbnail_path"):
        value=o["thumbnail_path"]
        cover=thumbnail(kind,value),Path(value).read_bytes()
    if kind=="youtube":
        data=dict(snippet=dict(title=title[:100],description=desc[:5000],categoryId=o.get("Category","22")),
                  status=dict(privacyStatus=o.get("Privacy","private"),selfDeclaredMadeForKids=bool(o.get("made_for_kids")),
                              containsSyntheticMedia=bool(o.get("contains_synthetic_media"))))
        tags=[tag.strip() for tag in o.get("Tags","").split(",") if tag.strip()]
        if tags:data["snippet"]["tags"]=tags
        if o.get("PublishAt"):
            data["status"]["publishAt"]=datetime.fromisoformat(o["PublishAt"]).astimezone(timezone.utc).isoformat(timespec="seconds")
        return youtube(auth,path,data,cover,notify,folder,digest,resume)
    if kind=="facebook":return facebook(auth,token,path,o,title,desc,cover,notify)
    if kind=="tiktok":return tiktok(auth,path,o,title,notify)
    if kind=="publish-api":
        url=endpoint(o["Target"],[])
        with path.open("rb") as video:
            request("POST",url,headers=auth,files={o.get("Field") or "file":(path.name,video,"video/mp4")},data=dict(title=title,description=desc))
        return "API · Đã gửi video"
    raise ValueError("Dịch vụ không hỗ trợ.")
