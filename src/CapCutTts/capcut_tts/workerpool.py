"""Tầng chạy song song — tối đa 2 worker, kết quả giữ nguyên thứ tự.

Vì sao phải có tầng riêng thay vì gọi ThreadPoolExecutor ở chỗ dùng:

    - Kết quả phải khớp thứ tự đầu vào. Ghép audio mà lệch thứ tự một đoạn là
      cả file sai, mà lỗi kiểu đó không báo gì cả — nghe mới biết.
    - Một worker chết thì phải dừng cả cụm, không để worker còn lại bắn tiếp.
      Bắn tiếp sau khi bị chặn là cách nhanh nhất để mất cả pool.
    - Giới hạn cứng 2 worker. Nhiều hơn không nhanh hơn (server bóp theo nhịp)
      mà chỉ làm tăng xác suất bị đánh dấu.
"""

from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Callable, Generic, Sequence, TypeVar

__all__ = ["MAX_WORKERS", "PoolResult", "run_ordered"]

T = TypeVar("T")
R = TypeVar("R")

MAX_WORKERS = 2


@dataclass
class PoolResult(Generic[R]):
    """Kết quả: `ok[i]` là kết quả thứ i, `errors[i]` là lỗi thứ i (nếu có)."""

    ok: list[R | None] = field(default_factory=list)
    errors: list[BaseException | None] = field(default_factory=list)
    skipped: list[bool] = field(default_factory=list)

    @property
    def failed_indexes(self) -> list[int]:
        return [i for i, e in enumerate(self.errors) if e is not None]

    @property
    def skipped_indexes(self) -> list[int]:
        return [i for i, s in enumerate(self.skipped) if s]

    @property
    def all_ok(self) -> bool:
        return not self.failed_indexes and not self.skipped_indexes

    @property
    def first_error(self) -> BaseException | None:
        idx = self.failed_indexes
        return self.errors[idx[0]] if idx else None


def run_ordered(
    items: Sequence[T],
    fn: Callable[[T, int], R],
    *,
    workers: int = 1,
) -> PoolResult[R]:
    """Chạy `fn(item, index)` cho từng item, giữ nguyên thứ tự kết quả.

    workers=1 -> chạy tuần tự, gọi thẳng (không tạo thread nào).
    workers>=2 -> tối đa MAX_WORKERS thread; một task ném lỗi là cả cụm dừng,
    các item chưa kịp chạy đánh dấu `skipped`.
    """
    n = len(items)
    res: PoolResult[R] = PoolResult(
        ok=[None] * n,
        errors=[None] * n,
        skipped=[False] * n,
    )
    if n == 0:
        return res

    workers = max(1, min(MAX_WORKERS, int(workers)))

    if workers == 1:
        try:
            for i, item in enumerate(items):
                res.ok[i] = fn(item, i)
        except BaseException as exc:            # noqa: BLE001 - chuyển nguyên lỗi ra ngoài
            res.errors[i] = exc
            for j in range(i + 1, n):
                res.skipped[j] = True
        return res

    stop = threading.Event()

    def work(i: int, item: T) -> None:
        if stop.is_set():
            res.skipped[i] = True
            return
        try:
            res.ok[i] = fn(item, i)
        except BaseException as exc:            # noqa: BLE001
            res.errors[i] = exc
            stop.set()                          # dừng cả cụm, đừng bắn tiếp

    with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="capcut-tts") as pool:
        futures = [pool.submit(work, i, item) for i, item in enumerate(items)]
        for fut in futures:
            try:
                fut.result()
            except BaseException:               # lỗi đã bắt trong work()
                pass
    return res
