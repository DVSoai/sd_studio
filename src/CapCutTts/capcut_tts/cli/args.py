"""Khai báo tham số dòng lệnh.

Tách khỏi phần thực thi để test được parser mà không chạy mạng.
"""

from __future__ import annotations

import argparse

from .. import __version__, config
from ..workerpool import MAX_WORKERS


def _add_common(p: argparse.ArgumentParser, *, retries: bool = False) -> None:
    p.add_argument("-s", "--speaker", default=config.DEFAULT_SPEAKER, help="id giọng, vd BV074_streaming")
    p.add_argument("--speed", type=float, default=1.0)
    p.add_argument("--pitch", type=float, default=0.0)
    p.add_argument("--volume", type=float, default=1.0)
    p.add_argument("--max-chunk", type=int, default=400, help="số ký tự tối đa mỗi task")
    p.add_argument(
        "-w", "--workers", type=int, default=1, choices=range(1, MAX_WORKERS + 1),
        metavar=f"{{1..{MAX_WORKERS}}}",
        help="số luồng chạy song song (tối đa %d)" % MAX_WORKERS,
    )
    if retries:
        p.add_argument("--retries", type=int, default=3)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="capcut-tts",
        description="Tổng hợp giọng nói qua CapCut web client và xuất file audio.",
    )
    p.add_argument("-v", "--version", action="version", version=f"capcut-tts {__version__}")
    p.add_argument("--log", default="info", choices=["debug", "info", "warn", "error", "quiet"])

    sub = p.add_subparsers(dest="cmd", required=True)

    # --- synth: một chuỗi ---
    s = sub.add_parser("synth", help="đọc một chuỗi và ghi ra file")
    s.add_argument("text", help="nội dung cần đọc")
    s.add_argument("-o", "--out", default="output.mp3")
    _add_common(s, retries=True)
    s.add_argument("--format", dest="out_format", choices=["source", "wav"], default="source")

    # --- file: đọc từ file text ---
    f = sub.add_parser("file", help="đọc nội dung từ file text")
    f.add_argument("path")
    f.add_argument("-o", "--out", default=None, help="mặc định: cùng tên với file gốc")
    _add_common(f, retries=True)
    f.add_argument("--format", dest="out_format", choices=["source", "wav"], default="source")

    # --- batch: mỗi dòng một file ---
    b = sub.add_parser("batch", help="mỗi dòng trong file -> một file audio")
    b.add_argument("path")
    b.add_argument("-d", "--out-dir", default="out")
    _add_common(b, retries=True)

    # --- srt: đọc theo phụ đề ---
    r = sub.add_parser("srt", help="đọc file .srt -> từng đoạn, hoặc một track khớp timeline")
    r.add_argument("path", help="file .srt")
    r.add_argument("-d", "--out-dir", default=None, help="mặc định: <tên file>_audio/")
    r.add_argument(
        "--mode", choices=["clip", "track"], default="track",
        help="clip = mỗi cue một file · track = một track khớp mốc thời gian (mặc định)",
    )
    r.add_argument("--fit", action="store_true", help="nén đoạn dài cho vừa ô timeline của nó")
    r.add_argument("--track-format", choices=["wav", "mp3"], default="wav")
    _add_common(r, retries=True)
    r.add_argument("--format", dest="out_format", choices=["source", "wav"], default="source")

    # --- voices ---
    v = sub.add_parser("voices", help="liệt kê giọng có trong danh mục")
    v.add_argument("--lang", default=None, help="ja | vi")

    # --- probe ---
    pr = sub.add_parser("probe", help="thử xem giọng nào còn dùng được")
    pr.add_argument("ids", nargs="+")

    # --- doctor ---
    sub.add_parser("doctor", help="tự kiểm tra môi trường và đường đi")

    # --- token ---
    t = sub.add_parser("token", help="chỉ lấy token và in thông tin đã che")
    t.add_argument("--json", action="store_true", help="in JSON gọn")

    return p
