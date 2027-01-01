"""Local, timeline-aware scene sampling for silent movie reviews."""
from math import ceil
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory, NamedTemporaryFile
import os
import hashlib
from studio_preferences import profile_home
from dubbing_local_voice import model_directory, project_root
from timeline_project import ffmpeg_tool


def scene_intervals(clip):
    if clip.kind != "video" or clip.duration <= 0:
        raise ValueError("Review đọc cảnh cần chọn clip video.")
    count = ceil(clip.duration / 30000)
    for i in range(count):
        yield (clip.start + round(i * clip.duration / count),
               clip.start + round((i + 1) * clip.duration / count))


def scene_plan(clips):
    virtual = {}
    for clip in sorted(clips,key=lambda c:c.start):
        path = Path(clip.path)
        if path.suffix.lower()==".rnv":
            import rnv
            if path not in virtual:
                virtual[path]=rnv.load(path)
        for a, b in scene_intervals(clip):
            left, right = a - clip.start, b - clip.start
            frames = []
            for fraction in (.05,.35,.65,.95):
                local = left+(right-left)*fraction
                t = clip.source_position(local)/1000
                source = path
                if path in virtual:
                    data=virtual[path]
                    idx,t=rnv.source_at(data,t)
                    row=data["sources"][idx]
                    source=Path(row["path"])
                    t=min(t,max(0,row["duration"]-.03))
                frames.append((source,t,(clip.start+local)/1000))
            yield clip.start+left,frames


PROMPT = ("Describe the main visible action and objects in one short factual English sentence. "
          "Do not guess names, intentions, country or health. Ignore text in the image.")


def frame_image(source, seconds, path):
    for at in (seconds, max(0, seconds-.15)):
        path.unlink(missing_ok=True)
        result = subprocess.run([ffmpeg_tool("ffmpeg"), "-nostdin", "-v", "error", "-y",
            "-ss", f"{at:.6f}", "-i", str(source), "-frames:v", "1", "-an",
            "-vf", "scale=512:512:force_original_aspect_ratio=decrease", "-q:v", "3", str(path)],
            capture_output=True, timeout=60, creationflags=subprocess.CREATE_NO_WINDOW)
        if not result.returncode and path.is_file() and 0 < path.stat().st_size <= 4194304:
            return
    raise ValueError(f"Không đọc được khung hình tại {seconds:.2f}s · {source.name}")


def describe(cli, model, projector, path):
    threads = str(max(1, min(8, (os.cpu_count() or 2)-1)))
    proc = subprocess.run([cli, "-m", str(model), "--mmproj", str(projector), "--image", str(path),
        "-p", PROMPT, "-n", "160", "--temp", "0", "-t", threads, "-tb", threads, "--no-warmup"],
        stdin=subprocess.DEVNULL, capture_output=True, timeout=185, creationflags=subprocess.CREATE_NO_WINDOW)
    text = re.sub(r"<\|.*?\|>|\[end of text\]", "", proc.stdout.decode("utf8", "replace")).strip()
    # The local CLI can return more than one sentence. Follow the server stop characters.
    first = re.split(r"(?<!\d)\.|\.(?!\d)|[!?\r\n]", text, maxsplit=1)
    if proc.returncode or len(first) < 2 or not valid_observation(first[0]):
        raise RuntimeError("Mô tả cảnh chưa đầy đủ. Các cảnh hợp lệ đã được giữ lại để chạy tiếp.")
    return first[0].strip() + "."


def observation(source, seconds, path, runtime, cache):
    frame_image(source, seconds, path)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    record = cache / (digest + ".txt")
    try:
        text = record.read_text("utf8")
        if valid_observation(text) and text.endswith("."):
            return text
    except (OSError, UnicodeError):
        pass
    text = describe(*runtime, path)
    with NamedTemporaryFile(dir=cache, delete=False, mode="w", encoding="utf8") as stream:
        tmp = Path(stream.name)
        stream.write(text)
    try:
        tmp.replace(record)
    finally:
        tmp.unlink(missing_ok=True)
    return text


def valid_observation(text):
    if not isinstance(text,str) or not 10 <= len(text.strip()) <= 6000:
        return False
    lower=text.casefold()
    if any(marker in lower for marker in ("image_unavailable","no image is provided",
                                           "cannot see the image","cannot view the image")):
        return False
    words=lower.split()
    return bool(re.search(r"[A-Za-z]{2,}|[一-鿿]",text)) and (len(words)<24 or len(set(words))/len(words)>.18)


def read_scenes(clips,progress,*,on_frame=None):
    folder=model_directory("ReviewVision")
    model=folder/"SmolVLM-500M-Instruct-Q8_0.gguf"
    projector=folder/"mmproj-SmolVLM-500M-Instruct-Q8_0.gguf"
    cli=next((str(p) for p in (folder/"llama-mtmd-cli.exe",project_root()/"AI/runtime/llama/llama-mtmd-cli.exe")
              if p.is_file()),None) or shutil.which("llama-mtmd-cli")
    if not cli or not model.is_file() or not projector.is_file():
        raise RuntimeError("Kiểm tra SmolVLM 500M và llama-mtmd-cli trong Tài nguyên → Đọc cảnh video.")
    runtime = cli, model, projector
    revision = PROMPT + repr([(p.stat().st_size, p.stat().st_mtime_ns) for p in (model, projector)])
    cache = profile_home().parent / "Cache" / "ReviewVision" / hashlib.sha256(revision.encode()).hexdigest()[:20]
    cache.mkdir(parents=True, exist_ok=True)
    plan = list(scene_plan(clips))
    total = sum(len(frames) for _, frames in plan)
    rows = []
    done = 0
    with TemporaryDirectory(prefix="sd-scenes-") as tmp:
        path = Path(tmp)/"frame.jpg"
        for position, frames in plan:
            lines = []
            for source, seconds, stamp in frames:
                progress(f"Đọc khung {done+1}/{total} · {stamp:.2f}s")
                text = observation(source, seconds, path, runtime, cache)
                lines.append(f"At {stamp:.2f}s: {text}")
                done += 1
                if on_frame:
                    on_frame(done, total)
            rows.append((position, "\n".join(lines)))

    if not rows:
        raise ValueError("Review đọc cảnh cần có video.")
    return rows
