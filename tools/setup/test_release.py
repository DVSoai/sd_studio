from pathlib import Path
import hashlib
import io
import json
import tempfile
import threading
import unittest
import zipfile
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from release_engine import APP, Updater, check_path, valid_url


class Releases(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.signer=Ed25519PrivateKey.generate()
        self.files={}
        self.requests=[]
        test=self
        class Server(BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def do_GET(self):
                test.requests.append(self.path)
                data=test.files.get(self.path[1:])
                if data is None:
                    self.send_error(404)
                    return
                offset=int(self.headers.get("Range","bytes=0-")[6:-1])
                self.send_response(206 if offset else 200)
                self.send_header("Content-Length",str(len(data)-offset))
                if offset:
                    self.send_header("Content-Range",f"bytes {offset}-{len(data)-1}/{len(data)}")
                self.end_headers()
                self.wfile.write(data[offset:])
        server=ThreadingHTTPServer(("127.0.0.1",0),Server)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        threading.Thread(target=lambda:server.serve_forever(.02),daemon=True).start()
        self.up=Updater(self.root,self.signer.public_key().public_bytes_raw(),
                        "http://127.0.0.1:"+str(server.server_port))
        self.publish(1)

    def publish(self,rev):
        packages={}
        for group,name,text in (("studio",APP,str(rev)),("runtime","AI/runtime/workers/python.exe","runtime"),
                                ("vision","AI/runtime/llama/llama-mtmd-cli.exe","vision")):
            buf=io.BytesIO()
            with zipfile.ZipFile(buf,"w") as archive:
                archive.writestr(zipfile.ZipInfo(name),text)
            data=buf.getvalue()
            path=group+".zip"
            self.files[path]=data
            packages[group]=dict(path=path,sha256=hashlib.sha256(data).hexdigest(),
                   size=len(data),unpacked=len(text),files={name:[len(text),hashlib.sha256(text.encode()).hexdigest()]})
        raw=json.dumps(dict(product="SD Studio",format=1,version="1.0.0."+str(rev),packages=packages)).encode()
        self.files["release.signed"]=self.signer.sign(raw)+raw

    def test_install_update(self):
        u=self.up
        u.update()
        self.assertNotIn("/vision.zip",self.requests)
        models=u.app/"AI/models"
        self.assertFalse(models.exists())
        models.mkdir()
        (models/"keep").write_text("user")
        u.component("vision")
        self.assertEqual(self.requests.count("/vision.zip"),1)
        self.publish(2)
        u.update(check=True)
        self.assertEqual((u.app/APP).read_text(),"1")
        self.assertEqual(self.requests.count("/runtime.zip"),1)
        self.files.clear()
        u.update()
        self.assertEqual((u.app/APP).read_text(),"2")
        self.assertEqual((models/"keep").read_text(),"user")
        u.component("vision")
        self.assertEqual(self.requests.count("/vision.zip"),1)
        self.assertIn("ngoại tuyến",u.update())
        self.publish(1)
        with self.assertRaises(ValueError):u.update()
        self.assertEqual((u.app/APP).read_text(),"2")

    def test_corruption(self):
        u=self.up
        u.update()
        self.publish(2)
        self.files["release.signed"]+=b"!"
        with self.assertRaises(ValueError):u.update()
        self.publish(2)
        self.files["studio.zip"]=b"x"*len(self.files["studio.zip"])
        with self.assertRaises(ValueError):u.update()
        self.assertEqual((u.app/APP).read_text(),"1")
        self.publish(2)
        u.update(check=True)
        (u.pending/APP).write_text("!")
        with self.assertRaises(ValueError):u.update()
        self.assertEqual((u.app/APP).read_text(),"1")
        u.update(check=True)
        u.update()
        self.assertEqual((u.app/APP).read_text(),"2")

    def test_resume(self):
        u=self.up
        u.cache.mkdir()
        data=self.files["runtime.zip"]
        (u.cache/(hashlib.sha256(data).hexdigest()+".part")).write_bytes(data[:35])
        u.update()
        self.assertEqual(self.requests.count("/runtime.zip"),1)
        (u.app/APP).write_text("-")
        u.update()
        self.assertEqual((u.app/APP).read_text(),"1")

    def test_recover(self):
        u=self.up
        u.update()
        (u.app/"AI/models").mkdir()
        (u.app/"AI/models/keep").write_text("user")
        self.publish(2)
        u.update(check=True)
        (self.root/".switch").write_text(json.dumps(["AI/models"]))
        u.app.rename(self.root/"previous")
        (self.root/"previous/AI/models").rename(u.pending/"AI/models")
        u.recover()
        self.assertEqual((u.app/"AI/models/keep").read_text(),"user")
        self.assertEqual((u.app/APP).read_text(),"1")

    def test_paths(self):
        for s in ("../app","C:/folder","file:stream","foo/CON","/tmp","foo\\bar"):
            with self.assertRaises(ValueError):check_path(s)
        for s in ("http://example.com","file:///X","https://user:pwd@foo"):
            with self.assertRaises(ValueError):valid_url(s)


if __name__=="__main__":unittest.main()
