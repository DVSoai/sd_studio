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

    first = query("iqiyi-page", page=1, category=0)
    print(len(first["topics"]),first["series"][0]["title"])
    assert first["topics"] and first["series"]
    if first["hasNext"]:
        assert query("iqiyi-page", page=2)["series"][0]["id"] != first["series"][0]["id"]
    for category in (1, 2, 3):
        card=query("iqiyi-page", page=1, category=category)["series"][0]
        episodes=query("episodes",**card)["episodes"]
        print(category,card["title"],len(episodes))
        assert episodes and all(e["address"].startswith("https://www.iq.com/play/") for e in episodes)
    item = dict(first["series"][0], source="iQIYI")
    assert query("favorite-toggle", **item)["added"]
    assert query("favorites", source="iQIYI")["series"][0]["id"] == item["id"]
    assert not query("favorite-toggle", **item)["added"]

    tv=query("iqiyi-page",category=1)
    print(tv["topics"][:3])
    assert query("iqiyi-page",category=1,topic=tv["topics"][1]["slug"])["series"]
    found=query("iqiyi-page",query="Luo Xiaohei")["series"]
    print([(x["id"],x["title"],x["episodes"]) for x in found])
    series=next(x for x in found if x["id"]=="19rrk2kkw5")
    assert any(x["id"]==series["id"] for x in query("iqiyi-page",query=series["title"])["series"])
    rows=query("episodes",**series)["episodes"]
    print(len(rows),rows[0])
    assert len(rows)==40
    assert len(set(r["address"] for r in rows)) == len(rows)
    query("queue-add", numbers=[1], **series)
    assert query("queue-plan", source="iQIYI", id=series["id"])["planned"] == 1
    assert query("queue-add", numbers=[1, 2], **series)["added"] == 1
    queue = query("queue")
    assert len(queue["jobs"]) == 2 and queue["positionCount"] == 1
    print("PASS iQIYI")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="sd-iqiyi-") as folder:
        check(Path(folder))
