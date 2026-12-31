"""Local-only regression tests for Appearance, storage and Auto."""
import os
from pathlib import Path
import tempfile
from threading import Event
import time
import unittest
from unittest.mock import patch

import studio_storage as storage
from studio_theme import colors, valid, SWATCHES
import auto_library as library
from auto_worker import join


class System224(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "Profile"
        self.root.mkdir()
        self.enterContext(patch.dict(os.environ, SD_STUDIO_QT_VIDEO_TEST_STATE=str(self.root)))
        self.enterContext(patch.object(storage, "speech_files", return_value=[]))
        self.enterContext(patch.object(storage, "scan", return_value=[]))
        self.stop = Event()

    def test_theme(self):
        self.assertTrue(valid("#101010", True))
        self.assertTrue(valid("#9bcdef", False))
        self.assertFalse(valid("#ffffff", True))
        self.assertFalse(valid("#000000", False))
        self.assertFalse(valid("#abcdefz", True))
        for name in SWATCHES:
            self.assertEqual(len(colors(dict(name=name))), 15)

    def test_units(self):
        self.assertEqual([storage.display(n) for n in (0,8192,86733,1048576)], ["0 B","8,0 KB","84,7 KB","1,0 MB"])

    def test_inventory_and_revalidation(self):
        cache = self.root / "Cache"
        cache.mkdir()
        old, fresh, busy, changed = [cache / (c*32+".partial") for c in "abcd"]
        unrelated = cache/"user.partial"
        project = self.root/"Projects"/"demo.rncclone"
        project.parent.mkdir()
        for f in (old,fresh,busy,changed,unrelated,project):
            f.write_bytes(b"abc")
            if f != fresh:
                os.utime(f, (time.time()-90000,)*2)
        progress = lambda *args: None
        rows, errors = storage.inventory(self.root,self.stop,progress)
        self.assertFalse(errors)
        self.assertEqual(sum(g.size for g in rows if g.kind=="cache"), 9)
        changed.write_bytes(b"new-data")
        removed, size, skipped = storage.remove_selected(self.root,rows,{busy},self.stop,progress)
        self.assertEqual((removed,size), (1,3))
        self.assertFalse(old.exists())
        self.assertEqual(set(skipped), {busy,changed,project})
        self.assertTrue(all(f.exists() for f in (fresh,busy,changed,unrelated,project)))

    def test_cancel_and_hardlink(self):
        folder=self.root/"Cache"
        folder.mkdir()
        f=folder/("a"*32+".partial")
        f.write_bytes(b"abc")
        self.stop.set()
        with self.assertRaises(InterruptedError):
            storage.inventory(self.root,self.stop,lambda *args: None)
        link=self.root/"alias"
        link.hardlink_to(f)
        self.assertIsNone(storage.snapshot(f))
        self.assertTrue(f.exists())

    def test_receipt(self):
        src=self.root/"input.mp4"
        src.write_bytes(b"sample")
        args=(src,self.root/"Kho",self.root,"test")
        target=Path(library.store(*args))
        self.assertEqual(library.store(*args),str(target))
        self.assertEqual(len(list(target.parent.iterdir())),1)
        target.write_bytes(b"edited by user")
        with self.assertRaises(ValueError):
            library.verified(target)
        with self.assertRaises(ValueError):
            library.store(*args)
        self.assertEqual(target.read_bytes(),b"edited by user")

    def test_pair_by_name(self):
        n={"inputs":{"v":"a","s":"b"}}
        results={"a":[{"v":"clip 1.mp4"},{"v":"clip-2.mp4"}],
                 "b":[{"s":"Clip_2.srt"},{"s":"clip1.srt"}]}
        self.assertEqual([r["s"] for r in join(n,results)],["clip1.srt","Clip_2.srt"])
        results["b"].append({"s":"clip-1.srt"})
        with self.assertRaises(ValueError):
            join(n,results)

    def test_metric_text_fits_immediately_after_scan(self):
        from PySide6.QtWidgets import QApplication
        from PySide6.QtCore import Qt
        app=QApplication.instance() or QApplication([])
        with patch.object(storage.StorageDialog, "scan"):
            d=storage.StorageDialog(None,self.root)
        d.setAttribute(Qt.WA_DontShowOnScreen)
        d.show()
        app.processEvents()
        try:
            for width, values in ((1035,["8,0 KB","84,7 KB","0 B","8,0 KB"]),
                                  (680,["1023,9 GB"]*4),
                                  (1035,["1023,9 MB"]*4)):
                d.resize(width,710)
                for field,value in zip(d.metrics,values):
                    field.setText(value)
                d.layout_metrics()
                # No processEvents after setText. The first paint must fit too.
                for box,caption,amount in d.tiles:
                    self.assertLess(caption.geometry().right(),amount.x())
                    self.assertLess(amount.geometry().right(),box.width()-10)
                    for w in (caption,amount):
                        self.assertGreaterEqual(w.width(),w.fontMetrics().horizontalAdvance(w.text()))
        finally:
            d.reject()
