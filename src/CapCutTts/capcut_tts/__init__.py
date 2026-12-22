"""capcut_tts — gọi TTS của CapCut web client và xuất file audio.

    from capcut_tts import Synthesizer, SynthOptions
    Synthesizer().synth_text("Xin chào", Path("out.mp3"))

Đọc phụ đề:
    syn = Synthesizer(workers=2)
    res = syn.synth_srt(Path("video.srt"), Path("audio"), mode="track", fit=True)
    print(res.track, res.done, res.total)
"""

from __future__ import annotations

from .config import DEFAULT_SPEAKER, SAMPLE_RATE
from .engine import SrtResult, SynthOptions, Synthesizer
from .errors import (
    AudioError,
    CapCutError,
    SignatureError,
    TaskFailed,
    TokenError,
    TransportError,
)
from .srt import Cue, parse_srt, write_srt
from .token import Credentials, TokenProvider

__version__ = "1.1.0"

__all__ = [
    "Synthesizer",
    "SynthOptions",
    "SrtResult",
    "TokenProvider",
    "Credentials",
    "Cue",
    "parse_srt",
    "write_srt",
    "CapCutError",
    "SignatureError",
    "TokenError",
    "TransportError",
    "TaskFailed",
    "AudioError",
    "DEFAULT_SPEAKER",
    "SAMPLE_RATE",
    "__version__",
]
