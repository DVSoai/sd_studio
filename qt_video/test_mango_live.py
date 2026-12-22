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

    first = query("mango-page", page=1, category=0)
    assert first["topics"] and first["series"]
    if first["hasNext"]:
        assert query("mango-page", page=2)["series"][0]["id"] != first["series"][0]["id"]
    for category in (1, 2, 3):
        assert query("mango-page", page=1, category=category)["series"]
    item = dict(first["series"][0], source="MangoTV")
    assert query("favorite-toggle", **item)["added"]
    assert query("favorites", source="MangoTV")["series"][0]["id"] == item["id"]
    assert not query("favorite-toggle", **item)["added"]

    # MangoTV intersperses highlights with the main episodes for this title.
    series = dict(source="MangoTV", id="912602", title="Cảng không bao giờ ngủ",
                  address="https://www.mgtv.com/b/912602/24871825.html")
    rows = query("episodes", **series)["episodes"]
    assert len(rows) == 24 and rows[2]["durationSeconds"] == 731
    assert len(set(r["address"] for r in rows)) == len(rows)
    query("queue-add", numbers=[1], **series)
    assert query("queue-plan", source="MangoTV", id=series["id"])["planned"] == 1
    assert query("queue-add", numbers=[1, 2], **series)["added"] == 1
    queue = query("queue")
    assert len(queue["jobs"]) == 2 and queue["positionCount"] == 1
    print("PASS MangoTV")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="sd-mango-") as folder:
        check(Path(folder))
