import hashlib
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import profile_store
import model_store as models


class StorageTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base=Path(tmp.name)
        self.profile=profile_store.Profile(self.base,self.base)
        self.store=models.Models(self.base,self.profile,lambda state:None)
        self.root=self.profile.models()
        self.root.mkdir(parents=True)
        self.payload=self.base/"test.onnx"
        self.payload.write_bytes(b"test file")
        self.entry=dict(id="8-0",pkgName="Example",pkgSource="test",pkgFolder="unit",
            pkgMaximum=1000,pkgarchiveHash=None,required=["test.bin"],title="Test",note="",source="",
            files=[dict(path="test.bin",url=self.payload.as_uri(),sha=hashlib.sha256(self.payload.read_bytes()).hexdigest())])
        mock=patch.object(models,"CATALOG",[self.entry])
        mock.start()
        self.addCleanup(mock.stop)

    def test_profile(self):
        self.profile.save({"comic-context-notes":"Giữ dấu tiếng Việt\nDòng hai","download-quality":"1080"})
        path=self.profile.root/"comic-context-notes.txt"
        path.unlink()
        restored=profile_store.Profile(self.base,self.base)
        self.assertEqual(restored.read("comic-context-notes"),"Giữ dấu tiếng Việt\nDòng hai")
        path.write_text("Changed outside Qt",encoding="utf8")
        self.assertEqual(restored.read("comic-context-notes"),"Changed outside Qt")

    def test_invalid_batch(self):
        for changes in ({"../escape":"1"},{"catalog-cache-mb":"0"},{"stt-model":"small"},
                        {"ai-gemini-web-profiles":'{"accounts":[1],"lanes":[5]}'},{"download-quality":"4800"}):
            with self.assertRaises(ValueError):
                self.profile.save({"comic-context-notes":"oops",**changes})
            self.assertFalse((self.profile.root/"comic-context-notes.txt").exists())

    def test_rollback(self):
        self.profile.save({"download-quality":"720"})
        real=profile_store.atomic
        def fail(path,raw):
            if path.name=="catalog-cache-mb.txt":
                raise OSError("locked")
            real(path,raw)
        with patch.object(profile_store,"atomic",fail),self.assertRaises(OSError):
            self.profile.save({"download-quality":"1080","catalog-cache-mb":"10"})
        self.assertEqual(self.profile.read("download-quality"),"720")

    @unittest.skipUnless(os.name=="nt","Windows DPAPI")
    def test_secret(self):
        self.profile.keys.add("assistant-key-test")
        self.profile.save({"assistant-key-test":"sample-test-key"})
        self.assertNotIn("sample-test-key",self.profile.read("assistant-key-test"))
        self.assertNotIn(b"sample-test-key",self.profile.ini.read_bytes())
        self.assertNotIn(b"assistant-key-test",self.profile.ini.read_bytes())

    def test_install_and_remove(self):
        self.store.execute(self.root,"install 8-0")
        self.payload.unlink()
        self.store.execute(self.root,"install 8-0")
        user_file=self.root/"unit"/"keep"
        user_file.write_bytes(b"unrelated")
        self.store.execute(self.root,"remove 8-0")
        self.assertEqual(user_file.read_bytes(),b"unrelated")
        with self.assertRaises(ValueError):
            self.store.execute(self.root,"remove 8-0")

    def test_bad_download_and_cancel(self):
        self.entry["files"][0]["sha"]="0"*64
        with self.assertRaises(ValueError):
            self.store.execute(self.root,"install 8-0")
        self.store.stop.set()
        with self.assertRaises(InterruptedError):
            self.store.execute(self.root,"install 8-0")
        self.assertFalse(list(self.root.iterdir()))

    def test_unrelated_installation_is_ignored(self):
        self.entry["id"]="1-1"
        shared=self.base/"Rinachi Studio/StoryTranslation/Manga/models/detection"
        shared.mkdir(parents=True)
        (shared/"test.bin").write_bytes(b"unrelated")
        self.assertEqual(self.profile.root,self.base/"SD Studio/Profile")
        self.store.execute(self.root,"install 1-1")
        self.assertEqual((self.root/"unit/test.bin").read_bytes(),b"test file")
        self.assertEqual((shared/"test.bin").read_bytes(),b"unrelated")

    def test_no_implicit_legacy_profile(self):
        old=self.base/"Rinachi Studio-clone"
        old.mkdir()
        (old/"download-quality.txt").write_text("720")
        clean=profile_store.Profile(self.base,self.base)
        self.assertEqual(clean.root,self.base/"SD Studio/Profile")
        self.assertEqual(clean.read("download-quality"),"")

    def test_shared_is_read_only(self):
        self.entry["id"]="1-1"
        shared=self.base/"SD Studio/StoryTranslation/Manga/models/detection"
        shared.mkdir(parents=True)
        (shared/"test.bin").write_bytes(b"shared")
        self.store.execute(self.root,"install 1-1")
        self.assertFalse((self.root/"unit").exists())
        with self.assertRaises(ValueError):
            self.store.execute(self.root,"remove 1-1")
        self.assertEqual((shared/"test.bin").read_bytes(),b"shared")


if __name__=="__main__":
    unittest.main()
