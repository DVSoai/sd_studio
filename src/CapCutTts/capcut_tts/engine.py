"""Tầng điều phối — chữ -> file audio.

Đây là chỗ duy nhất biết toàn bộ luồng. Các tầng dưới không biết nhau:
token lo token, transport lo socket, audio lo định dạng, chunker lo cắt chữ,
srt lo phụ đề, timeline lo ghép theo mốc thời gian, workerpool lo song song.
"""

from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

from . import audio, chunker, pacing, speakers, srt, timeline, transport, workerpool
from .errors import AudioError, CapCutError
from .token import Credentials, TokenProvider

__all__ = ["SynthOptions", "SrtResult", "Synthesizer"]

log = logging.getLogger("capcut_tts")


@dataclass
class SynthOptions:
    speaker: str = speakers.DEFAULT
    pitch: float = 0.0
    speed: float = 1.0
    volume: float = 1.0
    max_chunk: int = 400
    out_format: str = "source"          # "source" (giữ mp3) | "wav"


@dataclass
class SrtResult:
    """Kết quả đọc một file .srt."""

    cues: list[srt.Cue] = field(default_factory=list)
    clips: list[Path] = field(default_factory=list)
    track: Path | None = None
    timeline_srt: Path | None = None
    # (index, giây cần, giây có) — đoạn dài hơn ô timeline của nó
    overflow: list[tuple[int, float, float]] = field(default_factory=list)
    failed: list[int] = field(default_factory=list)

    @property
    def total(self) -> int:
        return len(self.cues)

    @property
    def done(self) -> int:
        return len(self.clips)

    @property
    def complete(self) -> bool:
        return self.done == self.total and not self.failed


class Synthesizer:
    """Ghép các tầng lại. Một instance dùng cho cả một batch."""

    def __init__(
        self,
        *,
        ttl: int = 600,
        min_interval: float = 0.6,
        max_interval: float = 1.2,
        retries: int = 3,
        tdid: str = "",
        workers: int = 1,
    ):
        self.tokens = TokenProvider(ttl=ttl, tdid=tdid)
        self.retries = max(0, retries)
        self.workers = max(1, min(workerpool.MAX_WORKERS, int(workers)))
        self._min_interval = min_interval
        self._max_interval = max(min_interval, max_interval)
        self._local = threading.local()
        self._stop = threading.Event()

    # ------------------------------------------------------------ nhịp

    def _pacer(self) -> pacing.Pacer:
        """Mỗi worker một Pacer riêng.

        Dùng chung một Pacer thì hai worker sẽ nối đuôi nhau chờ, thành ra
        chạy song song mà chẳng nhanh hơn. Tách ra thì mỗi luồng tự giữ nhịp
        0.6–1.2s của nó; hai luồng vẫn nằm trong ngưỡng an toàn.
        """
        p = getattr(self._local, "pacer", None)
        if p is None:
            p = pacing.Pacer(self._min_interval, self._max_interval)
            self._local.pacer = p
        return p

    # ------------------------------------------------------------ text

    def synth_text(
        self,
        text: str,
        out: Path,
        opts: SynthOptions | None = None,
        *,
        _allow_parallel: bool = True,
    ) -> Path:
        """Đọc `text`, ghi ra `out`. Text dài tự cắt rồi ghép lại."""
        opts = opts or SynthOptions()
        chunks = chunker.split_text(text, max_len=opts.max_chunk)
        if not chunks:
            raise CapCutError("không có chữ nào để đọc")

        log.info("chia %d ký tự thành %d đoạn", len(text), len(chunks))

        if len(chunks) == 1 or self.workers == 1 or not _allow_parallel:
            parts = [self._synth_chunk_with_retry(c, opts) for c in chunks]
        else:
            res = workerpool.run_ordered(
                chunks,
                lambda c, _i: self._synth_chunk_with_retry(c, opts),
                workers=self.workers,
            )
            if not res.all_ok:
                raise CapCutError(
                    f"{len(res.failed_indexes)} đoạn hỏng, "
                    f"{len(res.skipped_indexes)} đoạn chưa chạy. Lỗi đầu: {res.first_error}"
                )
            parts = [p for p in res.ok if p is not None]

        fmt = audio.sniff(parts[0])
        for p in parts[1:]:
            if audio.sniff(p) != fmt:
                raise AudioError(
                    "server trả hai định dạng khác nhau trong cùng một file — "
                    "dừng lại thay vì ghép bừa."
                )

        out.parent.mkdir(parents=True, exist_ok=True)
        merged = audio.concat_mp3(parts, out) if fmt == "mp3" else self._concat_other(parts, out, fmt)
        log.info("đã ghi %s (%d byte)", out.name, merged.stat().st_size)

        if opts.out_format == "wav" and merged.suffix.lower() != ".wav":
            wav_path = merged.with_suffix(".wav")
            audio.to_wav(merged, wav_path)
            return wav_path
        return merged

    def synth_file(self, src: Path, out_dir: Path, opts: SynthOptions | None = None) -> Path:
        """Đọc file text -> ghi ra file audio cùng tên."""
        text = src.read_text(encoding="utf-8")
        out = out_dir / (src.stem + ".mp3")
        return self.synth_text(text, out, opts)

    def synth_batch(
        self,
        lines: list[str],
        out_dir: Path,
        opts: SynthOptions | None = None,
        *,
        prefix: str = "line",
    ) -> list[Path]:
        """Mỗi dòng một file. Dừng hẳn nếu lỗi liên tiếp leo thang."""
        out_dir.mkdir(parents=True, exist_ok=True)
        jobs: list[tuple[int, str]] = []
        for idx, line in enumerate(lines, 1):
            line = line.strip()
            if line:
                jobs.append((idx, line))

        if self.workers == 1 or len(jobs) <= 1:
            written: list[Path] = []
            for idx, line in jobs:
                target = out_dir / f"{prefix}{idx:03d}.mp3"
                written.append(self.synth_text(line, target, opts, _allow_parallel=False))
            return written

        def job(item: tuple[int, str], _i: int) -> Path:
            idx, line = item
            target = out_dir / f"{prefix}{idx:03d}.mp3"
            return self.synth_text(line, target, opts, _allow_parallel=False)

        res = workerpool.run_ordered(jobs, job, workers=self.workers)
        written = [p for p in res.ok if p is not None]
        if not res.all_ok:
            raise CapCutError(
                f"batch dừng: {len(res.failed_indexes)} dòng lỗi, "
                f"đã ghi {len(written)} file. Lỗi đầu: {res.first_error}"
            )
        return written

    # ------------------------------------------------------------ srt

    def synth_srt(
        self,
        src: Path,
        out_dir: Path,
        opts: SynthOptions | None = None,
        *,
        mode: str = "clip",
        fit: bool = False,
        track_format: str = "wav",
    ) -> SrtResult:
        """Đọc file .srt -> mỗi cue một file, hoặc một track khớp timeline.

        mode="clip"   : mỗi cue ra một file riêng (không cần ffmpeg)
        mode="track"  : ghép tất cả vào đúng mốc start (cần ffmpeg)
        fit=True      : đoạn nào dài hơn ô của nó thì nén lại cho vừa
        """
        if not src.exists():
            raise CapCutError(f"không thấy file phụ đề: {src}")

        raw = src.read_text(encoding="utf-8-sig", errors="replace")
        cues = srt.parse_srt(raw)
        if not cues:
            raise CapCutError("file .srt không có cue nào có timecode hợp lệ")

        log.info("phụ đề: %d cue, %.1fs -> %.1fs", len(cues),
                 cues[0].start, max(c.end for c in cues))

        out_dir.mkdir(parents=True, exist_ok=True)
        stem = src.stem
        opts = opts or SynthOptions()
        suffix = ".wav" if opts.out_format == "wav" else ".mp3"

        def job(cue: srt.Cue, _i: int) -> Path:
            target = out_dir / f"{stem}_{cue.index:04d}{suffix}"
            return self.synth_text(cue.text, target, opts, _allow_parallel=False)

        res = workerpool.run_ordered(cues, job, workers=self.workers)

        out = SrtResult(cues=cues)
        for i, cue in enumerate(cues):
            path = res.ok[i]
            if res.errors[i] is not None or res.skipped[i]:
                out.failed.append(cue.index)
                log.warning("cue %d hỏng: %s", cue.index, res.errors[i] or "chưa chạy")
            elif path is not None:
                out.clips.append(path)

        if not out.clips:
            raise CapCutError(
                f"không cue nào đọc được. Lỗi đầu: {res.first_error}"
            )

        if mode == "track":
            out.track = self._build_track(cues, res.ok, out_dir, stem, fit, out)
            out.timeline_srt = self._write_timeline_srt(cues, out_dir, stem)
            if track_format == "mp3" and out.track.suffix.lower() == ".wav":
                out.track = timeline.encode_mp3(out.track, out.track.with_suffix(".mp3"))
        return out

    def _build_track(
        self,
        cues: list[srt.Cue],
        clips: list[Path | None],
        out_dir: Path,
        stem: str,
        fit: bool,
        out: SrtResult,
    ) -> Path:
        if not timeline.have_ffmpeg():
            raise AudioError(
                "chế độ track cần ffmpeg để giải mã và ghép theo mốc thời gian. "
                "Dùng --mode clip nếu chưa có ffmpeg."
            )

        rate = 24000
        buf = bytearray()
        cursor = 0.0

        for i, cue in enumerate(cues):
            clip = clips[i] if i < len(clips) else None
            if clip is None or not Path(clip).exists():
                continue

            pcm = timeline.decode_pcm(Path(clip), rate)
            dur = timeline.pcm_seconds(pcm, rate)
            if dur <= 0:
                continue

            place = max(cue.start, cursor)
            lead = place - cursor
            if lead > 0:
                buf += timeline.silence(lead, rate)

            budget = cue.end - place
            if dur > budget + 0.02:
                out.overflow.append((cue.index, dur, max(0.0, budget)))
                if fit and budget > 0.2:
                    fitted = out_dir / f".fit_{stem}_{cue.index:04d}.wav"
                    timeline.speed_up(Path(clip), dur / budget, fitted)
                    pcm = timeline.decode_pcm(fitted, rate)
                    dur = timeline.pcm_seconds(pcm, rate)
                    fitted.unlink(missing_ok=True)
                else:
                    log.warning(
                        "cue %d dài %.2fs nhưng ô chỉ %.2fs — chạy lại với --fit để nén",
                        cue.index, dur, budget,
                    )

            buf += pcm
            cursor = place + dur

        if not buf:
            raise AudioError("không ghép được track: mọi cue đều rỗng")

        track = out_dir / f"{stem}_track.wav"
        timeline.write_wav(track, bytes(buf), rate)
        log.info("track %s: %.1fs", track.name, timeline.pcm_seconds(bytes(buf), rate))
        return track

    def _write_timeline_srt(
        self, cues: list[srt.Cue], out_dir: Path, stem: str
    ) -> Path:
        """Ghi lại .srt theo đúng timeline đã ghép, để so với bản gốc."""
        dst = out_dir / f"{stem}_timeline.srt"
        dst.write_text(srt.write_srt(cues), encoding="utf-8")
        return dst

    # ------------------------------------------------------------ probe

    def probe_voice(self, voice_id: str) -> tuple[bool, str]:
        """Thử một giọng bằng câu ngắn. Trả (dùng được?, ghi chú)."""
        try:
            data = self._synth_chunk_with_retry("Xin chào.", SynthOptions(speaker=voice_id))
        except Exception as exc:
            return False, f"{type(exc).__name__}: {exc}"
        if len(data) < 2000:
            return False, f"trả về quá ngắn ({len(data)} byte), giọng coi như không có"
        return True, f"{len(data)} byte"

    # ------------------------------------------------------------ internals

    def _synth_chunk_with_retry(self, text: str, opts: SynthOptions) -> bytes:
        last: BaseException | None = None
        pacer = self._pacer()

        for attempt in range(self.retries + 1):
            if self._stop.is_set():
                raise CapCutError("đã dừng cả cụm vì một worker khác hỏng liên tiếp")

            pacer.wait()
            try:
                creds = self._credentials()
                res = transport.synthesize_once(
                    text,
                    speakers.resolve(opts.speaker),
                    creds,
                    pitch=opts.pitch,
                    speed=opts.speed,
                    volume=opts.volume,
                )
                pacer.ok()
                return res.audio
            except CapCutError as exc:
                last = exc
                if not pacing.is_retryable(exc):
                    raise
                pacer.fail()
                if pacer.tripped:
                    self._stop.set()
                    raise CapCutError(
                        f"lỗi liên tiếp {pacer.consecutive_failures} lần, "
                        f"dừng để không bị đánh dấu. Lỗi cuối: {exc}"
                    ) from exc
                delay = pacing.backoff_delay(attempt)
                log.warning("lỗi (%s), thử lại sau %.1fs", type(exc).__name__, delay)
                time.sleep(delay)
                self.tokens.invalidate()      # token có thể là thứ hỏng
            except Exception as exc:          # lỗi lạ (mạng...)
                last = exc
                pacer.fail()
                if pacer.tripped:
                    self._stop.set()
                if attempt >= self.retries:
                    break
                delay = pacing.backoff_delay(attempt)
                log.warning("lỗi mạng (%s), thử lại sau %.1fs", type(exc).__name__, delay)
                time.sleep(delay)

        raise CapCutError(f"đoạn này hỏng sau {self.retries + 1} lần thử: {last}")

    def _credentials(self) -> Credentials:
        return self.tokens.get()

    @staticmethod
    def _concat_other(parts: list[bytes], out: Path, fmt: str) -> Path:
        if fmt == "wav":
            out = out.with_suffix(".wav")
            out.write_bytes(b"".join(parts))
            return out
        raise AudioError(
            "server trả PCM thô ở giữa batch — không ghép mù được. "
            "Chạy lại với max_chunk lớn hơn để đi một task duy nhất."
        )
