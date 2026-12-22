"""Danh mục giọng + kiểm tra giọng nào còn dùng được.

Danh sách này là dữ liệu tĩnh server công bố kèm web client. Nó KHÔNG phải danh sách
đầy đủ: server có thêm giọng không nằm trong file của client. Vì vậy luôn cho phép
truyền id thô, và có hàm probe để tự kiểm tra trước khi đem vào batch dài.
"""

from __future__ import annotations

from dataclasses import dataclass

from . import config

__all__ = ["Voice", "CATALOG", "DEFAULT", "find", "resolve", "catalog_by_language"]


@dataclass(frozen=True)
class Voice:
    id: str
    title: str
    language: str
    note: str = ""

    @property
    def label(self) -> str:
        return f"{self.id:<34} {self.language:<3} {self.title:<18} {self.note}".rstrip()


DEFAULT = config.DEFAULT_SPEAKER

CATALOG: tuple[Voice, ...] = (
    # --- tiếng Nhật (bộ client công bố) ---
    Voice("BV525_streaming", "謎1 男子1", "ja", "nam"),
    Voice("BV528_streaming", "謎2 坊や", "ja", "nam trẻ"),
    Voice("BV017_streaming", "カワボ", "ja", "nữ dễ thương"),
    Voice("BV016_streaming", "お姉さん", "ja", "nữ · mặc định"),
    Voice("BV023_streaming", "少女", "ja", "nữ thiếu nữ"),
    Voice("BV024_streaming", "女子", "ja", "nữ"),
    Voice("BV018_streaming", "男子2", "ja", "nam"),
    Voice("BV523_streaming", "坊ちゃん", "ja", "nam nhỏ"),
    Voice("BV521_streaming", "女子", "ja", "nữ"),
    Voice("BV522_streaming", "女子アナ", "ja", "nữ MC"),
    Voice("BV524_streaming", "男性アナ", "ja", "nam MC"),
    Voice("BV520_streaming", "元気ロリ", "ja", "nữ nhí"),
    # --- tiếng Việt (đã chạy thật qua WS) ---
    Voice("BV074_streaming", "Giọng nữ Việt", "vi", "nữ"),
    Voice("BV075_streaming", "Giọng nam Việt", "vi", "nam"),
)


def find(voice_id: str) -> Voice | None:
    for v in CATALOG:
        if v.id == voice_id:
            return v
    return None


def resolve(voice_id: str | None) -> str:
    """Chuẩn hoá id: rỗng -> mặc định; có trong catalog -> id chuẩn; lạ -> giữ nguyên."""
    if not voice_id:
        return DEFAULT
    v = find(voice_id)
    return v.id if v else voice_id.strip()


def catalog_by_language(lang: str | None = None) -> list[Voice]:
    if not lang:
        return list(CATALOG)
    return [v for v in CATALOG if v.language.lower() == lang.lower()]
