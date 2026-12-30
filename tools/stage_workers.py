"""Build isolated Qt workers and VieNeu using the verified embedded Python from setup_whisper."""
from pathlib import Path
import os
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / "AI/runtime"
SKIP = shutil.ignore_patterns("__pycache__", "*.pyc", "*.pdb")


def copy_vc(target):
    # App-local VC++ libraries shipped by Qt. Never ship a graphics driver.
    import PySide6
    qt = Path(PySide6.__file__).parent
    for filename in ("msvcp140.dll","msvcp140_1.dll","msvcp140_2.dll","concrt140.dll","vcomp140.dll"):
        if not (target/filename).exists():
            shutil.copy2(qt/filename,target/filename)


def stage():
    import PySide6
    import shiboken6
    if sys.version_info[:2] != (3,14):
        raise SystemExit("Build with Python 3.14 x64")
    base = RUNTIME/"stt-embedded"
    if not (base/"python314.zip").is_file():
        raise SystemExit("Run tools/setup_whisper.ps1 first.")
    if not (RUNTIME/"worker-libs/edge_tts").is_dir():
        raise SystemExit("Install tools/worker-requirements.txt into AI/runtime/worker-libs.")
    local = RUNTIME/"local-tts312"
    if (local/"python.exe").exists():
        copy_vc(local)
    for role in ("workers","vieneu"):
        dest = RUNTIME/role
        shutil.copytree(base,dest,dirs_exist_ok=True,ignore=SKIP)
        copy_vc(dest)
        paths = ["python314.zip",".","../../../editor","../../../qt_video"]
        if role == "workers":
            paths += ["../worker-libs","../worker-libs/win32","../worker-libs/win32/lib",
                      "../worker-libs/pythonwin","../../../bin/Release/ComicOCR/ocrdeps",
                      "../../../bin/Release/SDStudioRuntime/stt/lib"]
            qt = Path(PySide6.__file__).parent
            target = dest/"PySide6"
            target.mkdir(exist_ok=True)
            for file in qt.iterdir():
                if file.name=="__init__.py" or file.suffix.lower()==".dll" or file.stem in (
                    "QtCore","QtGui","QtWidgets","QtMultimedia","QtMultimediaWidgets","QtNetwork","QtSvg","QtOpenGL"):
                    if file.is_file() and file.suffix in (".py",".dll",".pyd"):
                        shutil.copy2(file,target/file.name)
            for group in ("platforms","styles","imageformats","multimedia","iconengines","tls","networkinformation"):
                shutil.copytree(qt/"plugins"/group,target/"plugins"/group,dirs_exist_ok=True,ignore=SKIP)
            shutil.copytree(Path(shiboken6.__file__).parent,dest/"shiboken6",dirs_exist_ok=True,ignore=SKIP)
            for info in qt.parent.glob("*.dist-info"):
                if info.name.lower().startswith(("pyside6","shiboken6")) and (info/"licenses").is_dir():
                    shutil.copytree(info/"licenses",dest/info.name/"licenses",dirs_exist_ok=True)
        else:
            paths.append("../../voice-runtime/Lib/site-packages")
        (dest/"python314._pth").write_text("\n".join(paths+["import site",""]),encoding="ascii")
        (dest/"sitecustomize.py").write_text('''import os, sys
from pathlib import Path
home = Path(sys.executable).resolve().parent
tools = home.parents[2]/"bin/Release/HongguoBridge"
os.environ["PATH"] = str(tools)+os.pathsep+os.environ.get("PATH","")
if (home/"PySide6").is_dir():
    os.environ["QT_PLUGIN_PATH"] = str(home/"PySide6/plugins")
    os.environ.pop("QT_QPA_PLATFORM_PLUGIN_PATH",None)
    _win = os.add_dll_directory(str(home.parent/"worker-libs/pywin32_system32"))
''',encoding="utf8")
        print("Staged",dest)


def probe(root):
    env = dict(os.environ,PATH=os.environ["SystemRoot"]+r"\System32;"+os.environ["SystemRoot"],
               PYTHONHOME="invalid",PYTHONPATH="invalid",QT_QPA_PLATFORM="offscreen",HF_HUB_OFFLINE="1")
    for name,code in [
        ("workers","import fast_worker,auto_worker,edge_tts,win32com.client,requests,cv2,ctranslate2,sentencepiece,piper;"
         "from PySide6.QtWidgets import QApplication;app=QApplication([]);import shutil;assert shutil.which('ffmpeg')"),
        ("vieneu","from vieneu import Vieneu;import soundfile,onnxruntime"),
        ("local-tts312","import sherpa_onnx,torch,torchaudio,sentencepiece")]:
        exe=root/"AI/runtime"/name/"python.exe"
        subprocess.run([exe,"-I","-B","-X","utf8","-c",code],cwd=root,env=env,check=True,timeout=120)
        print(name,"OK")


if __name__=="__main__":
    stage()
    if "--probe" in sys.argv:
        probe(ROOT)
