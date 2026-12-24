"""Run directly to measure public profile availability against the Release bridge."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor

SAMPLES = {
    "douyin": [
        "MS4wLjABAAAA-DmawDa2Xjlz4OmEfzUoz7Rh6KQoie50dEbuGjiAruzO1D9z0kpOWfs7Y36y44jk",
        "MS4wLjABAAAAwP4BBFsAvJlLo-lc2X4P6FVMQZPYKiMixYa7B8N8CvIHNOu2Az66_0DMLTlTrENp",
        "MS4wLjABAAAAkdjAhF_cI-0iXI4-HorGv_PL8oSgDQMUCAWuHZDuapAkAvC5EmpVJEQjCjLAnEwC",
        "MS4wLjABAAAAobVHZ0wjAc_8lMN_RbfxRk6AHMeFtKjsEiKKPwD7MedPJD6qRiQwxc5gvGNUGyFu",
        "MS4wLjABAAAAdtfzYMjEsk2eGJlfgHhYwouTJ0MoUx6iJeH4hMRXjOk_HQJdZbUJeTbye1fLUXPX"
    ],
    "xiaohongshu": [
        "68aac858000000001900c410",
        "5e9aff5000000000010014ca",
        "60bf0b450000000001003d43",
        "5d21643f00000000160299f4",
        "677620dc0000000015004158"
    ]
}
ROOT = Path(__file__).resolve().parents[1] / "bin"


def scan(site):
    state = Path(tempfile.mkdtemp(prefix="check-profiles-", dir=ROOT))
    print(f"{site} {state}", flush=True)
    env = dict(os.environ, SD_STUDIO_QT_VIDEO_TEST_STATE=str(state))
    dy = site == "douyin"
    base = "https://www.douyin.com/user/" if dy else "https://www.xiaohongshu.com/user/profile/"
    prefix = "https://www.douyin.com/video/" if dy else "https://www.rednote.com/discovery/item/"
    hits = 0
    for i, owner in enumerate(SAMPLES[site]):
        request = state / f"{site}{i}-in.json"
        output = state / f"{site}{i}-out.json"
        request.write_text(json.dumps(dict(action="douyin-page" if dy else "xhs-page",
                                           query=base + owner, skip=0, category=0)))
        subprocess.run([ROOT / "Release/SD Studio.exe", "--qt-video-query", request, output],
                       timeout=140, env=env, check=True)
        result = json.loads(output.read_text(encoding="utf-8-sig"))
        rows = result.get("series", [])
        if result["ok"]:
            assert rows and len({r["id"] for r in rows}) == len(rows)
            assert all(r["id"] != owner and r["address"] == prefix + r["id"] for r in rows)
            assert len({r["author"] for r in rows if r["author"]}) <= 1, "Check mixed authors"
            hits += 1
        else:
            assert result.get("error") and not rows
        print(site, i, len(rows), rows[0]["author"] if rows else result["error"], flush=True)
    print(site, hits, "/", len(SAMPLES[site]), flush=True)


if __name__ == "__main__":
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(scan, SAMPLES))
