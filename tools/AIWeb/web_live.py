"""Opt-in live guest check. Run from the project after building Release."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

EXE = Path(__file__).resolve().parents[2]/"bin/Release/SD Studio.exe"


def probe(key, sample):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as directory:
        if sample:
            flag = "--translate-batch"
            job = dict(routes=[dict(id=key)], target="vi", name="Tiếng Việt",
                       rows=["Good morning.", "The blue train arrives at 9.", "Thank you for your help."])
        else:
            flag = "--ai-inference"
            job = dict(provider=key, prompt="Reply with exactly SD_OK")
        result = subprocess.run([EXE, flag], input=json.dumps(job).encode(), capture_output=True,
                                env=dict(os.environ, LOCALAPPDATA=directory), timeout=360)
        if result.returncode:
            print(key, result.stderr.decode(errors="replace")[:250])
            return False
        if sample:
            lines = json.loads(result.stdout)["lines"]
            print(key, lines)
            return len(lines)==len(job["rows"]) and all(s.strip() for s in lines) and lines!=job["rows"]
        ok = result.stdout.strip()==b"SD_OK"
        print(key, "OK" if ok else "Unexpected response")
        return ok


if __name__=="__main__":
    keys = ["gemini-web","chatgpt-web"]
    if sys.argv[1:] and sys.argv[1] in keys:
        keys = [sys.argv[1]]
    sys.exit(int(not all([probe(key, "sample" in sys.argv) for key in keys])))
