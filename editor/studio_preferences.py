import os
from pathlib import Path


def profile_home(local=None):
    return Path(local or os.environ["LOCALAPPDATA"])/"SD Studio"/"Profile"


def preference(name, default=""):
    root = os.environ.get("LOCALAPPDATA")
    if root:
        try:
            return (profile_home(root) / f"{name}.txt").read_text(encoding="utf-8-sig").strip()
        except OSError:
            pass
    return default


def voiceover_rate():
    try:
        return max(-10, min(10, int(preference("voiceover-rate"))))
    except ValueError:
        return 0


def dubbing_number(name, lower, upper, default):
    try:
        return max(lower, min(upper, int(preference(name))))
    except ValueError:
        return default
