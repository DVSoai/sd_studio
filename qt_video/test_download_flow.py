"""Exercise the Desktop build's isolated download, failure, and retry flow."""
import hashlib
import json
import os
import shutil
import subprocess
import uuid
import sys
from contextlib import contextmanager
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


PROJECT = Path(__file__).resolve().parents[1]
EXE = PROJECT / "bin/Release/SD Studio.exe"

@contextmanager
def fixture(workspace):
    root = workspace / ("sd-flow-" + uuid.uuid4().hex)
    root.mkdir()
    try:
        yield root
    finally:
        if root.resolve().parent == workspace and root.name.startswith("sd-flow-"):
            shutil.rmtree(root)



def main():
    assert EXE.is_file()
    workspace = Path(__file__).resolve().parents[1]
    with fixture(workspace) as folder:
        root = Path(folder)
        assert root.resolve().is_relative_to(workspace.resolve())
        state = root / "state"
        state.mkdir(exist_ok=True)
        sample = root / "sample.mp4"
        subprocess.run([shutil.which("ffmpeg"), "-loglevel", "error", "-f", "lavfi", "-i",
                        "color=c=blue:s=32x32:r=1", "-t", "1", "-c:v", "mpeg4", "-y", str(sample)],
                       check=True, capture_output=True, timeout=30)
        original = sample.read_bytes()
        available = {"second": False}
        requests = []
        pair = threading.Barrier(2, timeout=8)

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                requests.append(self.path)
                if self.path == "/second.mp4" and not available["second"]:
                    self.send_error(404)
                    return
                if self.path in ("/pair0.mp4", "/pair1.mp4"):
                    pair.wait()
                self.send_response(200)
                self.send_header("Content-Type", "video/mp4")
                self.send_header("Content-Length", str(len(original)))
                self.end_headers()
                self.wfile.write(original)

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            group = "Video:test-group"
            jobs = [dict(Url=f"http://127.0.0.1:{server.server_port}/{name}.mp4",
                         Path=str(root / f"{name}.mp4"), Quality="best", Status="Đang chờ",
                         Error="", GroupKey=group, RequireFull=False)
                    for name in ("first", "second")]
            (state / "film-queue.json").write_text(json.dumps(jobs), encoding="utf-8")
            env = dict(os.environ, SD_STUDIO_QT_VIDEO_TEST_STATE=str(state))

            def query(action, **options):
                request = root / "request.json"
                response = root / "response.json"
                request.write_text(json.dumps(dict(action=action, **options)), encoding="utf-8")
                response.unlink(missing_ok=True)
                process = subprocess.run([str(EXE), "--qt-video-query", str(request), str(response)],
                                         env=env, capture_output=True, timeout=40)
                assert process.returncode == 0 and response.is_file(), process.stderr.decode(errors="replace")
                return json.loads(response.read_text(encoding="utf-8-sig"))

            initial = query("queue")
            assert initial.get("positionCount") == 1 and len(initial["jobs"]) == 2, initial
            jobs[0]["Status"] = "Đang tải"
            (state / "film-queue.json").write_text(json.dumps(jobs))
            interrupted = query("queue")
            assert interrupted["jobs"][0]["status"] == "Đã dừng", interrupted
            first = query("download-next", groupKey=group)
            assert first["ok"] and first["remaining"] == 1, first
            assert hashlib.sha256((root / "first.mp4").read_bytes()).digest() == hashlib.sha256(original).digest()
            second = query("download-next", groupKey=group)
            assert not second["ok"] and second["remaining"] == 0, second
            assert "404" in second["error"] and not (root / "second.mp4").exists(), second
            failed = query("queue")
            assert [j["status"] for j in failed["jobs"]] == ["Hoàn tất", "Lỗi"], failed
            assert failed["positionCount"] == 1, failed
            available["second"] = True
            # A pending job and another group's failure must stay untouched.
            queue_path = state / "film-queue.json"
            saved = json.loads(queue_path.read_text(encoding="utf-8-sig"))
            saved.extend([dict(jobs[1], Path=str(root / "pending.mp4"), Url=jobs[1]["Url"]+"?pending"),
                          dict(jobs[1], GroupKey="other", Status="Lỗi", Path=str(root / "other.mp4"))])
            queue_path.write_text(json.dumps(saved))
            sys.path.insert(0, str(PROJECT / "qt_video"))
            os.environ["QT_QPA_PLATFORM"] = "offscreen"
            from video_page import QApplication, VideoPage, QPushButton
            app = QApplication([])
            page = VideoPage(EXE)
            def request(payload,callback,progress=None):
                if payload["action"]=="download-next":
                    assert progress
                    progress({"url":jobs[1]["Url"],"progress":"50 128 1024"})
                    assert dialog.progress_rows[jobs[1]["Url"]].rate.text().endswith("/s")
                callback(query(**payload))
            page.request=request
            page.queue_loaded(query("queue"))
            dialog = page.queue_dialog
            row = dialog.items.itemAt(0).widget()
            next(b for b in row.findChildren(QPushButton) if b.text()=="Thử lại").click()
            assert not dialog.running and "1 / 1" in dialog.message.text(), dialog.message.text()
            assert hashlib.sha256((root / "second.mp4").read_bytes()).digest() == hashlib.sha256(original).digest()
            final = query("queue")
            assert [j["status"] for j in final["jobs"]] == ["Hoàn tất", "Hoàn tất", "Đang chờ", "Lỗi"], final
            assert final["positionCount"] == 2, final
            assert requests == ["/first.mp4", "/second.mp4", "/second.mp4"], requests
            assert len((state / "video-history.txt").read_text(encoding="utf-8-sig").splitlines()) == 2
            assert not list(root.rglob("*.partial"))
            print("GET", requests, "bytes per file", len(original), "SHA256", hashlib.sha256(original).hexdigest())
            settings = query("download-settings")
            assert (settings["parallel"], settings["scanLimit"], settings["translateTitles"]) == (3, 100, True)
            prefs = dict(quality="best", parallel=2, scanLimit=1, translateTitles=False)
            assert query("download-settings-save", **prefs)["ok"]
            saved = query("download-settings")
            assert all(saved[k] == v for k, v in prefs.items())
            assert not query("download-settings-save", **dict(prefs, parallel=0))["ok"]
            scan = query("links-validate", text="https://example.org/a https://example.org/b")
            assert len(scan["links"]) == scan["omitted"] == 1, scan
            batch = [dict(jobs[1], Path=str(root / f"pair{i}.mp4"),
                          Url=f"http://127.0.0.1:{server.server_port}/pair{i}.mp4") for i in range(3)]
            queue_path.write_text(json.dumps(batch))
            result = query("download-next", groupKey=group, batch=True)
            assert result["ok"] and result["remaining"] == 1, result
            assert [j["status"] for j in query("queue")["jobs"]] == ["Hoàn tất", "Hoàn tất", "Đang chờ"]
            assert query("download-next", groupKey=group, batch=True)["remaining"] == 0
            assert all(Path(j["Path"]).read_bytes() == original for j in batch)
            print("PASS: settings, scan limit, two concurrent transfers and remaining job")
            print(EXE, "PASS: build downloads, reports failure, retries, and completes without touching user queue")
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    main()
