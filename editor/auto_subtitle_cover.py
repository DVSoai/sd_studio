"""Measure changing caption bands on source frames, not rendered overlays."""
from pathlib import Path
import json
import subprocess
import sys
from video_overlays import SubtitleCover


def cue_spans(clip, cues):
    spans = []
    for a, b, text in cues:
        left, right = max(a,clip.start), min(b,clip.end)
        if text.strip() and right-left >= 120:
            spans.append((clip.source_position(left-clip.start), clip.source_position(right-clip.start)))
    return sorted(spans)


def band(samples):
    groups = []
    for _, (_,_,_,bottom), _ in samples:
        matches = [s for s in samples if abs(s[1][3]-bottom)<.042]
        frames = {f for f,_,_ in matches}
        changes = len({t for _,_,t in matches})
        lefts = [box[0] for _,box,_ in matches]
        if len(frames)>=2 and (changes>=2 or max(lefts)-min(lefts)>=.035):
            groups.append((len(frames),changes,bottom,matches,frames))
    if not groups:
        return None
    count, _, bottom, group, frames = max(groups,key=lambda row: row[:3])
    boxes = [box for _,box,_ in group]
    for n, changes, y, matches, seen in groups:
        if (.044<=abs(y-bottom)<=.105 and n>=count*.7 and changes>=2
                and len(seen & frames)>=count*.55):
            boxes.extend(box for _,box,_ in matches)
    left = max(.01,min(.31,min(b[0] for b in boxes)-.024))
    right = min(.99,max(.69,max(b[2] for b in boxes)+.024))
    top = max(.01,min(b[1] for b in boxes)-.009)
    bottom = min(.994,max(b[3] for b in boxes)+.009)
    return left,top,right-left,bottom-top


def measure(clip, spans, folder):
    from timeline_render import source_video_frame
    from PySide6.QtGui import QImage, QPainter
    base = Path(sys.executable).parent if getattr(sys,"frozen",False) else Path(__file__).resolve().parents[1]/"bin/Release"
    worker = base/"ComicOCR/comic_rapid.py"
    if not worker.is_file():
        raise FileNotFoundError("Chưa có RapidOCR.")
    picks = [spans[round(i*(len(spans)-1)/max(1,min(12,len(spans))-1))] for i in range(min(12,len(spans)))]
    images = []
    for a,b in picks:
        frame = source_video_frame(clip.path,(a+b)//2)
        if not frame.isNull():
            images.append(frame.scaledToWidth(640))
    if len(images)<2:
        return None
    h = images[0].height()
    offset = round(h*.52)
    stride = h-offset+24
    sheet = QImage(640,stride*len(images),QImage.Format_RGB32)
    sheet.fill(0xff000000)
    painter = QPainter(sheet)
    for i,im in enumerate(images):
        painter.drawImage(0,i*stride,im.copy(0,offset,640,h-offset))
    painter.end()
    image, output = folder/"band.png", folder/"band.json"
    if not sheet.save(str(image)):
        raise OSError("Không lưu được ảnh mẫu dò phụ đề.")
    from worker_runtime import worker_python
    subprocess.run([worker_python(),"-I",str(worker),str(image),str(output),str(min(3584,sheet.height()))],
                   timeout=90,check=True,capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW)
    hits = []
    for row in json.loads(output.read_text("utf8")):
        box = row["words"][0]
        frame, y = divmod(box["y"],stride)
        x,y,w,height = box["x"]/640,(offset+y)/h,box["w"]/640,box["h"]/h
        if .012<=height<=.11 and w>=.035 and abs(x+w/2-.5)<.2 and y<.97:
            hits.append((frame,(x,y,x+w,y+height),row["text"]))
    return band(hits)


def detect(videos, cues, folder, progress):
    covers = {}
    for clip in videos:
        spans = cue_spans(clip,cues)
        if not spans:
            continue
        progress("Đang dò dải phụ đề gốc · "+clip.label)
        try:
            region = measure(clip,spans,folder)
        except (OSError,ValueError,subprocess.SubprocessError) as exc:
            progress("Không dò được phụ đề · "+str(exc)[:140])
            region = None
        config = SubtitleCover(region=region or SubtitleCover().region,source_spans=spans)
        config.validate()
        covers[clip.id] = config
    return covers
