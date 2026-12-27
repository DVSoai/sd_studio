import base64
import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch
from threading import Event

from profile_store import Profile
from speech_jobs import SpeechJobs, Audio, reserve, transcript

ROOT = Path(__file__).resolve().parents[1]


class SpeechTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.events = []
        self.jobs = SpeechJobs(ROOT, Profile(ROOT, tmp.name), self.events.append)
        self.q = self.jobs.queues["speech"]

    def send(self, action, **kw):
        packet = json.dumps(dict(action=action, **kw)).encode()
        self.jobs.command("speech " + base64.b64encode(packet).decode())

    def wait(self):
        deadline = time.monotonic() + 4
        while self.q.busy and time.monotonic() < deadline:
            time.sleep(.01)
        self.assertFalse(self.q.busy)

    def test_capacity_and_retry(self):
        self.send("init")
        def add():
            self.send("add", text="Xin chào", srt=False, filename="demo",
                      folder=str(self.folder), format="WAV", source="google",
                      voice="google:vi", tuning=[100,100,0,0,0,0,0])
        for _ in range(6):
            add()
        self.assertIn("5 mục", self.events[-1]["speech"]["message"])
        self.assertEqual(len({j["output"] for j in self.q.jobs}), 5)
        with patch.object(Audio, "export", side_effect=[ValueError("test")] + [None]*5) as export:
            self.send("run")
            self.wait()
            self.assertEqual(self.q.count, 1)
            self.send("run")
            self.wait()
            self.assertEqual(self.q.count, 0)
            self.assertEqual(export.call_count, 6)
            self.assertEqual(export.call_args_list[0], export.call_args_list[-1])
        add()
        self.assertEqual(self.q.count, 1)
        self.send("remove", id=self.q.jobs[-1]["id"])
        self.assertEqual(self.q.count, 0)

    def test_stop_and_restart(self):
        started = Event()
        def run(audio):
            if not started.is_set():
                started.set()
                self.q.stop.wait(2)
            audio.check()
        self.q.add({"action":"add"}, "demo", self.folder/"q.wav", "", run)
        self.send("run")
        self.assertTrue(started.wait(2))
        self.send("stop")
        self.wait()
        self.assertEqual(self.q.jobs[0]["state"], "Đã dừng")
        self.send("run")
        self.wait()
        self.assertEqual(self.q.count, 0)

    def test_preserve_existing(self):
        path = self.folder/"demo.wav"
        path.write_bytes(b"old")
        self.assertEqual(reserve(path, "wav", []), self.folder/"demo (2).wav")
        self.assertEqual(path.read_bytes(), b"old")

    def test_translation_preserves_interval(self):
        audio = Audio(ROOT, self.jobs.profile)
        path = self.folder/"vi.srt"
        interval = "00:00:00,125 --> 00:00:02,480"
        def recognize(_, target, *args, **kwargs):
            target.write_text(f"1\n{interval}\nHello\n", encoding="utf8")
        audio.recognize = recognize
        audio.run = lambda *_: json.dumps(dict(lines=["Chào"], messages=[]))
        transcript(audio, dict(language="en",target="vi",model="base",source="demo.wav",
                               routes=[{"id":"google"}]), path, lambda **kw: None, False)
        self.assertIn(interval+"\nChào", path.read_text(encoding="utf-8-sig"))


if __name__ == "__main__":
    unittest.main()
