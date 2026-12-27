import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
import shutil
from unittest.mock import patch
from web_sessions import CHAT, folder, worker_profile


class WebCopy(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        env=patch.dict(os.environ,{"LOCALAPPDATA":temp.name})
        env.start()
        self.addCleanup(env.stop)
        self.profile=SimpleNamespace(root=Path(temp.name)/"Rinachi Studio-clone")
        self.src=folder(self.profile,CHAT,1)
        self.src.mkdir(parents=True)
        (self.src/"Preferences").write_text("old")
        (self.src/"cache").mkdir()
        for name in ("cache/ignored","old.tmp","A.LOCK","DevToolsActivePort","SingletonLock"):
            (self.src/name).touch()

    def test_retry(self):
        copy=shutil.copyfile
        def flaky(src,dest):
            if mocked.call_count<3:raise PermissionError
            return copy(src,dest)
        with patch("shutil.copyfile",side_effect=flaky) as mocked:
            with worker_profile(self.src,CHAT,1) as work:
                self.assertEqual(mocked.call_count,3)
                self.assertEqual([p.name for p in work.iterdir()],["Preferences"])
                self.assertEqual((work/"Preferences").read_text(),"old")
                (work/"Preferences").write_text("new")
        self.assertFalse(work.parent.exists())
        self.assertEqual((self.src/"Preferences").read_text(),"old")

    def test_lock(self):
        with patch("shutil.copyfile",side_effect=PermissionError("busy")) as copy:
            with self.assertRaises(ValueError),worker_profile(self.src,CHAT,1):
                self.fail("partial copy exposed")
            self.assertEqual(copy.call_count,3)
        self.assertEqual(list(self.src.parent.iterdir()),[self.src])

    def test_boundary(self):
        with self.assertRaises(ValueError),worker_profile(self.src.parent,CHAT,1):pass
        guest=folder(self.profile,CHAT,0)
        with worker_profile(guest,CHAT,0) as work:self.assertEqual(work,guest)


if __name__=="__main__":
    unittest.main()
