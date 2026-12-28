"""Offline Fast Edit release check. Pass an MP4 and its matching project directory."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
import wave

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "editor"))
from fast_review_check import check_review
from review_guard import validate_part
from subtitle_tracks import parse_srt


def inspect_video(path):
    output = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries",
        "stream=codec_name,codec_type,width,height,duration,nb_frames,r_frame_rate",
        "-of", "json", str(path)])
    streams = json.loads(output)["streams"]
    if not {"video", "audio"}.issubset(s["codec_type"] for s in streams):
        raise ValueError("Cần cả hình và tiếng.")
    decoded = subprocess.run([
        "ffmpeg", "-nostdin", "-xerror", "-nostats", "-threads", "2",
        "-i", str(path), "-map", "0:v:0", "-map", "0:a:0",
        "-af", "ebur128=peak=true:framelog=verbose", "-f", "null", "-"],
        check=True, stderr=subprocess.PIPE)
    summary = decoded.stderr.decode("utf8", "replace").split("Summary:")[-1]
    def measurement(field):
        match = re.search(r"\b" + field + r":\s*(-?\d+(?:\.\d+)?)", summary)
        if not match:
            raise ValueError("Không đo được âm lượng " + field)
        return float(match[1])
    return dict(path=str(path), streams=streams, LUFS=measurement("I"), true_peak=measurement("Peak"))


def inspect_project(folder):
    rows = parse_srt(folder / "Fast Edit.srt")
    validate_part(" ".join(text for _, _, text in rows))
    result = dict(cues=len(rows), last_ms=rows[-1][1])
    if not (folder / "Loi-dan.txt").exists():
        return result
    check_review(folder)
    check_review(folder, final=True)
    script = json.loads((folder / ".review-script.json").read_text("utf8"))
    measured=folder/".review-timing.json"
    if measured.is_file():
        planned=script.get("windows") or []
        actual=json.loads(measured.read_text("utf8"))
        if len(actual)!=len(planned) or any(a<0 or b<=a or b>script["span"]+1 for a,b,*_ in actual):
            raise ValueError("Các phần giọng Review không khớp kế hoạch.")
        if any(b>c for (_,b,*_),(c,*_) in zip(actual,actual[1:])):
            raise ValueError("Các đoạn giọng Review bị chồng thời gian.")
        result["planned_ms"]=sum(b-a for a,b,*_ in planned)
        result["spoken_ms"]=sum(b-a for a,b,*_ in actual)
        result["unvoiced_tail_ms"]=script["span"]-actual[-1][1] if actual else script["span"]
        result["coverage_ratio"]=round(result["spoken_ms"]/max(1,result["planned_ms"]),4)
        result["missing_ms"]=max(0,result["planned_ms"]-result["spoken_ms"])
        result["gaps_ms"]=[c-b for (_,b,*_),(c,*_) in zip(actual,actual[1:])]
        if result["coverage_ratio"]<.6:
            result["warning"]="Thời lượng giọng dưới 60% các khoảng có lời. Kiểm tra mật độ, tốc độ và nội dung nguồn."
        script["windows"]=actual
    result["words"] = len(script["words"].split())
    result["windows"] = []
    with wave.open(str(folder / "Review-phim.wav"),"rb") as wav:
        if wav.getsampwidth()!=2:
            raise ValueError("Cần WAV PCM 16-bit.")
        rate = wav.getframerate()
        if measured.is_file() and actual and abs(wav.getnframes()*1000/rate-actual[-1][1])>2:
            raise ValueError("Độ dài WAV không khớp phần lời dẫn cuối.")
        for left, right, _, _ in script.get("windows") or []:
            wav.setpos(min(wav.getnframes(),round(rate*left/1000)))
            pcm = np.frombuffer(wav.readframes(round(rate*(right-left)/1000)),dtype="<i2")
            if not len(pcm) or not np.any(pcm):
                raise ValueError(f"Không có âm lồng ở mốc {left} ms.")
            covered = sum(max(0, min(b,right+script["start"])-max(a,left+script["start"])) for a,b,_ in rows)
            result["windows"].append(dict(start_ms=left, caption_ms=covered))
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video",type=Path)
    parser.add_argument("folder",type=Path,nargs="?")
    args=parser.parse_args()
    data=inspect_project(args.folder) if args.folder else {}
    print(json.dumps({**data,**inspect_video(args.video)},ensure_ascii=False,indent=2))
