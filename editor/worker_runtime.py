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
    if role != "workers" and not exe.is_file():
        ensure_component(root, role)
    if exe.is_file():
        return str(exe)
    if not frozen and role == "workers" and Path(sys.executable).name.lower() in {"python.exe","python","python3"}:
        return sys.executable
    raise FileNotFoundError(f"Thiếu bộ chạy {role}. Hãy chép đầy đủ thư mục SD Studio gồm AI, bin và editor. Thiếu {exe}")


def installed_launcher(root=None):
    app = Path(root or installation_root()).resolve()
    launcher = app.parent / "SD Studio.exe"
    if app.name == "app" and (app / ".release.signed").is_file() and launcher.is_file():
        return launcher
    return None


def ensure_component(root, name, progress=None):
    """Only the installed edition has a pinned updater. Portable already includes the runtimes."""
    import os
    import subprocess
    if name not in ("vieneu", "local-tts312", "vision", "cuda"):
        raise ValueError(name)
    launcher = installed_launcher(root)
    if launcher is None:
        return
    if progress:
        progress("Đang kiểm tra thư viện " + name + "…")
    env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")
    result = subprocess.run([str(launcher), "--component", name, "--silent"],
                            cwd=launcher.parent, env=env, creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:
        raise OSError("Không cài được thư viện " + name + ". Kiểm tra nguồn cập nhật hoặc thư mục feed/optional cạnh bộ cài SD Studio.")
