from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QImage,QColor
from timeline_project import TimelineProject,Clip,Motion,ffmpeg_tool
from timeline_render import compose,export_timeline,ExportOptions
from effects_engine import TRANSITIONS,MOTION_EFFECTS,VIDEO_EFFECTS,AUDIO_EFFECTS,default_effect_params
import subprocess


def reel(root):
    p=TimelineProject("Effects 221",width=320,height=180,fps=20)
    track=p.add_track()
    frames={}
    for name,color in (("a","#cb6125"),("b","#1994bd")):
        image=QImage(320,180,QImage.Format_RGBA8888)
        image.fill(QColor(color))
        from PySide6.QtGui import QPainter
        painter=QPainter(image)
        for x in range(15,300,30):
            painter.fillRect(x,x//3,12,45,QColor("white" if name=="a" else "black"))
        painter.end()
        path=str(root/(name+".png"))
        assert image.save(path)
        frames[path]=image
    def add(name,duration):
        c=Clip(str(len(p.clips)),track.id,str(root/(name+".png")),"image",duration,p.duration)
        p.clips.append(c)
        return c
    add("a",1000)
    for i,e in enumerate(TRANSITIONS):
        c=add("a" if i%2 else "b",1000)
        p.set_centered_transition(c,e.id,1500,default_effect_params(e.id,"transition"))
    for e in MOTION_EFFECTS:
        c=add("a",1600)
        reverse=e.id in ("fade_out","zoom_out")
        for at,end in ((0,False),(800,True)):
            c.motions.append(Motion(e.id,at,800,default_effect_params(e.id,"object"),reverse!=end))
    for e in VIDEO_EFFECTS:
        c=add("b",1000)
        c.visual_effects[e.id]=default_effect_params(e.id,"video")
    p.validate()
    return p,frames


class Effects221(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def test_pairs_and_masks(self):
        with TemporaryDirectory() as folder:
            root=Path(folder)
            p,frames=reel(root)
            p.save(root/"fx.rncclone")
            p=TimelineProject.load(root/"fx.rncclone")
            for i,e in enumerate(TRANSITIONS):
                with self.subTest(name=e.id):
                    c=p.clips[i+1]
                    start,end=p.transitions[i].bounds(c)
                    self.assertEqual((start,end),(i*1000+250,i*1000+1000))
                    for pos in (start,start+350,end-50):
                        im=compose(p,pos,lambda c,t:frames[c.path])
                        self.assertFalse(im.isNull())
                    self.assertEqual(im.pixelColor(10,10).alpha(),255)
            for c in p.clips[41:]:
                for point in (.25,.75):
                    self.assertFalse(compose(p,c.start+c.duration*point,lambda c,t:frames[c.path]).isNull())

    def test_art(self):
        from transition_ui import ART
        from visual_effects_ui import effect_art
        for e in VIDEO_EFFECTS:
            self.assertFalse(effect_art(e.id).isNull(),e.id)
        for group,items in (("transition",TRANSITIONS),("motion",MOTION_EFFECTS),("audio",AUDIO_EFFECTS)):
            for e in items:
                path=ART/group/(e.id+".jpg")
                if not path.exists() and group=="transition":
                    path=ART/"motion"/path.name
                self.assertFalse(QImage(str(path)).isNull(),e.id)

    def test_baked_motion_not_applied_twice(self):
        import json
        from edit_import import read_project
        from timeline_render import clip_transform
        with TemporaryDirectory() as folder:
            root=Path(folder)
            image=QImage(32,32,QImage.Format_RGBA8888)
            image.fill(QColor("red"))
            self.assertTrue(image.save(str(root/"a.png")))
            keys={k:[dict(time=0,value=v,easing="linear"),dict(time=1,value=1 if k=="opacity" else v,easing="linear")]
                  for k,v in dict(opacity=0,x=.5,y=.5,scale=1,rotation=0).items()}
            row=dict(id="i",kind="image",track_id="v",duration=1,start=0,path=str(root/"a.png"),
                     keyframes=keys,object_effects=[dict(effect_id="fade_in",start=0,duration=1)])
            file=root/"animated.rnc"
            for baked in (True,False):
                row["keyframes"]=keys if baked else {}
                file.write_text(json.dumps(dict(version=2,items=[row],tracks=[dict(id="v",name="Video")])))
                clip=read_project(file)[0].clips[0]
                self.assertEqual(len(clip.motions),0 if baked else 1)
                if baked:
                    self.assertAlmostEqual(clip_transform(clip,500)[-1],.5,places=3)

    def test_half_frame_motion_and_mask(self):
        from timeline_project import Transition
        from timeline_render import draw_transition
        from types import SimpleNamespace
        from unittest.mock import patch
        incoming=SimpleNamespace(start=250)
        with patch("timeline_render.draw_pair") as pair:
            for name in ("push_left","push_right","whip_left","whip_right","crossfade"):
                edge=Transition("a","b",name,1500,paired=True)
                draw_transition(None,None,incoming,edge,500,None,320,180,30)
                expected=8/22.5 if name=="crossfade" else 250/750
                self.assertAlmostEqual(pair.call_args.args[-1],expected)

    def test_video_filters_on_real_frames(self):
        import numpy as np
        ffmpeg=ffmpeg_tool("ffmpeg")
        with TemporaryDirectory() as folder:
            src=Path(folder)/"source.mp4"
            dst=Path(folder)/"out.mp4"
            subprocess.run([ffmpeg,"-v","error","-f","lavfi","-i","testsrc2=s=320x180:r=30:d=1",
                            "-c:v","libx264",str(src)],check=True)
            p=TimelineProject("Filter",width=320,height=180,fps=30)
            c=p.import_clip(src,None,0)
            c.visual_effects={"neon_glow":{},"grayscale":{"amount":1}}
            export_timeline(p,dst,ExportOptions(fps=30,prefer_gpu=False))
            pixels=subprocess.check_output([ffmpeg,"-v","error","-i",str(dst),"-pix_fmt","rgb24","-f","rawvideo","-"])
            frames=np.frombuffer(pixels,np.uint8).reshape(30,180,320,3)
            self.assertLess(float(np.ptp(frames,axis=3).mean()),3)
            self.assertGreater(float(frames.std()),10)

    def test_iris_rotates_then_reveals(self):
        from timeline_render import iris_in_frame
        from PySide6.QtGui import QPainter
        im=QImage(320,180,QImage.Format_ARGB32_Premultiplied)
        im.fill(QColor("blue"))
        painter=QPainter(im)
        painter.fillRect(0,0,160,180,QColor("red"))
        painter.end()
        frame=iris_in_frame(im,.5,1)
        self.assertGreater(frame.pixelColor(160,70).red(),245)
        self.assertGreater(frame.pixelColor(160,110).blue(),245)
        self.assertEqual(frame.pixelColor(10,10).alpha(),0)

    def test_short_tail_and_consecutive_edges(self):
        from timeline_project import Transition
        with TemporaryDirectory() as folder:
            root=Path(folder)
            p,frames=reel(root)
            p.clips=p.clips[:3]
            for c,start,length in zip(p.clips,(0,250,1250),(1000,1750,1000)):
                c.start,c.duration=start,length
            p.transitions=[Transition(left.id,right.id,name,1500,centered=True,paired=True,overlap_extension=750)
                           for left,right,name in zip(p.clips,p.clips[1:],("parallax","whip_left"))]
            p.save(root/"chain.rncclone")
            p=TimelineProject.load(root/"chain.rncclone")
            for t in (1000,1100,1167):
                im=compose(p,t,lambda c,local:frames[c.path])
                self.assertGreater(im.pixelColor(305,160).blue(),100)
            p.clips[2].duration=750
            with self.assertRaises(ValueError):
                p.validate_transitions()
