"""Manual Auto uploads. Credentials are supplied for this invocation only."""
from urllib.parse import urlparse
import re
import requests

def checked(response):
    if not 200<=response.status_code<300:
        raise RuntimeError(f"Dịch vụ xuất bản trả HTTP {response.status_code}.")
    return response

def endpoint(url,hosts):
    u=urlparse(url)
    if u.scheme!="https" or not u.hostname or u.username or u.password or u.port not in (None,443):
        raise ValueError("URL tải lên phải dùng HTTPS.")
    if hosts and not any(u.hostname==host or u.hostname.endswith("."+host) for host in hosts):
        raise ValueError("Máy chủ nhận video không thuộc nhà cung cấp.")
    return url

def upload(kind,o,path,token):
    if not token:raise ValueError("Cần access token.")
    auth={"Authorization":"Bearer "+token}
    title=(o.get("Title") or "{filename}").replace("{filename}",path.stem)
    desc=o.get("Description") or ""
    size=path.stat().st_size
    def request(method,url,**kw):
        return checked(requests.request(method,url,allow_redirects=False,timeout=(15,300),**kw))
    with path.open("rb") as video:
        if kind=="youtube":
            data=dict(snippet=dict(title=title[:100],description=desc[:5000],categoryId=o.get("Category","22")),
                      status=dict(privacyStatus=o.get("Privacy","private")))
            tags=[tag.strip() for tag in o.get("Tags","").split(",") if tag.strip()]
            if tags:data["snippet"]["tags"]=tags
            if o.get("PublishAt"):
                from datetime import datetime,timezone
                stamp=datetime.fromisoformat(o["PublishAt"]).astimezone(timezone.utc)
                if stamp<=datetime.now(timezone.utc) or data["status"]["privacyStatus"]!="private":
                    raise ValueError("Lịch YouTube cần thời điểm tương lai và chế độ riêng tư.")
                data["status"]["publishAt"]=stamp.isoformat()
            r=request("POST","https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
                      json=data,headers={**auth,"X-Upload-Content-Length":str(size),"X-Upload-Content-Type":"video/mp4"})
            url=endpoint(r.headers["Location"],["googleapis.com"])
            request("PUT",url,data=video,headers={**auth,"Content-Type":"video/mp4"}).json()["id"]
        elif kind=="facebook":
            page=o.get("Target","")
            if not re.fullmatch(r"\d+",page):raise ValueError("Page ID phải là số.")
            url="https://graph.facebook.com/v27.0/"+page+"/video_reels"
            init=request("POST",url,headers=auth,json={"upload_phase":"start"}).json()
            server=endpoint(init["upload_url"],["rupload.facebook.com"])
            request("POST",server,headers={"Authorization":"OAuth "+token,"offset":"0","file_size":str(size)},data=video)
            result=request("POST",url,headers=auth,json=dict(upload_phase="finish",video_id=init["video_id"],
                           video_state=o.get("Privacy","DRAFT"),title=title,description=desc)).json()
            if not result.get("success"):raise RuntimeError("Facebook chưa xác nhận.")
        elif kind=="tiktok":
            url="https://open.tiktokapis.com/v2/post/publish/"
            creator=request("POST",url+"creator_info/query/",headers=auth,json={}).json()["data"]
            privacy=o.get("Privacy","SELF_ONLY")
            if privacy not in creator["privacy_level_options"]:raise ValueError("Quyền xem không được tài khoản hỗ trợ.")
            chunk=min(16*1024*1024,size)
            count=size//chunk
            data=dict(post_info=dict(title=title[:2200],privacy_level=privacy,disable_comment=True,disable_duet=True,disable_stitch=True),
                      source_info=dict(source="FILE_UPLOAD",video_size=size,chunk_size=chunk,total_chunk_count=count))
            init=request("POST",url+"video/init/",headers=auth,json=data).json()["data"]
            server=endpoint(init["upload_url"],["tiktokapis.com"])
            for i in range(count):
                start=video.tell()
                block=video.read(chunk if i<count-1 else -1)
                request("PUT",server,data=block,headers={"Content-Type":"video/mp4","Content-Range":f"bytes {start}-{video.tell()-1}/{size}"})
        elif kind=="publish-api":
            url=endpoint(o["Target"],[])
            request("POST",url,headers=auth,files={o.get("Field") or "file":(path.name,video,"video/mp4")},data=dict(title=title,description=desc))
        else:raise ValueError("Dịch vụ không hỗ trợ.")
