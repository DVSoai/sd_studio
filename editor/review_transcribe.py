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


def transcribe(ai, job, device="cpu", compute="int8"):
    if device == "cuda":
        activate_cuda(ai)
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
    model = ctranslate2.models.Whisper(str(directory), device=device, compute_type=compute,
                                       intra_threads=cpu_threads(), inter_threads=1)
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


HIDDEN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
PROBE_FLAGS = HIDDEN | (getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0) if (os.cpu_count() or 2) >= 8 else 0)
CUDA_TYPES = ("float16", "int8_float16", "float32")
_DLLS = []


def bind_workers():
    # A Qt cancellation must also end the probe, GPU child and FFmpeg.
    if os.name != "nt":
        return
    import ctypes as c
    from ctypes import wintypes as w
    k = c.WinDLL("kernel32", use_last_error=True)
    k.CreateJobObjectW.restype = w.HANDLE
    k.SetInformationJobObject.argtypes = [w.HANDLE,c.c_int,c.c_void_p,w.DWORD]
    k.AssignProcessToJobObject.argtypes = [w.HANDLE,w.HANDLE]
    k.CloseHandle.argtypes = [w.HANDLE]
    handle = k.CreateJobObjectW(None,None)
    if handle:
        info = c.create_string_buffer(144 if c.sizeof(w.HANDLE)==8 else 112)
        c.c_uint32.from_buffer(info,16).value = 0x2000  # KILL_ON_JOB_CLOSE
        if not k.SetInformationJobObject(handle,9,info,len(info)) or not k.AssignProcessToJobObject(handle,-1):
            k.CloseHandle(handle)


def cpu_threads(logical=None):
    logical = max(1, logical or os.cpu_count() or 2)
    spare = 0 if logical <= 4 else min(2, max(1, logical // 10))
    threads = logical - spare
    limit = os.getenv("SD_FAST_STT_THREADS", "")
    return max(1, min(threads, int(limit))) if limit.isdecimal() else threads


def cuda_minimum(total, size):
    return max(1024, size * 3 / 1048576) + max(512, total * .1)


def cuda_room(free, total, size):
    return free > cuda_minimum(total, size)


def cuda_memory():
    try:
        proc = subprocess.run(["nvidia-smi", "--query-gpu=memory.free,memory.total",
                               "--format=csv,noheader,nounits"], stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, timeout=3, creationflags=HIDDEN)
        if not proc.returncode:
            free, total = map(int, proc.stdout.splitlines()[0].split(","))
            if 0 <= free <= total and total:
                return free, total
    except (OSError, IndexError, ValueError, subprocess.TimeoutExpired):
        pass
    # Missing nvidia-smi does not imply that the CUDA driver is missing.
    return None


def cuda_directories(ai):
    lib = ai / "lib"
    result = [lib / "ctranslate2", ai / "runtime/stt-gpu/nvidia/cublas/bin"]
    result.extend(lib.glob("nvidia/*/bin"))
    for key, suffix in (("CUDA_PATH","bin"), ("SD_STT_GPU_PACKAGES","nvidia/cublas/bin")):
        base = os.getenv(key)
        if base and Path(base).is_absolute():
            result.append(Path(base) / suffix)
    return [p.resolve() for p in result if p.is_dir()]


def cuda_environment(ai):
    paths = [str(p) for p in cuda_directories(ai)]
    return dict(os.environ, PATH=os.pathsep.join(paths + [os.getenv("PATH","")]))


def activate_cuda(ai):
    if os.name == "nt":
        for folder in cuda_directories(ai):
            try:
                _DLLS.append(os.add_dll_directory(str(folder)))
            except OSError:
                continue


def whisper_class(ai):
    import types
    sys.path.insert(0, str(ai / "lib"))
    try:
        import av
    except ModuleNotFoundError as exc:
        if exc.name != "av":
            raise
        # Decode via FFmpeg. Only arrays are passed to Faster-Whisper.
        sys.modules["av"] = types.ModuleType("av")
    from faster_whisper import WhisperModel
    return WhisperModel


def probe_cuda(ai, directory):
    activate_cuda(ai)
    WhisperModel = whisper_class(ai)
    import ctranslate2
    import numpy as np
    if not ctranslate2.get_cuda_device_count():
        raise RuntimeError("Không tìm thấy GPU CUDA.")
    kinds = ctranslate2.get_supported_compute_types("cuda")
    compute = next((v for v in CUDA_TYPES if v in kinds), None)
    if not compute:
        raise RuntimeError("GPU không hỗ trợ kiểu tính toán cần thiết.")
    model = WhisperModel(str(directory), device="cuda", compute_type=compute,
                         cpu_threads=1, num_workers=1, local_files_only=True)
    if not hasattr(model.hf_tokenizer, "token_to_id"):
        model.hf_tokenizer = model.hf_tokenizer.compile()
    rows, _ = model.transcribe(np.zeros(16000, dtype=np.float32), language="en",
                               beam_size=5, vad_filter=False)
    list(rows)  # consume the generator to exercise the driver, cuBLAS and decoder
    print(json.dumps({"compute": compute}), flush=True)


def worker_args(mode, *args):
    return [sys.executable, "-I", "-B", "-X", "utf8", __file__, mode, *args]


def check_cuda(ai, directory):
    try:
        result = subprocess.run(worker_args("--probe-cuda", ai, directory), timeout=45,
                                stdin=subprocess.DEVNULL, capture_output=True, text=True,
                                encoding="utf8", errors="replace", creationflags=PROBE_FLAGS,
                                env=cuda_environment(ai))
        if not result.returncode:
            kind = json.loads(result.stdout.splitlines()[-1])["compute"]
            if kind in CUDA_TYPES:
                return kind
        message = result.stderr.lower()
        detail = next((k for k in ("out of memory","cublas","cudnn","no kernel image","driver") if k in message), "")
        print("CUDA không qua kiểm tra Whisper" + (f" ({detail})" if detail else "") + ", dùng CPU.", flush=True)
    except subprocess.TimeoutExpired:
        print("CUDA quá 45 giây kiểm tra, dùng CPU.", flush=True)
    except (OSError, IndexError, KeyError, TypeError, ValueError):
        print("CUDA không xác định được khả năng tăng tốc, dùng CPU.", flush=True)
    return None


def probe_key(ai, weights):
    import hashlib, time
    identity = [str(weights.resolve()), weights.stat().st_mtime_ns, sys.executable,
                os.environ.get("CUDA_VISIBLE_DEVICES"), int(time.monotonic() // 1200)]
    for folder in cuda_directories(ai):
        identity.append(str(folder))
        for name in ("cublas64_12.dll", "cublasLt64_12.dll", "ctranslate2.dll", "cudnn64_9.dll"):
            file = folder / name
            if file.exists():
                identity.append(file.stat().st_mtime_ns)
    return hashlib.sha256(repr(identity).encode()).hexdigest()


def cached_probe(ai, directory):
    # Each transcription has its own process. Share successful tests, never
    # skip checking current VRAM and never cache a transient GPU failure.
    import tempfile
    cache = os.environ.get("LOCALAPPDATA")
    if not cache:
        return check_cuda(ai, directory)
    cache = Path(cache)/"SD Studio"/"cache"/"stt"
    key = probe_key(ai, directory/"model.bin")
    variant = os.getenv("RINACHI_WHISPER_VARIANT","base")
    path = cache / (variant+".json")
    try:
        entry = json.loads(path.read_text(encoding="utf8"))
        if entry["id"] == key and entry["kind"] in CUDA_TYPES:
            return entry["kind"]
    except (OSError, KeyError, ValueError, TypeError):
        pass
    kind = check_cuda(ai, directory)
    if kind:
        try:
            cache.mkdir(exist_ok=True, parents=True)
            with tempfile.TemporaryDirectory(dir=cache) as tmp:
                stage = Path(tmp) / "probe.json"
                stage.write_text(json.dumps(dict(id=key,kind=kind)), encoding="utf8")
                stage.replace(path)
        except OSError:
            pass
    return kind


def acceleration(ai):
    if os.getenv("SD_STT_DEVICE","auto").lower() == "cpu":
        return None
    directory = model_directory(ai)
    weights = directory / "model.bin"
    print("CUDA · Đang kiểm tra tăng tốc nhận dạng…", flush=True)
    memory = cuda_memory()
    if memory:
        free, total = memory
        size = weights.stat().st_size
        if not cuda_room(free, total, size):
            print(f"CUDA · Còn {free}/{total} MiB VRAM, cần trên {cuda_minimum(total,size):.1f} MiB. Dùng CPU.",flush=True)
            return None
    return cached_probe(ai, directory)


def run_cuda(ai, source, output, language, mode):
    kind = acceleration(ai)
    if not kind:
        return False
    import tempfile, shutil
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        trial = Path(tmp) / output.name
        if output.exists() and mode == "--cuda-stt":
            shutil.copyfile(output, trial)
        with tempfile.TemporaryFile() as errors:
            args = worker_args(mode, ai, source, trial, language, kind)
            status = subprocess.run(args, stdin=subprocess.DEVNULL, stderr=errors,
                                    env=cuda_environment(ai), creationflags=HIDDEN)
            if status.returncode == 0 and trial.is_file():
                vad = trial.with_name("speech-vad.json")
                if vad.exists():
                    vad.replace(output.with_name(vad.name))
                trial.replace(output)
                return True
            errors.seek(0)
            detail = errors.read().decode("utf8","replace").strip()[-1600:]
        if status.returncode == 1 and detail and not any(word in detail.lower() for word in
                ("cuda", "cudnn", "cublas", "gpu", "device", "out of memory", "bad_alloc")):
            raise RuntimeError(detail)
        print("CUDA không khả dụng, thử lại bằng CPU.", flush=True)
        return False


def export_stt(ai, source, output, language, precise=False):
    if output.exists() and (precise or os.getenv("SD_FAST_STT_RESUME") != "1"):
        raise FileExistsError(str(output))
    if not run_cuda(ai, source, output, language, "--cuda-captions" if precise else "--cuda-stt"):
        _recognize(ai, source, output, language, precise, "cpu")


def _recognize(ai,source,output,language,precise,device,compute="int8"):
    """STT uses Faster-Whisper's native segments and adaptive seek across windows."""
    import tempfile, re
    if device == "cuda":
        activate_cuda(ai)
    WhisperModel = whisper_class(ai)
    import numpy as np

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
        threads = cpu_threads()
        print(f"Whisper {device.upper()} · {compute} · {threads} CPU",flush=True)
        if os.getenv("SD_FAST_STT_RESUME"):print("Recognizing speech...",flush=True)
        model = WhisperModel(str(model_directory(ai)), device=device, compute_type=compute,
                             cpu_threads=threads, num_workers=1,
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


def export_speech(ai, source, output, language, device="cpu", compute="int8"):
    ffmpeg = "ffmpeg.exe"
    info = subprocess.run(["ffprobe.exe", "-v", "error", "-show_entries", "format=duration", "-of",
                           "default=noprint_wrappers=1:nokey=1", str(source)], stdin=subprocess.DEVNULL,
                          capture_output=True, check=True, creationflags=subprocess.CREATE_NO_WINDOW, timeout=30)
    duration = round(float(info.stdout.strip()) * 1000)
    job = {"ffmpeg": ffmpeg, "language": language, "timestamps": True, "report": os.getenv("SD_STT_PROGRESS") == "1",
           "clips": [{"path": str(source), "trim": 0, "start": 0, "duration": duration, "speed": 1}]}
    rows = transcribe(ai, job, device, compute)
    text = "\n\n".join(f"{i}\n{stamp(begin)} --> {stamp(end)}\n{line}" for i, (begin, end, line) in enumerate(rows, 1))
    with output.open("x", encoding="utf-8") as file:
        file.write(text + "\n" if text else "")


if __name__ == "__main__":
    try:
        if sys.argv[1] == "--vad":
            bind_workers()
            ai, source, output = map(Path,sys.argv[2:5])
            sys.path.insert(0,str(ai))
            sys.path.insert(0,str(ai/"lib"))
            sys.path.append(str(ai/"voice-runtime/Lib/site-packages"))
            from detect_speech import detect
            segments = detect(source)
            with output.open("x", encoding="utf8") as report:
                report.write("start_s\tend_s\n")
                for start,end in segments:
                    report.write(f"{start:.3f}\t{end:.3f}\n")
            print(len(segments))
        elif sys.argv[1] == "--probe-cuda":
            probe_cuda(Path(sys.argv[2]),Path(sys.argv[3]))
        elif sys.argv[1] in ("--cuda-stt","--cuda-captions"):
            _recognize(*map(Path, sys.argv[2:5]),sys.argv[5],sys.argv[1]=="--cuda-captions","cuda",sys.argv[6])
        elif sys.argv[1] in ("--stt","--captions"):
            bind_workers()
            export_stt(*map(Path, sys.argv[2:5]), sys.argv[5], sys.argv[1]=="--captions")
        elif sys.argv[1] == "--cuda-srt":
            export_speech(*map(Path,sys.argv[2:5]),sys.argv[5],"cuda",sys.argv[6])
        elif sys.argv[1] == "--srt":
            bind_workers()
            ai, source, output = map(Path, sys.argv[2:5])
            if output.exists():
                raise FileExistsError(str(output))
            if not run_cuda(ai, source, output, sys.argv[5], "--cuda-srt"):
                export_speech(ai, source, output, sys.argv[5])
        else:
            gpu = sys.argv[1] == "--cuda-clips"
            ai, input_file, output_file = map(Path, sys.argv[2:5] if gpu else sys.argv[1:])
            if not gpu:
                bind_workers()
            if gpu or not run_cuda(ai, input_file, output_file, "", "--cuda-clips"):
                rows = transcribe(ai, json.loads(input_file.read_text(encoding="utf-8")),
                                  "cuda" if gpu else "cpu", sys.argv[6] if gpu else "int8")
                output_file.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        print(str(error), file=sys.stderr)
        raise SystemExit(1)
