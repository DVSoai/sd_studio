"""Regression cases for the Fast Edit and Edit Video 221 comparison."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from timeline_project import TimelineProject, Motion
from video_overlays import SubtitleCover
from export_journal import progress_point, output_size


class Audit221(unittest.TestCase):
    def setUp(self):
        self.p = TimelineProject("Audit")
        self.first = self.p.add_track()
        self.second = self.p.add_track()

    def new(self, lane, start, length=1000):
        return self.p.add_text("X", "Segoe UI", "#ffffff", length, lane, start)

    def test_layer_icons_describe_next_action(self):
        from studio_editor import layer_actions
        for enabled in (False, True):
            track = SimpleNamespace(locked=enabled, visible=not enabled, muted=enabled)
            actions = layer_actions(track)
            self.assertEqual([row[1] for row in actions],
                             ["unlock", "eye", "volume"] if enabled else ["lock", "hidden", "mute"])
            self.assertEqual([row[3] for row in actions], [enabled]*3)

    def test_ripple_multiple_lanes(self):
        a = self.new(self.first, 500)
        b = self.new(self.first, 1800)
        c = self.new(self.second, 1500)
        d = self.new(self.p.add_track(), 1500)
        self.p.find_track(d.track).locked = True
        self.p.ripple_delete(a)
        self.assertEqual({x.id:x.start for x in self.p.clips}, {b.id:800,c.id:500,d.id:1500})

    def test_crossing_collision_no_partial_delete(self):
        a = self.new(self.first, 500)
        self.new(self.second, 0)
        self.new(self.second, 1500)
        with self.assertRaises(ValueError):
            self.p.ripple_delete(a)
        self.assertEqual([c.start for c in self.p.clips], [500,0,1500])

    def test_split_deep(self):
        a = self.new(self.first, 0)
        a.link_group = "linked"
        a.visual_effects = {"filter":{"amount":1}}
        a.motions = [Motion("fade_in", 0, 800)]
        b = self.p.split(a, 400)
        b.visual_effects["filter"]["amount"] = 5
        b.motions[0].params["test"] = 1
        self.assertEqual(a.visual_effects["filter"]["amount"],1)
        self.assertNotIn("test", a.motions[0].params)
        self.assertEqual((a.link_group, b.link_group), ("linked",""))

    def test_trim_speed_and_media_limit(self):
        a = self.new(self.first, 1000)
        a.kind, a.trim, a.speed, a.path = "video", 600, 2, "x.mp4"
        b = self.p.trimmed_clip(a, "before", 0)
        self.assertEqual((b.start,b.end,b.trim,b.id), (700,2000,0,a.id))
        with patch("timeline_project.probe",return_value=("video",3000)):
            b = self.p.trimmed_clip(a, "after", 3200)
        self.assertEqual(b.end,2200)
        self.assertEqual(self.p.trim_boundary(a,"before",1999),1900)

    def test_trim_neighbors_and_lock(self):
        self.new(self.first, 0)
        a = self.new(self.first, 1200)
        self.new(self.first, 2400)
        self.assertEqual(self.p.trim_boundary(a,"before",1),1000)
        self.assertEqual(self.p.trim_boundary(a,"after",4000),2400)
        self.first.locked = True
        self.assertIsNone(self.p.trimmed_clip(a,"before",0))

    def test_trim_curve_offset(self):
        a = self.new(self.first, 1000)
        a.keys = {"x":[dict(time=0.,value=.2),dict(time=1.,value=.8)]}
        b = self.p.trimmed_clip(a, "before", 1500)
        self.assertAlmostEqual(b.keys["x"][0]["value"],.5)
        b = self.p.trimmed_clip(a, "before", 500)
        self.assertEqual([v["time"] for v in b.keys["x"]],[.5,1.5])

    def test_cover_track_deleted(self):
        a = self.new(self.first,0)
        a.cover = SubtitleCover(track_id=self.second.id,source_spans=[(0,100)])
        self.p.subtitle_cover = SubtitleCover(track_id=self.second.id)
        self.p.tracks.remove(self.second)
        self.assertFalse(self.p.subtitle_cover.active_at(self.p,10))
        self.p.detach_cover_track(self.second.id)
        self.assertIsNone(self.p.subtitle_cover)
        self.assertEqual(a.cover.track_id,"")
        self.assertTrue(a.cover.active_at(self.p,50,a))
        self.assertFalse(a.cover.active_at(self.p,100,a))

    def test_watchdog_timestamps(self):
        self.assertEqual(progress_point(dict(out_time_ms="1250000",frame="10")), (10,1250000,0))
        self.assertEqual(progress_point(dict(out_time_us="N/A",out_time="00:01:03.250",total_size="30")), (0,63250000,30))
        self.assertEqual(progress_point(dict(frame="N/A",out_time="N/A")), (0,0,0))

    def test_watchdog_output_file(self):
        with TemporaryDirectory() as folder:
            f = Path(folder)/"out"
            process = SimpleNamespace(args=["ffmpeg",f])
            self.assertEqual(output_size(process),0)
            f.write_bytes(b"123")
            self.assertEqual(output_size(process),3)

    def test_no_objects(self):
        import fast_worker
        with self.assertRaisesRegex(ValueError, "Timeline"):
            fast_worker.process(dict(source=__file__,options=dict(voice=False,subtitles=False,showVideo=False)))

    def test_rnc_layer_flags(self):
        from fast_edit import FastEdit
        cfg = dict(video_enabled=False, narration_enabled=False, subtitles=True)
        obj = dict(kind="rinachi-fast-edit", version=1, title="Audit",
                   records=[dict(path="test.mp4",config=cfg)])
        with TemporaryDirectory() as folder, patch("fast_edit.state_folder",return_value=Path(folder)), patch("fast_edit.home",return_value=Path(folder)):
            record = FastEdit.import_rnc(None,obj)["records"][0]
        self.assertFalse(record["options"]["showVideo"])
        self.assertFalse(record["options"]["voice"])
        self.assertTrue(record["options"]["subtitles"])

    def test_manual_trim_watermark(self):
        from video_overlays import Watermark
        a = self.new(self.first, 0)
        a.watermark = Watermark(entire_project=True)
        b = self.p.trimmed_clip(a,"after",500)
        self.assertFalse(b.watermark.entire_project)
        self.assertTrue(a.watermark.entire_project)

    def test_half_fade_remove(self):
        from timeline_actions import TimelineActions
        a = self.new(self.first, 0)
        a.has_audio = True
        host = SimpleNamespace(editable_clip=lambda:a, snapshot=lambda:None, changed=lambda:None)
        with patch("timeline_actions.QInputDialog.getDouble",return_value=(.5,True)) as ask:
            TimelineActions.edit_clip_fade(host,"out")
            self.assertEqual(ask.call_args.args[-2],.5)
        self.assertEqual(a.audio_tuning["fade_out"],.5)
        self.assertEqual(a.motions[-1].start,500)
        with patch("timeline_actions.QInputDialog.getDouble",return_value=(0,True)):
            TimelineActions.edit_clip_fade(host,"out")
        self.assertFalse(a.motions)
        self.assertFalse(a.audio_tuning)

    def test_auto_canvas_priority_and_cache(self):
        with TemporaryDirectory() as folder:
            paths = [Path(folder)/f"{i}.mp4" for i in range(3)]
            for path in paths:
                path.touch()
            a = self.new(self.first,1000)
            b = self.new(self.second,0)
            a.kind, a.path = "video", str(paths[0])
            b.kind, b.path = "video", str(paths[1])
            self.p.media[str(paths[2])] = ["video",1000]
            def dims(src):
                return ("video",1000,False,*[(640,480),(480,640),(640,640)][paths.index(src)],30)
            cache = {}
            with patch("timeline_project.probe",side_effect=dims) as read:
                self.assertEqual(self.p.automatic_size(cache),(480,640))
                self.assertEqual(self.p.automatic_size(cache),(480,640))
                self.assertEqual(read.call_count,1)
                paths[1].write_bytes(b"new")
                self.assertEqual(self.p.automatic_size(cache),(480,640))
                self.assertEqual(read.call_count,2)
                a.start = 0
                self.assertEqual(self.p.automatic_size(cache),(640,480))
                paths[0].unlink()
                self.assertEqual(self.p.automatic_size(cache),(480,640))
                self.p.clips.clear()
                self.assertEqual(self.p.automatic_size(cache),(640,640))

    def test_old_canvas_unchanged(self):
        import json
        with TemporaryDirectory() as folder:
            path = Path(folder)/"old.rncclone"
            self.p.width,self.p.height,self.p.auto_canvas = 800,600,True
            self.p.save(path)
            self.assertTrue(TimelineProject.load(path).auto_canvas)
            head, body = path.read_text("utf8").split("\n",1)
            data = json.loads(body)
            del data["auto_canvas"]
            path.write_text(head+"\n"+json.dumps(data),"utf8")
            old = TimelineProject.load(path)
            self.assertEqual((old.auto_canvas,old.width,old.height),(False,800,600))

    def test_qt_auto_canvas_undo_and_real_portrait_export(self):
        import subprocess
        from PySide6.QtWidgets import QApplication
        from studio_editor import Editor
        from timeline_project import ffmpeg_tool
        from timeline_render import export_timeline, ExportOptions
        self.app = QApplication.instance() or QApplication([])
        with TemporaryDirectory() as folder:
            folder = Path(folder)
            path = folder/"vertical.mp4"
            subprocess.run([ffmpeg_tool("ffmpeg"),"-v","error","-f","lavfi","-i",
                            "testsrc2=s=180x320:r=30:d=1","-c:v","libx264",str(path)], check=True)
            self.p.import_clip(path,self.first,0,adopt_canvas=False)
            w = Editor(folder/"project.rncclone",self.p)
            try:
                w.select_profile(w.auto_profile)
                self.assertEqual(w.profile.currentText(),"Tự động · Theo video")
                self.assertEqual(w.preview.size,(180,320))
                w.undo()
                self.assertEqual((w.project.width,w.project.height),(1280,720))
                self.assertFalse(w.project.auto_canvas)
                w.redo()
                self.assertTrue(w.project.auto_canvas)
                dest = folder/"portrait.mp4"
                export_timeline(w.project,dest,ExportOptions(prefer_gpu=False))
                dims = subprocess.check_output([ffmpeg_tool("ffprobe"),"-v","error","-select_streams","v:0",
                                               "-show_entries","stream=width,height","-of","csv=p=0",str(dest)])
                self.assertEqual(dims.strip(),b"180,320")
            finally:
                w.dirty = False
                w.close()
                w.thumbnail_pool.shutdown(wait=True)
                w.deleteLater()
                # Qt Multimedia releases the Windows handle on deferred deletion.
                from PySide6.QtCore import QEvent
                from PySide6.QtTest import QTest
                self.app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
                for _ in range(40):
                    try:
                        path.unlink(missing_ok=True)
                        break
                    except PermissionError:
                        QTest.qWait(50)

    def test_watchdog_progress_and_stalls(self):
        from export_journal import Journal
        def simulate(sizes, active, rows=(), io_bytes=0):
            time = [0]
            killed = []
            class Clock:
                def wait(self, delay):
                    time[0] += 1
                    return time[0] >= len(sizes)
                def set(self):
                    pass
            class Thread:
                def __init__(self,target,daemon):
                    self.target = target
                def start(self):
                    if self.target.__name__=="read":
                        self.target()
                def join(self):
                    if self.target.__name__=="watch":
                        self.target()
            proc = SimpleNamespace(stdout=rows, poll=lambda:None, returncode=0,
                                   kill=lambda:killed.append(time[0]))
            with patch("export_journal.Thread",Thread), patch("export_journal.Event",Clock), \
                 patch("export_journal.monotonic",side_effect=lambda:time[0]), \
                 patch("export_journal.output_size",side_effect=lambda p:sizes[time[0]]), \
                 patch("export_journal.activity",side_effect=lambda p:(time[0] if active else 0,0,io_bytes*time[0])):
                finish=Journal(None,None,Path("test.mp4"),10000).monitor(proc,True)
                try:
                    finish()
                except TimeoutError:
                    self.assertTrue(killed)
                return killed
        self.assertEqual(simulate([0]*500, False),[121])
        self.assertEqual(simulate([0]*500, True),[181])
        self.assertEqual(simulate([0]*500, True, [b"frame=1",b"progress=continue"]),[361])
        self.assertEqual(simulate(list(range(500)),False),[])
        self.assertEqual(simulate([0]*500, False, io_bytes=65535),[121])
        self.assertEqual(simulate([0]*500, False, io_bytes=65536),[181])
        self.assertEqual(simulate([800]*110 + list(range(300)), False),[])
