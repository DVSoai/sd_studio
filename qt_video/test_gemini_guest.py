"""Exercise the packaged worker's decision paths without a live account."""
import json
import unittest
from unittest.mock import Mock, patch
import gemini_guest as guest

class GuestTests(unittest.TestCase):
    def test_timeout_keeps_completed_tabs(self):
        from pathlib import Path
        import web_sessions as web
        for status in ("timeout","verify","quota"):
            with self.subTest(status=status), patch.object(web,"exclusive"), patch.object(web.subprocess,"run") as launch:
                launch.side_effect=[Mock(stdout=json.dumps([dict(status="ok",text="a"),dict(status=status,text="")])),
                                    Mock(stdout=json.dumps([dict(status="ok",text="b")]))]
                output=web.run_lane(Path("guest"),web.GEM,0,["first","second"],2,Path("."))
                self.assertEqual(output[0],("ok","a"))
                if status=="timeout":
                    self.assertEqual(json.loads(launch.call_args.kwargs["input"]),["second"])
                    self.assertEqual(output[1],("ok","b"))
                else:
                    self.assertEqual(launch.call_count,1)
                    self.assertEqual(output[1],(status,""))

    def test_recovery(self):
        for reason in ("expired", "full"):
            with self.subTest(reason=reason), patch.object(guest.Task,"start") as start:
                t=guest.Task(0,"test")
                t.view=Mock()
                t.finish=Mock()
                t.retry=False
                notice=json.dumps(dict(state=reason))
                t.received(notice)
                self.assertEqual([call.args for call in start.call_args_list],[(False,),(True,)])
                t.view.deleteLater.assert_called_once()
                t.retry=True
                t.received(notice)
                t.finish.assert_called_once_with(reason)
                self.assertEqual(start.call_count,2)

    def test_no_replay(self):
        for reason in ("verify","network","quota"):
            with self.subTest(reason=reason),patch.object(guest.Task,"start") as start:
                t=guest.Task(0,"test")
                t.finish=Mock()
                t.received(json.dumps(dict(state=reason)))
                t.finish.assert_called_once_with(reason)
                start.assert_called_once_with(False)

if __name__=="__main__":
    unittest.main()
