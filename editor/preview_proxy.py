"""Discardable video previews. The source path in the timeline never changes."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
from uuid import uuid4
from timeline_project import ffmpeg_tool


def signature(clip):
    path = Path(clip.path).resolve()
    st = path.stat()
    identity = [1,str(path),st.st_mtime_ns,st.st_size,clip.trim,clip.source_length]
    return sha256(json.dumps(identity).encode()).hexdigest()[:32]


def cached(clip):
    return Path(os.environ["LOCALAPPDATA"])/"SD Studio"/"Preview"/(signature(clip)+".mp4")


def prune(folder,keep,limit=2*1024**3):
    files = []
    for item in folder.glob("*.mp4"):
        if len(item.stem)!=32 or any(ch not in "0123456789abcdef" for ch in item.stem):
            continue
        if not item.is_symlink() and item.is_file():
            st=item.stat()
            files.append((st.st_mtime_ns,st.st_size,item))
    total=sum(size for _,size,_ in files)
    for _,size,item in sorted(files):
        if total<=limit:
            break
        if item!=keep:
            try:
                item.unlink()
                total-=size
            except OSError:
                pass


def build(clip,stop):
    target=cached(clip)
    if target.is_file():
        return target
    target.parent.mkdir(exist_ok=True,parents=True)
    tmp=target.with_name(uuid4().hex+".partial.mp4")
    exe=ffmpeg_tool("ffmpeg")
    cmd=[exe,"-v","error","-nostdin","-xerror","-threads","2","-filter_threads","2",
         "-ss",str(clip.trim/1000),"-i",clip.path,"-t",str(clip.source_length/1000),
         "-map","0:V:0","-map","0:a:0?","-vf",
         "setpts=PTS-STARTPTS,fps=30,scale=w='min(iw,1280)':h='min(ih,1280)':force_original_aspect_ratio=decrease:force_divisible_by=2,setsar=1",
         "-threads:v","2","-c:v","libx264","-preset","veryfast","-crf","21","-pix_fmt","yuv420p",
         "-c:a","aac","-b:a","128k","-movflags","+faststart",str(tmp)]
    flags=subprocess.CREATE_NO_WINDOW
    try:
        with subprocess.Popen(cmd,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=flags) as proc:
            while proc.poll() is None:
                if stop.wait(.2):
                    proc.kill()
                    return None
            if proc.returncode:
                raise RuntimeError("Không tạo được bản xem trước.")
        frame=subprocess.run([exe,"-v","error","-i",str(tmp),"-frames:v","1","-vf","scale=2:2",
                              "-pix_fmt","rgb24","-f","rawvideo","pipe:1"],capture_output=True,timeout=10,creationflags=flags)
        if len(frame.stdout)!=12 or cached(clip)!=target:
            raise RuntimeError("Bản xem trước không hợp lệ hoặc nguồn đã thay đổi.")
        tmp.replace(target)
        prune(target.parent,target)
        return target
    finally:
        tmp.unlink(missing_ok=True)
