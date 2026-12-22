"""Isolated queue regression: many episodes occupy one of five slots."""
import json
import os
import subprocess
import tempfile
from pathlib import Path

from PySide6.QtWidgets import QApplication, QWidget

from video_page import QueueDialog


def main():
    exe = Path(__file__).resolve().parents[1] / "bin" / "Release" / "SD Studio.exe"
    assert exe.is_file(), exe
    with tempfile.TemporaryDirectory(prefix="sd-queue-test-", dir=exe.parents[2]) as folder:
        root = Path(folder)
        state = root / "state"
        state.mkdir()
        jobs = [{"Url": f"https://example.com/episode/{n}",
                 "Path": str(root / f"Bộ kiểm thử - Tập {n:03d}.mp4"),
                 "Quality": "best", "Status": "Đang chờ", "Error": "",
                 "RequireFull": False} for n in range(1, 177)]
        (state / "film-queue.json").write_text(json.dumps(jobs, ensure_ascii=False), encoding="utf-8")
        env = dict(os.environ, SD_STUDIO_QT_VIDEO_TEST_STATE=str(state))

        def query(payload):
            request = root / "request.json"
            response = root / "response.json"
            request.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            response.unlink(missing_ok=True)
            completed = subprocess.run([str(exe), "--qt-video-query", str(request), str(response)],
                                       env=env, capture_output=True, timeout=30)
            assert completed.returncode == 0, completed.stderr.decode("utf-8", "replace")
            assert response.is_file(), payload
            return json.loads(response.read_text(encoding="utf-8-sig"))

        initial = query({"action": "queue"})
        assert initial["positionCount"] == 1, initial.get("positionCount")
        assert len(initial["jobs"]) == 176
        assert len({job["groupKey"] for job in initial["jobs"]}) == 1

        app = QApplication([])
        dialog = QueueDialog(QWidget())
        dialog.set_items(initial)
        assert dialog.count.text() == "1 / 5 vị trí", dialog.count.text()
        assert dialog.items.count() == 2, dialog.items.count()  # one card + stretch
        dialog.close()
        app.quit()

        for n in range(1, 5):
            result = query({"action": "links-add", "text": f"https://example.com/extra/{n}",
                            "output": str(root / f"extra-{n}.mp4")})
            assert result["ok"] is True, result
        full = query({"action": "queue"})
        assert full["positionCount"] == 5, full.get("positionCount")
        sixth = query({"action": "links-add", "text": "https://example.com/extra/5",
                       "output": str(root / "extra-5.mp4")})
        assert sixth["ok"] is False and "5 vị trí" in sixth["error"], sixth
        print("PASS: 176 episodes = one Qt card and one slot; fifth slot accepted; sixth rejected")


if __name__ == "__main__":
    main()
