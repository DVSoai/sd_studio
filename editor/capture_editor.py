"""Render the embedded editor using Windows fonts, without changing a project."""
import argparse
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("video", type=Path)
    parser.add_argument("png", type=Path)
    parser.add_argument("--seconds", type=float, default=0)
    args = parser.parse_args()
    if not args.video.is_file() or args.png.suffix.lower() != ".png":
        parser.error("Chọn video có sẵn và đường dẫn ảnh PNG.")
    if sys.platform == "win32":
        os.environ["QT_QPA_PLATFORM"] = "windows"
    os.environ.setdefault("QT_FFMPEG_DECODING_HW_DEVICE_TYPES", ",")
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "qt_video"))
    os.environ["PATH"] = str(root / "bin/Release/HongguoBridge") + os.pathsep + os.environ["PATH"]
    from PySide6.QtWidgets import QApplication
    from PySide6.QtGui import QFontDatabase, QFontMetrics
    from PySide6.QtCore import Qt, QTimer
    from studio_editor import Editor, STYLE
    from timeline_project import TimelineProject

    app = QApplication([])
    app.setStyleSheet(STYLE)
    metrics = QFontMetrics(app.font())
    if not QFontDatabase.families() or not all(metrics.inFont(c) for c in "TiếngViệtĐồ"):
        raise RuntimeError("Qt thiếu phông tiếng Việt, dừng chụp để tránh ảnh ô vuông.")
    with TemporaryDirectory() as tmp:
        project = TimelineProject("Đối chiếu Edit Video 221", width=1920, height=1080, fps=30)
        src = args.video.resolve()
        clip = project.import_clip(src, None, 0, adopt_canvas=False)
        project.media[str(src)] = ["video", clip.duration]
        path = Path(tmp) / "sample.rncclone"
        project.save(path)
        window = Editor(path, project)
        window.host = type("CaptureHost", (), {"finish": lambda self: None})()
        window.set_embedded_layout()
        window.resize(1730, 956)
        window.setAttribute(Qt.WA_DontShowOnScreen)
        window.show()
        window.fit_embedded_workspace()
        QTimer.singleShot(500, lambda: window.seek(max(0, min(project.duration-1, round(args.seconds*1000)))))
        QTimer.singleShot(3000, app.quit)
        app.exec()
        saved = window.grab().save(str(args.png))
        window.dirty = False
        window.close()
        if not saved:
            raise OSError(args.png)


if __name__ == "__main__":
    main()
