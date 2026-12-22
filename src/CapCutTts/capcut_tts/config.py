"""Hằng số giao thức của CapCut web client.

Đây là tầng thấp nhất — mọi module khác đọc từ đây, không tự hardcode.
Đổi domain / version ở đúng một chỗ.
"""

from __future__ import annotations

import os

# ---------------------------------------------------------------- endpoint

EDIT_API_BASE = os.getenv("CAPCUT_EDIT_API", "https://edit-api-sg.capcut.com")
EDIT_API_PREFIX = "/lv/v1"

TOKEN_PATH = EDIT_API_PREFIX + "/common/tts/token"      # POST, body rỗng
WS_URL = os.getenv(
    "CAPCUT_WS_URL",
    "wss://sami-sg1.byteintlapi.com/internal/api/v1/ws",
)

# ---------------------------------------------------------------- danh tính

APP_VERSION = "5.8.0"        # -> header Appvr
PLATFORM = "7"               # -> header Pf
SIGN_VERSION = "1"           # -> header Sign-Ver
APP_ID = "348188"            # -> payload.appid của StartTask
SAMPLE_RATE = 24000          # -> payload.rate
ORIGIN = "https://www.capcut.com"

# ---------------------------------------------------------------- chữ ký
#
# raw = prefix | pathname[-tail:] | platform | appVersion | deviceTime | tdid | suffix
#
# tdid mặc định rỗng NHƯNG hai dấu "|" phải còn. Thiếu một dấu là md5 sai,
# server trả ret=1014 "system busy" — nhìn như server lỗi nhưng thật ra là sai chữ ký.
SIGN_PREFIX = "9e2c"
SIGN_SUFFIX = "11ac"
SIGN_PATH_TAIL = 7

# ---------------------------------------------------------------- cache

TOKEN_TTL = int(os.getenv("CAPCUT_TOKEN_TTL", "600"))
TOKEN_REFRESH_MARGIN = 60      # refresh sớm chừng này giây trước khi hết hạn

# ---------------------------------------------------------------- mạng

HTTP_TIMEOUT = 25
WS_OPEN_TIMEOUT = 20
WS_TASK_TIMEOUT = 90           # một câu dài nhất được chờ chừng này
USER_AGENT = os.getenv(
    "CAPCUT_UA",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/146.0.0.0 Safari/537.36",
)

DEFAULT_SPEAKER = "BV016_streaming"
