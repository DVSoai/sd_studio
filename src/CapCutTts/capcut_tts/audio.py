"""Tầng audio — nhận dạng định dạng trả về rồi ghi ra file.

Server hiện trả MP3 (frame sync 0xFF 0xF3 / ID3). Nhưng đừng đoán: sniff trước,
vì đổi backend là nó lặng lẽ trả PCM, và ghi PCM thành .mp3 thì ra file rác
không mở được mà cũng không báo lỗi.
"""

from __future__ import annotations

import shutil
import struct
import subprocess
import tempfile
import wave
from pathlib import Path

from . import config
from .errors import AudioError

__all__ = ["sniff", "write_audio", "to_wav"]

_MP3_MAGICS = (b"ID3",)


def sniff(data: bytes) -> str:
    """"mp3" | "wav" | "pcm"."""
    if not data:
        raise AudioError("buffer audio rỗng")
    if data[:3] in _MP3_MAGICS:
        return "mp3"
    if len(data) > 1 and data[0] == 0xFF and (data[1] & 0xE0) == 0xE0:
        return "mp3"          # MPEG frame sync
    if data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        return "wav"
    return "pcm"              # mặc định: PCM s16le mono @ SAMPLE_RATE


def _write_pcm_wav(data: bytes, path: Path) -> None:
    if len(data) % 2:
        data = data[:-1]      # PCM 16-bit, byte lẻ là rác
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(config.SAMPLE_RATE)
        wf.writeframes(data)


def write_audio(data: bytes, path: Path) -> str:
    """Ghi đúng định dạng thật của `data`, bất kể đuôi file người dùng muốn."""
    fmt = sniff(data)
    path.parent.mkdir(parents=True, exist_ok=True)

    if fmt == "wav":
        path.write_bytes(data)
    elif fmt == "mp3":
        path.write_bytes(data)
    else:
        _write_pcm_wav(data, path)
    return fmt


def _have_ffmpeg() -> bool:
    return shutil.which("ffmpeg") is not None


def to_wav(src: Path, dst: Path) -> None:
    """Chuyển sang WAV 24k mono. Cần ffmpeg; không có thì báo rõ, không giả vờ thành công."""
    if not _have_ffmpeg():
        raise AudioError(
            "không có ffmpeg trong PATH nên không ép sang WAV được. "
            "Giữ nguyên file gốc (mp3) hoặc cài ffmpeg."
        )
    dst.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(src),
         "-ac", "1", "-ar", str(config.SAMPLE_RATE), str(dst)],
        capture_output=True,
    )
    if proc.returncode != 0 or not dst.exists() or dst.stat().st_size == 0:
        raise AudioError(f"ffmpeg chuyển WAV thất bại: {proc.stderr.decode('utf-8', 'replace')[:400]}")


def concat_mp3(parts: list[bytes], dst: Path) -> Path:
    """Ghép nhiều đoạn MP3 bằng cách nối byte thô (MP3 là stream độc lập từng frame)."""
    if not parts:
        raise AudioError("không có đoạn nào để ghép")
    dst.parent.mkdir(parents=True, exist_ok=True)
    with open(dst, "wb") as fh:
        for part in parts:
            fh.write(part)
    return dst
