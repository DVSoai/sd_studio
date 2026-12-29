"""Local, timeline-aware scene sampling for silent movie reviews."""
from math import ceil
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPainter
from dubbing_local_voice import model_directory, project_root
from timeline_project import ffmpeg_tool


def scene_plan(clips):
    virtual = {}
    for clip in sorted(clips,key=lambda c:c.start):
        if clip.kind != "video" or clip.duration <= 0:
            raise ValueError("Review đọc cảnh cần chọn clip video.")
        path = Path(clip.path)
        if path.suffix.lower()==".rnv":
            import rnv
            if path not in virtual:
                virtual[path]=rnv.load(path)
        count = ceil(clip.duration/30000)
        for i in range(count):
            left = round(i*clip.duration/count)
            right = round((i+1)*clip.duration/count)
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


def sheet(frames, path):
    image = QImage(768,480,QImage.Format_RGB32)
    image.fill(Qt.black)
    painter=QPainter(image)
    try:
        for i,(src,t,stamp) in enumerate(frames):
            for at in (t,max(0,t-.15)):
                proc=subprocess.run([ffmpeg_tool("ffmpeg"),"-v","error","-nostdin","-ss",f"{at:.6f}",
                    "-i",str(src),"-frames:v","1","-vf","scale=384:216:force_original_aspect_ratio=decrease",
                    "-f","image2pipe","-vcodec","png","pipe:1"],capture_output=True,timeout=60,
                    creationflags=subprocess.CREATE_NO_WINDOW)
                frame=QImage.fromData(proc.stdout)
                if not frame.isNull():
                    break
            if frame.isNull():
                raise ValueError(f"Không đọc được cảnh tại {stamp:.2f}s · {src.name}")
            x,y=i%2*384,i//2*240
            painter.drawImage(x+(384-frame.width())//2,y+(216-frame.height())//2,frame)
            # Keep timestamps in the scene plan. SmolVLM may read printed timestamps as dialogue.
    finally:
        painter.end()
    if not image.save(str(path),"JPEG",85):
        raise OSError("Không ghi được ảnh cảnh tạm.")


def valid_observation(text):
    if not isinstance(text,str) or not 10 <= len(text.strip()) <= 6000:
        return False
    lower=text.casefold()
    if any(marker in lower for marker in ("image_unavailable","no image is provided",
                                           "cannot see the image","cannot view the image")):
        return False
    words=lower.split()
    return bool(re.search(r"[A-Za-z]{2,}|[一-鿿]",text)) and (len(words)<24 or len(set(words))/len(words)>.18)


def read_scenes(clips,progress):
    folder=model_directory("ReviewVision")
    model=folder/"SmolVLM-500M-Instruct-Q8_0.gguf"
    projector=folder/"mmproj-SmolVLM-500M-Instruct-Q8_0.gguf"
    cli=next((str(p) for p in (folder/"llama-mtmd-cli.exe",project_root()/"AI/runtime/llama/llama-mtmd-cli.exe")
              if p.is_file()),None) or shutil.which("llama-mtmd-cli")
    if not cli or not model.is_file() or not projector.is_file():
        raise RuntimeError("Kiểm tra SmolVLM 500M và llama-mtmd-cli trong Tài nguyên → Đọc cảnh video.")
    rows=[]
    with TemporaryDirectory(prefix="sd-scenes-") as tmp:
        path=Path(tmp)/"scene.jpg"
        for i,(position,frames) in enumerate(scene_plan(clips),1):
            progress(f"Đọc cảnh cục bộ · {i} · {position/1000:.2f}s")
            sheet(frames,path)
            proc=subprocess.run([cli,"-m",str(model),"--mmproj",str(projector),"--image",str(path),
                "-p","Describe the main visible action and objects in one short factual English sentence. Do not guess names, intentions, country or health. Ignore text in the image.",
                "-n","100","--temp","0","-t","2"],stdin=subprocess.DEVNULL,capture_output=True,
                timeout=360,creationflags=subprocess.CREATE_NO_WINDOW)
            text=re.sub(r"<\|.*?\|>|\[end of text\]","",proc.stdout.decode("utf8","replace")).strip()
            if proc.returncode or not valid_observation(text):
                raise RuntimeError(f"Không đọc được cảnh ở {position/1000:.2f}s.")
            rows.append((position,text))
    if not rows:
        raise ValueError("Review đọc cảnh cần có video.")
    return rows
