"""Tầng 4 — transport WebSocket.

Một task = một kết nối:
    connect -> gửi StartTask -> nhận frame nhị phân (audio) tới TaskFinished -> đóng.

Không giữ socket lâu, không dùng lại kết nối giữa hai câu: server đóng cũng được, mà
một task hỏng không kéo task sau chết theo.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Callable

from . import config
from .errors import TaskFailed, TransportError

__all__ = ["SynthResult", "synthesize_once"]


@dataclass
class SynthResult:
    audio: bytes
    events: list[str] = field(default_factory=list)
    task_id: str = ""
    frames: int = 0

    @property
    def bytes_len(self) -> int:
        return len(self.audio)


def _build_message(text: str, speaker: str, creds, *, pitch: float, speed: float, volume: float) -> str:
    payload = {
        "text": text,
        "speaker": speaker,
        "pitch": pitch,
        "speed": speed,
        "volume": volume,
        "rate": config.SAMPLE_RATE,
        "appid": config.APP_ID,
    }
    return json.dumps(
        {
            "token": creds.token,
            "appkey": creds.app_key,
            "namespace": "TTS",
            "event": "StartTask",
            "payload": json.dumps(payload, ensure_ascii=False),
        },
        ensure_ascii=False,
    )


def synthesize_once(
    text: str,
    speaker: str,
    creds,
    *,
    pitch: float = 0.0,
    speed: float = 1.0,
    volume: float = 1.0,
    on_audio: Callable[[bytes], None] | None = None,
) -> SynthResult:
    """Chạy một task, trả toàn bộ audio đã ghép."""
    if not text or not text.strip():
        raise TransportError("text rỗng, không gửi task")

    try:
        from websockets.sync.client import connect as ws_connect
    except ImportError as exc:  # pragma: no cover - phụ thuộc môi trường
        raise TransportError(
            "thiếu thư viện websockets. Cài: pip install -r requirements.txt"
        ) from exc

    message = _build_message(text, speaker, creds, pitch=pitch, speed=speed, volume=volume)
    chunks: list[bytes] = []
    result = SynthResult(audio=b"")

    try:
        with ws_connect(
            config.WS_URL,
            open_timeout=config.WS_OPEN_TIMEOUT,
            close_timeout=5,
            max_size=None,
            ping_interval=None,          # server tự ping; mình ping thêm dễ bị đóng
        ) as ws:
            ws.send(message)

            while True:
                frame = ws.recv(timeout=config.WS_TASK_TIMEOUT)

                if isinstance(frame, (bytes, bytearray)):
                    piece = bytes(frame)
                    if piece:
                        chunks.append(piece)
                        result.frames += 1
                        if on_audio is not None:
                            on_audio(piece)
                    continue

                # frame text = sự kiện điều khiển
                event = ""
                try:
                    obj = json.loads(frame)
                    event = obj.get("event", "")
                    if not result.task_id:
                        result.task_id = obj.get("task_id", "") or ""
                except json.JSONDecodeError:
                    obj = {}

                if event:
                    result.events.append(event)

                if event == "TaskFinished":
                    break
                if event == "TaskFailed":
                    raise TaskFailed(
                        obj.get("status_code", "?"),
                        obj.get("status_text", ""),
                        raw=frame if isinstance(frame, str) else "",
                    )

    except TaskFailed:
        raise
    except TransportError:
        raise
    except Exception as exc:
        raise TransportError(f"WebSocket lỗi: {type(exc).__name__}: {exc}") from exc

    result.audio = b"".join(chunks)
    if not result.audio:
        raise TransportError(
            f"task xong nhưng không có audio (events={result.events}, task_id={result.task_id})"
        )
    return result
