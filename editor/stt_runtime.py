"""Resolve the isolated Whisper runtime independently of Python on PATH."""
from pathlib import Path
import sys


def whisper_runtime(project):
    project = Path(project)
    if getattr(sys, "frozen", False):
        runtime = Path(sys.executable).parent / "SDStudioRuntime" / "stt"
    else:
        runtime = project / "bin/Release/SDStudioRuntime/stt"
    embedded = runtime / "python/python.exe"
    if embedded.is_file() and (runtime / "review_transcribe.py").is_file():
        return embedded, runtime / "review_transcribe.py", runtime
    ai = project / "AI"
    exe = ai / "runtime/stt-embedded/python.exe"
    if not exe.is_file():
        exe = ai / "runtime/python/python.exe"
    if not exe.is_file():
        raise FileNotFoundError("Thiếu runtime Whisper. Hãy cài lại bộ STT của SD Studio.")
    return exe, project / "editor/review_transcribe.py", ai
