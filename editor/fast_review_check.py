"""Fast Edit validation before reusing a generated project or publishing it."""
from types import SimpleNamespace
import json
from review_guard import validate_script,validate_part
from subtitle_tracks import parse_srt

def check_review(folder,final=False):
    saved=json.loads((folder/".review-script.json").read_text("utf8"))
    script=SimpleNamespace(**saved)
    from studio_preferences import preference
    validate_script(script,preference("review-online-language") or "vi-VN",preference("review-style"))
    text=(folder/"Loi-dan.txt").read_text("utf-8-sig").strip()
    if text!=script.words.strip():raise ValueError("Lời dẫn không khớp kịch bản.")
    rows=parse_srt(folder/("Fast Edit.srt" if final else "Review-phim.srt"))
    timing=folder/".review-timing.json"
    if timing.is_file():
        measured=json.loads(timing.read_text("utf8"))
        if len(measured)!=len(script.windows or []):raise ValueError("Thiếu mốc giọng Review.")
        script.windows=measured
    spoken=validate_part(text)
    if validate_part(" ".join(t for _,_,t in rows))!=spoken:
        raise ValueError("Phụ đề không khớp lời dẫn.")
    for i,(left,right,start,stop) in enumerate(script.windows or []):
        overlap=sum(max(0,min(b,right+script.start)-max(a,left+script.start)) for a,b,_ in rows)
        if overlap<min(5000 if stop-start>=5 else 250,(right-left)*.05):
            raise ValueError(f"Thiếu lời dẫn ở khoảng {i+1}.")
    return len(rows)
