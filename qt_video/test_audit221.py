import unittest
from pathlib import Path
from unittest.mock import Mock,patch
from threading import Event
import test_comic_scroll as fixtures
from comic_scroll import apply_project,TRANSITIONS
from comic_production import chunk_pages,extract_pages,page_dialogue,write_script
from speech_engine import Audio,Stopped


class Audit221(unittest.TestCase):
    def setUp(self):
        fixture=fixtures.ScrollTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.project=fixture.project

    def test_export_journal(self):
        from PySide6.QtWidgets import QApplication
        from export_progress import ExportProgress
        app = QApplication.instance() or QApplication([])
        progress = ExportProgress(None, Path("example.mp4"), "MP4", Event())
        self.addCleanup(progress.deleteLater)
        self.assertEqual(progress.progress.maximum(), 0)
        progress.update_state(0, 5, "Media")
        progress.update_state(1, 15, "Render")
        for percent in range(16, 36):
            progress.update_state(1, percent)
        progress.update_state(1, 36, "Đổi thông báo")
        progress.update_state(2, 92, "Ghép")
        self.assertEqual(progress.last_stage, 1)
        progress.complete(None)
        journal = progress.log.toPlainText().splitlines()
        self.assertEqual([line.split(" · ")[-1] for line in journal if "Render" in line],
                         ["15%", "25%", "35%"])
        self.assertTrue(any("Đổi thông báo · 36%" in line for line in journal))
        self.assertTrue(all(line.startswith("[") and line[9]=="]" for line in journal))
        self.assertEqual(progress.progress.value(), 100)
        self.assertIn("example.mp4", journal[-1])
        self.assertFalse(progress.location.isHidden())
        for cancelled in (False, True):
            p = ExportProgress(None, Path("failed.mp4"), "MP4", Event())
            self.addCleanup(p.deleteLater)
            if cancelled:
                p.reject()
            p.complete(RuntimeError("Test"))
            self.assertFalse(p.retry.isHidden())
            self.assertTrue(p.location.isHidden())

    def test_scroll(self):
        a,b=self.project.clips
        p=apply_project(self.project,"scroll",scope="item",selected=a.id,timing="seconds",seconds=2)
        self.assertEqual([c.duration for c in p.clips],[2000,5000])
        self.assertNotIn("y",p.clips[1].keys)
        p=apply_project(p,"scroll",scope="item",selected=b.id,timing="keep")
        p=apply_project(p,"clear_scroll",scope="item",selected=a.id)
        self.assertEqual(p.clips[0].duration,5000)
        self.assertIn("y",p.clips[1].keys)
        self.assertEqual(apply_project(p,"clear_scroll"),self.project)

    def test_transitions(self):
        p=apply_project(self.project,"scroll",timing="keep")
        for key in TRANSITIONS:
            q=apply_project(p,"transition",effect=key)
            self.assertEqual(len(q.transitions),1)
            self.assertFalse(q.comic_scroll_state)
            self.assertFalse(apply_project(q,"clear_transition").transitions)
        self.project.tracks[0].locked=True
        with self.assertRaises(ValueError):apply_project(self.project,"scroll")

    def test_ocr(self):
        pages=[Path(c.path) for c in self.project.clips]
        words=page_dialogue(dict(regions=[dict(translated="Hello",original="other"),dict(hidden=True,translated="skip")]))
        with patch("comic_production.eng.recognize",return_value=[dict(original="OCR")]) as ocr:
            ex={}
            rows=extract_pages([(0,words),(1,"")],pages,Event(),print,ex)
            self.assertEqual(rows,[(0,"Hello"),(1,"OCR")])
            self.assertEqual(ex,{1:"OCR"})
            ocr.assert_called_once_with(pages[1],"auto","RapidOCR")

    def test_batch(self):
        rows=list(enumerate(["A"]*9))
        self.assertEqual(list(map(len,chunk_pages(rows))),[8,1])
        self.assertEqual([len(a) for a in chunk_pages(enumerate(["a"*1400]*3))],[2,1])
        with patch("timeline_review.review_defaults",return_value=("online","gemini-web")),patch("ai_api.order",return_value=[]),patch("web_sessions.reply",side_effect=[['["one","two","three","four","five","six","seven","eight"]'],['{"translations":[{"id":0,"text":"nine"}]}']]):
            profile=Mock()
            profile.read.return_value=""
            self.assertEqual(write_script(rows,profile,None,Event())[8],"nine")

    def test_queue_retry(self):
        audio=Audio(None,None)
        audio.auto_speech_recovery=True
        audio.synthesize=Mock(side_effect=[TimeoutError()]*5+[Path("voice.mp3")])
        audio.stop.wait=Mock()
        with patch("random.uniform",return_value=0):
            audio.take(dict(engine="edge"),"test",None,1)
        self.assertEqual([c.args[0] for c in audio.stop.wait.call_args_list],[10,20,40,60,60])
        audio.synthesize=Mock(side_effect=TimeoutError())
        audio.stop.wait=Mock(side_effect=lambda _:audio.stop.set())
        with self.assertRaises(Stopped):audio.take(dict(engine="edge"),"test",None,1)

    def test_journal(self):
        from auto_worker import workflow_hash
        graph=dict(nodes=[dict(id="a",kind="schedule",options=dict(last_run=0))])
        key=workflow_hash(graph)
        graph["nodes"][0].update(x=45,options=dict(last_run=1))
        graph["nodes"].append(dict(kind="note"))
        self.assertEqual(workflow_hash(graph),key)
        graph["nodes"][0]["options"]["interval"]=5
        self.assertNotEqual(workflow_hash(graph),key)

    def test_retry_only_invalid_batch(self):
        answers=[['["a","b","c","d","e","f","g","h"]'],['[]'],['["nine"]']]
        with patch("timeline_review.review_defaults",return_value=("online","gemini-web")),patch("ai_api.order",return_value=[]),patch("web_sessions.reply",side_effect=answers) as reply:
            profile=Mock()
            profile.read.return_value=""
            rows=list(enumerate(["A"]*9))
            self.assertEqual(write_script(rows,profile,None,Event())[8],"nine")
            self.assertEqual([len(c.args[2]) for c in reply.call_args_list],[1,1,1])
            self.assertIn('"previous_review_tone": "g h"',reply.call_args_list[1].args[2][0])

    def test_resume_and_clear(self):
        from comic_production import create_wave
        import wave
        folder=Path(self.project.clips[0].path).parent
        calls=[]
        def take(job,path):
            calls.append(job["text"])
            if len(calls)==2:raise TimeoutError()
            with wave.open(str(path),"wb") as audio:
                audio.setparams((1,2,24000,0,"NONE","not compressed"))
                audio.writeframes(bytes([1,0])*24000)
        rows=[(0,"a"),(1,"b")]
        with patch.object(Audio,"export",side_effect=take):
            with self.assertRaises(TimeoutError):create_wave(folder,rows,{},None,None,Event())
            dest,cuts=create_wave(folder,rows,{},None,None,Event())
        self.assertEqual(calls,["a","b","b"])
        self.assertEqual(cuts,[(0,0,1000),(1,1000,1000)])
        self.assertFalse((folder/".speech-parts").exists())
        self.assertEqual(dest.name,"narration.wav")

    def test_ambiguous_upload(self):
        import auto_worker as worker
        folder=Path(self.project.clips[0].path).parent
        n=dict(kind="youtube",id="pub",options=dict(Live=True))
        with patch.object(worker,"ordered",return_value=[n]),patch.object(worker,"join",return_value=[{}]),patch.object(worker,"execute") as execute:
            with self.assertRaisesRegex(ValueError,"kết quả lần đăng"):
                worker._run_steps(dict(output=folder,graph={}),Mock(),{"pub:0":"running"})
            execute.assert_not_called()

    def test_review_ids(self):
        answers=[['{"translations":[{"id":0,"text":"X"},{"id":0,"text":"Y"}]}'],
                 ['{"translations":[{"id":1,"text":"B"},{"id":0,"text":"A"}]}']]
        with patch("timeline_review.review_defaults",return_value=("online","gemini-web")),patch("ai_api.order",return_value=[]),patch("web_sessions.reply",side_effect=answers) as reply:
            profile=Mock()
            profile.read.return_value=""
            rows=[(2,"one"),(5,"two")]
            self.assertEqual(write_script(rows,profile,None,Event()),{2:"A",5:"B"})
            self.assertEqual(reply.call_count,2)

    def test_place_voice(self):
        from comic_production import Production,page_file
        from types import SimpleNamespace as NS
        pages=[dict(image=str(n)) for n in range(2)]
        for page,clip in zip(pages,self.project.clips):
            clip.path=str(Path(clip.path).with_name(page_file(page)))
        for locked in (True,False):
            self.project.tracks[0].locked=locked
            v=Mock(position=1200,project=self.project,comic=NS(data=dict(pages=pages)))
            Production.place_voice(v,Path(self.project.clips[0].path).with_name("voice.wav"),[(0,0,4200),(1,4200,3300)],True,False,True)
            self.assertEqual([c.start for c in v.project.clips],[0,5000,1200,5400] if locked else [1200,5400,1200,5400])
            self.assertEqual(v.project.clips[-1].trim,4200)
            v.snapshot.assert_called_once()

    def test_direct_speech_preserves_edits(self):
        from comic_production import SpeechDialog
        from PySide6.QtCore import Qt
        ui=Mock(task=None,review=True,ids=["a","b","c"],lines=["first","second","third"],scripts={"a":"edited","c":"saved"})
        ui.pages.item.return_value.checkState.return_value=Qt.Checked
        ui.video.comic.assets=Path.cwd()
        ui.stop=Event()
        ui.jobs.voice.return_value={}
        ui.findChildren.return_value=[]
        ui.video.executor.submit.side_effect=lambda operation:operation()
        with patch("comic_production.write_script",return_value={1:"new"}) as write,patch("comic_production.create_wave") as voice:
            SpeechDialog.run(ui,False)
            self.assertEqual(write.call_args.args[0],[(1,"second")])
            self.assertEqual(voice.call_args.args[1],[(0,"edited"),(1,"new"),(2,"saved")])
