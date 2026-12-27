"""Exercise desktop routing without using the interactive user's download profile."""
import os
import time
from pathlib import Path
import tempfile
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from desktop_main import Desktop, RELEASE


def wait(until,timeout=45):
    deadline=time.monotonic()+timeout
    while not until():
        if time.monotonic()>deadline:
            raise AssertionError("Desktop timeout")
        app.processEvents()
        time.sleep(.02)


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as root:
        os.environ["SD_STUDIO_QT_VIDEO_TEST_STATE"]=root
        app=QApplication([])
        app.setQuitOnLastWindowClosed(False)
        shell=Desktop()
        shell.setAttribute(Qt.WA_DontShowOnScreen)
        shell.show()
        try:
            wait(lambda:shell.view)
            shell.nav["Tải video"].click()
            wait(lambda:shell.video.series)
            assert shell.video.exe==RELEASE/"SD Studio.exe"
            assert shell.video.source=="Hongguo"
            print("PASS desktop catalog",len(shell.video.series),flush=True)
            shell.dispatch("Kho")
            wait(lambda:not shell.library_dialog.loading)
            assert shell.library_dialog.isVisible()
            assert shell.library_dialog.root==Path(root)
            shell.library_dialog.reject()
            shell.agent.perform("open-library")
            wait(lambda:not shell.library_dialog.loading)
            assert shell.library_dialog.isVisible()
            shell.library_dialog.reject()
            shell.agent.perform("library-list")
            wait(lambda:not shell.agent.waiting)
            print("PASS desktop and AI MCP library",flush=True)
            wait(lambda:not shell.video.workers)
        finally:
            shell.close()
            wait(lambda:shell.ended)
