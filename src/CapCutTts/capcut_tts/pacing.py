"""Nhịp chạy + backoff.

Bắn liên tiếp là cách nhanh nhất để mất cả pool: server không khoá theo IP mà theo
nhịp. Nên mọi request trong package đi qua đây, không chỗ nào tự gọi thẳng.
"""

from __future__ import annotations

import random
import time

from .errors import TaskFailed, TokenError, TransportError

__all__ = ["Pacer", "is_retryable", "backoff_delay"]


def is_retryable(exc: BaseException) -> bool:
    """Lỗi nào đáng thử lại. 401/403 và TaskFailed thì không."""
    if isinstance(exc, TransportError):
        return True
    if isinstance(exc, TokenError):
        msg = str(exc)
        # 1014 = sai chữ ký -> thử lại chỉ tốn thời gian
        if "ret=1014" in msg:
            return False
        return True
    if isinstance(exc, TaskFailed):
        return False
    return False


def backoff_delay(attempt: int, base: float = 2.0, cap: float = 30.0) -> float:
    """2s, 4s, 8s ... cộng jitter để nhiều worker không dồn cùng lúc."""
    raw = min(cap, base * (2 ** attempt))
    return raw + random.uniform(0, raw * 0.25)


class Pacer:
    """Giữ khoảng cách tối thiểu giữa hai task + đếm lỗi liên tiếp."""

    def __init__(self, min_interval: float = 0.6, max_interval: float = 1.2):
        self._min = min_interval
        self._max = max(min_interval, max_interval)
        self._last = 0.0
        self.consecutive_failures = 0

    def wait(self) -> None:
        gap = random.uniform(self._min, self._max)
        elapsed = time.monotonic() - self._last
        if elapsed < gap:
            time.sleep(gap - elapsed)
        self._last = time.monotonic()

    def ok(self) -> None:
        self.consecutive_failures = 0

    def fail(self) -> int:
        self.consecutive_failures += 1
        return self.consecutive_failures

    @property
    def tripped(self) -> bool:
        """Quá nhiều lỗi liên tiếp -> caller nên dừng hẳn, không phải chờ."""
        return self.consecutive_failures >= 5
