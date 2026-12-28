"""Isolated regressions for downloads, follow notifications and the Qt shelf."""
import json,os,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from video_worker import Worker,series_path
from link_profiles import cookie_options
from video_library import scan
from video_page import QueueDialog,QWidget,QApplication

class Test219(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root=Path(folder.name)
        env=patch.dict(os.environ,SD_STUDIO_QT_VIDEO_TEST_STATE=folder.name)
        env.start()
        self.addCleanup(env.stop)
        self.w=Worker(Path(__file__).resolve().parents[1]/"bin/Release",self.root/"reply")
    def test_follow(self):
        f=self.root/"tv-favorites.json"
        f.write_text(json.dumps([dict(Id="22",Title="Demo",Address="https://www.tvmaze.com/shows/22",Episodes=1)]))
        with patch.object(self.w.catalog,"query") as read:
            read.return_value=dict(episodes=[dict(season=1,episode=1,number=1),dict(season=2,episode=1,number=2)])
            payload=dict(action="follow-refresh",source="Phim truyền hình",id="22")
            self.assertEqual(self.w.request(payload),dict(episodes=2,seasons=2,added=1))
            self.assertEqual(self.w.request(payload)["added"],0)
        updates=self.w.request(dict(action="follow-updates"))["updates"]
        self.assertEqual(len(updates),1)
        self.assertFalse(updates[0]["seen"])
        self.assertTrue(self.w.request(dict(action="follow-seen",key=updates[0]["key"]))["updates"][0]["seen"])
        self.w.request(dict(action="follow-remove",items=[dict(source="Phim truyền hình",id="22")]))
        self.assertEqual(self.w.request(dict(action="follow-updates"))["updates"],[])
    def test_cookie_scope(self):
        path=self.root/"sample.txt"
        path.write_text(".youtube.com\tTRUE\t/\tTRUE\t0\ta\tfake\n.youtube.com.invalid\tTRUE\t/\tTRUE\t0\tb\tignore\n")
        (self.root/"download-profiles.json").write_text(json.dumps({"YouTube":{"active":str(path)}}))
        self.assertFalse(cookie_options("https://example.com/",self.root))
        _,file=cookie_options("https://youtu.be/sample",self.root)
        self.assertIn("fake",Path(file).read_text())
        self.assertNotIn("ignore",Path(file).read_text())
        self.assertIn("ignore",path.read_text())
    def test_path(self):
        path=series_path(self.root/"Output","MangoTV","Tên: phim","999"," - Tập 001")
        self.assertEqual(path.parent.name,"Tên_ phim [999]")
        path.parent.mkdir(parents=True)
        path.write_bytes(b"broken")
        self.assertFalse(scan(self.root,0))
        (self.root/"video-download-log.txt").write_bytes(b"x\n"*5300000+b"last\n")
        result=self.w.request(dict(action="log"))["lines"]
        self.assertEqual((len(result),result[-1]),(1000,"last"))
    def test_mango(self):
        self.w.catalog.translate=False
        with patch("video_sources.mango_episodes",return_value=[dict(title="Demo")]):
            self.assertEqual(self.w.request(dict(action="mango-page",query="https://www.mgtv.com/b/912602/24871825.html"))["series"][0]["id"],"912602")
    def test_progress(self):
        parent=QWidget()
        dialog=QueueDialog(parent)
        dialog.set_items(dict(jobs=[dict(url=str(i),path="demo",status="Hoàn tất" if i==0 else "Đang tải",groupKey="demo") for i in (0,1)]))
        dialog.running=True
        dialog.download_group=""
        dialog.update_progress({"url":"1","progress":"50% 2.00MiB/s"})
        row=dialog.progress_rows["1"]
        self.assertEqual(row.bar.value(),75)
        self.assertIn("/s",row.rate.text())
        dialog.update_bubble()
        self.assertIn("75%",dialog.bubble.text())
        dialog.close()

if __name__=="__main__":
    app=QApplication([])
    unittest.main()
