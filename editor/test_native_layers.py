"""Run with a disposable video containing audio, at least six seconds long."""
def main():
    import sys,time,tempfile
    from pathlib import Path
    from PySide6.QtWidgets import QApplication
    sys.path.insert(0,str(Path.cwd()/"editor"))
    from timeline_project import TimelineProject
    from timeline_render import export_timeline,ExportOptions
    import native_layers
    from unittest.mock import patch
    app=QApplication([])
    root=Path(tempfile.mkdtemp())
    print(root)
    p=TimelineProject("219")
    for i in range(2):
        track=p.add_track()
        c=p.import_clip(Path(sys.argv[1]).resolve(),track,0)
        if i:
            c.duration=4900
            c.start=500
            c.base["scale"]=.6
            c.set_key("opacity",0,0,"linear")
            c.set_key("opacity",1600,1,"linear")
            c.set_key("swirl",0,0,"linear")
            c.set_key("swirl",2100,1,"linear")
            c.set_key("swirl",3100,0,"linear")
            c.set_key("reveal",0,0,"linear")
            c.set_key("reveal",2200,1,"linear")
    p.save(root/"layers.rncclone")
    p=TimelineProject.load(root/"layers.rncclone")
    def run(k,gpu):
        start=time.monotonic()
        seen=[]
        def update(a,b,m):
            if m and "·" in m:seen.append(m)
        export_timeline(p,root/(k+".mp4"),ExportOptions(prefer_gpu=gpu),update=update)
        print(k,round(time.monotonic()-start,2),seen)
        assert (root/(k+".mp4")).stat().st_size>0
        if k=="native":assert seen and "FFmpeg" in seen[-1]
    assert p.duration>=5400
    run("native",True)
    with patch.object(native_layers,"build",return_value=None):
        run("original",True)
    run("cpu",False)
    
    import subprocess,sys,re
    from pathlib import Path
    base=root
    for p in base.glob("*.mp4"):
        subprocess.run(["ffprobe","-v","error","-show_entries","stream=codec_name,nb_frames,duration:stream_tags=encoder","-of","compact",str(p)],check=True)
        subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(p),"-f","null","-"],check=True)
    r=subprocess.run(["ffmpeg","-hide_banner","-i",str(base/"native.mp4"),"-i",str(base/"original.mp4"),"-lavfi","ssim=stats_file=-","-f","null","-"],capture_output=True,check=True)
    scores=[float(x) for x in re.findall(rb"All:([0-9.]+)",r.stdout)]
    print("frames",len(scores),"avg",sum(scores)/len(scores),"min",min(scores),"worst",scores.index(min(scores)))

if __name__=="__main__":main()
