"""Exercise the real requests transport against a loopback-only receiver."""
import hashlib
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
import tempfile
import threading
import json
import os
import re
import subprocess
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit

import requests
from PySide6.QtGui import QImage,QColor
from auto_graph import graph
from auto_worker import run
from auto_publish import upload,tiktok_chunks,thumbnail,cover_ms,MIB


class Sink(BaseHTTPRequestHandler):
    def log_message(self,*args):pass

    def do_POST(self):
        test=self.server.test
        data=self.rfile.read(int(self.headers.get("Content-Length","0")))
        route=urlsplit(self.path).path
        test.order.append(route)
        def send(body,code=200,**headers):
            self.send_response(code)
            for key,value in headers.items():self.send_header(key,value)
            self.end_headers()
            self.wfile.write(json.dumps(body).encode())
        if route=="/upload/youtube/v3/videos":
            test.youtube=json.loads(data)
            send({},Location="https://www.googleapis.com/yt-stream")
        elif route=="/yt-stream":
            if self.headers["Content-Range"].startswith("bytes */"):
                test.resumes+=1
                send({},308,Range="bytes=0-"+str(test.offset-1))
            elif test.break_once and test.offset:
                test.break_once=False
                send({},503)
            else:
                test.accept_upload(self.headers,data)
                if test.offset==test.video.stat().st_size:send({"id":"demo"},201)
                else:send({},308,Range="bytes=0-"+str(test.offset-1))
        elif route=="/youtube/v3/videos":send({"items":[{"status":{"uploadStatus":"processed"}}]})
        elif route.endswith("thumbnails/set"):
            test.cover=data
            send({"items":[{}]})
        elif route.endswith("creator_info/query/"):send({"data":{"privacy_level_options":["SELF_ONLY"]}})
        elif route.endswith("video/init/"):
            test.init=json.loads(data)
            send({"data":{"publish_id":"t1","upload_url":"https://open-upload.tiktokapis.com/tt-stream"}})
        elif route=="/tt-stream":
            test.accept_upload(self.headers,data)
            send({},201 if test.offset==test.video.stat().st_size else 206)
        elif route.endswith("status/fetch/"):send({"data":{"status":test.tt_status,"publicaly_available_post_id":["56789"]}})
        elif route.endswith("/video_reels"):
            if json.loads(data)["upload_phase"]=="start":send({"upload_url":"https://rupload.facebook.com/fb","video_id":"12"})
            else:send({"success":True})
        elif route=="/fb":
            test.received.update(data)
            send({"success":True})
        elif route=="/v27.0/12/thumbnails":
            test.cover=data
            send({"success":test.allow_cover})
        elif route=="/own":
            test.custom_size=len(data)
            send({})
        else:send({},404)

    do_GET=do_PUT=do_POST


class Publishing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root=Path(tmp.name)
        cls.video=cls.root/"clip.mov"
        subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-f","lavfi","-i",
                        "testsrc2=s=960x540:r=30","-t","1.6","-pix_fmt","rgb24","-threads","2","-c:v","rawvideo",
                        str(cls.video)],check=True,timeout=45)
        if cls.video.stat().st_size<=64*MIB:raise AssertionError("Need a multi-chunk sample")
        cls.png=cls.root/"cover.png"
        im=QImage(360,180,QImage.Format_RGB32)
        im.fill(QColor("#225588"))
        assert im.save(str(cls.png))
        with cls.video.open("rb") as src:cls.expected=hashlib.file_digest(src,"sha256").hexdigest()

    def setUp(self):
        self.offset=0
        self.order=[]
        self.resumes=0
        self.received=hashlib.sha256()
        self.break_once=False
        self.allow_cover=True
        self.tt_status="PUBLISH_COMPLETE"
        s=ThreadingHTTPServer(("127.0.0.1",0),Sink)
        s.test=self
        threading.Thread(target=s.serve_forever,daemon=True).start()
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)
        client=requests.Session()
        client.trust_env=False
        self.addCleanup(client.close)
        def loop(method,url,**kwargs):
            self.assertFalse(kwargs["allow_redirects"])
            return client.request(method,"http://127.0.0.1:"+str(s.server_port)+urlsplit(url).path,**kwargs)
        self.enterContext(patch("requests.request",loop))
        self.events=self.enterContext(patch("auto_worker.event"))
        self.keys={}
        self.enterContext(patch("keyring.get_password",lambda service,name:self.keys.get(name)))
        self.enterContext(patch("keyring.set_password",lambda service,name,value:self.keys.update({name:value})))
        self.enterContext(patch("keyring.delete_password",lambda service,name:self.keys.pop(name)))

    def accept_upload(self,headers,data):
        self.assertEqual(headers["Content-Range"],f"bytes {self.offset}-{self.offset+len(data)-1}/{self.video.stat().st_size}")
        self.offset+=len(data)
        self.received.update(data)

    def test_youtube_interrupted(self):
        self.break_once=True
        g=graph("upload","video youtube")
        g["nodes"][1]["value"]=str(self.video)
        n=g["nodes"][2]
        n["options"]=dict(Live=True,thumbnail_path=str(self.png),made_for_kids=True,contains_synthetic_media=True)
        out=self.root/"run"
        job=dict(graph=g,output=str(out),retry=2,skip=True,keep=False,approved=n["id"],token="fake-test-token")
        with self.assertRaisesRegex(RuntimeError,"503"):run(job)
        self.assertEqual(self.offset,8*MIB)
        run(job)
        run(job)
        self.assertTrue(any(call.kwargs.get("message")=="https://youtu.be/demo" and call.kwargs.get("status")=="Đã xử lý" for call in self.events.call_args_list))
        self.assertEqual(self.resumes,1)
        self.assertEqual(self.order.count("/upload/youtube/v3/videos"),1)
        self.assertEqual(self.expected,self.received.hexdigest())
        self.assertEqual(self.cover,self.png.read_bytes())
        self.assertTrue(self.youtube["status"]["containsSyntheticMedia"])
        self.assertFalse(self.keys)
        for file in out.rglob("*.json"):
            self.assertNotIn("fake-test-token",file.read_text("utf8"))
            self.assertNotIn("/yt-stream",file.read_text("utf8"))

    def test_tiktok(self):
        for size in (16*MIB+1,64*MIB):self.assertEqual(tiktok_chunks(size),(size,1))
        self.assertEqual(tiktok_chunks(64*MIB+1),(10*MIB,6))
        self.assertIn("56789 · t1",upload("tiktok",dict(cover_time_seconds=0.505,is_aigc=True),self.video,"fake"))
        self.assertEqual(self.init["post_info"]["video_cover_timestamp_ms"],505)
        self.assertTrue(self.init["post_info"]["is_aigc"])
        self.assertEqual(self.order.count("/tt-stream"),self.video.stat().st_size//(10*MIB))
        self.assertEqual(self.expected,self.received.hexdigest())

    def test_facebook(self):
        upload("facebook",dict(Target="123",thumbnail_path=str(self.png)),self.video,"fake")
        self.assertIn(self.png.read_bytes(),self.cover)
        self.assertEqual(self.expected,self.received.hexdigest())
        self.assertEqual(self.order,["/v27.0/123/video_reels","/fb","/v27.0/12/thumbnails","/v27.0/123/video_reels"])

    def test_bad_cover_never_finishes(self):
        self.allow_cover=False
        with self.assertRaisesRegex(RuntimeError,"Chưa xuất bản"):
            upload("facebook",dict(Target="123",thumbnail_path=str(self.png)),self.video,"fake")
        self.assertEqual(self.order.count("/v27.0/123/video_reels"),1)

    def test_cover_limits(self):
        with self.assertRaises(ValueError):cover_ms({"cover_time_seconds":1.6},self.video)
        bad=self.root/"bad.png"
        bad.write_bytes(b"invalid")
        with self.assertRaises(ValueError):thumbnail("youtube",bad)
        bad.write_bytes(self.png.read_bytes()+b"0"*(2*MIB))
        with self.assertRaises(ValueError):thumbnail("youtube",bad)
        self.assertEqual(thumbnail("facebook",bad),"image/png")
        self.assertFalse(self.order)

    def test_custom(self):
        upload("publish-api",dict(Target="https://example.invalid/own"),self.video,"fake")
        self.assertGreater(self.custom_size,self.video.stat().st_size)

    def test_two_channels(self):
        from auto_accounts import access
        with patch("google.oauth2.credentials.Credentials") as cls,patch("auto_accounts.channels") as listing:
            cls.return_value.token="demo-token"
            for cid in ("first","second"):
                listing.return_value=[{"id":cid}]
                self.assertEqual(access(cid),"demo-token")
            with self.assertRaises(RuntimeError):access("first")

    def test_tiktok_secret(self):
        from auto_accounts import main,social_secret
        a=main(dict(action="social",kind="tiktok",token="dummy"))
        self.assertNotIn("dummy",json.dumps(a))
        self.assertEqual(a["choices"],["SELF_ONLY"])
        self.assertEqual(social_secret("tiktok",a["credential"]),"dummy")
        main(dict(action="social",kind="tiktok",credential=a["credential"],forget=True))
        self.assertFalse(self.keys)

    def test_changed_cover_blocks_old_session(self):
        self.break_once=True
        cover=self.root/"new.png"
        cover.write_bytes(self.png.read_bytes())
        g=graph("recheck","video youtube")
        g["nodes"][1]["value"]=str(self.video)
        n=g["nodes"][2]
        n["options"]=dict(Live=True,thumbnail_path=str(cover))
        job=dict(graph=g,output=str(self.root/"changed"),retry=0,skip=True,keep=False,approved=n["id"],token="dummy")
        with self.assertRaisesRegex(RuntimeError,"503"):run(job)
        cover.write_bytes(self.png.read_bytes()+b"0")
        with self.assertRaisesRegex(ValueError,"kết quả lần đăng trước"):run(job)
        self.assertEqual(self.order.count("/upload/youtube/v3/videos"),1)
        self.assertEqual(self.resumes,0)

    def test_tiktok_processing(self):
        self.tt_status="PROCESSING_UPLOAD"
        with patch("auto_publish.time.sleep") as sleep:
            result=upload("tiktok",{},self.video,"dummy")
        self.assertIn("đang xử lý",result)
        self.assertNotIn("Đã đăng",result)
        self.assertEqual(sleep.call_count,23)
