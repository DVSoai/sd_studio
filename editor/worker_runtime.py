"""Resolve SD Studio's isolated, relocatable interpreters. Never search Windows PATH."""
from pathlib import Path
import sys


def installation_root():
    if getattr(sys,"frozen",False):
        return Path(sys.executable).resolve().parents[2]
    return Path(__file__).resolve().parents[1]


def studio_exe():
    return installation_root()/"bin/Release/SD Studio.exe"


def worker_python(root=None, role="workers"):
    if role not in {"workers","vieneu","local-tts312"}:
        raise ValueError(role)
    frozen = getattr(sys, "frozen", False)
    if root is None:
        root = installation_root()
    exe = Path(root).resolve()/"AI/runtime"/role/"python.exe"
    if exe.is_file():
        return str(exe)
    if not frozen and role == "workers" and Path(sys.executable).name.lower() in {"python.exe","python","python3"}:
        return sys.executable
    raise FileNotFoundError(f"Thiếu bộ chạy {role}. Hãy chép đầy đủ thư mục SD Studio gồm AI, bin và editor. Thiếu {exe}")
