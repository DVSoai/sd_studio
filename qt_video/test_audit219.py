"""Offline regression checks for the 219 logic audit."""
import unittest, tempfile, wave
from pathlib import Path
from unittest.mock import Mock
from datetime import datetime
from speech_engine import Audio
from subtitle_document import Cue, read_srt, parse_time
from fast_artifacts import ready
from auto_graph import next_time
from review_transcribe import cuda_room
from ai_agent import _tool_result_is_pending


class Audit(unittest.TestCase):
    def test_subtitle(self):
        self.assertEqual([parse_time("0:01:02"+x) for x in ("",",1",".12",",123")],[62000,62100,62120,62123])
        with self.assertRaises(ValueError):Cue(1,20,"a")
        self.assertEqual(read_srt("00:00:00 --> 00:00:00.01\nTest")[0].end,20)

    def test_interval(self):
        o=dict(Mode="interval",unit="seconds",Minutes=15,start_at="2027-01-02 09:00")
        now=datetime(2027,1,2,8,0)
        self.assertEqual(next_time(o,now).hour,9)
        self.assertEqual(next_time(dict(o,last_run_at=str(now)),now).second,15)

    def test_clone_selection(self):
        from unittest.mock import patch
        from voice_profiles import preview_selection
        for engine,lang in [("vieneu","vi"),("vieneu","en"),("chatterbox","zh")]:
            with patch("voice_profiles.preference",side_effect=[engine,lang]):
                self.assertEqual(preview_selection()[:2],(engine,lang))
        with patch("voice_profiles.preference",side_effect=["chatterbox","vi"]):
            with self.assertRaises(ValueError):preview_selection()

    def test_cuda(self):
        self.assertFalse(cuda_room(1536,2048,10))
        self.assertTrue(cuda_room(1537,2048,10))
        self.assertFalse(cuda_room(6000,8192,2000*1048576))

    def test_pending(self):
        self.assertTrue(_tool_result_is_pending({'content':[dict(type='text',text='{"state":"loading"}')]}))
        self.assertTrue(_tool_result_is_pending('{"scheduled":true}'))
        self.assertFalse(_tool_result_is_pending(dict(status="completed",scheduled=True)))
        self.assertFalse(_tool_result_is_pending(dict(status="queued",error="cancel")))

    def test_recovery(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"voice.wav"
            with wave.open(str(p),"wb") as f:
                f.setparams((1,2,16000,0,"NONE",""))
                f.writeframes(b"\x01\x00"*16000)
            for engine in ("google","edge","capcut"):
                a=Audio(None,None)
                a.stop.wait=Mock()
                a.synthesize=Mock(side_effect=[RuntimeError("HTTP 503"),p])
                self.assertEqual(a.take(dict(engine=engine,tuning=[100,100]),"hello",p.parent,1),p)
                a.stop.wait.assert_called_once()
                for message in ("HTTP 404","disk full","invalid key"):
                    a.synthesize=Mock(side_effect=RuntimeError(message))
                    with self.assertRaises(RuntimeError):a.take(dict(engine=engine),"test",p.parent,1)
                    a.synthesize.assert_called_once()
            (p.parent/"aligned.srt").write_text("1\n00:00:00,000 --> 00:00:00,500\nhello")
            opts=dict(mode="voiceover",translate=False)
            self.assertTrue(ready(p.parent,opts))
            p.write_bytes(p.read_bytes()[:-128])
            self.assertFalse(ready(p.parent,opts))
            (p.parent/"aligned.srt").write_text("invalid")
            self.assertFalse(ready(p.parent,dict(opts,voice=False)))
