"""Per-export telemetry. The GUI receives actual FFmpeg statistics, never estimates."""
from concurrent.futures import CancelledError
from contextvars import ContextVar
from threading import Event, Thread
from time import monotonic
from pathlib import Path

current = ContextVar("timeline_export", default=None)


def activity(process):
    """CPU seconds and bytes transferred by this FFmpeg child on Windows."""
    import ctypes as ct
    try:
        handle = ct.c_void_p(int(process._handle))
        kernel = ct.windll.kernel32
        times = (ct.c_ulonglong * 4)()
        io = (ct.c_ulonglong * 6)()
        if (kernel.GetProcessTimes(handle, *(ct.byref(times, i*8) for i in range(4)))
                and kernel.GetProcessIoCounters(handle, ct.byref(io))):
            return (times[2]+times[3])/1e7, io[3], io[4]
    except (AttributeError, OSError, TypeError):
        pass
    return None


def progress_point(values):
    def number(key):
        try:
            return int(values[key])
        except (TypeError, KeyError, ValueError):
            return None
    # FFmpeg writes both legacy out_time_ms and out_time_us in microseconds.
    timestamp = number("out_time_us")
    if timestamp is None:
        timestamp = number("out_time_ms")
    if timestamp is None:
        try:
            h, m, s = values["out_time"].split(":")
            timestamp = round((3600 * int(h) + 60 * int(m) + float(s)) * 1_000_000)
        except (KeyError, AttributeError, ValueError, OverflowError):
            timestamp = 0
    return max(0, number("frame") or 0), max(0, timestamp), max(0, number("total_size") or 0)


def output_size(process):
    args = getattr(process, "args", None)
    if not isinstance(args, (list, tuple)) or not args:
        return 0
    try:
        return Path(args[-1]).stat().st_size
    except (TypeError, OSError, ValueError):
        return 0


class ExportStallError(TimeoutError):
    """The encoder watchdog saw no forward progress."""


class ExportProcessError(RuntimeError):
    # Windows termination statuses and the signed -9/-11 exits used by FFmpeg.
    RETRY_CODES = {0xC0000005, 0xC0000409, 0xFFFFFFF7, 0xFFFFFFF5, 0xC0000017, 0xC000009A}

    def __init__(self, code, detail, frame=0, stamp="?"):
        self.returncode = code
        self.recoverable = code & 0xffffffff in self.RETRY_CODES
        hint = " Kiểm tra bộ nhớ và trình điều khiển mã hóa." if self.recoverable else ""
        super().__init__(f"FFmpeg dừng với mã {code} (0x{code & 0xffffffff:08X}).{hint} "
                         f"Khung cuối {frame}, thời gian {stamp}.\n{detail.strip()}")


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
        self.out_time = "?"
        self.floor = 15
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
        frame, timestamp, _ = progress_point(values)
        seconds = timestamp / 1_000_000
        self.frames = max(self.frames, frame)
        self.out_time = values.get("out_time", self.out_time)
        pct = max(self.pct, min(95, self.floor + round(seconds * (95-self.floor)*1000 / self.duration)))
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

    def monitor(self, process, read_stats, timeout=360):
        done = Event()
        state = {"advance": monotonic(), "stalled": False, "started": False}

        def read():
            batch = {}
            previous = (0, 0, 0)
            for line in process.stdout:
                key, _, value = line.decode("ascii", "replace").strip().partition("=")
                batch[key] = value.strip()
                if key == "progress":
                    point = tuple(map(max, previous, progress_point(batch)))
                    if point != previous:
                        if any(point[:2]):
                            state["started"] = True
                        state["advance"] = monotonic()
                        previous = point
                    self.stats(batch)
                    batch = {}

        def watch():
            last_active = file_advanced = state["advance"]
            size = output_size(process) if read_stats else 0
            previous = activity(process) if read_stats else None
            while not done.wait(.2) and process.poll() is None:
                if read_stats:
                    now = monotonic()
                    sample = activity(process)
                    current_size = output_size(process)
                    # Compare consecutive samples. Tiny log writes cannot keep a stuck
                    # encoder alive. A restarted output may grow below its old size.
                    if current_size < size or (sample and previous and (
                            sample[0] - previous[0] >= .02 or
                            any(now_bytes - old_bytes >= 65536
                                for now_bytes, old_bytes in zip(sample[1:], previous[1:])))):
                        last_active = now
                    previous = sample
                    if current_size > size:
                        file_advanced = now
                    size = current_size
                    advanced = max(file_advanced, state["advance"])
                    limit = timeout if state["started"] else min(timeout, 180)
                    if now - max(last_active, advanced) > min(timeout, 120):
                        state["stalled"] = "FFmpeg không có tiến độ hoặc hoạt động CPU và I/O."
                    elif now - advanced > limit:
                        state["stalled"] = f"FFmpeg không tiến thêm trong {limit:g} giây."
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
                raise ExportStallError(state["stalled"])
        return finish
