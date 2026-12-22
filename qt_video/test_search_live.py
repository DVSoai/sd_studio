"""Opt-in Qt bridge tests. Source rankings vary, so log counts for comparison."""
import json
import os
from pathlib import Path
import subprocess
import tempfile

EXE = Path(__file__).resolve().parents[1] / "bin/Release/SD Studio.exe"


def run(root):
    def query(source, term, page=1):
        request, reply = root/"request.json", root/"reply.json"
        request.write_text(json.dumps(dict(action=source+"-page", query=term, page=page)))
        reply.unlink(missing_ok=True)
        subprocess.run([str(EXE), "--qt-video-query", str(request), str(reply)],
                       env=dict(os.environ, SD_STUDIO_QT_VIDEO_TEST_STATE=str(root)),
                       timeout=100, check=True)
        result = json.loads(reply.read_text("utf-8-sig"))
        assert result["ok"], result
        rows = result["series"]
        print(source, term, page, len(rows), result["hasNext"], [r["episodes"] for r in rows])
        assert len(rows) <= 16
        ids = [r["id"] for r in rows]
        assert len(ids)==len(set(ids))
        return ids

    first = query("hongguo", "公路求生")
    second = query("hongguo", "公路求生", 2)
    assert first and second and set(first).isdisjoint(second)
    assert first == query("hongguo", "公路求生")
    assert "7717682679008742424" in query("hongguo", "公路求生榜一")
    query("hongguo", "Đường Sinh Tồn Mùa 4")
    for term in ["盘龙", "开心锤锤", "斗罗大陆", "全职法师", "龙王传说", "世界", "开心锤锤世界", "Hành trình sao Panlong"]:
        query("huolong", term)
    for source, key, url in [
        ("hongguo","7717682679008742424","https://hongguoduanju.com/detail?series_id=7717682679008742424"),
        ("huolong","mzc0030lj95chxn","https://m.manju.v.qq.com/z/kairos/share/index.html?cid=mzc0030lj95chxn&vid=z32437lelky"),
    ]:
        assert query(source, key)==query(source, url)==[key]


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="sd-search-",dir=EXE.parents[1]) as folder:
        run(Path(folder))
    print("PASS search")

