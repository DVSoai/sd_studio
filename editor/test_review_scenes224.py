"""Regression checks for visual review and no-progress AI retries."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from types import SimpleNamespace
from timeline_project import Clip
from subtitle_tracks import parse_srt
from editor_scenes import describe, read_scenes, scene_plan
from fast_artifacts import Stages, fingerprint


class Scenes224(TestCase):
    def test_one_visual_chapter_per_scene_in_both_modes(self):
        from timeline_review import prepare_review, ReviewOptions
        from editor_scenes import scene_intervals
        from dataclasses import replace
        clip = Clip("v1","v","a.mp4","video",1129750)
        intervals = list(scene_intervals(clip))
        self.assertEqual(len(intervals),38)
        text = "At 1.49s: A cup. At 10.41s: A plate."
        rows = [(a,text) for a,_ in intervals]  # identical frames are still independent scenes
        cues = [SimpleNamespace(start=a,duration=b-a,text=text) for a,b in intervals]
        options = ReviewOptions("visual","","","","voice","vi","capcut",False,Path("."),
                                style="visual_scenes", configured_pacing=True, writer_mode="online")
        with patch("editor_scenes.read_scenes",return_value=rows), \
                patch("timeline_review.measure_summary_voice"),patch("timeline_review._global_pace",return_value=.004), \
                patch("timeline_review.write_review",return_value="Có gì trong chiếc cốc?"):
            for mode in ("summary","detailed"):
                editor = prepare_review([clip],replace(options,review_mode=mode),clip.end,lambda _:None)
                fast = prepare_review(cues,replace(options,source="subtitle",review_mode=mode),clip.end,lambda _:None,lambda *_:None)
                self.assertEqual(editor.windows,fast.windows)
                self.assertEqual(editor.windows,[(a,b,i,i+1) for i,(a,b) in enumerate(intervals)])
                self.assertEqual(len(editor.lines),38)
                self.assertEqual(editor.windows[-1][1],1129750)
                self.assertEqual(max(b-a for a,b,_,_ in editor.windows),29731)

    def test_scene_cuts_do_not_fill_empty_timeline_gaps(self):
        from timeline_review import visual_chapters
        clips = [Clip("a","v","a.mp4","video",12000,start=3000),
                 Clip("b","v","b.mp4","video",10000,start=23000)]
        rows = [(3000,"One."),(23000,"Two.")]
        self.assertEqual(visual_chapters(rows,clips,3000,30000,sampled=True)[1],
                         [(0,12000,0,1),(20000,30000,1,2)])
        with self.assertRaises(ValueError):
            visual_chapters(rows[:1],clips,3000,30000,sampled=True)

    def test_visual_payload_keeps_neighbours_out_of_current_evidence(self):
        from timeline_review import configured_narration, ReviewOptions
        import json
        options = ReviewOptions("visual","","","","voice","vi","capcut",False,Path("."),
                                style="visual_scenes", writer_mode="online", review_part="2/38",
                                review_duration_ms=29730,prior_dialogue=("previous",),upcoming_dialogue=("next",))
        with patch("timeline_review.request_prose",return_value="ok") as send:
            configured_narration([(29730,"current")],options,120)
        body = json.loads(send.call_args.args[1].split("\n\n")[-1])["cues"][0]
        self.assertEqual(body["source_visual_observations"],["current"])
        self.assertEqual(body["prior_dialogue"],["previous"])
        self.assertEqual(body["upcoming_dialogue"],["next"])
        self.assertEqual(body["duration_seconds"],29.73)
        self.assertEqual(body["review_profile"],"visual_video_review")
        self.assertNotIn("dialogue",body)

    def test_web_writers_take_turns_without_holding_another_provider(self):
        from timeline_review import _writer_turn, _web_turns
        from concurrent.futures import ThreadPoolExecutor
        from time import monotonic, sleep
        opts = SimpleNamespace(writer_provider="gemini-web",writer_mode="online")
        order = []
        def write(n):
            with _writer_turn(opts):
                order.append(n)
                if n == 1:
                    raise ValueError("bad response")
        lock, queue = _web_turns["gemini-web"]
        with ThreadPoolExecutor(3) as pool:
            with _writer_turn(opts):
                tasks = []
                for n in range(1,4):
                    tasks.append(pool.submit(write,n))
                    until = monotonic()+3
                    while monotonic()<until:
                        with lock:
                            if len(queue)==n+1:
                                break
                        sleep(.005)
                    self.assertEqual(len(queue),n+1)
                with _writer_turn(SimpleNamespace(writer_provider="chatgpt-web",writer_mode="online")):
                    self.assertEqual(order,[])
            with self.assertRaisesRegex(ValueError,"bad response"):
                tasks[0].result()
            for t in tasks[1:]:
                t.result()
        self.assertEqual(order,[1,2,3])
        self.assertFalse(queue)

    def test_bad_scene_does_not_hide_finished_scenes(self):
        from timeline_review import ReviewOptions, write_review
        opts=ReviewOptions("visual","","","","voice","vi","capcut",False,Path("."),
                           style="visual_scenes",writer_mode="online",configured_pacing=True)
        progress=[]
        corrections=[]
        def reply(rows, current, budget):
            if rows[0][0]==0:
                return "Sao chiếc xe màu xanh lại dừng ngay giữa đường như thế này?"
            if rows[0][0]==30000:
                corrections.append(current.validation_errors)
                return "Cảnh này có gì đặc biệt ở giữa phố vậy?"
            return "Chiếc cốc trên bàn đang nghiêng sang bên phải, liệu nó có đổ không?"
        with patch("timeline_review.configured_narration",side_effect=reply), \
                patch("timeline_review._global_pace",return_value=.004), \
                patch("concurrent.futures.as_completed",side_effect=lambda futures: iter(futures)):
            with self.assertRaisesRegex(ValueError,"Phần 2"):
                write_review([(0,"Car."),(30000,"Town."),(60000,"Cup.")],opts,400,
                             lambda *args:progress.append(args),[(0,30000,0,1),(30000,60000,1,2),(60000,90000,2,3)])
        self.assertEqual(progress,[("write",1,3),("write",2,3)])
        self.assertFalse(corrections[0])
        self.assertTrue(corrections[-1])

    def test_visual_labels_and_persona(self):
        from review_guard import validate_visual, validate_script, VisualNarrationError
        for label in ("Cảnh này", "Cảnh kế tiếp", "Ở khung hình", "Theo quan sát",
                      "Mô tả cho thấy", "This frame contains", "you can see"):
            with self.assertRaises(VisualNarrationError):
                validate_visual(label+" có gì thú vị?", "visual_video_review", "vi")
        plain="Một người đứng dậy rồi mở cửa."
        with self.assertRaises(VisualNarrationError):
            validate_visual(plain,"visual_scenes","vi-VN")
        validate_visual(plain,"street_food_south_asia","vi")
        validate_visual(plain,"visual_scenes","en")
        validate_visual(plain,"chinese_movie_story","vi")
        validate_visual("Điều gì khiến anh ấy đứng dậy?", "visual_scenes","vi")
        saved=SimpleNamespace(words="Điều gì khiến anh ấy đứng dậy?\n\n"+plain,
                              windows=[[0,10000,0,1],[10000,20000,1,2]])
        with self.assertRaises(VisualNarrationError):
            validate_script(saved,"vi","visual_scenes")

    def test_read_each_frame_and_resume(self):
        with TemporaryDirectory() as root:
            p = Path(root)
            for name in ("SmolVLM-500M-Instruct-Q8_0.gguf","mmproj-SmolVLM-500M-Instruct-Q8_0.gguf","llama-mtmd-cli.exe"):
                (p/name).touch()
            clip = Clip("clip","v","test.mp4","video",61000,start=3000,trim=1000)
            plan=list(scene_plan([clip]))
            self.assertEqual([a for a,_ in plan],[3000,23333,43667])
            def image(source,t,path):
                path.write_text(str(t))
            with patch("editor_scenes.profile_home",return_value=p/"prefs"), \
                 patch("editor_scenes.model_directory",return_value=p), \
                 patch("editor_scenes.frame_image",side_effect=image), \
                 patch("editor_scenes.describe") as infer:
                infer.side_effect=["A person walks.","A person turns.",RuntimeError("cancel")]
                with self.assertRaisesRegex(RuntimeError,"cancel"):
                    read_scenes([clip],lambda msg:None)
                infer.reset_mock()
                infer.side_effect=None
                infer.return_value="A person walks."
                rows=read_scenes([clip],lambda msg:None)
                self.assertEqual(infer.call_count,10)
                self.assertIn("At 4.02s: A person walks.",rows[0][1])
                self.assertEqual([text.count("At ") for _,text in rows],[4,4,4])
                self.assertEqual(rows,read_scenes([clip],lambda msg:None))
                self.assertEqual(infer.call_count,10)

    def test_fast_and_editor_share_sampling(self):
        from fast_worker import visual_captions
        with TemporaryDirectory() as tmp, patch("timeline_project.probe",return_value=("video",31000)), \
                patch("editor_scenes.read_scenes",return_value=[(0,"Frame one."),(15500,"Frame two.")]) as reader:
            path=visual_captions(Path("file.mp4"),Path(tmp))
            self.assertEqual(reader.call_args.args[0][0].duration,31000)
            self.assertEqual(list(parse_srt(Path(path))),[(0,15500,"Frame one."),(15500,31000,"Frame two.")])

    def test_first_sentence_and_no_truncated_response(self):
        with patch("editor_scenes.subprocess.run") as run:
            for line,wanted in [(b"A cat on a 1.5 m wall. More text.","A cat on a 1.5 m wall."),
                                (b"No image is provided.",None),(b"A truncated description",None)]:
                run.return_value=SimpleNamespace(returncode=0,stdout=line)
                if wanted:
                    self.assertEqual(describe("cli","model","proj","image"),wanted)
                else:
                    with self.assertRaises(RuntimeError):
                        describe("cli","model","proj","image")

    def test_retry_timer_resets_only_on_new_work(self):
        with TemporaryDirectory() as folder, patch("fast_artifacts.time.sleep") as sleep:
            progress=[]
            stages=Stages(dict(source=str(Path(folder)/"a.mp4"),options={"mode":"review"}),
                          Path(folder),lambda **kw:progress.append(kw))
            runs=iter([0,0,1,1,1,1,1])
            def run():
                stages.advanced("write",next(runs))
                error=RuntimeError("Gemini Web timeout")
                error.web_retry_after=10.2
                raise error
            with self.assertRaises(RuntimeError):
                stages.attempt(run)
            self.assertEqual([c.args[0] for c in sleep.call_args_list],[11,20,11,20,40])
            self.assertTrue(progress[-1]["waiting_for_ai"])

    def test_visual_cache_accounts_for_mirroring(self):
        job={"source":"dummy.mp4","options":{"mode":"review"}}
        with patch("fast_artifacts.preference",side_effect=lambda k: "visual_scenes" if k=="review-style" else ""):
            old=fingerprint(job)
            job["options"]["flipX"]=True
            self.assertNotEqual(old,fingerprint(job))

