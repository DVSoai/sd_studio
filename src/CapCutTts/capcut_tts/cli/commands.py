"""Thực thi các lệnh CLI. Không logic nghiệp vụ — chỉ gọi xuống engine."""

from __future__ import annotations

import base64
import json
import logging
import shutil
import sys
import time
from pathlib import Path

from .. import __version__, config, speakers
from ..engine import SynthOptions, Synthesizer
from ..errors import CapCutError
from ..token import TokenProvider
from .args import build_parser

log = logging.getLogger("capcut_tts")


def _setup_logging(level: str) -> None:
    table = {
        "debug": logging.DEBUG,
        "info": logging.INFO,
        "warn": logging.WARNING,
        "error": logging.ERROR,
        "quiet": logging.CRITICAL + 1,
    }
    logging.basicConfig(
        level=table.get(level, logging.INFO),
        format="%(message)s",
        stream=sys.stderr,
    )


def _opts(a, *, out_format: str = "source") -> SynthOptions:
    return SynthOptions(
        speaker=speakers.resolve(getattr(a, "speaker", None)),
        pitch=getattr(a, "pitch", 0.0),
        speed=getattr(a, "speed", 1.0),
        volume=getattr(a, "volume", 1.0),
        max_chunk=getattr(a, "max_chunk", 400),
        out_format=out_format,
    )


def _synth(a) -> Synthesizer:
    return Synthesizer(
        retries=getattr(a, "retries", 3),
        workers=getattr(a, "workers", 1),
    )


# ---------------------------------------------------------------- commands


def cmd_synth(a) -> int:
    syn = _synth(a)
    out = Path(a.out)
    path = syn.synth_text(a.text, out, _opts(a, out_format=a.out_format))
    print(path)
    return 0


def cmd_file(a) -> int:
    src = Path(a.path)
    if not src.exists():
        print(f"không thấy file: {src}", file=sys.stderr)
        return 2
    out = Path(a.out) if a.out else src.with_suffix(".mp3")
    syn = _synth(a)
    path = syn.synth_text(src.read_text(encoding="utf-8"), out, _opts(a, out_format=a.out_format))
    print(path)
    return 0


def cmd_batch(a) -> int:
    src = Path(a.path)
    if not src.exists():
        print(f"không thấy file: {src}", file=sys.stderr)
        return 2
    lines = [ln for ln in src.read_text(encoding="utf-8").splitlines() if ln.strip()]
    syn = _synth(a)
    written = syn.synth_batch(lines, Path(a.out_dir), _opts(a), prefix="line")
    print(f"đã ghi {len(written)} file vào {a.out_dir}")
    return 0


def cmd_srt(a) -> int:
    src = Path(a.path)
    if not src.exists():
        print(f"không thấy file: {src}", file=sys.stderr)
        return 2

    out_dir = Path(a.out_dir) if a.out_dir else src.parent / f"{src.stem}_audio"
    syn = _synth(a)
    res = syn.synth_srt(
        src,
        out_dir,
        _opts(a, out_format=a.out_format),
        mode=a.mode,
        fit=a.fit,
        track_format=a.track_format,
    )

    print(f"{res.done}/{res.total} cue -> {out_dir}")
    if res.track:
        print(f"track: {res.track}  ({res.track.stat().st_size} byte)")
    if res.timeline_srt:
        print(f"timeline: {res.timeline_srt}")
    if res.overflow:
        shown = res.overflow[:5]
        print(
            f"\ncảnh báo: {len(res.overflow)} đoạn dài hơn ô timeline của nó"
            + ("" if a.fit else " — thêm --fit để nén lại cho khớp"),
            file=sys.stderr,
        )
        for idx, need, have in shown:
            print(f"  cue {idx}: cần {need:.2f}s, ô có {have:.2f}s", file=sys.stderr)
    if res.failed:
        print(f"\n{len(res.failed)} cue hỏng: {res.failed[:20]}", file=sys.stderr)
        return 1
    return 0


def cmd_voices(a) -> int:
    items = speakers.catalog_by_language(a.lang)
    for v in items:
        print(v.label)
    print(f"\n{len(items)} giọng trong danh mục. Mặc định: {speakers.DEFAULT}")
    return 0


def cmd_probe(a) -> int:
    syn = Synthesizer(min_interval=0.8, max_interval=1.4)
    bad = 0
    for vid in a.ids:
        ok, note = syn.probe_voice(speakers.resolve(vid))
        print(f"{'OK  ' if ok else 'FAIL'} {vid:<32} {note}")
        bad += 0 if ok else 1
    return 0 if bad == 0 else 1


def cmd_token(a) -> int:
    creds = TokenProvider().get()
    info = {
        "token_len": len(creds.token),
        "app_key_len": len(creds.app_key),
        "fetched_at": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(creds.fetched_at)),
    }
    claims = _jwt_claims(creds.token)
    if claims:
        info["claims"] = {
            k: claims.get(k)
            for k in ("app_id", "app_name", "account_id", "user_id", "exp", "iat")
            if k in claims
        }
        if "exp" in claims:
            info["expires_in_s"] = int(claims["exp"] - time.time())

    if a.json:
        print(json.dumps(info, ensure_ascii=False, indent=2))
    else:
        for k, v in info.items():
            print(f"{k:<14} {v}")
    return 0


def _jwt_claims(token: str) -> dict:
    try:
        part = token.split(".")[1]
        part += "=" * (-len(part) % 4)
        return json.loads(base64.urlsafe_b64decode(part))
    except Exception:
        return {}


def cmd_doctor(a) -> int:
    checks: list[tuple[str, bool, str]] = []

    checks.append(("python", sys.version_info >= (3, 9), sys.version.split()[0]))
    try:
        import websockets

        checks.append(("websockets", True, websockets.__version__))
    except Exception as exc:
        checks.append(("websockets", False, f"thiếu: {exc}"))

    ff = shutil.which("ffmpeg")
    checks.append(("ffmpeg", bool(ff), ff or "không có · chỉ xuất được mp3, không dùng --mode track"))

    try:
        from .. import srt as srt_mod

        demo = srt_mod.parse_srt("1\n00:00:01,000 --> 00:00:02,500\nxin chào\n")
        checks.append(("srt", len(demo) == 1 and demo[0].start == 1.0, "đọc được .srt"))
    except Exception as exc:
        checks.append(("srt", False, f"{type(exc).__name__}: {exc}"))

    try:
        creds = TokenProvider().get()
        ok = bool(creds.token and creds.app_key)
        checks.append(("token", ok, f"token {len(creds.token)} ký tự · app_key {len(creds.app_key)} ký tự"))
    except CapCutError as exc:
        checks.append(("token", False, str(exc)[:120]))

    if any(name == "token" and ok for name, ok, _ in checks):
        syn = Synthesizer()
        good, note = syn.probe_voice(speakers.DEFAULT)
        checks.append(("ws+tts", good, f"{speakers.DEFAULT} · {note}"))

    print(f"capcut-tts {__version__}\n")
    width = max(len(n) for n, _, _ in checks)
    for name, ok, note in checks:
        print(f"  {'✓' if ok else '✗'} {name:<{width}}  {note}")

    failed = [n for n, ok, _ in checks if not ok]
    print()
    if failed:
        print(f"còn {len(failed)} mục chưa đạt: {', '.join(failed)}")
        return 1
    print("tất cả đạt.")
    return 0


# ---------------------------------------------------------------- entry


def main(argv: list[str] | None = None) -> int:
    a = build_parser().parse_args(argv)
    _setup_logging(a.log)

    handlers = {
        "synth": cmd_synth,
        "file": cmd_file,
        "batch": cmd_batch,
        "srt": cmd_srt,
        "voices": cmd_voices,
        "probe": cmd_probe,
        "token": cmd_token,
        "doctor": cmd_doctor,
    }
    try:
        return handlers[a.cmd](a)
    except CapCutError as exc:
        print(f"lỗi: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("dừng bằng tay.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
