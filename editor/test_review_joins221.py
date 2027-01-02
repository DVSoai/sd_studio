import wave
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from types import SimpleNamespace
import numpy as np

from review_joins import arrange, quiet_spans
from timeline_review import ReviewOptions, plot_notes, review_direction
from timeline_render import transition_overlay


class Review221(TestCase):
    def test_boundary_before_rounding_and_skipped_intervals(self):
        from timeline_review import narration_windows
        import json
        offsets=[]
        # 165001 / 4 = 41250.25 ms. The 41250 cue still belongs to part one.
        windows=narration_windows([(0,"a"),(41250,"b"),(41251,"c"),(130000,"d")],
                                  165001,detailed=True,anchor_frames=offsets)
        self.assertEqual(windows,[(0,41250,0,2),(41250,82500,2,3),(123751,165001,3,4)])
        self.assertEqual(offsets,[0,990006,2970018])
        with patch("review_joins.smooth_take",side_effect=lambda p,d,i,g:(p,g)):
            self.assertEqual(arrange([0,1,2],windows,None,json.loads(json.dumps(offsets))),offsets)
            expected=[a*24 for a,*_ in windows]
            for bad in (None,[0,1],[-1,990006,2970018],[0,"bad",2970018],[0,990030,2970018]):
                self.assertEqual(arrange([0,1,2],windows,None,bad),expected)

    def test_join_does_not_modify_cached_speech(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            path=root/"source.wav"
            signal=np.repeat(np.array([3000,0,-32768,0,2500,0],dtype="<i2"),
                             np.array([200,100,200,200,200,500])*24)
            with wave.open(str(path),"wb") as dest:
                dest.setparams((1,2,24000,0,"NONE",""))
                dest.writeframes(signal.tobytes())
            old=path.read_bytes()
            paths=[path,path]
            starts=arrange(paths,[(0,2500),(2500,4000)],root)
            self.assertEqual(starts,[0,1540*24])
            self.assertEqual(path.read_bytes(),old)
            with wave.open(str(paths[0]),"rb") as src:
                self.assertEqual(src.getnframes(),1435*24)
                data=src.readframes(src.getnframes())
            self.assertEqual(quiet_spans(data),[(200*24,580*24),(780*24,1160*24),(1360*24,1435*24)])
            out=np.frombuffer(data,"<i2")
            np.testing.assert_array_equal(out[out!=0],signal[signal!=0])
            for boundary in (1974,2026):
                takes=[path,path]
                self.assertEqual(arrange(takes,[(0,boundary),(2000,4000)],root),[0,48000])
                self.assertEqual(takes,[path,path])
            self.assertEqual(arrange([path,path],[(0,1200),(1200,3000)],root),[0,1200*24])

    def test_short_tail_and_stereo(self):
        signal=np.zeros((495,2),dtype="<i2")
        self.assertEqual(quiet_spans(signal.tobytes(),24000,2),[(0,495)])
        signal[-1,1]=-32768
        self.assertEqual(quiet_spans(signal.tobytes(),24000,2),[(0,480)])

    def test_review_context(self):
        opts=ReviewOptions("audio","zh","","đầu "+"một cảnh "*1400+"kết","","vi","capcut",
                           False,Path("."),writer_mode="online")
        with patch("timeline_review.request_prose",side_effect=["Mở đầu","Kết thúc"]) as ask:
            self.assertEqual(plot_notes(opts,None),"Mở đầu\nKết thúc")
            self.assertIn("kết",ask.call_args.args[-1])
        self.assertIn("Infer the genre",review_direction(opts))
        from dataclasses import replace
        for legacy in ("genre","neutral","dramatic"):
            restored=replace(opts,tone=legacy)
            self.assertEqual(restored.tone,"")
            self.assertEqual(restored.context,opts.context)

    def test_preview_and_export_peaks(self):
        edge=SimpleNamespace(effect="flash_white",params={"curve":2})
        self.assertAlmostEqual(transition_overlay(edge,.5,True)[0],.46)
        self.assertAlmostEqual(transition_overlay(edge,.5,False)[0],.92)
        edge.effect="fade_black"
        self.assertEqual(transition_overlay(edge,.25,False),(.5,"black"))

    def test_overlay_covers_upper_layer_on_frame_48(self):
        from PySide6.QtGui import QImage,QColor
        from timeline_project import TimelineProject,Clip
        from timeline_render import compose
        p=TimelineProject("Fade",width=320,height=180,fps=30)
        base,top=p.add_track(),p.add_track()
        a=Clip("a",base.id,"a.png","image",2000,0)
        b=Clip("b",base.id,"b.png","image",2000,2000)
        p.clips=[a,b,Clip("c",top.id,"c.png","image",4000,0)]
        p.set_centered_transition(b,"fade_black",1500)
        white=QImage(320,180,QImage.Format_RGBA8888)
        white.fill(QColor("white"))
        def level(frame,preview=False):
            return compose(p,frame*1000/30,lambda *_:white,preview=preview).pixelColor(100,100).red()
        self.assertEqual(level(48),0)
        self.assertGreater(level(47),15)
        self.assertGreater(level(49),15)
        self.assertEqual(level(60),255)
        self.assertLess(level(48.75,True),2)

    def test_user_gap_and_density_disable_auto_join(self):
        from timeline_review import render_review_passages,ReviewScript
        with TemporaryDirectory() as temp:
            root=Path(temp)
            path=root/"test.wav"
            with wave.open(str(path),"wb") as dest:
                dest.setparams((1,2,24000,0,"NONE",""))
                dest.writeframes(bytes(24000))
            def done(*args):pass
            done.cache=lambda *args:path
            for i,settings in enumerate(({"review_gap":100},{"review_pause":200},{"review_density":80})):
                work=root/str(i)
                work.mkdir()
                opts=ReviewOptions("subtitle","","","","","vi","capcut",False,work,
                                   configured_pacing=True,writer_provider="extract",**settings)
                script=ReviewScript(0,4000,[],"Câu đầu tiên.\n\nTiếp theo là đoạn hai.",[(0,2000,0,1),(2000,4000,1,2)])
                with patch("review_joins.arrange") as join:
                    render_review_passages(script,opts,work,work/"result.wav",done)
                    join.assert_not_called()

    def test_uncertain_letters(self):
        from timeline_review import review_evidence,ReviewOptions
        opts=ReviewOptions("audio","zh","","","","vi","capcut",False,Path("."))
        lines=[(0,"xy 来了"),(5,"TV 新闻"),(8,"3 km 路"),(9,"ab 到"),(10,"ab 来"),(12,"it is")]
        self.assertEqual(review_evidence(lines,opts),[(0,"[unclear] 来了")]+lines[1:])
        self.assertEqual(lines[0][1],"xy 来了")
