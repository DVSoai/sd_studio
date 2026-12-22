"""Opt-in network integration check. Uses isolated queue state and downloads no media."""
from pathlib import Path
import json
import os
import subprocess
import tempfile


def check(root):
    exe = Path(__file__).resolve().parents[1] / "bin/Release/SD Studio.exe"
    env = dict(os.environ, SD_STUDIO_QT_VIDEO_TEST_STATE=str(root))

    def query(action, **options):
        request, response = root / "request.json", root / "response.json"
        request.write_text(json.dumps(dict(action=action, **options)), encoding="utf-8")
        response.unlink(missing_ok=True)
        subprocess.run([str(exe), "--qt-video-query", str(request), str(response)],
                       env=env, check=True, timeout=100)
        result = json.loads(response.read_text(encoding="utf-8-sig"))
        assert result["ok"], result
        return result

    (root/"video-translate-titles.txt").write_text("0")
    for name,count in [("mango-page",37), ("wetv-page",16)]:
        result=query(name,category=0,page=1)
        topics=result["topics"][1:]
        print(name,len(topics),[x["label"] for x in topics])
        assert len(topics)==count
        for index in [0,2,-1]:
            t=topics[index]
            page=query(name,topic=t["slug"],page=1)
            print(t["label"],len(page["series"]),page["hasNext"])
            assert page["topics"]==result["topics"]
            if page["hasNext"]:
                nxt=query(name,topic=t["slug"],page=2)
                assert not ({x["id"] for x in page["series"]} & {x["id"] for x in nxt["series"]})
        for c in range(1,4):
            p=query(name,category=c)
            print(c,len(p["topics"])-1,len(p["series"]))
    for cid,n in [("le1lbx64do19qal",2),("nmrrmu3fs9sldn4",8)]:
        rows=query("episodes",source="WeTV",id=cid,address="https://wetv.vip/en/play/"+cid)["episodes"]
        assert rows[n-1]["vip"] and not rows[0]["vip"]
    print("PASS")
if __name__=="__main__":
    with tempfile.TemporaryDirectory() as folder:
        check(Path(folder))
