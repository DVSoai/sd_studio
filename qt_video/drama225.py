"""Short-lived DramaBox metadata shared by separate catalog workers."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import time
from urllib.parse import urlsplit
from profile_store import atomic

TTL=1800
MAX_IDS=512


def load(root):
    try:
        path=Path(root)/"dramabox-meta.json"
        if path.stat().st_size>4194304:return {}
        now=time.time()
        saved=json.loads(path.read_text("utf8"))
        return {k:v for k,v in saved.items() if isinstance(v,list) and len(v)==2
                and 0<=now-float(v[0])<TTL and (v[1] is None or isinstance(v[1],str))}
    except (AttributeError,ValueError,TypeError,OSError):
        return {}


def save(root,changes):
    if not changes:return
    records=load(root)
    records.update(changes)
    recent=sorted(records,key=lambda k:records[k][0])[-MAX_IDS:]
    try:
        Path(root).mkdir(exist_ok=True,parents=True)
        atomic(Path(root)/"dramabox-meta.json",json.dumps({k:records[k] for k in recent}).encode())
    except OSError:pass


def public_cover(value):
    try:
        url=urlsplit(str(value or "").replace("http://","https://",1))
        if (url.scheme=="https" and url.hostname and not url.username and not url.password
            and not url.query and len(url.geturl())<=4096):
            return url.geturl()
    except ValueError:pass
    return ""


def remember_404(root,key,error):
    if "DramaBox HTTP 404" in str(error):
        save(root,{str(key):[time.time(),None]})
        return True
    return False


def hydrate(root,rows,lookup):
    records=load(root)
    changes={}
    pending={}
    result=[]
    for row in rows:
        key=str(row.get("id",""))
        cached=records.get(key)
        if cached and cached[1] is None:continue
        result.append(row)
        if not key.isdecimal():continue
        url=public_cover(row.get("cover"))
        if url:
            row["cover"]=url
            changes[key]=[time.time(),url]
        elif cached:row["cover"]=cached[1]
        elif not row.get("cover"):pending.setdefault(key,[]).append(row)

    def resolve(key):
        try:
            detail=lookup(key)
            if str(detail.get("id"))==key:return public_cover(detail.get("cover"))
        except (ValueError,OSError,RuntimeError) as error:
            if "DramaBox HTTP 404" in str(error):return None
        return ""

    if pending:
        with ThreadPoolExecutor(max_workers=8) as pool:
            for key,url in zip(pending,pool.map(resolve,pending)):
                if url is None or url:changes[key]=[time.time(),url]
                if url:
                    for row in pending[key]:row["cover"]=url
    save(root,changes)
    return [r for r in result if changes.get(str(r.get("id")),("",True))[1] is not None]
