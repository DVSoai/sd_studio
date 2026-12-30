"""Copy a relocatable SD Studio distribution, never a user profile or an entire checkout."""
from pathlib import Path
import os
import shutil
import sys
import tempfile
from stage_workers import ROOT,probe

RELEASE = ("SD Studio.exe","SDStudio.Services.exe","SDStudioRuntime","ComicOCR",
           "HongguoBridge","VideoPlugins","action-icons","sidebar-icons","platform-icons","assets",
           "SDGeminiQt","app-icon.ico","capcut-voice-catalog.json")
MODELS = ("whisper-base","whisper-small","whisper-medium","piper-vi","kokoro","vieneu","chatterbox",
          "ReviewVision","m2m100","manga-runtime","manga-detector","manga-ocr48","manga-lama")
DENY = {".git",".cache","__pycache__",".pytest_cache","cookies","cookies.txt","token","tokens.json",
        "credentials.json",".env","pyvenv.cfg","profiles","user data","login data","direct_url.json"}
EXCLUDE = {".pyc",".pdb",".log",".key",".hex",".rnc",".rcomic",".sdfast",".sdproject",".srt",".wav",
           ".mp4",".mov",".mkv",".sqlite",".sqlite3",".db",".lock",".tmp",".bak"}


def ignored(folder,names):
    skip = ["bin"] if Path(folder).name in {"worker-libs","site-packages","site"} else []
    for name in names:
        p = Path(folder)/name
        if name.lower() in DENY or p.suffix.lower() in EXCLUDE:
            skip.append(name)
        elif p.is_symlink() or p.is_junction():
            raise ValueError(f"Unresolved link in package: {p}")
    return skip


def pack():
    parent = ROOT/"bin/Portable"
    parent.mkdir(parents=True,exist_ok=True)
    out = parent/"SD Studio"
    if out.exists():
        raise FileExistsError("Move the previous distribution before rebuilding: "+str(out))
    tmp = Path(tempfile.mkdtemp(prefix="stage-",dir=parent))
    def add(rel):
        src,dst = ROOT/rel,tmp/rel
        if src.is_symlink() or src.is_junction():
            raise ValueError(src)
        if src.is_file():
            dst.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(src,dst)
        else:
            shutil.copytree(src,dst,ignore=ignored)
        print(rel,flush=True)
    for name in RELEASE:
        add(Path("bin/Release")/name)
    for name in ("workers","worker-libs","vieneu","local-tts312","llama"):
        add(Path("AI/runtime")/name)
    add("AI/voice-runtime/Lib/site-packages")
    for name in MODELS:
        if (ROOT/"AI/models"/name).is_dir():
            add(Path("AI/models")/name)
    for name in ("assets","src/CapCutTts","tools/yt-dlp.exe","tools/phantomjs.exe","tools/LICENSE.BSD",
                 "AI/comic_ocr.ps1","AI/detect_speech.py","AI/whisper_transcribe.py"):
        add(name)
    for folder in ("editor","qt_video"):
        for f in (ROOT/folder).iterdir():
            if f.is_file() and not f.name.startswith("test_") and (f.suffix==".py" or
                f.name in {"title_presets.json","music_presets.json","vieneu_voice_catalog.json",
                           "review_context_catalog.json","resource_catalog.json","manga_cpu_requirements.txt"}):
                add(f.relative_to(ROOT))
    (tmp/"Mo SD Studio.cmd").write_text('@echo off\nstart "" "%~dp0bin\\Release\\SD Studio.exe"\n',encoding="ascii")
    from stage_workers import copy_vc
    if (tmp/"AI/models/manga-runtime/python").is_dir():
        copy_vc(tmp/"AI/models/manga-runtime/python")
    shutil.copy2(ROOT/"tools/portable-readme.txt",tmp/"README.md")
    probe(tmp)
    tmp.rename(out)
    print(out)


if __name__=="__main__":
    pack()
