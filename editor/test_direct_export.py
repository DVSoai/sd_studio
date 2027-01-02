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

    def test_recover_split_and_resume(self):
        from export_journal import Journal, ExportProcessError
        from export_windows import render_windows, release_windows
        from timeline_render import stream_composite
        project = TimelineProject("split", width=96, height=64, fps=10)
        path = self.folder / "split.mp4"
        starts = []
        def render(*args):
            start, end = args[-2:]
            starts.append((start, end))
            if (start, end) == (50, 170):
                # Simulate a dead encoder at the pipe boundary, including the
                # unsigned Windows return code. The child only exits.
                import sys
                launch = subprocess.Popen
                def fail_encoder(cmd, **opts):
                    return launch([sys.executable, "-c", "import sys; sys.exit(-11)"], **opts)
                with patch("timeline_render.subprocess.Popen", side_effect=fail_encoder):
                    with self.assertRaises(ExportProcessError) as caught:
                        stream_composite(*args)
                self.assertTrue(caught.exception.recoverable)
                raise caught.exception
            if start == 110 and starts.count((110, 170)) == 1:
                raise CancelledError()
            # Give each frame its own gray value so a missing/duplicated frame
            # at a checkpoint cannot hide behind an unchanged total frame count.
            def counter(project, position, *_args, **_kwargs):
                from PySide6.QtGui import QImage, QColor
                index = round(position * project.fps / 1000)
                frame = QImage(project.width, project.height, QImage.Format_RGBA8888)
                frame.fill(QColor(index, index, index))
                return frame
            with patch("timeline_render.compose", side_effect=counter):
                stream_composite(*args)
        for first_try in (True, False):
            job = Journal(None, None, path, 17000)
            try:
                inputs = render_windows(job, project, [(0, 50), (50, 170)], self.ffmpeg,
                                        self.folder / "tmp", render, lambda *_: None)
                self.assertFalse(first_try)
                subprocess.run([self.ffmpeg, "-v", "error", *inputs, "-c:v", "libx264rgb", "-crf", "0", str(path)], check=True)
                raw = subprocess.check_output([self.ffmpeg, "-v", "error", "-xerror", "-i", str(path),
                                               "-pix_fmt", "rgb24", "-f", "rawvideo", "-"])
                self.assertEqual(len(raw), 96 * 64 * 3 * 170)
                self.assertEqual(raw[::96 * 64 * 3], bytes(range(170)))
            except CancelledError:
                self.assertTrue(first_try)
            finally:
                release_windows(job, not first_try)
        self.assertEqual(starts, [(0, 50), (50, 170), (50, 110), (110, 170), (110, 170)])
        self.assertFalse(list(self.folder.glob(".sd-export-*")))

    def test_recovery_limits(self):
        from export_journal import Journal, ExportStallError, ExportProcessError
        from export_windows import render_windows, release_windows, read_plan
        from unittest.mock import Mock
        project = TimelineProject("stall", width=96, height=64, fps=10)
        original = [(0, 20), (20, 30)]
        header = dict(version=1, total=30, fps=10, key="project")
        plan = self.folder / "plan.json"
        for bad in ([[0, 30]], [[0, 20], [21, 30]], [[False, 20], [20, 30]],
                    [[0, 20], [20, 20], [20, 30]], [[0, 20], [20, 31]], [[0, 20]]):
            plan.write_text(json.dumps(dict(header, intervals=bad, done={"bad": "hash"})), "utf8")
            self.assertEqual(read_plan(plan, original, header), (original, {}))
        for error, frames, count in ((ExportStallError(), 99, 1), (ExportStallError(), 1600, 4),
                                     (ExportProcessError(1, "bad filter"), 1600, 1),
                                     (OSError(28, "No space left on device"), 1600, 1)):
            job = Journal(None, None, self.folder / "x.mp4", 160000)
            render = Mock(side_effect=error)
            try:
                with self.assertRaises((RuntimeError, OSError)):
                    render_windows(job, project, [(0, frames)], self.ffmpeg,
                                   self.folder / "tmp", render, lambda *_: None)
                self.assertEqual(render.call_count, count)
            finally:
                release_windows(job, True)

    def test_compact_encoder_probe(self):
        from timeline_render import available_gpu_encoder, encoder_pixel_format
        from export_dialog import ExportDialog
        dlg = ExportDialog(None, self.project, self.folder / "auto.mp4", compact=True)
        opts = dlg.options()
        self.assertTrue(opts.prefer_gpu)
        dlg.load_settings({"prefer_gpu": False})
        self.assertFalse(dlg.options().prefer_gpu)
        dlg.reject()
        with patch("timeline_render.subprocess.run") as run:
            run.side_effect = [subprocess.CompletedProcess([], rc) for rc in (1, 0)]
            encoder = available_gpu_encoder(self.ffmpeg, self.project, ".mp4", opts)
            self.assertEqual(encoder[0], "h264_qsv")
            self.assertEqual(encoder_pixel_format(encoder), "nv12")
            for flag, value in [("-preset", "faster"), ("-bf", "0"), ("-look_ahead", "0")]:
                self.assertEqual(encoder[encoder.index(flag) + 1], value)
            run.reset_mock()
            run.side_effect = subprocess.TimeoutExpired("ffmpeg", 4)
            self.assertIsNone(available_gpu_encoder(self.ffmpeg, self.project, ".mp4", opts))
            self.assertEqual(run.call_count, 3)
            run.reset_mock()
            self.assertIsNone(available_gpu_encoder(self.ffmpeg, self.project, ".mp4", ExportOptions(crf=0)))
            run.assert_not_called()

    def test_gpu_failure_retries_on_cpu(self):
        path = self.folder / "fallback.mp4"
        events = []
        # Simulate hardware becoming unavailable after a successful probe.
        with patch("timeline_render.available_gpu_encoder", return_value=["unavailable_test_encoder"]):
            export_timeline(self.project, path, ExportOptions(prefer_gpu=True, fps=30),
                            update=lambda stage, pct, msg: events.append(msg))
        self.assertTrue(any(msg.endswith("unavailable_test_encoder") for msg in events))
        self.assertTrue(any(msg.endswith("libx264") for msg in events))
        data = json.loads(subprocess.check_output([self.probe, "-v", "error", "-count_frames", "-show_streams",
                                                   "-of", "json", str(path)]))
        self.assertEqual([s["codec_name"] for s in data["streams"]], ["h264", "aac"])
        self.assertEqual(int(data["streams"][0]["nb_read_frames"]), 60)

    def test_shifted_video_pts(self):
        # Matroska with AAC priming starts video roughly 21 ms after the audio clock.
        import numpy as np
        source = self.folder / "delayed.mkv"
        subprocess.run([self.ffmpeg, "-v", "error", "-i", self.clip.path, "-c", "copy", str(source)], check=True)
        p = TimelineProject("Nonzero video PTS")
        p.import_clip(source, None, 0)
        opts = ExportOptions(fps=30, prefer_gpu=False)
        fast = self.folder / "fast.mp4"
        painted = self.folder / "qt.mp4"
        messages = []
        export_timeline(p, fast, opts, update=lambda a,b,msg: messages.append(msg))
        self.assertTrue(any(m.startswith("FFmpeg ·") for m in messages))
        with patch("native_layers.build",return_value=None):
            export_timeline(p, painted, opts)

        def luma(path):
            raw = subprocess.check_output([self.ffmpeg, "-v","error","-i",str(path),"-pix_fmt","gray",
                                            "-f","rawvideo","pipe:1"])
            return np.frombuffer(raw, dtype=np.uint8).reshape(-1,180,320).astype(float)

        expected, actual = luma(fast), luma(painted)
        self.assertEqual(expected.shape, actual.shape)
        # A one-frame lag is most apparent in the moving region of testsrc2.
        difference = abs(actual-expected).mean(axis=(1,2))
        self.assertLess(difference.mean(), 2.0)
        self.assertLess(difference.max(), 4.0)

    def test_resume_windows(self):
        from PySide6.QtGui import QImage
        project = self.project
        photo = self.folder / "sample.png"
        image = QImage(64, 64, QImage.Format_RGB32)
        image.fill(0xff22aaaa)
        self.assertTrue(image.save(str(photo)))
        track = None
        for i in range(41):
            clip = project.import_clip(photo, track, i*80, adopt_canvas=False)
            track = project.find_track(clip.track)
            clip.duration = 80
        path = self.folder / "recovered.mp4"
        cancel = Event()
        logs = []

        def update(stage, percent, text):
            logs.append(text)
            if "Đã lưu đoạn 1/" in text:
                cancel.set()

        options = ExportOptions(fps=25, prefer_gpu=False)
        for _ in range(2):
            cancel.clear()
            with self.assertRaises(CancelledError):
                export_timeline(project, path, options, journal=True, update=update, cancel=cancel)
            self.assertFalse(path.exists())
            part = next(self.folder.glob(".sd-export-*/part-*.mkv"))
            if not _:
                part.write_bytes(b"broken")
        self.assertEqual(sum("Đã lưu đoạn 1/" in msg for msg in logs), 2)
        cancel.clear()
        export_timeline(project, path, options, journal=True, update=update, cancel=cancel)
        self.assertTrue(any("Khôi phục đoạn 1/" in msg for msg in logs))
        self.assertFalse(list(self.folder.glob(".sd-export-*")))
        report = subprocess.check_output([self.probe, "-v","error","-count_frames","-show_streams",
                                          "-of","json",str(path)])
        video, audio = json.loads(report)["streams"]
        self.assertEqual(int(video["nb_read_frames"]),82)
        self.assertEqual(audio["codec_type"],"audio")
        self.assertLess(abs(float(video["duration"])-float(audio["duration"])),.03)

    def test_source_cover_and_keys(self):
        from auto_subtitle_cover import band, cue_spans
        from keyframe_panel import scaled_keys
        from video_overlays import SubtitleCover
        clip = self.clip
        static = [(i, (.4,.8,.6,.88), "logo") for i in range(4)]
        self.assertIsNone(band(static))
        region = band([(i,box,str(i)) for i,box,_ in static])
        spans = cue_spans(clip,[(100, 300,"abc"),(400,501,"too short")])
        self.assertEqual(spans,[(100,300)])
        clip.cover = SubtitleCover(region, source_spans=spans)
        clip.set_key("x", 100, .35, "linear")
        clip.set_key("x", 800, .65, "linear")
        path = self.folder / "sample.sd"
        self.project.save(path)
        loaded = TimelineProject.load(path).clips[0]
        loaded.trim, loaded.speed, loaded.start = 100, 2, 2000
        self.assertTrue(loaded.cover.active_at(None,2000,loaded))
        self.assertFalse(loaded.cover.active_at(None,2100,loaded))
        repeated = scaled_keys(clip, loaded.keys, loaded.duration, 2)
        self.assertEqual([point["time"] for point in repeated["x"]],[.05,.4,1.05,1.4])
        with self.assertRaises(ValueError):
            scaled_keys(clip,{"x":[dict(time=0,value=900)]},1000)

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
        if suffix == ".mp4":
            self.assertIn(b"moof", path.read_bytes())
            self.assertIn("-frag_duration", commands[0])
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
