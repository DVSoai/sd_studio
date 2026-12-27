"""Regression for queued per-video quality, without any network calls."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import RLock
import unittest
from video_worker import Worker,WAIT,ERROR,DONE


class QueueQuality(unittest.TestCase):
    def test_batch_and_retry(self):
        with TemporaryDirectory() as folder:
            jobs=[dict(Url=f"https://example.org/{i}",Path=str(Path(folder)/f"{i}.mp4"),
                       Status=WAIT,Quality=quality,Error="",RequireFull=False)
                  for i,quality in enumerate(["best","720p","2160",None])]
            w=Worker.__new__(Worker)
            w.parallel=4
            w.lock=RLock()
            w.quality="480"
            w.load=lambda _:jobs
            w.save=lambda *_:None
            w.progress=lambda *_:None
            w.log=lambda *_:None
            seen={}
            def capture(job):
                seen[job["Path"]]=job["Quality"]
                return ""
            w.fetch=capture
            result=w.batch({"batch":True})
            self.assertTrue(result["ok"])
            self.assertEqual([seen[j["Path"]] for j in jobs],["best","720","2160","480"])
            seen.clear()
            jobs[2]["Status"]=ERROR
            w.quality="360"
            w.batch({"batch":True,"retryPath":jobs[2]["Path"]})
            self.assertEqual(seen,{jobs[2]["Path"]:"2160"})
            self.assertTrue(all(j["Status"]==DONE for j in jobs))


if __name__=="__main__":unittest.main()
