import subprocess
from pathlib import Path

def fixtures(root,ff):
    for name,codec,size in [('A','libx265','640x360'),('B','libx264','480x360'),('C','libx265','480x360')]:
        for i in [1,2]:
            dest=root/f"SDMix217{name} - Tập {i:03}.mp4"
            subprocess.run([ff,"-v","error","-nostdin","-f","lavfi","-i",
                f"color={'red' if i==1 else 'blue'}:s={'640x360' if i==1 else size}:r=24:d=2",
                "-f","lavfi","-i",f"sine=frequency={440*i}:duration=2:sample_rate=48000",
                "-c:a","aac","-c:v","libx264" if i==1 else codec,"-preset","ultrafast",
                *(["-x265-params","log-level=error:pools=2"] if i==2 and codec=='libx265' else []),dest],check=True)

import os, sys, tempfile, time, array
os.environ['QT_QPA_PLATFORM']='offscreen'
from PySide6.QtWidgets import QApplication,QWidget
from video_merge import MergeProgress, MergeJob

def wait(condition):
    limit=time.monotonic()+35
    while not condition():
        app.processEvents()
        if time.monotonic()>limit:
            raise TimeoutError('merge')
        time.sleep(.015)

def validate(path,job):
    p=job.probe(path)
    assert p['codec']=='h264' and p['size']==(640,360) and p['fps']==24 and p['audio'],p
    assert abs(p['duration']-4)<.08
    frames=job.command('-i',path,'-vf','scale=16:8','-pix_fmt','rgb24','-f','rawvideo','-')
    n=16*8*3
    assert len(frames)==96*n,(path,len(frames)/n)
    switch=next(i for i in range(96) if frames[n*i+8*3+2]>180)
    assert switch==48,switch
    assert frames[47*n+8*3]>180
    if '217A' not in path.name:
        assert frames[60*n+2]<50 # padding
    samples=array.array('h')
    samples.frombytes(job.command('-i',path,'-ac','1','-ar','48000','-f','s16le','-'))
    freq=[]
    for k in (1.8,2.1):
        chunk=samples[int(k*48000):int(k*48000)+4800]
        freq.append(10*sum(a<=0<b for a,b in zip(chunk,chunk[1:])))
    assert all(abs(a-b)<=10 for a,b in zip(freq,[440,880])),freq
    print(path.name,p['duration'],switch,freq,flush=True)
    return p['duration']

if __name__=='__main__':
    app=QApplication([])
    parent=QWidget()
    parent.release=Path(__file__).resolve().parents[1]/'bin/Release'
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        source=Path(sys.argv[1]) if len(sys.argv)>1 else root
        if source==root:
            fixtures(root,parent.release/'HongguoBridge/ffmpeg.exe')
        for case in 'ABC':
            prefix='SDMix217'+case
            paths=sorted(source.glob(prefix+' - Tập *.mp4'))
            assert len(paths)==2,paths
            dest=root/(prefix+'.mp4')
            for cancel in [True,False]:
                d=MergeProgress(parent,paths,dest)
                d.open()
                d.job.start()
                wait(lambda:d.box.isVisible() or d.job.isFinished())
                assert d.box.isVisible() and not dest.exists(),d.job.error
                reason=d.job.issues[1].lower()
                assert ('codec' in reason)==(case!='B') and ('kích thước' in reason)==(case!='A'),reason
                if cancel:
                    d.stop.click()
                    wait(lambda:not d.isVisible())
                    assert not dest.exists()
                else:
                    d.go.click()
                    wait(lambda:d.stop.text()=='Đóng')
                    assert d.job.success,d.job.error
                    actual=validate(dest,d.job)
                    if source!=root:
                        expected=validate(next(source.glob(prefix+' - Ghép*.mp4')),d.job)
                        assert abs(actual-expected)<.05
                    d.stop.click()
        print("PASS mixed merges, cancellation, video frames and audio transitions")
