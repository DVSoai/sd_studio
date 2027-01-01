"""Build a narrated Edit Video project for the Review phim AI workflow node."""
from dataclasses import asdict
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace

from studio_preferences import preference
from subtitle_tracks import parse_srt, timestamp
from timeline_project import TimelineProject
from timeline_review import ReviewOptions, ReviewScript, finish_review, prepare_review, review_defaults, review_profile_notes, review_timing
from dubbing_local_voice import ENGINES


def create(request):
    stage = Path(request["stage"])
    destination = Path(request["destination"])
    video = Path(request["video"])
    run = request["options"]
    online = run["Writer"] == "gemini"
    key = os.environ.get("GEMINI_API_KEY", "").strip() if online else ""
    model = os.environ.get("RINACHI_REVIEW_GEMINI_MODEL") or preference("review-model")
    if online and (not key or not model):
        raise ValueError("Review phim AI cần khóa GEMINI_API_KEY và tên model Gemini trong Thiết lập chung.")
    engine = run["Engine"]
    direct = engine == "capcut-direct"
    if direct:
        engine = "capcut"
    if engine not in ("windows", "edge", "google", "capcut", "capcut-web", *ENGINES):
        raise ValueError("Để chạy Auto hãy chọn giọng Windows, Edge, Google hoặc CapCut TTS.")
    voice = run["Voice"].split("\t", 1)[0].strip()
    capcut_url = preference("review-capcut-url") if engine == "capcut" and not direct else ""
    if engine == "capcut" and (not voice or (not direct and not capcut_url)):
        raise ValueError("Hãy lưu URL dịch vụ và chọn mã giọng CapCut TTS trước khi chạy Auto.")
    if engine in ("google", "edge") and not voice:
        raise ValueError("Hãy chọn mã giọng của nguồn TTS đã chọn.")
    mode, provider = review_defaults() if run["Writer"] == "shared-review" else ("", "")
    context = run["Context"] or (review_profile_notes(run["Style"]) if mode else "")
    timing = review_timing()
    timing["voice_speed"] = run["Speed"]
    if run.get("Density"):timing["review_density"]=max(25,min(100,int(run["Density"])))
    options = ReviewOptions("subtitle", "", run["Character"],
                            "\n".join(filter(None, (context, run["Plot"]))), voice, run["Language"],
                            engine, False, stage, model=model, api_key=key, capcut_url=capcut_url,
                            review_mode="summary" if run.get("ReviewMode") in ("summary","Review tóm tắt") else "detailed",
                            ocr_names=tuple(request.get("ocr_names",[])), terms=request.get("terms",""), pace=run["Pace"], style=run["Style"], genre=run["Genre"],
                            tone=run["Tone"], writer_mode=mode, writer_provider=provider, configured_pacing=bool(mode),
                            reference_audio=run.get("AutoReference",preference("review-reference") if preference("review-reference-enabled")=="1" else ""),
                            **timing)
    project = TimelineProject("Review phim AI · " + video.stem)
    video_track = project.add_track()
    video_track.name = "Video nguồn"
    clip = project.import_clip(video, video_track, 0, include_audio_tail=bool(request.get("steps")))
    checkpoint = stage / ".review-script.json"
    imported = request.get("imported")
    steps=request.get("steps")
    from review_guard import validate_script, VisualNarrationError
    script=None
    resume=None
    language=options.voice_language if provider!="extract" else ""
    if (steps or imported) and checkpoint.is_file():
        try:
            from review_guard import strip_assistant_labels
            script=ReviewScript(**json.loads(checkpoint.read_text("utf8")))
            cleaned=strip_assistant_labels(script.words)
            if cleaned!=script.words:
                if imported:raise ValueError("Giọng nhập có kịch bản lẫn nhãn trợ lý.")
                script.words=cleaned
            validate_script(script,language,options.style)
            if steps and not imported:
                temp=checkpoint.with_suffix(".tmp")
                temp.write_text(json.dumps(asdict(script),ensure_ascii=False),"utf8")
                temp.replace(checkpoint)
        except (ValueError,TypeError,IndexError,AttributeError) as issue:
            if imported:raise ValueError("Kịch bản Review đã lưu không hợp lệ. Hãy tạo lại trước khi nhập giọng.")
            from review_guard import is_review_refusal
            if steps and script and isinstance(script.words,str) and (isinstance(issue,VisualNarrationError) or is_review_refusal(script.words)):
                resume=script
            else:
                checkpoint.unlink(missing_ok=True)
            script=None
    if imported:
        if engine != "capcut-web":
            raise ValueError("Chỉ nhập tệp audio ở chế độ CapCut Web.")
        if script is None:raise ValueError("Thiếu kịch bản Review. Hãy tạo lời dẫn trước khi nhập giọng.")
    elif script is None:
        captions = [SimpleNamespace(start=start, duration=end-start, text=words)
                    for start, end, words in parse_srt(Path(request["captions"])) if start < clip.duration]
        if not captions:
            raise ValueError("Không có lời thoại SRT trong thời lượng video.")
        script = prepare_review(captions, options, clip.duration, lambda _: None,request.get("part_done"),resume=resume)
        validate_script(script,language,options.style)
        if steps:
            temp=checkpoint.with_suffix(".tmp")
            temp.write_text(json.dumps(asdict(script),ensure_ascii=False),"utf8")
            temp.replace(checkpoint)
            steps.save("script")
        if engine == "capcut-web":
            checkpoint.write_text(json.dumps(asdict(script), ensure_ascii=False), encoding="utf-8")
            return script.words
    plan=asdict(script)
    if callable(request.get("on_voice")):request["on_voice"]()
    start, generated = finish_review(script, options, lambda _: None, Path(imported) if imported else None,request.get("part_done"))[0]
    if steps and script.words!=plan["words"]:
        plan["words"]=script.words
        temp=checkpoint.with_suffix(".tmp")
        temp.write_text(json.dumps(plan,ensure_ascii=False),"utf8")
        temp.replace(checkpoint)
    package_file=generated.parent/"Kich-ban-Review.txt"
    if package_file.is_file():
        package_file.replace(stage/"review-script.txt")
    elif script.package:
        from review_package import save_package
        save_package(stage/"review-script.txt",script.words,script.package)
    if steps and script.windows:
        # Keep the source plan intact for retries and record the measured voice spans separately.
        (stage/".review-timing.json").write_text(json.dumps(script.windows),"utf8")
    if not steps:checkpoint.unlink(missing_ok=True)
    audio = stage / "Review-phim.wav"
    generated.replace(audio)
    if not any(generated.parent.iterdir()):
        generated.parent.rmdir()
    voice_track = project.add_track()
    voice_track.name = "Lời dẫn review"
    narration = project.import_clip(audio, voice_track, start)
    narration.path = str(destination / audio.name)
    if clip.has_audio:
        clip.base["volume"] = 0.2
    (stage / "Loi-dan.txt").write_text(script.words + "\n", encoding="utf-8-sig")
    # Caption each synthesized take only while its PCM is audible.
    subtitle_track = project.add_track()
    subtitle_track.name = "Phụ đề review"
    cues = []
    segments=zip(script.windows,script.words.split("\n\n")) if script.windows else [((0,narration.duration,0,0),script.words)]
    for (left,right,_,_),passage in segments:
        words=passage.split()
        for pos in range(0,len(words),10):
            first=start+left+round(pos*(right-left)/len(words))
            last=start+left+round(min(pos+10,len(words))*(right-left)/len(words))
            text=" ".join(words[pos:pos+10])
            if last>first:
                cues.append(f"{len(cues)+1}\n{timestamp(first)} --> {timestamp(last)}\n{text}")
                project.add_text(text, "Arial", "#ffffff", last-first, subtitle_track,first)
    (stage / "Review-phim.srt").write_text("\n\n".join(cues) + "\n", encoding="utf-8-sig")
    project.save(stage / "Review-phim.rncclone")


if __name__ == "__main__":
    try:
        words = create(json.loads(sys.stdin.read().lstrip("\ufeff")))
        if words is not None:
            print(words)
    except Exception as error:
        sys.exit(str(error))
