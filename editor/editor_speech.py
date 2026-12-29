"""Speech grouping and cancellable, per-request web retries for the editor."""
import re
from concurrent.futures import CancelledError
from threading import Event


def request(fn, progress, stop=None):
    stop = stop or Event()
    for attempt in range(5):
        if stop.is_set():
            raise CancelledError("Đã dừng tạo giọng.")
        try:
            return fn()
        except (RuntimeError, ConnectionError, TimeoutError) as exc:
            text = str(exc).casefold()
            if any(t in text for t in ("captcha","challenge","xác minh","401","403","đăng nhập",
                                       "login required","session expired","hết phiên","unauthorized")):
                raise RuntimeError("Kiểm tra đăng nhập trong Thiết lập chung → Hồ sơ Web. "+str(exc)) from exc
            if attempt==4 or not (isinstance(exc,(ConnectionError,TimeoutError)) or any(
                    t in text for t in ("timeout","timed out","temporar","connection reset",
                                        "mất kết nối","502","503","504"))):
                raise
            delay = min(60,10*2**attempt)
            progress(f"Kết nối AI gián đoạn · Thử lại sau {delay} giây · lần {attempt+1}/4")
            if stop.wait(delay):
                raise CancelledError("Đã dừng tạo giọng.") from exc


def phrases(rows):
    groups = []
    for row in rows:
        if groups:
            last = groups[-1]
            s,t = last["text"].rstrip(),row["text"].lstrip()
            finished = re.search(r"""[.!?。！？…]["'”’）】\]]*$""",s) and not re.search(
                r"(?:\b(?:mr|mrs|ms|dr|prof|ts|ths|pgs|tp|v\.v|v\.d))\.$",s,re.I)
            if (s and t and not finished and not re.match(r"^(?:[-–—]\s|\[[^]]+\])",t)
                and -20<=row["start"]-last["end"]<=1000 and row["end"]-last["start"]<=30000
                and len(s)+len(t)<=700 and all(last.get(k)==row.get(k) for k in
                    ("source_clip","speaker","cast_character","cast_voice","cast_pitch","speaker_gender"))):
                join = "" if all(re.match(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]",ch) for ch in (s[-1],t[0])) else " "
                last.update(text=s+join+t,end=row["end"])
                last["indices"].extend(row["indices"])
                continue
        groups.append(dict(row,indices=list(row["indices"])))
    return groups


def grouped_dialogue(cues, dialogue, roles, clips):
    rows = []
    for i, ((start,end,text),role) in enumerate(zip(dialogue,roles,strict=True)):
        origin = next((c for c in clips if c.start<=start<c.end),None)
        # Split at original media boundaries; consecutive subtitles share a source track.
        source = (origin.track if origin.kind=="text" else origin.id) if origin else None
        gender = getattr(origin,"speaker_gender","")
        match = re.fullmatch(r"\[(NAM|NU)\]\s*(\S.*)",text,re.S)
        if match:
            role = role or ("male" if match[1]=="NAM" else "female")
            text = match[2]
        rows.append(dict(start=start,end=end,text=text,source_clip=source,speaker_gender=gender,
                         speaker=role or gender,indices=[i]))
    grouped = phrases(rows)
    return ([(r["start"],r["end"]," ".join(cues[i][2] for i in r["indices"])) for r in grouped],
            [(r["start"],r["end"],r["text"]) for r in grouped],[r["speaker"] for r in grouped])


def speech_files(paths=(), title="", forget=()):
    """Store only references. Never delete a project asset when removing a history item."""
    from PySide6.QtCore import QSettings
    import json
    from pathlib import Path
    from hashlib import sha256
    prefs = QSettings("SD Studio","EditorSpeech")
    def ident(path):
        return "files/"+sha256(str(path).casefold().encode("utf8")).hexdigest()
    for path in forget:
        prefs.remove(ident(path))
    for path in paths:
        path=Path(path).resolve()
        if path.is_file():
            st=path.stat()
            prefs.setValue(ident(path),json.dumps([str(path),title,st.st_size,st.st_mtime_ns]))
    if paths:
        return
    result=[]
    for key in prefs.allKeys():
        if not key.startswith("files/"):
            continue
        try:
            name,project,size,stamp=json.loads(prefs.value(key))
            path=Path(name)
            if path.is_absolute() and path.suffix.lower() in (".wav",".mp3",".srt"):
                st=path.stat()
                if (size,stamp)==(st.st_size,st.st_mtime_ns):
                    result.append((stamp,path,project))
        except (OSError,ValueError,TypeError):
            continue
    return sorted(result,reverse=True)
