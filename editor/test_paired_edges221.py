"""Regression tests for 221 paired edges in the Qt timeline and exported composite."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import subprocess
import unittest

from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication

from edit_import import read_project
from timeline_project import TimelineProject, ffmpeg_tool
from timeline_render import ExportOptions, compose, export_timeline, legacy_whip_offsets
from timeline_widget import Timeline
from export_dialog import ExportDialog


class PairedEdges(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.d = Path(folder.name)
        self.images = {}
        items = []
        for n, (color,start,duration) in enumerate([("blue",0,1), ("red",.25,1.75), ("blue",1.25,1)]):
            src = self.d / f"{n}.png"
            im = QImage(320,180,QImage.Format_RGBA8888)
            im.fill(QColor(color))
            self.assertTrue(im.save(str(src)))
            self.images[str(n)] = im
            items.append(dict(id=str(n),path=str(src),track_id="v",kind="image",start=start,duration=duration))
        for n,effect in enumerate(("parallax","whip_left")):
            pair = dict(effect_id=effect,pair_duration=1.5,duration=.75,base_keyframes={})
            items[n]["transition_out"] = dict(pair,to_item_id=str(n+1))
            items[n+1]["transition_in"] = dict(pair,from_item_id=str(n),overlap_extension=.75)
        self.data = dict(version=2,title="Edges",width=320,height=180,tracks=[dict(id="v",name="Video")],items=items,fps=30)

    def load(self):
        src = self.d / "pair.rnc"
        src.write_text(json.dumps(self.data),"utf8")
        project,warnings = read_project(src)
        self.assertFalse(warnings)
        return project

    def test_rotated_overlay_uses_padded_diagonal(self):
        from timeline_render import overlay_center
        self.assertEqual(overlay_center(155.27,90,320,180,True),(156,90))
        self.assertEqual(overlay_center(164.73,90,320,180,True),(165,90))
        self.assertEqual(overlay_center(164.73,90,320,180,False),(164,90))

    def test_animated_still_uses_even_dimensions_only_for_export(self):
        item=self.data["items"][0]
        self.data["items"]=[item]
        del item["transition_out"]
        item["keyframes"]={"scale":[{"time":0.,"value":.35},{"time":1.,"value":.37}]}
        project=self.load()
        # FFmpeg force_original_aspect_ratio=decrease:force_divisible_by=2
        # fits a 320x180 source inside 112x62 at 110x62, not 112x62.
        from timeline_render import fitted_even_size
        self.assertEqual(fitted_even_size(320,180,320,180,.88840573),(280,158))
        self.assertEqual(fitted_even_size(320,180,320,180,.98835779),(312,176))
        self.assertEqual(fitted_even_size(180,320,180,320,.88840573),(158,280))
        for ms,w,h in ((0,110,62),(500,114,64)):
            image=compose(project,ms,lambda *_:self.images["0"])
            pixels=[x for x in range(320) if image.pixelColor(x,90).blue()>128]
            self.assertEqual(pixels,list(range(160-w//2,160+w//2)))
            self.assertEqual(sum(image.pixelColor(160,y).blue()>128 for y in range(180)),h)
        self.assertEqual(project.clips[0].keys["scale"][0]["value"],.35)

    def test_rotation_uses_source_pts_while_preview_keeps_local_time(self):
        item=self.data["items"][0]
        self.data["items"]=[item]
        del item["transition_out"]
        item.update(start=66.6,keyframes={"rotation":[{"time":0.,"value":0.},{"time":1/30,"value":90.}]})
        p=self.load()
        frame=lambda *_:self.images["0"]
        # A rotated 320x180 rectangle no longer covers this edge.
        self.assertEqual(compose(p,66600,frame).pixelColor(10,90).blue(),0)
        self.assertEqual(compose(p,66600,frame,preview=True).pixelColor(10,90).blue(),255)
        item["start"]=66.5
        self.assertEqual(compose(self.load(),66500,frame).pixelColor(10,90).blue(),255)

    def test_noise_on_still_changes_over_time_and_preserves_alpha(self):
        from contextlib import ExitStack
        from timeline_render import TemporalStill
        item=self.data["items"][0]
        self.data["items"]=[item]
        del item["transition_out"]
        p=self.load()
        clip=p.clips[0]
        image=self.images["0"]
        image.fill(QColor(120,120,120,180))
        self.assertTrue(image.save(clip.path))
        for effect in ("film_grain","vhs"):
            clip.visual_effects={effect:{}}
            with ExitStack() as stack:
                stream=TemporalStill(ffmpeg_tool("ffmpeg"),p,clip,stack)
                start=bytes(stream.read(0).constBits())
                self.assertEqual(start,bytes(stream.read(0).constBits()))
                end=bytes(stream.read(200).constBits())
                self.assertNotEqual(start,end)
                self.assertEqual(set(end[3::4]),{180})
                if effect=="film_grain":
                    self.assertEqual(stream.count,30)
                    stream.read(1000)
                    self.assertEqual(stream.index,29)
                    self.assertEqual(stream.process.wait(timeout=5),0)
            self.assertIsNotNone(stream.process.poll())

    def test_alpha_mask_expires_at_filter_eof(self):
        from timeline_render import mask_expired
        from effects_engine import REVEAL_TRANSITIONS
        item=self.data["items"][1]
        effect=sorted(REVEAL_TRANSITIONS)[0]
        item["transition_in"]["effect_id"]=effect
        self.data["items"][0]["transition_out"]["effect_id"]=effect
        project=self.load()
        clip=next(c for c in project.clips if c.id=="1")
        clip.start=250
        clip.duration=1000
        # At 30 fps the timestamp is truncated to frame 7 and the mask lasts 30 frames.
        self.assertFalse(mask_expired(project,clip,36*1000/30))
        self.assertTrue(mask_expired(project,clip,37*1000/30))
        project.imported_layers=False
        self.assertFalse(mask_expired(project,clip,37*1000/30))

    def test_base_keyframes_prefer_incoming(self):
        item = self.data["items"][1]
        keys = [dict(time=0,value=.8,easing="linear"),dict(time=1,value=.6,easing="linear")]
        item["transition_in"]["base_keyframes"] = {"x":keys}
        item["transition_out"]["base_keyframes"] = {"x":[dict(time=0,value=.3)]}
        for _ in range(2):
            p = self.load()
            path = self.d/"roundtrip.rncclone"
            p.save(path)
            p = TimelineProject.load(path)
            self.assertEqual(next(c for c in p.clips if c.id=="1").keys["x"],keys)
            self.assertFalse(legacy_whip_offsets(p))
            self.data["items"].reverse()

    def test_imported_still_cut_uses_overlay_clock(self):
        # Compare two exact cuts and a cut where PTS * time_base is just
        # below the decimal enable threshold. No dependency on the fixture FPS.
        for fps, frame in ((30, 30), (25, 50), (30, 1566)):
            start = frame / fps
            first, second = self.data["items"][:2]
            first.pop("transition_out", None)
            first.update(duration=start)
            second.pop("transition_in", None)
            second.pop("transition_out", None)
            second.update(start=start, duration=1., scale=.5)
            self.data.update(fps=fps, items=[first, second])
            p = self.load()

            def colors(t, preview=False):
                im = compose(p, t, lambda c, local: self.images[c.id], preview=preview)
                return [im.pixelColor(x, 90).name() for x in (8,160)]

            at = frame * 1000 / fps
            self.assertEqual(colors(at), ["#0000ff", "#0000ff" if frame == 1566 else "#ff0000"])
            self.assertEqual(colors(at + 1000/fps), ["#000000", "#ff0000"])
            self.assertEqual(colors(at, True), ["#000000", "#ff0000"])
            p.imported_layers = False
            self.assertEqual(colors(at), ["#000000", "#ff0000"])

    def test_completed_transition_does_not_persist_under_next_image(self):
        last = self.data["items"][-1]
        last.update(duration=1.75)
        self.data["items"].append(dict(id="3", path=str(self.d/"1.png"), track_id="v",
                                       kind="image", start=3., duration=1., opacity=0.))
        p = self.load()
        im = compose(p, 3000, lambda c, local: self.images.get(c.id, self.images["1"]))
        self.assertEqual(im.pixelColor(160,90).name(), "#000000")

    def test_imported_video_eof_without_transition(self):
        from timeline_render import past_overlap_source
        p = self.load()
        clip = p.clips[0]
        clip.kind = "video"
        clip.trim = 1568
        p.media[clip.path] = ["video", 2000]
        self.assertFalse(past_overlap_source(p, clip, 400))
        self.assertTrue(past_overlap_source(p, clip, 13000/30))
        p.media[clip.path] = ["video", 1]  # Unknown duration sentinel
        self.assertFalse(past_overlap_source(p, clip, 400))
        p.imported_layers = False
        p.media[clip.path] = ["video", 2000]
        self.assertFalse(past_overlap_source(p, clip, 500))

    def test_text_end_and_logo_duration(self):
        from timeline_render import text_font
        self.data["tracks"].extend([dict(id="sub",name="Text"),dict(id="logo",name="Logo")])
        self.data["items"].extend([
            dict(id="s",kind="text",text="SD",track_id="sub",start=0,duration=2.2,font_size=96),
            dict(id="l",kind="text",text="Example",track_id="logo",start=0,duration=2,
                 watermark=dict(role="project_logo",preset="nova",size_percent=20))])
        p = self.load()
        p.save(self.d/"test.rncclone")
        p = TimelineProject.load(self.d/"test.rncclone")
        title,logo=p.clips[-2:]
        self.assertEqual(logo.duration,2250)
        font=text_font(title,0,320)
        self.assertEqual((font.pixelSize(),int(font.weight())), (32,700))
        def subtitles(exporting):
            return [c.id for track,clips,_ in p.presentation_tracks(2200,exporting=exporting)
                    for c in clips if track.id=="sub"]
        self.assertEqual(subtitles(True),["s"])
        self.assertEqual(subtitles(False),[])
        from dataclasses import replace
        p.clips.append(replace(title,id="next",start=2200))
        self.assertEqual(subtitles(True),["next"])

    def test_preview_preserves_frame(self):
        p = self.load()
        offsets = legacy_whip_offsets(p)
        self.assertEqual(offsets,{"1":36})
        def color(frame,preview=False):
            image = compose(p,frame*1000/30,lambda c,t:self.images[c.id],
                            preview=preview,legacy_offsets=offsets)
            return image.pixelColor(300,160)
        self.assertGreater(color(30,True).red(),240)
        self.assertLess(color(35).red(),8)
        self.assertGreater(color(36).red(),240)
        p.imported_layers=False
        self.assertFalse(legacy_whip_offsets(p))

    def test_timeline_handles_close_cuts(self):
        p = self.load()
        widget = Timeline(p)
        for zoom in (75, 665):
            widget.zoom = zoom
            for n,edge in enumerate(p.transitions):
                span,badge = widget.transition_rects(edge,p.clips[n+1],["v"])
                self.assertEqual(badge.center().x(),widget.x_at((n+1)*1000))
                self.assertEqual(span.width(),zoom*1.5)
                self.assertEqual(badge.width(),max(110,min(180,zoom*1.5)))
                self.assertIs(widget.transition_at(badge.center()),edge)
        widget.deleteLater()

    def test_export_choice(self):
        p = self.load()
        for compact in (False,True):
            dlg = ExportDialog(None,p,self.d/"video.mp4",compact=compact)
            self.assertIsNotNone(dlg.legacy_whip.parent())
            self.assertFalse(dlg.options().legacy_whip_canvas)
            dlg.legacy_whip.setChecked(True)
            self.assertTrue(dlg.options().legacy_whip_canvas)
            dlg.deleteLater()

    def test_export_multiple_layers_over_shared_clip(self):
        import numpy as np
        p = self.load()
        title = p.add_text("SD","Segoe UI","#ffffff",2250,p.add_track(),0)
        title.base.update(x=.65,y=.74,font_size=30)
        title.set_key("x",0,.65,"linear")
        title.set_key("x",2000,.75,"linear")
        logo = p.import_clip(self.d/"0.png",p.add_track(),0,adopt_canvas=False)
        logo.duration = 2250
        logo.base.update(x=.92,y=.24,scale=.10)
        hidden = p.import_clip(self.d/"0.png",p.add_track(),0,adopt_canvas=False)
        hidden.duration = 2250
        p.find_track(hidden.track).visible = False
        path = self.d/"multi.rncclone"
        p.save(path)
        p = TimelineProject.load(path)
        for legacy in (False,True):
            dst = self.d/f"multi-{legacy}.mp4"
            export_timeline(p,dst,ExportOptions(legacy_whip_canvas=legacy))
            data = subprocess.check_output([ffmpeg_tool("ffmpeg"),"-v","error","-i",str(dst),
                                            "-f","rawvideo","-pix_fmt","rgb24","-"])
            frames = np.frombuffer(data,np.uint8).reshape(-1,180,320,3)
            self.assertEqual(len(frames),68)
            self.assertGreater(frames[30,43,295,2],200)
            self.assertGreater(frames[30,110:150,160:270,:].min(axis=2).max(),175)
            self.assertEqual(bool(frames[30,165,100,0]>180),not legacy)
