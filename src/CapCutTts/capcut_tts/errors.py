"""Cây ngoại lệ. Mỗi lỗi phải nói được nó hỏng ở tầng nào."""

from __future__ import annotations


class CapCutError(Exception):
    """Gốc của mọi lỗi trong package."""


class SignatureError(CapCutError):
    """Tầng chữ ký md5 — sai layout, lệch đồng hồ."""


class TokenError(CapCutError):
    """Tầng token — ret != 0, thiếu field, 401."""


class TransportError(CapCutError):
    """Tầng WebSocket — không mở được, đứt giữa đường."""


class TaskFailed(CapCutError):
    """Server trả event TaskFailed."""

    def __init__(self, status_code: int | str, status_text: str, raw: str = ""):
        self.status_code = status_code
        self.status_text = status_text
        self.raw = raw
        super().__init__(f"TaskFailed {status_code}: {status_text}")


class AudioError(CapCutError):
    """Tầng audio — không nhận dạng được định dạng, buffer rỗng."""
