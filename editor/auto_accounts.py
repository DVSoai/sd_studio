"""Desktop YouTube authorization. The workspace only sees channel names and IDs."""
import json
import sys
import re

SERVICE="SD Studio Auto YouTube"
SCOPES=["https://www.googleapis.com/auth/youtube.upload","https://www.googleapis.com/auth/youtube.readonly"]

def channels(creds):
    from google.auth.transport.requests import AuthorizedSession
    with AuthorizedSession(creds) as client:
        r=client.get("https://www.googleapis.com/youtube/v3/channels",
                     params=dict(part="id,snippet",mine="true"),timeout=20)
        r.raise_for_status()
        return [{"id":c["id"],"name":c["snippet"]["title"]} for c in r.json().get("items",[])]

def connect(client,secret):
    from google_auth_oauthlib.flow import InstalledAppFlow
    import keyring
    if not client.endswith(".apps.googleusercontent.com") or not secret:
        raise ValueError("Nhập Client ID và Client Secret của ứng dụng Desktop.")
    config={"installed":dict(client_id=client,client_secret=secret,
            auth_uri="https://accounts.google.com/o/oauth2/v2/auth",token_uri="https://oauth2.googleapis.com/token",
            redirect_uris=["http://localhost"])}
    flow=InstalledAppFlow.from_client_config(config,SCOPES,autogenerate_code_verifier=True)
    creds=flow.run_local_server(host="127.0.0.1",port=0,timeout_seconds=180,prompt="consent",
        authorization_prompt_message=None,success_message="SD Studio: You can close this window.")
    if not creds.refresh_token:raise RuntimeError("Google chưa cấp quyền ngoại tuyến.")
    rows=channels(creds)
    if len(rows)!=1:raise RuntimeError("Chọn đúng một kênh YouTube để kết nối.")
    keyring.set_password(SERVICE,rows[0]["id"],json.dumps(dict(client_id=client,client_secret=secret,
        refresh_token=creds.refresh_token)))
    return rows[0]

def access(channel):
    import keyring
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    try:
        info=json.loads(keyring.get_password(SERVICE,channel) or "{}")
        creds=Credentials(token=None,token_uri="https://oauth2.googleapis.com/token",scopes=SCOPES,**info)
        creds.refresh(Request())
        if [r["id"] for r in channels(creds)]==[channel]:return creds.token
    except Exception:pass
    raise RuntimeError("Hãy kết nối lại đúng kênh YouTube đã chọn.")

def social_secret(kind,identifier):
    import keyring
    if kind not in ("facebook","tiktok") or not re.fullmatch("[a-f0-9]{32}",identifier):
        raise ValueError("Chọn lại kết nối đăng video.")
    token=keyring.get_password("SD Studio Auto "+kind,identifier)
    if not token:raise ValueError("Không có mã truy cập trên máy này. Hãy kết nối lại.")
    return token

def main(req):
    if req["action"]=="social":
        from uuid import uuid4
        import keyring
        kind=req["kind"]
        if kind not in ("facebook","tiktok"):raise ValueError("Dịch vụ không hợp lệ.")
        identifier=req.get("credential","")
        service="SD Studio Auto "+kind
        if req.get("forget"):
            social_secret(kind,identifier)
            keyring.delete_password(service,identifier)
            return {"removed":True}
        token=req.get("token","").strip()
        data={}
        if kind=="facebook" and req.get("verify"):
            from auto_publish import request
            page=str(req.get("page","")).strip()
            version=req.get("version","v27.0")
            if not page.isdecimal() or not re.fullmatch(r"v\d+\.\d+",version):
                raise ValueError("Page ID hoặc phiên bản Graph API không hợp lệ.")
            auth={"Authorization":"Bearer "+(token or social_secret(kind,identifier))}
            result=request("GET",f"https://graph.facebook.com/{version}/{page}?fields=id,name",headers=auth).json()
            if str(result.get("id"))!=page:raise ValueError("Không đúng Facebook Page đã chọn.")
            data["name"]=result.get("name") or "Trang "+page
        if kind=="tiktok":
            from auto_publish import tik_api
            creator=tik_api({"Authorization":"Bearer "+(token or social_secret(kind,identifier))},"creator_info/query",{})
            data["choices"]=creator.get("privacy_level_options")
            if not data["choices"]:raise ValueError("Chưa nhận được quyền xem.")
            data["creator"]=creator.get("creator_nickname") or creator.get("creator_username") or "TikTok"
        if req.get("verify_only"):
            return data
        if token:
            if not identifier:identifier=uuid4().hex
            elif not re.fullmatch("[a-f0-9]{32}",identifier):raise ValueError("Mã kết nối không hợp lệ.")
            keyring.set_password(service,identifier,token)
        elif not identifier:raise ValueError("Thiếu mã truy cập.")
        data["credential"]=identifier
        return data
    if req["action"]=="connect":return connect(req["client"].strip(),req["secret"].strip())
    if req["action"]=="remove":
        import keyring
        if not re.fullmatch(r"[\w-]+",req["id"]):raise ValueError("Mã kênh không hợp lệ.")
        if keyring.get_password(SERVICE,req["id"]):keyring.delete_password(SERVICE,req["id"])
        return {"removed":True}
    if req["action"]=="scan":
        from auto_sources import scan
        return {"rows":scan(req["url"],req["source"])}
    raise ValueError("Thao tác không hợp lệ.")

if __name__=="__main__":
    try:
        result=main(json.loads(sys.stdin.buffer.read()))
    except Exception as e:
        result={"error":"Không thực hiện được. Kiểm tra thông tin kết nối hoặc liên kết nguồn · "+type(e).__name__}
    print("@RESULT "+json.dumps(result),flush=True)
