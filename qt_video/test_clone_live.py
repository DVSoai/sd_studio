"""Exercise the local clone library and TTS using an isolated synthetic reference."""
from pathlib import Path
import sys
import tempfile
import wave
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
import voice_profiles as vp
from profile_store import Profile
from speech_jobs import SpeechJobs, Audio
from studio_workspace import Workspace
from video_page import VideoPage


def run(source, target):
    app = QApplication.instance() or QApplication([])
    root = Path(__file__).resolve().parents[1]
    release = root/"bin/Release"
    exe = release/"SD Studio.exe"
    w = Workspace(VideoPage(exe), release/"action-icons", exe)
    w.setAttribute(Qt.WA_DontShowOnScreen)
    with tempfile.TemporaryDirectory() as tmp:
        profile = Profile(root, Path(tmp).resolve())
        vp.ROOT = profile.ini.parent/"TTS/create voice"
        w.receive_state(dict(page="Giọng clone", editor=False, assistant=True, maximized=False))
        v = w.clones
        v.use(source)
        v.name.setText("Mẫu kiểm thử")
        v.commit()
        assert v.job.waitForFinished(30000), v.note.text()
        app.processEvents()
        assert v.current and v.current.is_relative_to(vp.ROOT), v.note.text()
        v.name.setText("Đổi tên")
        v.commit()
        jobs = SpeechJobs(root, profile, lambda _: None)
        jobs.init_tts()
        assert jobs.data["catalog"]["profile"] == [[str(v.current), "Đổi tên"]]
        options = jobs.voice("profile", str(v.current))
        assert options["reference"] == str(v.current)
        Audio(root, profile).export(dict(options, text="Đây là câu thử giọng trên máy.", tuning=[100,100,0,0,0,0,0]),target)
        with wave.open(str(target)) as wav:
            assert wav.getnframes() and any(wav.readframes(wav.getnframes()))
            print("PASS",target,wav.getnframes()/wav.getframerate())


if __name__ == "__main__":
    run(*[Path(p).resolve() for p in sys.argv[1:]])
