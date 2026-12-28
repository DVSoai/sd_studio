"""Integration checks using real FFmpeg, temporary media and the local Qt renderer."""
from concurrent.futures import CancelledError
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from threading import Event
import unittest
from unittest.mock import patch

from PySide6.QtWidgets import QApplication

from timeline_project import TimelineProject, ffmpeg_tool
from timeline_render import ExportOptions, export_timeline


class DirectExport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.ffmpeg = ffmpeg_tool("ffmpeg")
        cls.probe = ffmpeg_tool("ffprobe")

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        src = self.folder / "video test.mp4"
        subprocess.run([self.ffmpeg, "-v", "error", "-f", "lavfi", "-i",
                        "testsrc2=s=320x180:r=30:d=2", "-f", "lavfi", "-i",
                        "sine=f=330:d=2", "-c:v", "libx264", "-c:a", "aac", str(src)], check=True)
        self.project = TimelineProject("Test")
        self.clip = self.project.import_clip(src, None, 0)

    def check_export(self, options, suffix=".mp4", audio=True):
        path = self.folder / ("kết quả" + suffix)
        logs = []
        commands = []
        launch = subprocess.Popen

        def record(args, **kwargs):
            if "-max_muxing_queue_size" in args:
                commands.append(args)
                self.graph = Path(args[args.index("-/filter_complex") + 1]).read_text("utf8")
            return launch(args, **kwargs)

        with patch("timeline_render.subprocess.Popen", side_effect=record):
            export_timeline(self.project, path, options, journal=True,
                            update=lambda a,b,c: logs.append(c))
        self.assertEqual(1, len(commands), logs)
        self.assertFalse(any("dự phòng" in x for x in logs), logs)
        self.assertTrue(any("Direct 1-Pass" in x for x in logs))
        self.assertIn("[finalv]", commands[0])
        self.assertEqual(audio, "[out]" in commands[0])
        self.assertFalse(list(self.folder.glob(".rinachi-*")))
        report = subprocess.check_output([self.probe, "-v", "error", "-show_streams",
                                          "-of", "json", str(path)])
        streams = json.loads(report)["streams"]
        self.assertEqual(["video","audio"] if audio else ["video"], [s["codec_type"] for s in streams])
        for s in streams:
            if "duration" in s:
                self.assertAlmostEqual(self.project.duration / 1000, float(s["duration"]), delta=.04)
        subprocess.run([self.ffmpeg, "-v", "error", "-xerror", "-i", str(path), "-f", "null", "-"], check=True)
        return logs

    def test_metadata_and_checksum(self):
        self.check_export(ExportOptions(strip_metadata=False, checksums=True, write_uuid=True))
        self.assertTrue(list(self.folder.glob("*.checksums.txt")))

    def test_muted(self):
        self.check_export(ExportOptions(mute_source=True), audio=False)

    def test_qt_and_normalized_audio(self):
        with patch("native_layers.build", return_value=None):
            logs = self.check_export(ExportOptions(normalize_output=True, channels=2))
        self.assertTrue(any("Qt + FFmpeg" in x for x in logs))

    def test_page_gap_and_delayed_audio(self):
        from PySide6.QtGui import QImage
        from timeline_project import Clip, new_id
        img = QImage(320, 180, QImage.Format_RGB32)
        img.fill(0xffffffff)
        page = self.folder / "trang.png"
        self.assertTrue(img.save(str(page)))
        self.project.clips.clear()
        lane = self.project.add_track()
        voice = self.project.add_track()
        for pos in (0, 1000):
            self.project.clips.append(Clip(new_id(),lane.id,str(page),"image",500,pos))
            self.project.clips.append(Clip(new_id(),voice.id,self.clip.path,"audio",500,pos,has_audio=True))
        logs = self.check_export(ExportOptions(sample_rate=44100))
        self.assertTrue(any("Disk audio mix | 2 clips" in x for x in logs))
        self.assertFalse(any("Qt + FFmpeg" in x for x in logs))
        self.assertIn("anull[packed_audio]", self.graph)
        self.assertIn("atrim=duration=1.500000,asetpts=PTS-STARTPTS[silence]", self.graph)
        self.assertIn("[silence][packed_audio]amix=inputs=2:duration=first:dropout_transition=0:normalize=0", self.graph)
        self.assertEqual(2 + 2 * 2 + 3, len(self.graph.split(";")))
        self.assertTrue(any("9 nhánh" in x for x in logs))
        path = str(next(self.folder.glob("kết quả.mp4")))
        def samples(flags):
            return subprocess.check_output([self.ffmpeg, "-v", "error", "-i", path, *flags, "-f", "rawvideo", "-"])
        frames = samples(["-an", "-vf", "scale=1:1", "-pix_fmt", "gray"])
        self.assertGreater(frames[7], 240)
        self.assertLess(frames[22], 10)
        self.assertGreater(frames[37], 240)
        pcm = subprocess.check_output([self.ffmpeg, "-v", "error", "-i", path, "-vn", "-ar", "8000", "-ac", "1", "-f", "u8", "-"])
        self.assertGreater(max(pcm[800:3000]), 132)
        self.assertLessEqual(max(pcm[5000:7000]), 129)
        self.assertGreater(max(pcm[9000:11000]), 132)

    def test_short_voice_stereo_silence_tail(self):
        from timeline_project import Clip, new_id
        self.clip.muted = True
        voice = self.project.add_track()
        self.project.clips.append(Clip(new_id(), voice.id, self.clip.path, "audio", 750, 0, has_audio=True))
        self.check_export(ExportOptions(sample_rate=48000))
        self.assertNotIn("packed_audio", self.graph)
        self.assertIn("[silence][a0]amix=inputs=2:duration=first", self.graph)
        path = self.folder / "kết quả.mp4"
        stream = json.loads(subprocess.check_output([self.probe, "-v", "error", "-select_streams", "a",
                              "-show_streams", "-of", "json", str(path)]))["streams"][0]
        self.assertEqual((stream["channels"], stream["sample_rate"]), (2, "48000"))
        samples = subprocess.check_output([self.ffmpeg, "-v", "error", "-i", str(path),
                        "-vn", "-ar", "8000", "-ac", "1", "-f", "u8", "-"])
        self.assertGreater(max(samples[800:4000]), 132)
        self.assertLessEqual(max(samples[8000:15000]), 129)

    def test_webm(self):
        self.check_export(ExportOptions(sample_rate=48000), ".webm")

    def test_cancel_at_encoder(self):
        path = self.folder / "cancel.mp4"
        stop = Event()
        def cancel(stage, pct, msg):
            if "Direct 1-Pass" in msg:
                stop.set()
        with self.assertRaises(CancelledError):
            export_timeline(self.project, path, update=cancel, cancel=stop, journal=True)
        self.assertFalse(path.exists())
        self.assertFalse(list(self.folder.glob(".rinachi-*")))


if __name__ == "__main__":
    unittest.main()
