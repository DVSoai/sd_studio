"""Tầng phụ đề — đọc .srt, giữ nguyên timecode, tách việc theo từng cue.

Không dính gì tới mạng. Đây là tầng thuần dữ liệu: vào chuỗi .srt, ra danh sách
Cue có start/end tính bằng giây. Mọi chỗ cần "đọc theo phụ đề" đều đi qua đây,
để chỉ có một chỗ hiểu định dạng là chỗ này.

Định dạng SRT có vài biến thể thực tế phải chịu được:
    - BOM ở đầu file (Windows hay ghi)
    - xuống dòng CRLF / CR
    - mốc thời gian dùng dấu phẩy hoặc dấu chấm (một số tool xuất dấu chấm)
    - khối có số thứ tự hoặc không có
    - dòng text nhiều dòng, có thẻ <i> </i> <b> hoặc {\an8}
    - dòng timecode có thêm toạ độ kiểu X1:040 X2:560 Y1:460 Y2:500
    - file có khối rác / khối trùng số thứ tự
"""

from __future__ import annotations

import re
from dataclasses import dataclass

__all__ = [
    "Cue",
    "parse_srt",
    "write_srt",
    "parse_time",
    "format_time",
    "plain_text",
]

_TS = re.compile(r"(\d{1,3}):([0-5]?\d):([0-5]?\d)[,.](\d{1,3})")
_TAG = re.compile(r"<[^>]{1,20}>|\{\\[^}]{1,40}\}")
_SPACES = re.compile(r"[ \t\u00a0]+")
_BOM = "\ufeff"


@dataclass(frozen=True)
class Cue:
    """Một dòng phụ đề. `start`/`end` là giây (float)."""

    index: int
    start: float
    end: float
    text: str = ""
    raw_text: str = ""          # nguyên văn, giữ thẻ trang trí để ghi lại

    @property
    def duration(self) -> float:
        return max(0.0, self.end - self.start)


# ------------------------------------------------------------------ thời gian


def parse_time(stamp: str) -> float:
    """'00:01:23,456' -> 83.456. Sai định dạng thì ValueError có nội dung rõ ràng."""
    m = _TS.search(stamp or "")
    if not m:
        raise ValueError(f"mốc thời gian không hợp lệ: {stamp!r}")
    hh, mm, ss, ms = m.groups()
    return int(hh) * 3600 + int(mm) * 60 + int(ss) + int(ms.ljust(3, "0")[:3]) / 1000.0


def format_time(seconds: float) -> str:
    """83.456 -> '00:01:23,456'. Luôn 9 ký tự theo chuẩn SRT."""
    if seconds < 0:
        seconds = 0.0
    total_ms = int(round(seconds * 1000))
    ms = total_ms % 1000
    total_s = total_ms // 1000
    ss = total_s % 60
    total_m = total_s // 60
    mm = total_m % 60
    hh = total_m // 60
    return f"{hh:02d}:{mm:02d}:{ss:02d},{ms:03d}"


def plain_text(raw: str) -> str:
    """Bỏ thẻ trang trí và gộp khoảng trắng — chữ đem đi đọc, không cần <i>."""
    txt = _TAG.sub("", raw or "")
    txt = txt.replace("\n", " ")
    txt = _SPACES.sub(" ", txt).strip()
    return txt


# ------------------------------------------------------------------ đọc


def _blocks(raw: str) -> list[list[str]]:
    text = raw.replace(_BOM, "").replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\n\x0b", "\n")
    out: list[list[str]] = []
    for block in re.split(r"\n[ \t]*\n", text.strip()):
        lines = [ln for ln in block.split("\n")]
        while lines and not lines[0].strip():
            lines.pop(0)
        while lines and not lines[-1].strip():
            lines.pop()
        if lines:
            out.append(lines)
    return out


def parse_srt(raw: str) -> list[Cue]:
    """Phân tích .srt. Khối nào không có timecode thì bỏ qua, không làm chết cả file."""
    cues: list[Cue] = []
    for lines in _blocks(raw):
        idx: int | None = None
        if lines and re.fullmatch(r"\s*\d+\s*", lines[0]):
            idx = int(lines[0].strip())
            lines = lines[1:]
        if not lines or "-->" not in lines[0]:
            # một số file đặt số thứ tự sau timecode; thử dò dòng đầu tiên có mũi tên
            arrow_at = next((i for i, ln in enumerate(lines) if "-->" in ln), None)
            if arrow_at is None:
                continue
            lines = lines[arrow_at:]
        left, right = lines[0].split("-->", 1)
        try:
            start = parse_time(left)
            end = parse_time(right)
        except ValueError:
            continue

        body = "\n".join(lines[1:]).strip()
        plain = plain_text(body)
        if not plain:
            continue
        if end <= start:
            end = start + 0.001          # file lỗi: giữ cue nhưng không cho âm lượng

        cues.append(
            Cue(
                index=idx if idx is not None else len(cues) + 1,
                start=start,
                end=end,
                text=plain,
                raw_text=body,
            )
        )
    return cues


def write_srt(cues: list[Cue], *, keep_raw: bool = False) -> str:
    """Ghi lại thành .srt chuẩn (dùng để xuất timeline đã khớp sau khi ghép tiếng)."""
    parts: list[str] = []
    for i, cue in enumerate(cues, 1):
        body = cue.raw_text if (keep_raw and cue.raw_text) else cue.text
        parts.append(
            f"{i}\n{format_time(cue.start)} --> {format_time(cue.end)}\n{body}\n"
        )
    return "\n".join(parts)
