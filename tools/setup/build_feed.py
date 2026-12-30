"""Build a signed SD Studio feed directly from the Release tree. Run on Windows."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import hashlib, json, os, sys, zipfile, tempfile
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PrivateFormat, NoEncryption

ROOT=Path(__file__).resolve().parents[2]
DIST=ROOT/"bin/Setup223"
sys.path.insert(0,str(ROOT/"tools"))
from pack_portable import RELEASE,ignored
FEED=DIST/"feed"
EXE="bin/Release/SD Studio.exe"
EXTRA={
 "vieneu":["AI/runtime/vieneu","AI/voice-runtime"],
 "local-tts312":["AI/runtime/local-tts312"],
 "vision":["AI/runtime/llama"],
 "cuda":["bin/Release/SDStudioRuntime/stt/lib/nvidia"],
}
def digest(file):
    with file.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def category(rel):
    if rel.startswith("AI/models/") or rel in ("README.md","Mo SD Studio.cmd"):
        return None
    for name,dirs in EXTRA.items():
        if any(rel.startswith(d+"/") for d in dirs):return name
    if rel==EXE or rel.startswith(("qt_video/","editor/")):return "studio"
    return "runtime"

def pack(item):
    name,files=item
    package_dir=FEED/("core" if name in ("studio","runtime") else "optional")
    package_dir.mkdir(exist_ok=True,parents=True)
    size=0
    listing={}
    with tempfile.NamedTemporaryFile(dir=package_dir,delete=False,suffix=".part") as f: tmp=Path(f.name)
    try:
        with zipfile.ZipFile(tmp,"w",zipfile.ZIP_DEFLATED,compresslevel=2) as archive:
            for file,rel in sorted(files):
                if file.is_symlink() or file.is_junction():raise ValueError(file)
                listing[rel]=[file.stat().st_size,digest(file)]
                size+=listing[rel][0]
                archive.write(file,rel)
        if not listing:raise ValueError(name)
        sha=digest(tmp)
        final=package_dir/(name+"-"+sha[:16]+".zip")
        tmp.replace(final)
        record=dict(path=final.relative_to(FEED).as_posix(),size=final.stat().st_size,
                    unpacked=size,sha256=sha,files=listing)
        (DIST/(name+".index")).write_text(json.dumps(record,separators=(",",":")),"utf8")
        print(name,len(files),record["size"],flush=True)
    finally:tmp.unlink(missing_ok=True)

def packages(names):
    jobs={n:[] for n in names}
    def include(f):
        rel=f.relative_to(ROOT).as_posix()
        group=category(rel)
        if group in jobs:jobs[group].append((f,rel))
    paths=[ROOT/"bin/Release"/n for n in RELEASE]
    paths.extend(ROOT/p for p in ("AI/runtime/workers","AI/runtime/worker-libs",
                 "AI/runtime/vieneu","AI/runtime/local-tts312","AI/runtime/llama",
                 "AI/voice-runtime/Lib/site-packages","assets","src/CapCutTts",
                 "tools/yt-dlp.exe","tools/phantomjs.exe","tools/LICENSE.BSD",
                 "AI/comic_ocr.ps1","AI/detect_speech.py","AI/whisper_transcribe.py"))
    for folder in paths:
        if folder.is_symlink() or folder.is_junction():raise ValueError(folder)
        if folder.is_file():
            include(folder)
            continue
        if not folder.is_dir():raise FileNotFoundError(folder)
        for base,dirs,files in os.walk(folder):
            d=Path(base)
            skip=set(ignored(base,dirs+files))
            dirs[:]=[n for n in dirs if n not in skip]
            for n in files:
                if n not in skip:include(d/n)
    for module in ("editor","qt_video"):
        for f in (ROOT/module).iterdir():
            if f.is_file() and not f.name.startswith("test_") and (f.suffix==".py" or
                f.name in {"title_presets.json","music_presets.json","vieneu_voice_catalog.json",
                           "review_context_catalog.json","resource_catalog.json","manga_cpu_requirements.txt"}):
                include(f)
    with ThreadPoolExecutor(3) as pool:list(pool.map(pack,jobs.items()))

def signing_key():
    import win32crypt
    path=Path(os.environ["LOCALAPPDATA"])/"SD Studio/BuildKeys/feed-ed25519.dpapi"
    if not path.exists():
        if (DIST/"publisher.pub").exists():raise RuntimeError("Missing publisher key")
        path.parent.mkdir(exist_ok=True,parents=True)
        raw=Ed25519PrivateKey.generate().private_bytes(Encoding.Raw,PrivateFormat.Raw,NoEncryption())
        with path.open("xb") as f:
            f.write(win32crypt.CryptProtectData(raw,"SD Studio build",None,None,None,1))
    key=Ed25519PrivateKey.from_private_bytes(win32crypt.CryptUnprotectData(path.read_bytes(),None,None,None,1)[1])
    public=key.public_key().public_bytes_raw()
    pin=DIST/"publisher.pub"
    if pin.exists() and pin.read_bytes()!=public:raise ValueError("Unexpected signing key")
    pin.write_bytes(public)
    return key

def sign(version):
    key=signing_key()
    groups={name:json.loads((DIST/(name+".index")).read_text("utf8")) for name in ("studio","runtime",*EXTRA)}
    for p in groups.values():
        if digest(FEED/p["path"])!=p["sha256"]:raise ValueError(p["path"])
    raw=json.dumps(dict(product="SD Studio",format=1,version=version,packages=groups),
                   separators=(",",":"),sort_keys=True).encode()
    data=key.sign(raw)+raw
    tmp=FEED/"release.part"
    tmp.write_bytes(data)
    tmp.replace(FEED/"release.signed")
    print(version,len(data))

if __name__=="__main__":
    DIST.mkdir(exist_ok=True,parents=True)
    if sys.argv[1]=="sign":sign(sys.argv[2])
    elif sys.argv[1]=="pin":signing_key()
    else:packages(sys.argv[1:])
