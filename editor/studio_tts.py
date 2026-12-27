"""Synthesize a raw audio file for the desktop TTS workbench."""
import asyncio
import base64
import hashlib
import json
import os
from pathlib import Path
import random
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


def edge_voices():
    import edge_tts

    async def load():
        return await asyncio.wait_for(edge_tts.list_voices(), timeout=25)

    return [{"id": item["ShortName"], "name": item.get("FriendlyName") or item.get("Name") or item["ShortName"],
             "language": item["Locale"], "gender": item.get("Gender", "")}
            for item in sorted(asyncio.run(load()), key=lambda item: (not item["Locale"].lower().startswith("vi"), item["Locale"].lower(),
                                                               (item.get("FriendlyName") or item["ShortName"]).lower()))]


def google_translate_speech(body, target, language):
    locales = {"google:vi": "vi", "google:en": "en", "google:zh": "zh-CN"}
    if language not in locales:
        raise ValueError("Chọn ngôn ngữ của giọng Google TTS.")
    chunks = []
    for sentence in re.split(r"(?<=[.!?。！？])\s+", body.strip()):
        sentence = sentence.strip()
        while len(sentence) > 100:
            cut = sentence.rfind(" ", 0, 101)
            cut = cut if cut > 50 else 100
            chunks.append(sentence[:cut].strip())
            sentence = sentence[cut:].strip()
        if sentence:
            chunks.append(sentence)
    with target.open("wb") as output:
        for part in chunks:
            args = json.dumps([part, locales[language], None, "null"], ensure_ascii=False)
            payload = json.dumps([[["jQ1olc", args, None, "generic"]]], ensure_ascii=False)
            request = Request("https://translate.google.com/_/TranslateWebserverUi/data/batchexecute",
                              data=urlencode({"f.req": payload}).encode("ascii"),
                              headers={"Content-Type": "application/x-www-form-urlencoded;charset=UTF-8",
                                       "Referer": "https://translate.google.com/"})
            try:
                with urlopen(request, timeout=20) as response:
                    content = response.read(524288)
            except HTTPError as error:
                if error.code == 429:
                    raise RuntimeError("Google TTS đang giới hạn lượt tạo giọng (HTTP 429).") from None
                raise RuntimeError(f"Google TTS trả lỗi HTTP {error.code}.") from None
            except (OSError, URLError):
                raise RuntimeError("Không kết nối được Google TTS.") from None
            audio = None
            for line in content.splitlines():
                if not line.lstrip().startswith(b"["):
                    continue
                try:
                    rows = json.loads(line)
                    for row in rows:
                        if isinstance(row, list) and len(row) >= 3 and row[:2] == ["wrb.fr", "jQ1olc"]:
                            candidate = base64.b64decode(json.loads(row[2])[0], validate=True)
                            if len(candidate) >= 128:
                                audio = candidate
                                break
                except (ValueError, TypeError, IndexError, KeyError):
                    continue
                if audio:
                    break
            if not audio:
                raise RuntimeError("Google TTS không trả âm thanh hợp lệ.")
            output.write(audio)


def local_speech(engine, body, target, voice, config):
    directory = Path(config["service"]).resolve()
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    try:
        if engine == "vieneu":
            if (directory / "hub").is_dir():
                os.environ["HF_HUB_CACHE"] = str(directory / "hub")
            from vieneu import Vieneu
            from tokenizers import Tokenizer
            if not hasattr(Tokenizer, "encode"):
                raise RuntimeError("VieNeu cần tokenizers 0.22.x; phiên bản hiện tại không hỗ trợ tạo giọng.")

            graph = next((root for root in (directory / "onnx_int8", directory / "onnx_update", directory)
                          if (root / "vieneu_prefill.onnx").is_file()), None)
            if graph is None:
                raise ValueError("Chưa có tài nguyên ONNX VieNeu-TTS v3 Turbo.")
            tts = Vieneu(mode="v3turbo", backbone_repo=str(directory), onnx_dir=str(graph), backend="onnx", device="cpu")
            import numpy as np
            # Stabilize the sampling for a given voice and sentence without
            # affecting other jobs or the random preset selector.
            reference = config.get("reference")
            identity = reference or voice or ""
            seed = hashlib.sha256(f"vieneu-v3-turbo\0{identity}\0{body}".encode("utf-8")).digest()
            state = np.random.get_state()
            try:
                np.random.seed(int.from_bytes(seed[:4], "little"))
                synthesize_vieneu_voice(tts, body, target, voice, reference)
            finally:
                np.random.set_state(state)
        elif engine == "chatterbox":
            from chatterbox.mtl_tts import ChatterboxMultilingualTTS
            import torchaudio

            tts = ChatterboxMultilingualTTS.from_local(directory, device="cpu")
            if config.get("randomVoice") and not config.get("reference"):
                import torch
                torch.manual_seed(random.SystemRandom().randrange(2**31))
            wave = tts.generate(body, language_id=voice or "en", audio_prompt_path=config.get("reference") or None)
            torchaudio.save(str(target), wave, tts.sr)
        elif (directory / "model.int8.onnx").is_file():
            import sherpa_onnx
            import soundfile as sf

            asset = lambda name: str(directory / name)
            kokoro = sherpa_onnx.OfflineTtsKokoroModelConfig(
                model=asset("model.int8.onnx"), voices=asset("voices.bin"), tokens=asset("tokens.txt"),
                lexicon=",".join(asset(name) for name in ("lexicon-us-en.txt", "lexicon-zh.txt")),
                data_dir=asset("espeak-ng-data"),
            )
            options = sherpa_onnx.OfflineTtsConfig(
                model=sherpa_onnx.OfflineTtsModelConfig(kokoro=kokoro, provider="cpu", num_threads=2),
                rule_fsts=",".join(asset(name) for name in ("phone-zh.fst", "date-zh.fst", "number-zh.fst")),
                max_num_sentences=2,
            )
            tts = sherpa_onnx.OfflineTts(options)
            sid = int(voice) if voice.isdecimal() else {"af_heart": 0, "am_michael": 1, "zf_001": 3}.get(voice, 0)
            audio = tts.generate(body, sid=sid)
            if len(audio.samples) == 0:
                raise ValueError("Kokoro không tạo được âm thanh.")
            sf.write(target, audio.samples, audio.sample_rate)
        else:
            from kokoro_onnx import Kokoro
            import soundfile as sf

            model = directory / "kokoro-v1.1-zh.int8.onnx"
            voices = directory / "voices-v1.1-zh.bin"
            if not model.is_file() or not voices.is_file():
                raise ValueError("Chưa có model và gói giọng Kokoro v1.1 INT8.")
            tts = Kokoro(str(model), str(voices))
            language = "cmn" if voice.startswith("z") else "en-us"
            samples, rate = tts.create(body, voice=voice, lang=language)
            sf.write(target, samples, rate)
    except ImportError:
        raise RuntimeError(f"Chưa có bộ chạy Python của model {engine}.") from None


def synthesize_vieneu_voice(tts, body, target, voice, reference=None):
    preset_prefix, style_prefix = "__vieneu_preset__:", "__vieneu_style__:"
    if voice=="__vieneu_random__":
        choices=[voice_id for _,voice_id in tts.list_preset_voices()]
        if not choices:
            raise ValueError("Không có giọng preset VieNeu trong model cục bộ.")
        voice=preset_prefix+random.choice(choices)
    if not voice.startswith((preset_prefix, style_prefix)):
        tts.save(tts.infer(body, voice=voice or None, ref_audio=reference or None), str(target))
        return
    voice_type, identifier = voice.split(":", 1)
    filters = []
    if voice_type + ":" == style_prefix:
        from dubbing_local_voice import vieneu_catalog
        style = next((item for item in vieneu_catalog()["styles"] if item["id"] == identifier), None)
        if style is None:
            raise ValueError("Phong cách VieNeu đã chọn không có trong danh mục clone.")
        identifier, filters = style["base_voice"], style["filters"]
    if not any(voice_id == identifier for _, voice_id in tts.list_preset_voices()):
        raise ValueError(f"Giọng {identifier} không có trong runtime VieNeu cục bộ.")
    audio = tts.infer(body, voice=identifier)
    if not filters:
        tts.save(audio, str(target))
        return
    ffmpeg = shutil.which("ffmpeg.exe")
    if ffmpeg is None:
        raise RuntimeError("Cần FFmpeg để áp dụng phong cách VieNeu.")
    with TemporaryDirectory(dir=target.parent, prefix="vieneu-") as scratch:
        raw = Path(scratch) / "voice.wav"
        tts.save(audio, str(raw))
        result = subprocess.run([ffmpeg, "-v", "error", "-nostdin", "-y", "-i", str(raw),
                                 "-af", ",".join(filters), str(target)],
                                capture_output=True, encoding="utf-8", timeout=90,
                                creationflags=subprocess.CREATE_NO_WINDOW)
        if result.returncode!=0:
            raise RuntimeError(result.stderr.strip() or "Không áp dụng được phong cách VieNeu.")


def synthesize(config):
    body = config["text"]
    target = Path(config["target"])
    voice = config["voice"]
    engine = config["engine"]
    if engine == "windows":
        from win32com.client import Dispatch
        speaker = Dispatch("SAPI.SpVoice")
        if voice:
            match = next((v for v in speaker.GetVoices() if v.GetDescription()==voice),None)
            if match is None:
                raise ValueError("Không tìm thấy giọng Windows đã chọn.")
            speaker.Voice = match
        stream = Dispatch("SAPI.SpFileStream")
        stream.Open(str(target),3,False)
        try:
            speaker.AudioOutputStream = stream
            speaker.Rate = int(config.get("windowsRate",0))
            speaker.Speak(body,16)
        finally:
            stream.Close()
        return
    if engine == "edge":
        try:
            import edge_tts
        except ImportError:
            raise RuntimeError("Thiếu thư viện edge-tts trong Python.") from None
        rate = int(config.get("rate", 100)) - 100
        volume = int(config.get("volume", 100)) - 100
        for attempt in range(2):
            try:
                edge_tts.Communicate(body, voice, rate=f"{rate:+d}%", volume=f"{volume:+d}%",
                                     connect_timeout=15, receive_timeout=30).save_sync(str(target))
                if not target.is_file() or target.stat().st_size == 0:
                    raise edge_tts.exceptions.NoAudioReceived("No audio was received")
                break
            except edge_tts.exceptions.NoAudioReceived:
                target.unlink(missing_ok=True)
                if attempt:
                    raise RuntimeError("Edge TTS không trả về âm thanh. Hãy thử lại sau hoặc chọn nguồn giọng khác.") from None
                import time
                time.sleep(0.35)
        return
    if engine == "google" and voice in ("google:vi", "google:en", "google:zh"):
        google_translate_speech(body, target, voice)
        return
    if engine in ("vieneu", "chatterbox", "kokoro"):
        local_speech(engine, body, target, voice, config)
        return
    if engine == "capcut":
        from capcut_stream import synthesize as capcut_synthesize
        def report(index, total, attempt):
            print(f"CapCut · Đoạn {index}/{total} · Lần {attempt}/3", flush=True)
        asyncio.run(capcut_synthesize(config.get("service") or "", voice, body, target, report))
        return
    if engine != "google":
        raise ValueError("Nguồn giọng không được hỗ trợ.")
    from review_providers import google_audio
    audio = google_audio(voice, body)
    with target.open("xb") as output:
        output.write(audio)


if __name__ == "__main__":
    try:
        if sys.argv[1:] == ["--capcut-voices"]:
            from review_providers import capcut_voices
            print(json.dumps(capcut_voices(sys.stdin.read(),True)))
        elif sys.argv[1:] == ["--edge-voices"]:
            print(json.dumps(edge_voices(), ensure_ascii=False))
        else:
            synthesize(json.loads(sys.stdin.read().lstrip("\ufeff")))
    except Exception as error:
        print(str(error) if isinstance(error, (ValueError, RuntimeError)) else "Không tạo được giọng (" + type(error).__name__ + ").", file=sys.stderr)
        raise SystemExit(1)
