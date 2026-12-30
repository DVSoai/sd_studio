"""AI operations shared by Edit Video and Auto."""
import json
from pathlib import Path
from ai_api import Provider, PROVIDERS, order
from profile_store import Profile


def review(profile, job, release):
    from web_sessions import reply
    local=job["mode"]=="local"
    keys=order(profile,local)
    preferred=job.get("provider")
    if preferred in PROVIDERS and (preferred in ("lmstudio","ollama"))==local:
        keys=list(dict.fromkeys([preferred,*keys]))
    if job.get("image_paths"):
        if preferred not in ("gemini-web","chatgpt-web") or local:
            raise ValueError("Chọn nguồn Web để đính kèm ảnh.")
        return reply(profile,preferred,[job["prompt"]],release,image_paths=job["image_paths"])[0]
    failed=[]
    for key in keys:
        if key not in PROVIDERS:continue
        try:
            provider=Provider(profile,key)
            if provider.web:
                text=reply(profile,key,[job["prompt"]],release)[0]
            elif provider.ready:
                text=provider.call(job["prompt"])
            else:continue
            if text.strip():return text.strip()
        except Exception:
            # Try the next configured provider without exposing keys or dialogue.
            pass
        failed.append(PROVIDERS[key][0])
    if failed:raise ValueError("Các nguồn AI chưa trả lời dẫn hợp lệ: "+", ".join(failed))
    raise ValueError("Chưa có nguồn AI viết lời dẫn sẵn sàng trong Cấu hình AI.")


def run(release,args):
    from speech_jobs import providers,routes
    from translation_engine import dubbing
    root=release.parents[1]
    profile=Profile(root)
    path=Path(args[1])
    if path.stat().st_size>4194304:raise ValueError("Danh sách lời thoại quá lớn.")
    data=json.loads(path.read_text("utf-8-sig"))
    if args[0]=="--timeline-review-write":
        if data.get("mode") not in ("online","local") or not data.get("prompt","").strip():
            raise ValueError("Thiếu nguồn hoặc nội dung viết lời dẫn.")
        Path(args[2]).write_text(review(profile,data,release),"utf8")
        return
    mode=data.get("Mode")
    rows=data.get("Lines")
    if mode not in ("online","local") or not isinstance(rows,list) or not rows or not all(isinstance(t,str) and t.strip() for t in rows):
        raise ValueError("Thiếu nguồn dịch hoặc lời thoại.")
    source=(data.get("Source") or "").split("-")[0]
    target=(data.get("Target") or "").split("-")[0]
    if not target:raise ValueError("Chọn ngôn ngữ giọng đọc.")
    local=mode=="local"
    available={}
    for key,_ in providers(local):
        if key=="shared-ai":continue
        try:available[key]=routes(root,profile,local,key,source)[0]
        except ValueError:continue
    return dubbing(profile,dict(mode=mode,rows=rows,available=available,source=source,
                               target=target,names=data.get("Names",""),cast=bool(data.get("Cast"))),release)
