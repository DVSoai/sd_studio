"""Stage an independent Windows x64 STT runtime. No drivers, models or user data."""
from pathlib import Path
import hashlib
import shutil
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
AI = ROOT / "AI"
RUNTIME = AI / "runtime"
DLLS = {
    "cublas64_12.dll": "52ce5ba0ec5327d39be6021f0f9362d2ed4d64d7206f9b5afc06398d827b8e82",
    "cublasLt64_12.dll": "71705a7cf0923f4ab034d0d2620bbfc989ff669ac3d79f868b7a7c597ca559c5",
}


def copy(source, target):
    shutil.copytree(source, target, dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "Scripts", "*.pth", "*.pdb"))


def stage(dest):
    target = dest.resolve() / "stt"
    lib = target / "lib"
    for req in ("stt-embedded/python.exe","stt-gpu/nvidia/cublas/bin", "stt-vad/onnxruntime"):
        if not (RUNTIME / req).exists():
            raise SystemExit(f"Missing {req}. Run tools/setup_whisper.ps1 before building.")
    copy(RUNTIME / "stt-embedded", target / "python")
    from stage_workers import copy_vc
    copy_vc(target / "python")
    copy(AI / "lib", lib)
    copy(RUNTIME / "stt-vad", lib)
    gpu = RUNTIME / "stt-gpu"
    package = lib / "nvidia/cublas"
    (package/"bin").mkdir(parents=True, exist_ok=True)
    for name, expected in DLLS.items():
        src = gpu / "nvidia/cublas/bin" / name
        with src.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != expected:
                raise SystemExit("Unexpected NVIDIA cuBLAS binary: "+name)
        shutil.copy2(src, package/"bin"/name)
    shutil.copy2(next(gpu.glob("nvidia_cublas_cu12-*.dist-info/licenses/License.txt")), package/"LICENSE.txt")
    shutil.copy2(AI / "detect_speech.py", target / "detect_speech.py")
    for name in ("review_transcribe.py", "subtitle_timing.py"):
        shutil.copy2(ROOT/"editor"/name, target/name)
    subprocess.run([target/"python/python.exe", "-I","-B","-X","utf8","-c",
        "import sys,types;sys.path.insert(0,sys.argv[1]);sys.modules['av']=types.ModuleType('av');"
        "import ctranslate2,numpy,onnxruntime;from faster_whisper import WhisperModel;"
        "from faster_whisper.vad import get_vad_model;get_vad_model();"
        "print('STT runtime ready',sys.version.split()[0],ctranslate2.__version__)",lib],check=True,timeout=60)


if __name__ == "__main__":
    stage(Path(sys.argv[1]))
