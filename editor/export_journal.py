"""Per-export telemetry. The GUI receives actual FFmpeg statistics, never estimates."""
from concurrent.futures import CancelledError
from contextvars import ContextVar
from threading import Event, Thread
from time import monotonic

current = ContextVar("timeline_export", default=None)


class Journal:
    def __init__(self, callback, cancel, destination, duration):
        self.callback = callback
        self.cancel = cancel
        self.started = monotonic()
        self.format = destination.suffix[1:].upper()
        self.duration = max(1, duration)
        self.progress_callback = None
        self.direct = False
        self.frames = 0
        self.last_detail = monotonic()
        self.last_percent = 14
        self.pct = 0

    def log(self, text):
        if self.callback:
            self.callback(-1, self.pct, f"+{monotonic()-self.started:06.1f}s {text}")

    def audio_step(self, label, index, total):
        if self.callback:
            self.callback(0, 12 + round(2 * index / total), f"{label} {index}/{total}")

    def stats(self, values):
        if "frame" not in values:
            return
        try:
            seconds = max(0, int(values.get("out_time_us", values.get("out_time_ms", 0)))) / 1000000
            frame = int(values["frame"])
        except ValueError:
            return
        self.frames = frame
        pct = max(self.pct, min(95, 15 + round(seconds * 80000 / self.duration)))
        self.pct = pct
        if self.progress_callback:
            self.progress_callback(pct)
        if not self.callback:
            return
        stamp = values.get("out_time", "?")
        speed = values.get("speed", "?")
        self.callback(1, pct, f"Đang xuất {self.format} · {stamp} · {speed}")
        if pct >= self.last_percent + 5 or monotonic() - self.last_detail >= 10:
            self.last_percent = pct
            self.last_detail = monotonic()
            self.log(f"FFmpeg {pct}% | khung={frame} | fps={values.get('fps','?')} | tốc độ={speed} | video time={stamp}")

    def monitor(self, process, read_stats, timeout=300):
        done = Event()
        state = {"advance": monotonic(), "stalled": False}

        def read():
            batch = {}
            previous = None
            for line in process.stdout:
                key, _, value = line.decode("ascii", "replace").strip().partition("=")
                batch[key] = value.strip()
                if key == "progress":
                    point = tuple(batch.get(k) for k in ("frame", "out_time_us", "total_size"))
                    if point != previous:
                        state["advance"] = monotonic()
                        previous = point
                    self.stats(batch)
                    batch = {}

        def watch():
            while not done.wait(.2) and process.poll() is None:
                state["stalled"] = read_stats and monotonic() - state["advance"] > timeout
                if state["stalled"] or (self.cancel and self.cancel.is_set()):
                    process.kill()
                    return

        threads = [Thread(target=watch, daemon=True)]
        if read_stats:
            threads.append(Thread(target=read, daemon=True))
        for thread in threads:
            thread.start()

        def finish():
            done.set()
            for thread in threads:
                thread.join()
            if self.direct or process.returncode:
                self.log(f"FFmpeg kết thúc | mã={process.returncode} | thời lượng worker={monotonic()-self.started:.1f}s")
            if self.cancel and self.cancel.is_set():
                raise CancelledError("Đã hủy xuất video.")
            if state["stalled"]:
                raise TimeoutError("FFmpeg không tiến thêm trong 300 giây.")
        return finish
