"""Cắt văn bản thành đoạn vừa một task.

Task quá dài thì server cắt cụt hoặc báo lỗi, mà cắt theo độ dài thuần (slice cứng)
thì ra câu què, giọng đọc ngắt giữa từ. Nên cắt theo dấu câu trước, chỉ khi không
tìm được dấu nào gần cuối đoạn mới slice cứng.
"""

from __future__ import annotations

from . import config

__all__ = ["split_text"]

# Ưu tiên từ mạnh -> yếu. Gặp cái nào trước thì cắt ở đó.
_BOUNDARIES = ("\n\n", "\n", ". ", "! ", "? ", "; ", ": ", ", ", " ")


def _cut_point(chunk: str, limit: int, min_ratio: float) -> int:
    """Trả vị trí cắt trong `chunk` (<= limit), hoặc -1 nếu không có chỗ đẹp."""
    window = chunk[:limit]
    floor = int(limit * min_ratio)
    for sep in _BOUNDARIES:
        pos = window.rfind(sep)
        if pos >= floor:
            return pos + len(sep)
    return -1


def split_text(
    text: str,
    max_len: int = 400,
    min_ratio: float = 0.5,
) -> list[str]:
    """Chia `text` thành các đoạn <= max_len, ưu tiên ranh giới câu."""
    if max_len < 20:
        raise ValueError("max_len phải >= 20 ký tự")

    normalized = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not normalized:
        return []

    out: list[str] = []
    rest = normalized

    while len(rest) > max_len:
        cut = _cut_point(rest, max_len, min_ratio)
        if cut <= 0:
            cut = max_len          # không có dấu nào: cắt cứng, thà què còn hơn mất chữ
        piece = rest[:cut].strip()
        if piece:
            out.append(piece)
        rest = rest[cut:].strip()

    if rest:
        out.append(rest)
    return out
