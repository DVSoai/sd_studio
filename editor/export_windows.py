"""Frame-indexed recovery for large editor exports. Audio is mixed only once."""
from dataclasses import asdict
from hashlib import sha256, file_digest
import json
from pathlib import Path
import subprocess

from PySide6.QtCore import QLockFile
from export_journal import current, Journal, ExportProcessError, ExportStallError
from concurrent.futures import CancelledError


def intervals(project, inputs):
    fps = project.fps
    total = (project.duration * fps + 999) // 1000
    visible = {t.id for t in project.tracks if t.visible}
    starts = sorted(c.start * fps // 1000 for c in project.clips
                    if c.track in visible and c.kind != "audio")
    if max(len(starts), inputs.count("-i")) <= 40 and len(subprocess.list2cmdline(inputs).encode("utf-16le")) < 44000:
        return []
    cuts = sorted({0, total, *starts[32::32], *range(30 * fps, total, 30 * fps)})
    return list(zip(cuts, cuts[1:]))


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def read_plan(path, original, header):
    """Only accept refinements of the current project's complete frame partition."""
    try:
        if path.is_symlink() or path.stat().st_size > 1048576:
            return original, {}
        saved = json.loads(path.read_text("utf8"))
        if not isinstance(saved, dict) or any(saved.get(k) != v for k, v in header.items()):
            return original, {}
        rows = saved.get("intervals")
        done = saved.get("done")
        if not isinstance(rows, list) or not rows or not isinstance(done, dict):
            return original, {}
        boundaries = {0}
        end = 0
        for row in rows:
            if not isinstance(row, list) or len(row) != 2 or any(type(v) is not int for v in row):
                return original, {}
            if row[0] != end or not end < row[1] <= header["total"]:
                return original, {}
            end = row[1]
            boundaries.add(end)
        if end != header["total"] or any(v not in boundaries for pair in original for v in pair):
            return original, {}
        return list(map(tuple, rows)), done
    except (ValueError, OSError, RecursionError):
        return original, {}


def check_outputs(paths):
    if any(p.is_symlink() or (p.exists() and (not p.is_file() or p.stat().st_nlink != 1)) for p in paths):
        raise ValueError("Tệp phục hồi không hợp lệ.")


def render_windows(job, project, windows, executable, directory, render, notify):
    files = {}
    for path in {Path(c.path).resolve() for c in project.clips if c.path and c.kind != "text"}:
        stat = path.stat()
        files[str(path)] = (stat.st_size, stat.st_mtime_ns)
    data = json.dumps([4, asdict(project), files, getattr(job, "legacy_offsets", {})], default=str, sort_keys=True)
    key = sha256(data.encode()).hexdigest()
    root = directory.parent / (".sd-export-" + key[:24])
    root.mkdir(exist_ok=True)
    if root.is_symlink() or root.resolve() != directory.parent.resolve() / root.name:
        raise ValueError("Thư mục phục hồi không hợp lệ.")
    lock = QLockFile(str(root / "export.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(0):
        raise RuntimeError("Dự án này đang xuất ở một cửa sổ khác.")
    job.window_lock = lock
    plan = root / "recovery-plan.json"
    pending = root / "pending.mkv"
    temp = root / "pending.json"
    fps = project.fps
    total = windows[-1][1]
    header = dict(version=1, key=key, fps=fps, total=total)
    windows, done = read_plan(plan, list(windows), header)
    parts = [root / f"part-{i:06d}.mkv" for i in range(len(windows))]
    job.window_files = [*parts, pending, temp, plan]
    check_outputs(job.window_files)

    def checkpoint():
        temp.write_text(json.dumps(dict(header, intervals=windows, done=done)), "utf8")
        temp.replace(plan)

    lines = ["ffconcat version 1.0"]
    splits = 0
    minimum = max(1, round(5 * fps))
    i = 0
    while i < len(windows):
        if job.cancel and job.cancel.is_set():
            raise CancelledError("Đã hủy xuất video.")
        first, last = windows[i]
        part = parts[i]
        i += 1
        label = f"đoạn {i}/{len(parts)} · khung {first}–{last-1}"
        notify(1, 15 + first * 60 // total, "Kiểm tra " + label)
        if part.is_file() and done.get(part.name) == digest(part):
            job.log("Khôi phục " + label)
        else:
            job.log("Xuất " + label)
            child = Journal(None, job.cancel, pending, round((last-first)*1000/fps))
            child.legacy_offsets = getattr(job, "legacy_offsets", None)
            token = current.set(child)
            try:
                render(executable, project, ["-y", "-f", "rawvideo", "-pix_fmt", "rgba",
                       "-video_size", f"{project.width}x{project.height}", "-framerate", str(fps),
                       "-i", "pipe:0", "-an", "-c:v", "ffv1", "-level", "3", "-threads", "2",
                       "-pix_fmt", "bgra", str(pending)], job.cancel, first, last)
            except (ExportStallError, ExportProcessError) as error:
                if job.cancel and job.cancel.is_set():
                    raise CancelledError("Đã hủy xuất video.") from error
                if isinstance(error, ExportProcessError) and not error.recoverable:
                    raise
                if splits >= 3 or last-first < 2 * minimum:
                    raise RuntimeError(f"Không phục hồi được đoạn {first/fps:.2f}–{last/fps:.2f}s. "
                                       f"Các đoạn đã hoàn tất vẫn được giữ để tiếp tục. {error}") from error
                middle = (first + last) // 2
                extra = root / f"part-{len(parts):06d}.mkv"
                check_outputs([extra])
                parts.append(extra)
                job.window_files.append(extra)
                i -= 1
                # Indices after the split no longer refer to the same frame ranges.
                windows[i:i+1] = [(first, middle), (middle, last)]
                done = {p.name: done[p.name] for p in parts[:i]}
                checkpoint()
                splits += 1
                job.log(f"Phục hồi đoạn {first/fps:.2f}–{last/fps:.2f}s · chia tại {middle/fps:.2f}s")
                notify(1, 15 + first * 60 // total, "Đang phục hồi riêng đoạn gặp lỗi · giữ kết quả đã hoàn tất")
                continue
            finally:
                current.reset(token)
            if child.frames != last-first or not pending.stat().st_size:
                raise RuntimeError("Thiếu khung hình ở " + label)
            pending.replace(part)
            done[part.name] = digest(part)
            checkpoint()
            job.log("Đã lưu " + label)
        lines.extend([f"file '{part.name}'", f"duration {(last-first)/fps:.12f}"])
    listing = root / "parts.ffconcat"
    listing.unlink(missing_ok=True)
    listing.write_text("\n".join(lines)+"\n", "ascii")
    job.window_files.append(listing)
    notify(1, 75, "Ghép các đoạn và âm thanh")
    job.floor = 75
    return ["-f", "concat", "-safe", "1", "-i", str(listing)]


def release_windows(job, success):
    lock = getattr(job, "window_lock", None)
    if lock is None:
        return
    try:
        if success:
            for path in job.window_files:
                path.unlink(missing_ok=True)
    except OSError as error:
        job.log(f"Chưa dọn được tệp phục hồi | {error}")
    finally:
        lock.unlock()
    if success:
        try:
            job.window_files[0].parent.rmdir()
        except OSError:
            pass

