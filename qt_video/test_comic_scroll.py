import tempfile
import unittest
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"editor"))
from PySide6.QtGui import QImage
from timeline_project import TimelineProject,Clip,new_id
from timeline_render import compose
from comic_scroll import plan,legacy

class ScrollTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder=Path(temp.name)
        self.project=TimelineProject("sample",width=640,height=360)
        track=self.project.add_track()
        self.ids=[]
        self.paths=[]
        for i,color in enumerate((0xffff0000,0xff00ff00)):
            img=QImage(300,450,QImage.Format_RGB32)
            img.fill(color)
            path=self.folder/f"{i}.png"
            self.assertTrue(img.save(str(path)))
            self.paths.append(path)
            c=Clip(new_id(),track.id,str(path),"image",5000,5000*i)
            self.ids.append(c.id)
            self.project.clips.append(c)

    def test_join(self):
        for up in (False,True):
            for mode in ("keep","seconds","speed"):
                timeline=plan(self.project,self.ids,True,up,mode,6,150)
                frame=compose(timeline,timeline.duration//2,lambda c,_:QImage(c.path))
                self.assertEqual(frame.pixel(320,130),0xffff0000)
                self.assertEqual(frame.pixel(320,230),0xff00ff00)
                self.assertNotIn(0xff000000,{frame.pixel(320,y) for y in range(360)})
                self.assertEqual(len(self.project.tracks),1)
                separate=plan(self.project,self.ids,False,up,mode,6,150)
                self.assertEqual(separate.clips[0].end,separate.clips[1].start)
                self.assertEqual(separate.clips[0].keys["y"][0]["value"]<.5,up)

    def test_render_all_presets(self):
        from copy import deepcopy
        from editor_catalog import EFFECT_GROUPS
        from effects_engine import default_effect_params
        from timeline_project import Motion
        from timeline_render import apply_filter
        for category in ("object","video","transition"):
            for key in EFFECT_GROUPS[category]:
                with self.subTest(category=category,key=key):
                    project=deepcopy(self.project)
                    current,after=project.clips
                    params=default_effect_params(key,category)
                    pos=560
                    if category=="transition":
                        project.set_centered_transition(after,key,1500,params)
                        pos=4900
                    elif category=="object":
                        current.motions.append(Motion(key,0,1200,params))
                    else:
                        current.visual_effects[key]=params
                    project.validate()
                    frame=compose(project,pos,lambda c,_:apply_filter(c,QImage(c.path).scaled(64,96)),(160,90))
                    self.assertFalse(frame.isNull())

    def test_locked(self):
        self.project.tracks[0].locked=True
        with self.assertRaises(ValueError):plan(self.project,self.ids,True,False,"keep",6,150)

    def test_old(self):
        pages=[dict(image=p.name) for p in self.paths]
        updated,first=legacy(self.project,dict(seconds=2,durations={"1.png":4}),pages,self.paths,self.folder)
        self.assertEqual(updated.clips[-2].id,first)
        self.assertEqual(updated.clips[-1].end,6000)
        self.assertEqual(len(self.project.clips),2)
        (self.folder/"test.srt").write_text("1\n00:00:00,000 --> 00:00:02,500\nOne\n\n2\n00:00:02,500 --> 00:00:06,000\nTwo")
        updated,_=legacy(self.project,dict(mode="voice",srt="test.srt"),pages,self.paths,self.folder)
        self.assertEqual(updated.clips[-1].start,2500)

if __name__=="__main__":unittest.main()
