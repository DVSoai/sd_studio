"""Opt-in desktop/service integration test. Requires the built Windows services."""
import sys
import time
import tempfile
from profile_store import Profile
from pathlib import Path
import unittest
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from desktop_main import Desktop, SERVICE


@unittest.skipUnless(sys.platform == "win32" and SERVICE.exists(), "Build the services first")
class DesktopTest(unittest.TestCase):
    def wait(self, predicate, timeout=15):
        deadline = time.monotonic() + timeout
        while not predicate() and time.monotonic() < deadline:
            self.app.processEvents()
            time.sleep(.015)
        self.assertTrue(predicate())

    def test_pages(self):
        self.app = QApplication.instance() or QApplication([])
        self.app.setQuitOnLastWindowClosed(False)
        w = Desktop()
        w.setAttribute(Qt.WA_DontShowOnScreen)
        w.show()
        try:
            self.wait(lambda: w.view)
            self.assertIs(w.stack.currentWidget(), w.projects)
            print("Started", w.view["page"], flush=True)
            for name, attr in [("TTS","speech"), ("STT","recognition"), ("Phụ đề","captions"),
                               ("Auto","automation"), ("Dịch truyện","comic"),
                               ("Giọng clone","clones"), ("Edit Video","projects")]:
                w.nav[name].click()
                self.wait(lambda: w.stack.currentWidget() is getattr(w, attr, None))
                self.assertTrue(w.nav[name].isChecked())
                if attr == "speech":
                    self.wait(lambda: w.speech.data.get("catalog"))
                elif attr == "recognition":
                    self.wait(lambda: w.recognition.data.get("models"))
                elif attr == "captions":
                    self.wait(lambda: w.captions.lang.count() > 1)
                print(name, "OK", flush=True)
            w.dispatch("maximize")
            self.assertTrue(w.isMaximized())
            w.dispatch("maximize")
            self.assertFalse(w.isMaximized())
            w.fold()
            self.assertEqual(w.side.width(), 57)
            w.fold()
            self.assertEqual(w.side.width(), 190)
            w.open_settings()
            self.wait(lambda: getattr(w, "prefs", None) is not None)
            prefs=w.prefs
            with tempfile.TemporaryDirectory() as isolated:
                original=w.web_checks.profile
                w.web_checks.profile=Profile(SERVICE.parents[2],isolated)
                try:
                    for provider in ("gemini-web","chatgpt-web"):
                        prefs.inspect_session(provider,"99")
                        self.wait(lambda: prefs.sessions.get((provider,"99"))=="guest")
                finally:
                    w.web_checks.profile=original
            print("Web session signals OK",flush=True)
            prefs.nav.setCurrentRow(2)
            field=prefs.fields["comic-context-notes"]
            old=field[2]()
            field[3]("Thử giữ bản nháp")
            w.dispatch("settings-comic-resources")
            self.wait(lambda: hasattr(w, "resource_snapshot"), 45)
            self.assertEqual(len(w.resource_snapshot["entries"]),16)
            print("Ready", [e["id"] for e in w.resource_snapshot["entries"] if e["ready"]],flush=True)
            w.resource_center.reject()
            self.assertTrue(prefs.isVisible())
            self.assertEqual(field[2](),"Thử giữ bản nháp")
            with tempfile.TemporaryDirectory() as temp:
                saved=w.profile
                w.profile=Profile(SERVICE.parents[2],temp)
                w.profile.keys.update(saved.keys)
                w.profile.providers=saved.providers
                prefs.save.click()
                self.wait(lambda:not prefs.pending)
                self.assertEqual(w.profile.read("comic-context-notes"),"Thử giữ bản nháp",prefs.msg.text())
                self.assertFalse(prefs.diff())
                prefs.done(0)
                w.open_settings(2)
                self.wait(lambda: w.prefs is not None)
                self.assertEqual(w.prefs.fields["comic-context-notes"][2](),"Thử giữ bản nháp")
                w.prefs.done(0)
                w.profile=saved
            print("Settings OK", flush=True)
        finally:
            w.close()
            self.wait(lambda: w.ended)
            self.assertFalse(w.isVisible())


if __name__ == "__main__":
    unittest.main()
