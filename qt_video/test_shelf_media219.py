"""Real local media, no user state or external account required."""
import json,os,subprocess,threading,tempfile,wave,sys
from pathlib import Path
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from array import array
from speech_engine import Audio
from video_sources import transfer,fragment_folder
import rnv
release=Path(__file__).resolve().parents[1]/"bin/Release"
os.environ["PATH"]=str(release/"HongguoBridge")+os.pathsep+os.environ["PATH"]

def ff(*args):
    subprocess.run(["ffmpeg.exe","-loglevel","error","-nostdin",*args],check=True)

with tempfile.TemporaryDirectory() as d:
    root=Path(d)
    os.environ["SD_STUDIO_QT_VIDEO_TEST_STATE"]=d
    clips=[]
    for i,rate in enumerate([44100,0,48000]):
        out=root/f"clip{i}.mp4"
        args=["-f","lavfi","-i",f"sine=frequency={420+i*100}:sample_rate={rate}","-c:a","aac"] if rate else []
        ff("-f","lavfi","-i","color=s=320x180:r=25",*args,"-t","1","-c:v","libx264",out)
        clips.append(str(out))
    virtual=root/"sample.rnv"
    rnv.create(virtual,clips)
    audio=root/"speech.wav"
    Audio(root,None).virtual_audio(virtual,audio)
    with wave.open(str(audio),"rb") as f:
        assert f.getnframes()==48000 and f.getframerate()==16000
        chunks=[max(array("h",f.readframes(16000))) for _ in clips]
        assert chunks[0]>500 and chunks[1]==0 and chunks[2]>500,chunks
        print("PASS RNV 44.1k/silent/48k",chunks,flush=True)

    ff("-f","lavfi","-i","testsrc2=s=320x180:r=25","-t","6","-c:v","libx264","-g","25","-hls_time","1","-hls_list_size","0","-hls_playlist_type","vod",root/"movie.m3u8")
    seen=[]
    class Handler(SimpleHTTPRequestHandler):
        def __init__(self,*args,**kwargs):super().__init__(*args,directory=d,**kwargs)
        def log_message(self,*args):pass
        def do_GET(self):
            seen.append(self.path)
            if self.path=="/movie2.ts" and not ready:
                return self.send_error(404)
            super().do_GET()
    ready=False
    server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        job=dict(Url=f"http://127.0.0.1:{server.server_port}/movie.m3u8",Path=str(root/"done.mp4"),Quality="best",ExpectedSeconds=6,Status="Đang chờ",GroupKey="Video:local",Error="",RequireFull=False)
        def query(action,**params):
            inp=root/"input.json"
            out=root/"reply.json"
            out.unlink(missing_ok=True)
            inp.write_text(json.dumps(dict(action=action,**params)),"utf8")
            subprocess.run([release/"SD Studio.exe","--qt-video-query",inp,out],check=True,timeout=100)
            return json.loads(out.read_text("utf8"))
        if "--exe" in sys.argv:
            (root/"film-queue.json").write_text(json.dumps([job]),"utf8")
            first=query("download-next",groupKey=job["GroupKey"])
            assert not first["ok"],first
        else:
            try:transfer(release,job,print)
            except ValueError as exc:print(str(exc)[-190:])
            else:raise AssertionError("Expected incomplete transfer")
        print("checkpoint",[p.name for p in fragment_folder(job).iterdir()],seen,flush=True)
        assert "/movie1.ts" in seen and not Path(job["Path"]).exists()
        seen.clear()
        ready=True
        if "--exe" in sys.argv:
            assert query("queue-retry",url=job["Url"],path=job["Path"])["ok"]
            res=query("download-next",groupKey=job["GroupKey"])
            assert res["ok"],res
        else:transfer(release,job,lambda _:None)
        assert "/movie1.ts" not in seen and "/movie5.ts" in seen,seen
        assert not fragment_folder(job).exists()
        ff("-i",job["Path"],"-f","null","-")
        print("PASS HLS retry",seen)
    finally:
        server.shutdown()
        server.server_close()
