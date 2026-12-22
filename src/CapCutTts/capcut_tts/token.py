"""Tầng 3b — lấy token + app_key, có cache.

Token là JWT, sống rất lâu (exp - iat ~ 24h) nhưng vẫn cache ngắn cho an toàn:
xài lại một token quá lâu là kiểu bị đánh dấu nhanh nhất.
"""

from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

from . import config, signature
from .errors import TokenError

__all__ = ["Credentials", "TokenProvider"]


@dataclass(frozen=True)
class Credentials:
    token: str
    app_key: str
    fetched_at: float

    @property
    def age(self) -> float:
        return time.time() - self.fetched_at


class TokenProvider:
    """Lấy + cache token. An toàn khi nhiều thread cùng gọi."""

    def __init__(self, ttl: int = config.TOKEN_TTL, tdid: str = ""):
        self._ttl = max(30, ttl)
        self._tdid = tdid
        self._lock = threading.Lock()
        self._creds: Credentials | None = None

    # ------------------------------------------------------------ public

    def get(self, *, force: bool = False) -> Credentials:
        with self._lock:
            if not force and self._fresh(self._creds):
                return self._creds            # type: ignore[return-value]
            self._creds = self._fetch()
            return self._creds

    def invalidate(self) -> None:
        with self._lock:
            self._creds = None

    def peek(self) -> Credentials | None:
        with self._lock:
            return self._creds

    # ------------------------------------------------------------ internals

    def _fresh(self, c: Credentials | None) -> bool:
        if c is None or not c.token or not c.app_key:
            return False
        return c.age < (self._ttl - config.TOKEN_REFRESH_MARGIN)

    def _fetch(self) -> Credentials:
        dt = signature.device_time()
        pathname = config.EDIT_API_PREFIX + "/common/tts/token"
        headers = {
            "Appvr": config.APP_VERSION,
            "Device-Time": dt,
            "Origin": config.ORIGIN,
            "Pf": config.PLATFORM,
            "Sign": signature.sign(pathname, dt, self._tdid),
            "Sign-Ver": config.SIGN_VERSION,
            "User-Agent": config.USER_AGENT,
        }
        url = config.EDIT_API_BASE + pathname
        req = urllib.request.Request(url, data=b"", method="POST", headers=headers)

        try:
            with urllib.request.urlopen(req, timeout=config.HTTP_TIMEOUT) as resp:
                body = resp.read()
        except urllib.error.HTTPError as exc:
            detail = exc.read()[:400].decode("utf-8", "replace")
            raise TokenError(f"HTTP {exc.code} từ token endpoint: {detail}") from exc
        except urllib.error.URLError as exc:
            raise TokenError(f"không gọi được token endpoint: {exc.reason}") from exc

        try:
            payload = json.loads(body.decode("utf-8"))
        except json.JSONDecodeError as exc:
            raise TokenError(f"token endpoint trả không phải JSON: {body[:200]!r}") from exc

        ret = str(payload.get("ret", ""))
        if ret != "0":
            # 1014 = sai chữ ký -> đừng retry mù, sửa sign trước
            hint = " (ret=1014 thường là chữ ký md5 sai layout hoặc lệch giờ)" if ret == "1014" else ""
            raise TokenError(
                f"token endpoint từ chối: ret={ret} errmsg={payload.get('errmsg')!r}{hint}"
            )

        data = payload.get("data") or {}
        token = data.get("token")
        app_key = data.get("app_key")
        if not token or not app_key:
            raise TokenError(f"response thiếu token/app_key: {sorted(data)}")

        return Credentials(token=token, app_key=app_key, fetched_at=time.time())
