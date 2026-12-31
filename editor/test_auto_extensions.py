import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock

from auto_worker import execute, join
from auto_graph import node
from auto_sources import select
from auto_accounts import connect
from auto_publish import upload


class Extensions(unittest.TestCase):
    def test_shared_speech_settings(self):
        from auto_worker import block_options
        n=node("dub",0)
        n["options"]=dict(custom=False,engine="edge",speed=62,original_volume=24)
        prefs={"voiceover-speed":"127","voiceover-translation":"none","voiceover-gap-ms":"250"}
        with patch("auto_worker.preference",side_effect=prefs.get):
            shared=block_options(n)
            self.assertEqual((shared["speed"],shared["gap"],shared["original_volume"]),(127,250,24))
            self.assertFalse(shared["translate"])
            self.assertNotIn("engine",shared)
            n["options"]["custom"]=True
            self.assertEqual(block_options(n)["speed"],62)
            self.assertEqual(block_options(n)["engine"],"edge")

    def test_split(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            video = base / "clip.mp4"
            video.touch()
            cond = node("condition", 0)
            cond["value"] = "has_subtitles"
            no = execute(cond, {"v": str(video)}, base, {})
            video.with_suffix(".srt").touch()
            yes = execute(cond, {"v": str(video)}, base, {})
            target = node("save", 1)
            target["inputs"] = {"f": cond["id"]}
            target["branches"] = {"f": "n"}
            rows = {cond["id"]: [yes, no]}
            self.assertEqual(join(target, rows), [None, {"v": str(video)}])
            target["branches"]["f"] = "y"
            result = join(target, rows)
            self.assertIn("s", result[0])
            self.assertNotIn("_branch", result[0])
            self.assertIsNone(result[1])

    @unittest.skipUnless(os.getenv("SD_AUTO_SAMPLE"), "Needs sample video with audio")
    def test_media(self):
        video = Path(os.environ["SD_AUTO_SAMPLE"])
        cond = node("condition", 0)
        for rule, seconds, expected in [("has_audio", 0, "y"), ("duration_gte", 1, "y"),
                                        ("duration_gte", 99999, "n"), ("file_exists", 0, "y")]:
            cond.update(value=rule, options={"seconds": seconds})
            self.assertEqual(execute(cond, {"v": str(video)}, video.parent, {})["_branch"], expected)

    def test_range(self):
        rows = [{"number": n} for n in range(1, 801)]
        self.assertEqual(select(rows, "1-3, 5, 2"), rows[:3] + [rows[4]])
        for bad in ("0", "1-801", "5-2", "801", "3,"):
            with self.assertRaises(ValueError):
                select(rows, bad)

    @patch("keyring.set_password")
    @patch("auto_accounts.channels", return_value=[{"id": "abc", "name": "Example"}])
    @patch("google_auth_oauthlib.flow.InstalledAppFlow.from_client_config")
    def test_connect(self, flow, channels, save):
        flow.return_value.run_local_server.return_value.refresh_token = "fixture"
        self.assertEqual(connect("sample.apps.googleusercontent.com", "fixture"), channels.return_value[0])
        save.assert_called_once()
        channels.return_value = []
        with self.assertRaises(RuntimeError):
            connect("sample.apps.googleusercontent.com", "fixture")
        save.assert_called_once()

    @patch("requests.request")
    def test_upload(self, request):
        with tempfile.TemporaryDirectory() as folder:
            clip = Path(folder) / "clip.mp4"
            clip.write_bytes(b"fixture")
            first = Mock(status_code=200, headers={"Location": "https://www.googleapis.com/upload/test"})
            second = Mock(status_code=200)
            second.json.return_value = {"id": "example"}
            request.side_effect = [first, second]
            upload("youtube", {"Tags": "one, two", "PublishAt": "2099-06-01T00:00:00+00:00"}, clip, "fixture")
            self.assertEqual([call.args[0] for call in request.call_args_list], ["POST", "PUT"])
            payload = request.call_args_list[0].kwargs["json"]
            self.assertEqual(payload["snippet"]["tags"], ["one", "two"])
            self.assertEqual(payload["status"]["privacyStatus"], "private")
            with self.assertRaises(ValueError):
                upload("youtube", {"PublishAt": "2000-01-01T00:00:00+00:00"}, clip, "fixture")
            self.assertEqual(request.call_count, 2)


if __name__ == "__main__":
    unittest.main()
