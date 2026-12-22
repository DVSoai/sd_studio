"""Tầng thời gian — ghép tiếng lẻ thành một track khớp timeline phụ đề.

Dùng cho kiểu "đọc cả file .srt thành một bản lồng tiếng": mỗi cue được đọc
riêng, rồi đặt vào đúng mốc start của nó, chỗ trống chèn im lặng.

Vì sao giải mã về PCM thô rồi tự ghép thay vì để ffmpeg concat:
    - concat filter phải nạp cả danh sách đầu vào vào một lệnh, file vài trăm
      cue là lệnh dài quá giới hạn, hỏng giữa đường mà khó biết đoạn nào.
    - mình cần biết chính xác từng đoạn dài bao nhiêu giây để xử lý tràn
      timeline. Giải mã ra PCM là biết ngay, khỏi đoán.
    - ghép byte PCM rồi tự ghi header WAV là việc chắc chắn đúng, không phụ
      thuộc phiên bản ffmpeg.
"""

from __future__ import annotations

import shutil
import subprocess
import wave
from pathlib import Path

from . import config
from .errors import AudioError

__all__ = [
    "have_ffmpeg",
    "decode_pcm",
    "silence",
    "pcm_seconds",
    "write_wav",
    "speed_up",
    "encode_mp3",
]

BACKEND_WAV = "wav"


def have_ffmpeg() -> bool:
    return shutil.which("ffmpeg") is not None


def _run(args: list[str], what: str) -> None:
    proc = subprocess.run(args, capture_output=True)
    if proc.returncode != 0:
        raise AudioError(
            f"{what} thất bại: {proc.stderr.decode('utf-8', 'replace')[:400]}"
        )


def decode_pcm(src: Path, rate: int = config.SAMPLE_RATE) -> bytes:
    """Giải mã bất kỳ file audio -> PCM s16le mono @ rate. Cần ffmpeg."""
    if not have_ffmpeg():
        raise AudioError("không có ffmpeg nên không giải mã được để ghép timeline.")
    if not src.exists():
        raise AudioError(f"không thấy file nguồn: {src}")
    args = [
        "ffmpeg", "-v", "error", "-i", str(src),
        "-f", "s16le", "-acodec", "pcm_s16le",
        "-ac", "1", "-ar", str(rate), "-",
    ]
    proc = subprocess.run(args, capture_output=True)
    if proc.returncode != 0:
        raise AudioError(
            f"giải mã {src.name} thất bại: {proc.stderr.decode('utf-8', 'replace')[:300]}"
        )
    data = proc.stdout
    if len(data) % 2:
        data = data[:-1]
    return data


def pcm_seconds(pcm: bytes, rate: int = config.SAMPLE_RATE) -> float:
    return len(pcm) / 2.0 / float(rate)


def silence(seconds: float, rate: int = config.SAMPLE_RATE) -> bytes:
    """Im lặng đúng số giây, PCM s16le mono."""
    if seconds <= 0:
        return b""
    frames = int(round(seconds * rate))
    return b"\x00\x00" * frames


def write_wav(dst: Path, pcm: bytes, rate: int = config.SAMPLE_RATE) -> Path:
    if len(pcm) % 2:
        pcm = pcm[:-1]
    dst.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(dst), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(pcm)
    return dst


def speed_up(src: Path, factor: float, dst: Path) -> Path:
    """Nén đoạn dài cho vừa ô timeline. atempo chỉ nhận 0.5–2.0 nên phải xâu chuỗi."""
    if factor <= 1.001:
        shutil.copyfile(src, dst)
        return dst
    if not have_ffmpeg():
        raise AudioError("không có ffmpeg nên không nén được đoạn tràn timeline.")

    chain: list[str] = []
    rest = min(factor, 100.0)
    while rest > 2.0:
        chain.append("atempo=2.0")
        rest /= 2.0
    chain.append(f"atempo={rest:.4f}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    _run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(src),
         "-filter:a", ",".join(chain),
         "-ac", "1", "-ar", str(config.SAMPLE_RATE), str(dst)],
        f"nén {src.name}",
    )
    return dst


def encode_mp3(src_wav: Path, dst: Path, bitrate: str = "96k") -> Path:
    if not have_ffmpeg():
        raise AudioError("không có ffmpeg nên không xuất được mp3.")
    dst.parent.mkdir(parents=True, exist_ok=True)
    _run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(src_wav),
         "-codec:a", "libmp3lame", "-b:a", bitrate,
         "-ac", "1", "-ar", str(config.SAMPLE_RATE), str(dst)],
        "xuất mp3",
    )
    return dst
