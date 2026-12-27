import sys,tempfile,time,json,shutil
from pathlib import Path
from PySide6.QtWidgets import QApplication,QWidget
from PySide6.QtCore import Qt
from video_merge import MergeProgress, EncoderFailure

app=QApplication([])
parent=QWidget()
parent.release=Path(__file__).resolve().parents[1]/'bin/Release'
source=Path.home()/'AppData/Local/Rinachi Studio/Output/SDMergeTest217'
root=parent.release.parent
def wait(condition):
    limit=time.monotonic()+130
    while not condition():
        app.processEvents()
        time.sleep(.015)
        assert time.monotonic()<limit

def check(prefix,mode):
    with tempfile.TemporaryDirectory(dir=root) as temp:
        files=sorted(source.glob(prefix+' - Tập *.mp4'))
        assert len(files)==2
        dest=Path(temp)/'merged.mp4'
        d=MergeProgress(parent,files,dest)
        d.setAttribute(Qt.WA_DontShowOnScreen)
        j=d.job
        seen=set()
        if mode=='fallback':
            original=j.stream
            def fail_gpu(*args):
                if j.encoder.startswith('h264_'):
                    raise EncoderFailure('simulated')
                return original(*args)
            j.stream=fail_gpu
        d.open()
        j.start()
        wait(lambda:d.box.isVisible() or j.isFinished())
        assert d.box.isVisible(),j.error
        def capture(name):
            app.processEvents()
            d.grab().save(str(root/('gpu217-'+name+'.png')))
        if mode=='normal':
            capture('confirm')
        assert all(d.table.visualItemRect(d.table.topLevelItem(i)).intersects(d.table.viewport().rect()) for i in range(2))
        d.go.click()
        def tick():
            seen.update(p.suffix for p in Path(temp).rglob('*') if p.is_file())
            return d.bar.value()>1 or j.isFinished()
        wait(tick)
        if mode=='cancel':
            d.stop.click()
            wait(lambda:not d.isVisible())
            assert not dest.exists() and not list(Path(temp).iterdir())
            print('PASS cancel cleanup')
            return
        if mode=='normal':
            capture('progress')
            d.toggle.click()
            capture('details')
            d.toggle.click()
        wait(lambda:d.stop.text()=='Đóng')
        assert j.success,j.error
        assert not seen.intersection({'.mov','.mkv','.wav','.pcm'})
        if mode=='normal':
            capture('done')
        def meta(path):
            return json.loads(j.command('-show_entries','stream=codec_name,width,height,nb_frames,duration:stream_tags=encoder','-of','json',path,probe=True))['streams']
        m=meta(dest)
        ref=meta(next(source.glob(prefix+' - Ghép*.mp4')))
        print(mode,j.encoder,m,ref,seen,flush=True)
        assert j.encoder==('libx264' if mode=='fallback' else 'h264_qsv')
        assert j.encoder in m[0]['tags']['encoder']
        assert abs(float(m[0]['duration'])-float(ref[0]['duration']))<.1
        assert all(b.isVisible() for b in d.results)
        actions=[]
        parent.open_path=lambda p: actions.append(p)
        parent.create=lambda paths: actions.extend(paths)
        for b in d.results:
            b.click()
        assert actions==[dest.parent,dest,dest] and not d.isVisible()
        print('PASS folder, play and project button targets')
        if mode=='normal':
            shutil.copyfile(dest,root/'gpu217-sample.mp4')
        app.processEvents()

if __name__=='__main__':
    check('SDGPU217','normal')
    check('SDMix217A','fallback')
    check('SDGPU217','cancel')
