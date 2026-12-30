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


class WavPreview:
    """Publish closed, cumulative PCM snapshots to the requesting job only."""
    def __init__(self, folder, rate):
        self.folder=Path(folder) if folder else None
        self.rate=rate
        self.pcm=bytearray()
        self.threshold=int(rate*1.5)
        self.last=self.serial=0

    def add(self, samples):
        if self.folder is None:return
        import numpy as np
        self.pcm.extend((np.clip(np.asarray(samples,dtype=np.float32),-1,1)*32767).astype("<i2").tobytes())
        if len(self.pcm)//2>=self.threshold:self.publish()

    def publish(self):
        if not self.pcm or self.last==len(self.pcm):return
        import wave
        self.serial+=1
        dest=self.folder/f"preview-{self.serial:04d}.wav"
        with wave.open(str(dest),"wb") as w:
            w.setparams((1,2,self.rate,0,"NONE","not compressed"))
            w.writeframes(self.pcm)
        print("__TTS_PREVIEW__|"+dest.name,flush=True)
        self.last=len(self.pcm)
        n=self.last//2
        self.threshold=n+int(self.rate*min(30,max(5,n/self.rate/4)))


def sherpa_speech(folder, engine, text, target, voice, config):
    import wave
    import numpy as np
    import sherpa_onnx as so

    def asset(name):
        path = folder / name
        if not path.exists():
            raise FileNotFoundError(f"Thiếu tài nguyên {engine}: {name}")
        return str(path)

    common = dict(tokens=asset("tokens.txt"), data_dir=asset("espeak-ng-data"))
    rules = ""
    if engine == "piper":
        frontend = dict(vits=so.OfflineTtsVitsModelConfig(
            model=asset("vi_VN-vais1000-medium.onnx"), **common))
        sid = 0
    else:
        frontend = dict(kokoro=so.OfflineTtsKokoroModelConfig(
            model=asset("model.int8.onnx"), voices=asset("voices.bin"),
            lexicon=",".join(asset(n) for n in ("lexicon-us-en.txt", "lexicon-zh.txt")), **common))
        rules = ",".join(asset(n) for n in ("phone-zh.fst", "date-zh.fst", "number-zh.fst"))
        sid = {"af_heart":0, "am_michael":1, "zf_001":3, "zm_001":58}.get(voice,voice.rsplit(":",1)[-1] or "0")
    options = so.OfflineTtsConfig(
        model=so.OfflineTtsModelConfig(**frontend, provider="cpu", num_threads=min(4,os.cpu_count() or 1)),
        rule_fsts=rules, max_num_sentences=1)
    if not options.validate():
        raise ValueError(f"Không nạp được cấu hình Sherpa của {engine}.")
    tts = so.OfflineTts(options)
    gen = so.GenerationConfig()
    gen.sid = int(sid)
    if not 0 <= gen.sid < tts.num_speakers:
        raise ValueError("Mã giọng nằm ngoài danh sách của model.")
    gen.speed = max(.5,min(2.,config.get("rate",100)/100))
    gen.silence_scale = .45
    gain = max(0.,min(2.,config.get("volume",100)/100))
    preview=WavPreview(config.get("previewDir"),tts.sample_rate)
    with wave.open(str(target),"wb") as out:
        out.setparams((1,2,tts.sample_rate,0,"NONE","not compressed"))
        for part in re.split(r"(?<=[.!?。！？])\s+",text.strip()):
            samples = np.asarray(tts.generate(part, gen).samples,dtype=np.float32)
            if not samples.size:
                raise ValueError("Sherpa không tạo được âm thanh.")
            out.writeframesraw((np.clip(samples*gain,-1.,1.)*32767).astype("<i2").tobytes())
            preview.add(samples*gain)
    preview.publish()


def load_chatterbox(directory, language):
    """Use locally installed weights. PyPI 0.1.7 only exposes a v2 factory."""
    import torch
    from chatterbox import mtl_tts as mtl

    device = "cuda" if torch.cuda.is_available() else "cpu"
    if device == "cpu":
        torch.set_num_threads(min(4,os.cpu_count() or 1))
    v3 = directory / "t3_mtl23ls_v3.safetensors"
    if not v3.is_file():
        return mtl.ChatterboxMultilingualTTS.from_local(directory, device=device)
    from safetensors.torch import load_file
    def load(module, name):
        state = torch.load(directory/name, map_location="cpu", weights_only=True)
        module.load_state_dict(state)
        return module.to(device).eval()
    model = mtl.T3(mtl.T3Config.multilingual())
    model.load_state_dict(load_file(str(v3)))
    voice = load(mtl.VoiceEncoder(), "ve.pt")
    generator = load(mtl.S3Gen(), "s3gen.pt")
    # Chatterbox 0.1.7 initializes a remote Chinese dictionary even for English.
    # Use the installed mapping and defer the optional Chinese segmenter.
    from chatterbox.models.tokenizers.tokenizer import ChineseCangjieConverter, Tokenizer
    class LocalConverter(ChineseCangjieConverter):
        def _load_cangjie_mapping(self, model_dir=None):
            for row in json.loads((directory/"Cangjie5_TC.json").read_text("utf8")):
                word, code = row.split("\t")[:2]
                self.word2cj[word] = code
                self.cj2word.setdefault(code,[]).append(word)
        def _init_segmenter(self):
            if (Path.home()/".pkuseg/spacy_ontonotes/features.msgpack").is_file():
                super()._init_segmenter()

    class OfflineTokenizer(mtl.MTLTokenizer):
        def __init__(self):
            self.tokenizer = Tokenizer.from_file(str(directory/"grapheme_mtl_merged_expanded_v1.json"))
            self.cangjie_converter = LocalConverter() if language == "zh" else None
            self.check_vocabset_sot_eot()

    tokenizer = OfflineTokenizer()
    preset = directory/"conds.pt"
    conds = mtl.Conditionals.load(preset, map_location="cpu").to(device) if preset.is_file() else None
    return mtl.ChatterboxMultilingualTTS(model.to(device).eval(), generator, voice, tokenizer, device, conds=conds)


def preview_endpoint(samples, rate, alignment):
    """End the fixed profile greeting only in silence after the last text tokens."""
    import numpy as np
    frames = getattr(alignment, "curr_frame_pos", 0)
    done = getattr(alignment, "completed_at", None)
    size = samples.shape[-1]
    # In multilingual Chatterbox each speech token represents 40 ms. Some
    # releases expose no alignment, or a different time base. Leave those intact.
    if not done or not frames or abs(size / rate - frames * .04) > .10:
        return size
    block = max(1, round(rate * .01))
    start = round((done * .04 + .10) * rate)
    if size - start < 40 * block:
        return size
    signal = samples[..., start:start + ((size-start)//block)*block]
    rms = np.sqrt(np.mean(signal.reshape(-1, signal.shape[-1]//block, block)**2, axis=-1))
    quiet = (rms < .003).all(axis=0)
    runs = np.flatnonzero(np.convolve(quiet.astype(int), np.ones(18, dtype=int), 'valid') == 18)
    if not runs.size:
        return size
    end = start + (int(runs[0]) + 14) * block
    return end if size-end >= 24*block else size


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
                synthesize_vieneu_voice(tts, body, target, voice, reference,config)
            finally:
                np.random.set_state(state)
        elif engine == "chatterbox":
            import torchaudio

            import torch
            lang = voice if voice and not voice.startswith("__") else "en"
            tts = load_chatterbox(directory,lang)
            ref = config.get("reference") or None
            if not config.get("randomVoice"):
                seed = hashlib.sha256(f"{lang}\0{body}".encode()).digest()
                torch.manual_seed(int.from_bytes(seed[:4],"little"))
            if ref and not Path(ref).is_file():
                raise ValueError("Hồ sơ đã bị xóa hoặc thiếu mẫu. Chọn lại trong tab Giọng clone.")
            if config.get("randomVoice") and getattr(tts,"conds",None) is None:
                raise ValueError("Chatterbox thiếu giọng mặc định. Chọn hồ sơ từ tệp âm thanh.")
            def generate(part):
                audio=tts.generate(part,language_id=lang,audio_prompt_path=ref).detach().cpu()
                return audio.unsqueeze(0) if audio.ndim==1 else audio
            if config.get("previewDir"):
                chunks=[]
                for sentence in re.split(r"(?<=[.!?。！？])\s+",body.strip()):
                    while len(sentence)>240:
                        cut=sentence.rfind(" ",0,241)
                        cut=cut if cut>120 else 240
                        chunks.append(sentence[:cut].strip())
                        sentence=sentence[cut:].strip()
                    if sentence:chunks.append(sentence)
                publisher=WavPreview(config["previewDir"],tts.sr)
                blocks=[]
                for i,part in enumerate(chunks):
                    piece=generate(part)
                    if i:
                        pause=piece.new_zeros((1,int(tts.sr*.15)))
                        blocks.append(pause)
                        publisher.add(pause[0].numpy())
                    blocks.append(piece)
                    publisher.add(piece[0].numpy())
                if not blocks:raise RuntimeError("Model không tạo được âm thanh để nghe thử.")
                publisher.publish()
                audio=torch.cat(blocks,dim=-1)
            else:
                audio=generate(body)
                if config.get("profilePreview") and ref:
                    model = getattr(getattr(tts, "t3", None), "patched_model", None)
                    alignment = getattr(model, "alignment_stream_analyzer", None)
                    end = preview_endpoint(audio.numpy(), tts.sr, alignment)
                    if end < audio.shape[-1]:
                        audio = audio[..., :end].clone()
                        fade = round(tts.sr * .015)
                        audio[..., -fade:] *= torch.linspace(1., 0., fade)
            if not audio.numel() or not torch.isfinite(audio).all() or not audio.abs().max():
                raise RuntimeError("Chatterbox không tạo được tín hiệu giọng hợp lệ.")
            # Chatterbox returns floating samples that can exceed full scale.
            # Apply a single gain before conversion, preserving relative dynamics.
            peak=float(audio.abs().max())
            if peak>0.89:
                audio=audio*(0.89/peak)
            torchaudio.save(str(target),audio,tts.sr,encoding="PCM_S",bits_per_sample=16)
        elif engine == "piper" or (directory / "model.int8.onnx").is_file():
            sherpa_speech(directory, engine, body, target, voice, config)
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


def synthesize_vieneu_voice(tts, body, target, voice, reference=None,config=None):
    config=config or {}
    def infer(**kw):
        if not config.get("previewDir") or not hasattr(tts,"infer_stream"):
            return tts.infer(body,**kw)
        import numpy as np
        publisher=WavPreview(config["previewDir"],tts.sample_rate)
        blocks=[]
        for piece in tts.infer_stream(body,**kw):
            block=np.asarray(piece,dtype=np.float32).reshape(-1)
            if block.size:
                blocks.append(block)
                publisher.add(block)
        publisher.publish()
        if not blocks:raise RuntimeError("Model không tạo được âm thanh để nghe thử.")
        return np.concatenate(blocks)
    preset_prefix, style_prefix = "__vieneu_preset__:", "__vieneu_style__:"
    if voice=="__vieneu_random__":
        choices=[voice_id for _,voice_id in tts.list_preset_voices()]
        if not choices:
            raise ValueError("Không có giọng preset VieNeu trong model cục bộ.")
        voice=preset_prefix+random.choice(choices)
    if not voice.startswith((preset_prefix, style_prefix)):
        tts.save(infer(ref_audio=reference, denoise=True) if reference else infer(voice=voice or None), str(target))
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
    audio = infer(voice=identifier)
    if not filters or config.get("deferStyle"):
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
                client=edge_tts.Communicate(body, voice, rate=f"{rate:+d}%", volume=f"{volume:+d}%",
                                             connect_timeout=15, receive_timeout=30)
                if config.get("previewDir"):
                    async def receive():
                        threshold=8192
                        with target.open("wb") as stream:
                            async for message in client.stream():
                                if message["type"]!="audio":continue
                                stream.write(message["data"])
                                if stream.tell()>=threshold:
                                    stream.flush()
                                    dest=Path(config["previewDir"])/f"preview-{stream.tell():08d}.mp3"
                                    shutil.copyfile(target,dest)
                                    print("__TTS_PREVIEW__|"+dest.name,flush=True)
                                    threshold=stream.tell()+32768
                    asyncio.run(receive())
                else:
                    client.save_sync(str(target))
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
    if engine in ("vieneu", "chatterbox", "kokoro", "piper"):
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
