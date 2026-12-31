import re

STAMP = r"(\d{2,}):([0-5]\d):([0-5]\d)[,.](\d{3})"
TIMING = re.compile(rf"^({STAMP})\s*-->\s*({STAMP})(?:\s|$)")


def parse_srt(path):
    cues = []
    for block in re.split(r"\n[ \t]*\n", path.read_text(encoding="utf-8-sig").strip()):
        lines = block.splitlines()
        if lines and lines[0].strip().isdigit():
            lines.pop(0)
        match = TIMING.match(lines[0].strip()) if lines else None
        if not match:
            raise ValueError("Không đọc được mốc thời gian trong tệp SRT.")
        start = milliseconds(match.groups()[1:5])
        end = milliseconds(match.groups()[6:10])
        text = "\n".join(lines[1:]).strip()
        if end <= start or not text:
            raise ValueError("Một mục SRT bị trống hoặc có mốc kết thúc không hợp lệ.")
        cues.append((start, end, text))
    return sorted(cues, key=lambda cue: cue[0])


def milliseconds(parts):
    hour, minute, second, ms = map(int, parts)
    return ((hour * 60 + minute) * 60 + second) * 1000 + ms


def timestamp(ms):
    seconds, remainder = divmod(ms, 1000)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02}:{minutes:02}:{seconds:02},{remainder:03}"


def subtitle_clip(clip):
    return (clip.kind == "text" and not any(getattr(clip, k, None) is not None
            for k in ("watermark", "logo", "waveform")) and bool(clip.text.strip()))


def target_path(path, suffix):
    from pathlib import Path
    path = Path(path)
    if suffix not in (".srt", ".ass"):
        raise ValueError("Định dạng xuất phụ đề được hỗ trợ là SRT hoặc ASS.")
    return path if path.suffix.lower() == suffix else path.with_suffix(suffix)


def file_state(path):
    try:
        st = path.stat()
    except FileNotFoundError:
        return None
    if not path.is_file():
        raise ValueError(f"Đích xuất không phải là một tệp: {path}")
    return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns


def confirm_target(parent, path, reference=None):
    from PySide6.QtWidgets import QMessageBox
    state = file_state(path)
    if reference and (path.resolve() == reference.resolve() or
                      (state and reference.exists() and path.samefile(reference))):
        raise ValueError("Hãy chọn tên hoặc thư mục khác để giữ tệp media tham chiếu.")
    if state:
        title = "Thay tệp giọng đọc" if path.suffix.lower() == ".wav" else "Thay tệp phụ đề"
        if QMessageBox.question(parent, title, f"Thay thế {path.name}?",
                                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            return False
    return True


def export_srt(path, clips, *, replace=False):
    rows = sorted(((c.start, c.end, c.text) for c in clips if subtitle_clip(c) and c.end > c.start),
                  key=lambda row: row[0])
    if not rows:
        raise ValueError("Timeline chưa có lớp chữ để xuất SRT.")
    if replace:
        publish_srt(path, rows)
    else:
        write_cues(path, rows)


def publish_srt(path, cues, *, expected=..., register=True):
    """Write user exports beside the destination. Internal jobs still use exclusive write_cues."""
    from tempfile import TemporaryDirectory
    from pathlib import Path
    rows = [(a,b,"\n".join(line for line in t.strip().splitlines() if line.strip()))
            for a,b,t in cues if t.strip() and 0 <= a < b]
    if not rows:
        raise ValueError("Chưa có phụ đề thật để xuất.")
    rows.sort(key=lambda row:row[0])
    with TemporaryDirectory(dir=path.parent, prefix=".sd-srt-") as temp:
        stage = Path(temp)/"captions.srt"
        stage.write_text("\n\n".join(f"{i}\n{timestamp(a)} --> {timestamp(b)}\n{text}"
                           for i,(a,b,text) in enumerate(rows,1))+"\n", encoding="utf-8-sig")
        if expected is not ... and file_state(path) != expected:
            raise ValueError("Tệp phụ đề đã thay đổi trong lúc xử lý. Hãy chọn lại nơi lưu.")
        stage.replace(path)
    if not register:
        return
    try:
        from media_picker import remember
        remember(3,[path])
    except (ImportError, OSError):
        pass


def write_cues(path, cues):
    content = "\n\n".join(f"{index}\n{timestamp(start)} --> {timestamp(end)}\n{text}"
                           for index, (start, end, text) in enumerate(cues, 1))
    with path.open("x", encoding="utf-8") as stream:
        stream.write(content + "\n")


def connected_dialogue(cues, continuations=()):
    """Group one source and speaker for translation, with times in milliseconds."""
    grouped = []
    for index,(start,end,line) in enumerate(cues):
        text = line.strip()
        if not text:
            continue
        if grouped:
            left,right,prev = grouped[-1]
            forced = index-1 in continuations
            boundary = re.search(r'[。！？!?…；.]["”’）】]*$', prev)
            speaker = re.match(r'[-—–【♪♫]|\[|[^：:]{1,12}[：:]', text)
            # A timestamp discontinuity or explicit speaker label starts a new unit.
            if (not speaker and (forced or not boundary) and -20 <= start-right <= 1200
                    and end-left <= (25000 if forced else 12000)
                    and len(prev)+len(text)+1 <= 600):
                grouped[-1] = left,max(right,end),prev+" "+text
                continue
        grouped.append((start,end,text))
    return grouped
