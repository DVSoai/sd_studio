"""Transcribe selected source ranges in the clone's bundled Whisper runtime."""
import json
import os
from pathlib import Path
import subprocess
import sys


def model_directory(ai):
    def ready(directory):
        try:
            for filename in ("model.bin", "tokenizer.json", "config.json", "vocabulary.txt"):
                with (directory / filename).open("rb") as file:
                    if not file.read(1):
                        return False
        except OSError:
            return False
        return True

    variant = os.environ.get("RINACHI_WHISPER_VARIANT", "base")
    if variant not in ("base", "small", "medium"):
        raise ValueError("Model Whisper không được hỗ trợ.")
    override = os.environ.get("RINACHI_WHISPER_DIR")
    if override:
        directory = Path(override)
        if ready(directory):
            return directory
        raise FileNotFoundError(f"Thiếu model Whisper {variant} trong thư mục đã chọn.")
    local = Path(os.environ.get("RINACHI_WHISPER_MODELS") or ai / "models") / f"whisper-{variant}"
    if not ready(local):
        raise FileNotFoundError(f"Thiếu model Whisper {variant} trong thư mục Tài nguyên.")
    return local


def transcribe(ai, job):
    sys.path.insert(0, str(ai / "lib"))
    import ctranslate2
    import numpy as np
    # Only the NumPy feature extractor is needed. Avoid importing optional AV/ONNX backends.
    extractor_file = ai / "lib" / "faster_whisper" / "feature_extractor.py"
    if extractor_file.is_file():
        import runpy
        FeatureExtractor = runpy.run_path(str(extractor_file))["FeatureExtractor"]
    else:
        from faster_whisper.feature_extractor import FeatureExtractor
    from tokenizers import Tokenizer

    timestamps = job.get("timestamps", False)
    directory = model_directory(ai)
    model = ctranslate2.models.Whisper(str(directory), device="cpu", compute_type="int8")
    tokenizer = Tokenizer.from_file(str(directory / "tokenizer.json"))
    if not hasattr(tokenizer, "token_to_id"):
        tokenizer = tokenizer.compile()  # tokenizers 1.x
    extractor = FeatureExtractor()
    rows = []
    for clip in job["clips"]:
        length = round(clip["duration"] * clip["speed"])
        for offset in range(0, length, 25000):
            command = [job["ffmpeg"], "-v", "error", "-nostdin", "-ss", str((clip["trim"] + offset) / 1000),
                       "-i", clip["path"], "-t", str(min(25000, length - offset) / 1000),
                       "-map", "0:a:0", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"]
            raw = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True, check=True,
                                 creationflags=subprocess.CREATE_NO_WINDOW, timeout=60).stdout
            samples = np.frombuffer(raw, dtype="<f4")
            if samples.size < 4000 or np.sqrt(np.mean(samples * samples)) < .001:
                continue
            padded = np.pad(samples[:480000], (0, max(0, 480000 - samples.size)))
            mel = np.ascontiguousarray(extractor(padded)[None, :, :3000], dtype=np.float32)
            features = model.encode(ctranslate2.StorageView.from_array(mel))
            language = job["language"]
            if language:
                language_token = f"<|{language}|>"
            else:
                language_token, probability = model.detect_language(features)[0][0]
                if job.get("report"):
                    print("language", language_token[2:-2], float(probability), flush=True)
            tokens = ["<|startoftranscript|>", language_token, "<|transcribe|>"]
            if not timestamps:
                tokens.append("<|notimestamps|>")
            prompt = [tokenizer.token_to_id(token) for token in tokens]
            result = model.generate(features, [prompt], beam_size=5, return_no_speech_prob=True)[0]
            if result.no_speech_prob >= .75:
                continue
            ids = result.sequences_ids[0]
            start = clip["start"] + round(offset / clip["speed"])
            if timestamps:
                for begin, end, text in timed_rows(tokenizer, ids, 0, round(samples.size / 16)):
                    first = start + round(begin / clip["speed"])
                    last = min(clip["start"] + clip["duration"], start + round(end / clip["speed"]))
                    if last > first:
                        rows.append((first, last, text))
                        if job.get("report"):
                            print(f"[{stamp(first)} – {stamp(last)}] {text}".replace(",", ".", 2), flush=True)
            else:
                words = tokenizer.decode(ids, skip_special_tokens=True).strip()
                if words:
                    rows.append((start, words))
    return rows


def timed_rows(tokenizer, ids, offset, duration):
    rows, words, begin = [], [], 0
    # Systran tokenizers can omit timestamps that are present in vocabulary.txt.
    # Whisper reserves 1501 consecutive 20 ms ticks after <|notimestamps|>.
    first = tokenizer.token_to_id("<|notimestamps|>") + 1
    for token in ids:
        if first <= token <= first + 1500:
            end = min(duration, (token - first) * 20)
        else:
            words.append(token)
            continue
        text = tokenizer.decode(words, skip_special_tokens=True).strip()
        if text and end > begin:
            rows.append((offset + begin, offset + end, text))
        begin = max(begin, end)
        words.clear()
    text = tokenizer.decode(words, skip_special_tokens=True).strip()
    if text and duration > begin:
        rows.append((offset + begin, offset + duration, text))
    return rows


def stamp(ms):
    hours, ms = divmod(ms, 3600000)
    minutes, ms = divmod(ms, 60000)
    seconds, ms = divmod(ms, 1000)
    return f"{hours:02}:{minutes:02}:{seconds:02},{ms:03}"


def cuda_room(free,total,size):
    return free>max(1024,size*3/1048576)+max(512,total*.1)


def export_stt(ai, source, output, language, precise=False):
    # Isolate CUDA DLL failures from the CPU fallback and existing checkpoints.
    if os.getenv("SD_STT_DEVICE","auto")!="cpu":
        try:
            result=subprocess.run(["nvidia-smi","--query-gpu=memory.free,memory.total","--format=csv,noheader,nounits"],
                                  capture_output=True,text=True,timeout=3,creationflags=subprocess.CREATE_NO_WINDOW)
            free,total=map(int,result.stdout.splitlines()[0].split(","))
            allowed=cuda_room(free,total,(model_directory(ai)/"model.bin").stat().st_size)
        except (IndexError,ValueError,OSError,subprocess.TimeoutExpired):
            allowed=False
        if allowed:
            import tempfile,shutil
            with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
                trial=Path(tmp)/output.name
                if output.exists():shutil.copyfile(output,trial)
                status=subprocess.run([sys.executable,"-I","-B","-X","utf8",__file__,
                                       "--cuda-captions" if precise else "--cuda-stt",ai,source,trial,language],
                                      creationflags=subprocess.CREATE_NO_WINDOW)
                if status.returncode==0 and trial.is_file():
                    vad=trial.with_name("speech-vad.json")
                    if vad.exists():vad.replace(output.with_name(vad.name))
                    trial.replace(output)
                    return
                print("CUDA không khả dụng, thử lại bằng CPU.",flush=True)
    _recognize(ai,source,output,language,precise,"cpu")


def _recognize(ai,source,output,language,precise,device):
    """STT uses Faster-Whisper's native segments and adaptive seek across windows."""
    import tempfile
    import re, types
    sys.path.insert(0, str(ai / "lib"))
    import numpy as np
    # The lightweight installation only decodes with FFmpeg. PyAV is never
    # called when transcribe receives an array instead of a file name.
    try:
        import av
    except ModuleNotFoundError as exc:
        if exc.name != "av":
            raise
        sys.modules["av"] = types.ModuleType("av")
    from faster_whisper import WhisperModel

    with tempfile.TemporaryDirectory(dir=output.parent) as scratch:
        raw = Path(scratch) / "audio.f32"
        fast = os.environ.get("SD_FAST_STT_RESUME")=="1" and not precise
        filters = ["-af","aresample=16000:async=1:first_pts=0"]
        if os.getenv("SD_FAST_STT_RESUME"):print("Extracting audio with FFmpeg...",flush=True)
        subprocess.run(["ffmpeg.exe", "-nostdin", "-v", "error", "-i", str(source), *filters,
                        "-map", "0:a:0", "-vn", "-ac", "1", "-ar", "16000",
                        "-f", "f32le", str(raw)], check=True, creationflags=subprocess.CREATE_NO_WINDOW)
        if raw.stat().st_size < 4:
            raise ValueError("Không tìm thấy âm thanh trong tệp.")
        resume=fast
        threads = max(1, (os.cpu_count() or 2) - 1)
        limit = os.getenv("SD_FAST_STT_THREADS", "")
        if limit.isdecimal():
            threads = max(1, min(threads, int(limit)))
        compute="int8"
        if device=="cuda":
            import ctranslate2
            kinds=ctranslate2.get_supported_compute_types("cuda")
            compute=next((v for v in ("float16","int8_float16","int8","float32") if v in kinds),None)
            if not compute:raise RuntimeError("CUDA không hỗ trợ Whisper.")
        print(f"Whisper {device.upper()} · {compute} · {threads} CPU",flush=True)
        if os.getenv("SD_FAST_STT_RESUME"):print("Recognizing speech...",flush=True)
        model = WhisperModel(str(model_directory(ai)), device=device, compute_type=compute,
                             cpu_threads=threads,
                             local_files_only=True)
        if not hasattr(model.hf_tokenizer, "token_to_id"):
            model.hf_tokenizer = model.hf_tokenizer.compile()
        audio = np.memmap(raw, dtype="<f4", mode="r")
        try:
            offset_ms=0
            count=0
            if resume and output.is_file():
                raw_rows=output.read_bytes().decode("utf8","ignore").replace("\r\n","\n").split("\n\n")[:-1]
                valid=[]
                for block in raw_rows:
                    match=re.match(r"^([0-9]+)\n[0-9:,]+ --> (\d+):(\d+):(\d+),(\d{3})\n.+",block)
                    if not match or int(match[1])!=len(valid)+1:break
                    h,m,sec,ms=map(int,match.groups()[1:])
                    offset_ms=((h*60+m)*60+sec)*1000+ms
                    valid.append(block)
                count=len(valid)
                output.write_text("".join(b+"\n\n" for b in valid),encoding="utf8")
                if offset_ms*16>=len(audio):return
            if not language:
                language=model.detect_language(audio=audio,language_detection_segments=5,
                                               language_detection_threshold=0.8)[0]
            if precise or fast:
                sys.path.insert(0,str(Path(__file__).resolve().parent))
                sys.path.append(str(ai / "voice-runtime" / "Lib" / "site-packages"))
                from subtitle_timing import captions
                if fast and os.getenv("SD_SKIP_LYRICS")=="1" and language=="zh":
                    try:
                        from faster_whisper.vad import get_vad_model
                        vad=get_vad_model()
                        scores=[]
                        for pos in range(0,len(audio),512*2048):
                            chunk=np.array(audio[pos:pos+512*2048],copy=True)
                            scores.extend(np.asarray(vad(np.pad(chunk,(0,-len(chunk)%512)))).reshape(-1).tolist())
                        output.with_name("speech-vad.json").write_text(json.dumps([round(s,4) for s in scores]),"utf8")
                    except (ImportError,RuntimeError,OSError,ValueError):
                        print("VAD unavailable, retaining unconfirmed dialogue",flush=True)
                segments, info = captions(model, audio[offset_ms*16:], language, recheck_missing=precise,
                                          skip_lyrics=fast and os.getenv('SD_SKIP_LYRICS')=='1')
            else:
                segments, info = model.transcribe(audio, language=language or None, beam_size=5, vad_filter=False)
            songs=None
            if not (precise or fast) and os.getenv("SD_STT_SKIP_LYRICS")=="1":
                sys.path.insert(0,str(Path(__file__).resolve().parent))
                from subtitle_timing import SongFilter,mask_lyrics
                songs=SongFilter(audio)
            print("language", info.language, info.language_probability, flush=True)
            with output.open("a" if resume else "x", encoding="utf-8") as stream:
                for segment in segments:
                    line = segment.text.strip()
                    if songs:
                        line=mask_lyrics(line).strip()
                        if not line or songs.singing(segment.start,segment.end):continue
                    if resume and (line.casefold()=="zither harp" or re.fullmatch(r"(?:字幕\s*by|subtitles?\s+by|phụ đề\s+bởi)\s*[\w.·-]+[.!。]?", line, re.I)):
                        continue
                    start, end = offset_ms+round(segment.start * 1000), offset_ms+round(segment.end * 1000)
                    if not line or end <= start:
                        continue
                    count += 1
                    a, b = stamp(start), stamp(end)
                    suffix = " X-Continue:1" if fast and segment.continues else ""
                    stream.write(f"{count}\n{a} --> {b}{suffix}\n{line}\n\n")
                    if resume:stream.flush()
                    print(f"[{a} – {b}] {line}".replace(",", ".", 2), flush=True)
        finally:
            del audio


def export_speech(ai, source, output, language):
    ffmpeg = "ffmpeg.exe"
    info = subprocess.run(["ffprobe.exe", "-v", "error", "-show_entries", "format=duration", "-of",
                           "default=noprint_wrappers=1:nokey=1", str(source)], stdin=subprocess.DEVNULL,
                          capture_output=True, check=True, creationflags=subprocess.CREATE_NO_WINDOW, timeout=30)
    duration = round(float(info.stdout.strip()) * 1000)
    job = {"ffmpeg": ffmpeg, "language": language, "timestamps": True, "report": os.getenv("SD_STT_PROGRESS") == "1",
           "clips": [{"path": str(source), "trim": 0, "start": 0, "duration": duration, "speed": 1}]}
    rows = transcribe(ai, job)
    text = "\n\n".join(f"{i}\n{stamp(begin)} --> {stamp(end)}\n{line}" for i, (begin, end, line) in enumerate(rows, 1))
    with output.open("x", encoding="utf-8") as file:
        file.write(text + "\n" if text else "")


if __name__ == "__main__":
    try:
        if sys.argv[1] in ("--cuda-stt","--cuda-captions"):
            _recognize(*map(Path, sys.argv[2:5]),sys.argv[5],sys.argv[1]=="--cuda-captions","cuda")
        elif sys.argv[1] in ("--stt","--captions"):
            export_stt(*map(Path, sys.argv[2:5]), sys.argv[5], sys.argv[1]=="--captions")
        elif sys.argv[1] == "--srt":
            ai, source, output = map(Path, sys.argv[2:5])
            export_speech(ai, source, output, sys.argv[5])
        else:
            ai, input_file, output_file = map(Path, sys.argv[1:])
            rows = transcribe(ai, json.loads(input_file.read_text(encoding="utf-8")))
            output_file.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        print(str(error), file=sys.stderr)
        raise SystemExit(1)
