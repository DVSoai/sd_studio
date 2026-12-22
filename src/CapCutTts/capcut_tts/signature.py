"""Tầng 3a — chữ ký md5 cho edit-api.

Layout (không được "tối ưu"):
    md5( prefix | pathname[-7:] | platform | appVersion | deviceTime | tdid | suffix )

tdid = "" mặc định, nhưng dấu "|" quanh nó vẫn phải giữ nguyên.
"""

from __future__ import annotations

import hashlib
import time

from . import config
from .errors import SignatureError

__all__ = ["device_time", "raw_signable", "sign"]


def device_time(now: float | None = None) -> str:
    """Unix giây dạng chuỗi — server so với đồng hồ của nó, lệch > 5 phút là chết."""
    return str(int(now if now is not None else time.time()))


def raw_signable(pathname: str, dt: str, tdid: str = "") -> str:
    """Chuỗi thô trước khi băm. Tách riêng để test so được từng ký tự."""
    tail = pathname[-config.SIGN_PATH_TAIL :]
    if len(tail) < config.SIGN_PATH_TAIL:
        raise SignatureError(f"pathname quá ngắn để lấy {config.SIGN_PATH_TAIL} ký tự đuôi: {pathname!r}")
    return (
        f"{config.SIGN_PREFIX}|{tail}|{config.PLATFORM}|{config.APP_VERSION}"
        f"|{dt}|{tdid}|{config.SIGN_SUFFIX}"
    )


def sign(pathname: str, dt: str, tdid: str = "") -> str:
    """Trả md5 hex chữ thường."""
    raw = raw_signable(pathname, dt, tdid)
    return hashlib.md5(raw.encode("utf-8")).hexdigest().lower()
