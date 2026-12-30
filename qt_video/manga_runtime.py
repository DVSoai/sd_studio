"""JSON lines worker for public manga sources. No desktop state or Qt event loop."""
import base64
from collections import OrderedDict
import json
from pathlib import Path
import queue
import subprocess
import sys
import threading
import time


class Catalog:
    def __init__(self):
        self.cache = OrderedDict()
        self.size = 0

    def resolve(self, op, args, refresh=False):
        import manga_sources as sources
        key = (op, *args) if op == "search" else (op, args[0]["source"], args[0]["url"], args[1])
        if key in self.cache:
            expires, raw = self.cache.pop(key)
            self.size -= len(raw)
            if not refresh and expires > time.monotonic():
                self.cache[key] = expires, raw
                self.size += len(raw)
                return json.loads(raw)
        rows = (sources.search if op == "search" else sources.chapters)(*args)
        raw = json.dumps(rows, ensure_ascii=False).encode()
        limit = 8 * 1024 * 1024
        if rows and len(rows) <= 3000 and len(raw) <= limit:
            self.cache[key] = time.monotonic() + (180 if op == "search" else 120), raw
            self.size += len(raw)
            while len(self.cache) > 24 or self.size > limit:
                self.size -= len(self.cache.popitem(last=False)[1][1])
        return rows


def serve(reader, writer):
    from manga_sources import fetch, pages
    catalog = Catalog()
    stop = threading.Event()

    def send(**message):
        writer.write(json.dumps(message, ensure_ascii=False).encode() + b"\n")
        writer.flush()

    def download(args):
        try:
            import manga_library
            root, book, chapter, folder, links = args
            dest = manga_library.download(Path(root), book, chapter, stop,
                    lambda n, total: send(progress=[n, total]), Path(folder) if folder else None, links)
            send(result=str(dest))
        except Exception as exc:
            send(error=str(exc) or type(exc).__name__)

    task = None
    try:
        for line in reader:
            try:
                message = json.loads(line)
                op, args = message["op"], message.get("args", [])
                if op == "stop":
                    stop.set()
                    continue
                if task:
                    task.join()
                    task = None
                if op == "download":
                    stop.clear()
                    task = threading.Thread(target=download, args=(args,))
                    task.start()
                    continue
                if op in ("search", "chapters"):
                    result = catalog.resolve(op, args, message.get("refresh"))
                elif op == "cover":
                    result = base64.b64encode(fetch(args[0], args[1], True)).decode("ascii")
                elif op == "pages":
                    result = pages(args[0])
                else:
                    raise ValueError("Tác vụ manga không hợp lệ.")
                send(result=result)
            except Exception as exc:
                send(error=str(exc) or type(exc).__name__)
    finally:
        stop.set()
        if task:
            task.join()
    return 0


def receive(stream, inbox):
    try:
        with stream:
            for line in stream:
                inbox.put(line)
    finally:
        inbox.put(None)


class Channel:
    """A single outstanding call per child. Keep metadata warm across tab changes."""
    def __init__(self, cmd, idle):
        self.cmd, self.idle = cmd, idle
        self.lock = threading.Lock()
        self.proc = self.timer = None
        self.closed = False

    def retire(self):
        if self.timer:
            self.timer.cancel()
            self.timer = None
        proc, self.proc = self.proc, None
        if proc:
            try:
                proc.stdin.close()
            except OSError:
                pass
            try:
                proc.wait(timeout=1)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()

    def reap(self):
        with self.lock:
            if self.timer is threading.current_thread():
                self.retire()

    def close(self):
        self.closed = True
        if self.lock.acquire(False):
            try:
                self.retire()
            finally:
                self.lock.release()

    def call(self, op, args, refresh=False, stop=None, notify=None):
        with self.lock:
            if self.closed:
                raise RuntimeError("Đã đóng trình tải manga.")
            if self.timer:
                self.timer.cancel()
            if not self.proc or self.proc.poll() is not None:
                self.retire()
                self.proc = subprocess.Popen(self.cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                        stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                self.inbox = queue.Queue()
                threading.Thread(target=receive, args=(self.proc.stdout, self.inbox), daemon=True).start()
            try:
                stream = self.proc.stdin
                stream.write(json.dumps(dict(op=op, args=args, refresh=refresh)).encode() + b"\n")
                stream.flush()
                deadline = time.monotonic() + (7200 if op == "download" else 180)
                stopping = False
                while True:
                    if not stopping and (self.closed or (stop and stop.is_set())):
                        if op != "download":
                            raise InterruptedError("Đã dừng tác vụ manga.")
                        stopping = True
                        stream.write(b'{"op":"stop"}\n')
                        stream.flush()
                        deadline = time.monotonic() + 15
                    if time.monotonic() > deadline:
                        raise TimeoutError("Nguồn manga không phản hồi.")
                    try:
                        line = self.inbox.get(timeout=.1)
                    except queue.Empty:
                        continue
                    if line is None:
                        raise EOFError("Tiến trình manga bị gián đoạn. Hãy thử lại.")
                    result = json.loads(line)
                    if "progress" in result:
                        if notify:
                            notify(*result["progress"])
                        continue
                    if "error" in result:
                        raise RuntimeError(result["error"])
                    return result["result"]
            except (OSError, EOFError, ValueError):
                self.retire()
                raise
            finally:
                if self.closed:
                    self.retire()
                elif self.proc:
                    self.timer = threading.Timer(self.idle, self.reap)
                    self.timer.daemon = True
                    self.timer.start()


class Runtime:
    def __init__(self, exe=None):
        cmd = ([str(exe or sys.executable), "--manga-worker"] if exe or getattr(sys, "frozen", False)
               else [sys.executable, "-B", str(Path(__file__).resolve())])
        self.catalog = Channel(cmd, 180)
        self.transfer = Channel(cmd, 20)
        self.images = [Channel(cmd, 20) for _ in range(2)]

    def cover(self, url, referer):
        return base64.b64decode(self.images[hash(url) % len(self.images)].call("cover", [url, referer]))

    def download(self, root, book, chapter, stop, notify, folder=None, links=None):
        return Path(self.transfer.call("download", [str(root), book, chapter,
                    str(folder) if folder else None, links], stop=stop, notify=notify))

    def close(self):
        for channel in (self.catalog, self.transfer, *self.images):
            channel.close()


if __name__ == "__main__":
    sys.exit(serve(sys.stdin.buffer, sys.stdout.buffer))
