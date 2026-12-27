"""Test the Python speech engine used by the Qt pages."""
import sys
from pathlib import Path

root, sample, out = map(Path, sys.argv[1:])
sys.path.insert(0, str(root / "qt_video"))
from speech_engine import Audio, voice_rows
from profile_store import Profile

rows = voice_rows(r"2|00:00:06,000 --> 00:00:07,000|other||1|00:00:00,500 --> 00:00:04,500|{\an8}<b>A &amp; B</b>".replace("|", "\n"))
assert rows[0].text == "A & B"
with (out / "timeline.f32").open("w+b") as stream:
    stream.truncate(5 * 44100 * 8)
    Audio(root, Profile(root)).mix(stream, sample, rows[0], out, 5 * 44100)
    for offset in (0, 4500):
        stream.seek(offset * 44100 * 8 // 1000)
        assert stream.read(176400) == bytes(176400), "Silence outside cue changed"
