"""Decode a complete MA06 DESIRES export and compare with the original timeline."""
import json,subprocess,os,sys
from pathlib import Path
import numpy as np
from PySide6.QtGui import QImage
from PySide6.QtCore import Qt

def verify(source,video,voice=None):
    # The 24 clips share one narration WAV. With independent TTS runs the
    # reference timeline still supplies cuts but each export needs its own WAV.
    original=json.loads(source.read_text("utf-8"))["video_layers"]
    images=sorted((r for r in original["items"] if r["kind"]=="image"),key=lambda x:x["start"])
    sound=sorted((r for r in original["items"] if r["kind"]=="audio"),key=lambda x:x["start"])
    assert len(images)==len(sound)==24
    info=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_entries","stream=codec_name,width,height,avg_frame_rate,duration,sample_rate,channels,nb_frames","-of","json",str(video)]))
    print(info)
    stream=next(s for s in info["streams"] if "width" in s)
    assert (stream["width"],stream["height"],stream["avg_frame_rate"])==(1920,1080,"30/1")
    total=sound[-1]["start"]+sound[-1]["duration"]
    assert abs(float(stream["duration"])-total)<.04
    def pcm(path):
        return np.frombuffer(subprocess.check_output(["ffmpeg","-nostdin","-v","error","-xerror","-i",str(path),"-map","0:a:0","-ac","1","-ar","16000","-f","f32le","-"]),"float32")
    assert len({cut["path"] for cut in sound})==1
    soundtrack=voice if voice is not None else source.parent/sound[0]["path"]
    wave=pcm(soundtrack)
    for image,cut in zip(images,sound):
        assert all(abs(image[key]-cut[key])<.0005 for key in ("start","duration"))
        assert cut["trim_in"]+cut["duration"]<=len(wave)/16000+.001
    exported=pcm(video)
    # Both 223 and SD apply atempo at 1x and a look-ahead limiter. Phase
    # changes are expected. Compare level and timing in 40 ms windows, and
    # measure correlation with a reference that includes the audio filters.
    args=[]
    filters=[]
    for k,cut in enumerate(sound):
        args+=["-ss",str(cut["trim_in"]),"-t",str(cut["duration"]),"-i",str(soundtrack)]
        delay=round(cut["start"]*1000)
        filters.append(f"[{k}:a]atempo=1,atrim=duration={cut['duration']},asetpts=PTS-STARTPTS,volume=1,aresample=44100,aformat=channel_layouts=stereo,adelay={delay}:all=1[a{k}]")
    filters.append("".join(f"[a{i}]" for i in range(len(sound)))+f"amix=inputs={len(sound)}:normalize=0,alimiter=limit=.95:level=disabled[ref]")
    ref=np.frombuffer(subprocess.check_output(["ffmpeg","-nostdin","-v","error","-xerror",*args,"-filter_complex",";".join(filters),"-map","[ref]","-ar","16000","-ac","1","-f","f32le","-"]),"float32")
    def rms(x):
        return np.sqrt(np.mean(x*x,axis=-1))
    levels=[]
    envelopes=[]
    correlations=[]
    for cut in sound:
        start,trim,size=(round(cut[k]*16000) for k in ("start","trim_in","duration"))
        a,b=wave[trim:trim+size],exported[start:start+size]
        length=min(len(a),len(b))
        assert length>=size-320
        levels.append(abs(20*np.log10(rms(a)/rms(b))))
        n=(length//640)*640
        envelopes.append(np.corrcoef(rms(a[:n].reshape(-1,640)),rms(b[:n].reshape(-1,640)))[0,1])
        segment=ref[start:start+length]
        correlations.append(float(np.corrcoef(segment,b[:len(segment)])[0,1]))
    print("Max RMS level difference dB",max(levels),"min 40 ms envelope correlation",min(envelopes))
    assert max(levels)<.25 and min(envelopes)>.97
    print("Audio correlation min / mean",min(correlations),sum(correlations)/len(correlations),"seconds",len(exported)/16000)
    positions={round((x["start"]+x["duration"]*.5)*30):x for x in images}
    errors=[]
    n=0
    with subprocess.Popen(["ffmpeg","-nostdin","-v","error","-xerror","-i",str(video),"-map","0:v:0","-vf","scale=320:180","-pix_fmt","rgb24","-f","rawvideo","-"],stdout=subprocess.PIPE) as proc:
        while True:
            raw=proc.stdout.read(320*180*3)
            if not raw:break
            assert len(raw)==320*180*3
            if n in positions:
                frame=np.frombuffer(raw,"uint8").reshape(180,320,3)
                q=QImage(str(source.parent/positions[n]["path"]))
                assert not q.isNull()
                q=q.scaled(320,180,Qt.KeepAspectRatio,Qt.SmoothTransformation).convertToFormat(QImage.Format_RGB888)
                expected=np.frombuffer(q.bits(),"uint8").reshape(q.height(),q.bytesPerLine())[:,:3*q.width()].reshape(q.height(),q.width(),3)
                x=(320-q.width())//2
                y=(180-q.height())//2
                errors.append(float(np.abs(frame[y:y+q.height(),x:x+q.width()].astype(float)-expected).mean()))
            n+=1
        assert proc.wait()==0
    print(n,"frames",len(errors),"pages, mean and max image MAE",np.mean(errors),max(errors))
    assert len(errors)==24 and max(errors)<16 and n==int(stream.get("nb_frames",round(total*30))) and min(correlations)>.9
if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video",type=Path)
    parser.add_argument("--source",type=Path,default=Path(__file__).resolve().parents[1]/"bin/desires-221-full/R221.rcomic")
    parser.add_argument("--voice",type=Path,help="Independent narration WAV using the same 24 cuts")
    args=parser.parse_args()
    verify(args.source,args.video,args.voice)
