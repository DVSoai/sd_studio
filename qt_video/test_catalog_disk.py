import unittest,tempfile,sys
from pathlib import Path
from unittest.mock import Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"editor"))
from video_sources import Catalog

class Disk(unittest.TestCase):
    def test_resume(self):
        from unittest.mock import MagicMock,patch
        from video_sources import direct_mp4,platform
        self.assertEqual(platform("https://m.hongguoshipin.com/detail"),"Hongguo")
        for status in (200,206):
            with tempfile.TemporaryDirectory() as tmp,patch("requests.get") as get:
                r=get.return_value.__enter__.return_value
                r.status_code=200
                r.headers={"Content-Length":"6","ETag":'"one"'}
                r.iter_content.return_value=[b"abc"]
                args=("https://example.org/sample.mp4",Path(tmp)/"sample.mp4",Path(tmp)/"result.mp4",lambda *_:None)
                with self.assertRaises(ValueError):direct_mp4(*args)
                r.status_code=status
                if status==206:
                    r.headers["Content-Range"]="bytes 3-5/6"
                    r.iter_content.return_value=[b"def"]
                else:
                    r.headers["ETag"]='"two"'
                    r.iter_content.return_value=[b"123456"]
                direct_mp4(*args)
                self.assertEqual(args[2].read_bytes(),b"abcdef" if status==206 else b"123456")
                self.assertEqual(get.call_args.kwargs["headers"]["Range"],"bytes=3-")
                self.assertEqual(get.call_args.kwargs["headers"]["If-Range"],'"one"')

    def test_reload(self):
        with tempfile.TemporaryDirectory() as tmp:
            cat=Catalog(None,Path(tmp),True,100)
            cat.fetch=Mock(return_value=dict(series=[dict(id="a")]))
            req=dict(action="hongguo-page",category=1,page=1)
            cat.query(req)
            other=Catalog(None,Path(tmp),True,100)
            other.fetch=cat.fetch
            self.assertEqual(other.query(req)["series"][0]["id"],"a")
            self.assertEqual(cat.fetch.call_count,1)
            other.query(dict(req,page=2))
            self.assertEqual(cat.fetch.call_count,2)
            cat.fetch.return_value=dict(episodes=[dict(number=1)])
            req=dict(action="episodes",source="Hongguo",id="a")
            cat.query(req)
            other.query(req)
            self.assertEqual(cat.fetch.call_count,3)
            other.query(dict(req,refresh=True))
            self.assertEqual(cat.fetch.call_count,4)

if __name__=="__main__":unittest.main()
