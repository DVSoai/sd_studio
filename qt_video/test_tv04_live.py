"""Opt-in TV04 smoke test. Real installed EXE, public sources and a disposable state."""
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import tempfile

EXE=Path(__file__).resolve().parents[1]/"bin"/"Release"/"SD Studio.exe"
TERMS={
    "hongguo":"公路求生榜一","huolong":"开心锤锤","mango":"以爱为营",
    "wetv":"Tales of Demon and God","iqiyi":"Luo Xiaohei","dramabox":"Số Phận",
    "anime":"Bananya","tv":"Bluey","bili":"猫咪","douyin":None,"xhs":None,
}


def check(name):
    failures=[]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        root=Path(tmp)
        (root/"video-translate-titles.txt").write_text("0")
        request,response=root/"request",root/"response"

        def query(label,**args):
            try:
                response.unlink(missing_ok=True)
                request.write_text(json.dumps(dict(action=name+"-page",**args)))
                env=dict(os.environ,SD_STUDIO_QT_VIDEO_TEST_STATE=tmp)
                subprocess.run([EXE,"--qt-video-query",request,response],check=True,timeout=100,env=env)
                data=json.loads(response.read_text("utf-8-sig"))
                if not data["ok"]:raise ValueError(data.get("error","Lỗi nguồn")[:150])
                rows=data["series"]
                assert rows and len({s["id"] for s in rows})==len(rows),"empty or duplicate"
                assert all(s["title"] and s["address"] for s in rows),"missing title or address"
                topics=[t for t in data.get("topics",[]) if t["slug"]]
                print(name,label,len(rows),"topics",len(topics),"total",data.get("total",0),
                      [x.get("episodes") for x in rows] if label in ("tag","search") else "",flush=True)
                return data
            except Exception as exc:
                failures.append((name,label,str(exc)[:150]))
                return None

        first=query("catalog",page=1,category=0)
        if TERMS[name]:
            results=query("search",query=TERMS[name],page=1)
            if name=="iqiyi" and results and results.get("hasNext"):
                second=query("search-next",query=TERMS[name],page=2)
                if second and {x["id"] for x in results["series"]}&{x["id"] for x in second["series"]}:
                    failures.append((name,"duplicate across search pages"))
        if first and name in ("wetv","mango","iqiyi"):
            other=query("next",page=2,category=0)
            if other and {x["id"] for x in first["series"]}&{x["id"] for x in other["series"]}:
                failures.append((name,"duplicate across pages"))
            query("category",page=1,category=1)
        if first and name in ("wetv","mango","iqiyi","dramabox","hongguo"):
            chosen=next((x["slug"] for x in first["topics"] if x["slug"]),None)
            if chosen:query("topic",topic=chosen,category=0,page=1)
            else:failures.append((name,"no topics"))
        if name=="hongguo":
            extra=query("tag",topic="tag:反转",category=0,page=1)
            if extra and not all("反转" in x["tags"] for x in extra["series"]):
                failures.append((name,"wrong tag"))
    return failures


if __name__=="__main__":
    import sys
    with ThreadPoolExecutor(2) as pool:
        errors=[err for group in pool.map(check,sys.argv[1:] or TERMS) for err in group]
    print("Errors",errors)
    raise SystemExit(bool(errors))
