"""Exercise the packaged worker's decision paths without a live account."""
import json
import unittest
from unittest.mock import Mock, patch
import gemini_guest as guest

class GuestTests(unittest.TestCase):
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
