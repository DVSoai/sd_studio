"""Integration test for relocated x64 bundles. No network or system Python for child jobs."""
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile

def main():
    root = Path(sys.argv[1]).resolve(strict=True)
    release = root/"bin/Release"
    app = release/"SD Studio.exe"
    worker = root/"AI/runtime/workers/python.exe"
    ff = release/"HongguoBridge/ffmpeg.exe"
    probe = ff.with_name("ffprobe.exe")


    def run(*args, data=None):
        p=subprocess.run(args,input=data or b"",capture_output=True,timeout=300,cwd=scratch,env=env)
        if p.returncode:
            raise RuntimeError((p.returncode, (p.stdout+p.stderr).decode("utf8","replace")[-1050:]))
        return p.stdout


    def inspect(path,video=False):
        obj=json.loads(run(probe,"-loglevel","error","-show_streams","-show_format","-of","json",path))
        assert float(obj["format"]["duration"])>.3
        streams=[s["codec_name"] for s in obj["streams"]]
        if video:
            assert any(s["codec_type"]=="video" for s in obj["streams"])
        sound=run(ff,"-v","error","-i",path,"-map","0:a","-f","s16le","-")
        assert len(sound)>4096 and any(sound)
        print(path.name,streams,obj["format"]["duration"],flush=True)


    with tempfile.TemporaryDirectory(prefix="SD chuyển máy ") as folder:
        scratch=Path(folder)
        env={k.upper():v for k,v in os.environ.items() if k.upper() in {"SYSTEMROOT","WINDIR","COMSPEC","PATHEXT","SYSTEMDRIVE","NUMBER_OF_PROCESSORS","PROCESSOR_ARCHITECTURE","PROGRAMDATA"}}
        for k in ("LOCALAPPDATA","APPDATA","USERPROFILE","TEMP","TMP","HF_HOME"):
            (scratch/k).mkdir()
            env[k]=str(scratch/k)
        env.update(PATH=env["SYSTEMROOT"]+r"\System32;"+env["SYSTEMROOT"],QT_QPA_PLATFORM="offscreen",
                   PYTHONHOME="invalid",PYTHONPATH="invalid",HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1")
        profile=scratch/"LOCALAPPDATA/SD Studio/Profile"
        profile.mkdir(parents=True)
        (profile/"stt-model.txt").write_text("base")
        (profile/"stt-language.txt").write_text("vi")
        text=scratch/"text.txt"
        text.write_text("Chào buổi sáng. Chuyến tàu màu xanh sẽ đến lúc chín giờ.",encoding="utf8")
        wav=scratch/"piper.wav"
        for engine in ("piper","vieneu"):
            print("TTS",engine,flush=True)
            target=scratch/(engine+".wav")
            run(app,"--tts-export-check",text,target,engine,"","100")
            inspect(target)
        srt=scratch/"check.srt"
        run(app,"--stt-srt",scratch/"vieneu.wav",srt,"vi")
        recognized=srt.read_text("utf-8-sig")
        assert "-->" in recognized
        print("STT",recognized[:180],flush=True)
        src=scratch/"test.mp4"
        run(ff,"-v","error","-f","lavfi","-i","testsrc2=size=480x270:rate=24:duration=8","-i",scratch/"vieneu.wav",
            "-c:v","libx264","-threads","2","-af","apad","-shortest","-c:a","aac",src)
        print("Auto",flush=True)
        run(app,"--auto",src,scratch)
        auto=scratch/"test-auto.mp4"
        inspect(auto,True)
        print("Auto:",(scratch/"test-auto.txt").read_text("utf8")[:100],flush=True)
        rnv=root/"editor/rnv.py"
        combo=scratch/"test.rnv"
        files=[str(src),str(auto)]
        run(worker,"-B",rnv,"create",combo,data=json.dumps(files).encode())
        assert json.loads(run(worker,"-B",rnv,"expand",combo))==files
        print("RNV OK",flush=True)
        code="""
    import numpy as np,cv2
    from pathlib import Path
    from comic_engine import recognize,manga_folder
    a=np.full((180,600,3),255,dtype='uint8')
    cv2.putText(a,'STUDIO 2026',(28,105),cv2.FONT_HERSHEY_SIMPLEX,2.0,(0,0,0),4)
    cv2.imwrite('ocr.png',a)
    for name in ('runtime','lama','ocr48','detector'):
     assert manga_folder(name).is_relative_to(Path(__import__('sys').executable).parents[3])
    print(str(recognize(Path('ocr.png').resolve(),'en'))[:250])
    """
        from textwrap import dedent
        code=dedent(code)
        ocr=run(worker,"-B","-X","utf8","-c",code).decode("utf8")
        print("OCR",ocr,flush=True)
        assert "2026" in ocr
        translated=run(worker,"-B","-X","utf8",root/"editor/local_translation.py",data=json.dumps(
            dict(texts=["This is a test."],source="en",target="vi",directory=str(root/"AI/models/m2m100"))).encode())
        words=json.loads(translated)
        assert words[0] and words[0]!="This is a test."
        print("M2M100",words,flush=True)
        print("Fast Edit",flush=True)
        out=scratch/"fast"
        out.mkdir()
        cfg=dict(mode="voiceover",srt=str(srt),language="vi",target="vi",translate=False,engine="piper",voice=True,
                 width=480,height=270,fps=24,subtitles=True)
        batch=dict(output=str(out),records=[dict(source=str(src),options=cfg)])
        run(app,"--fast-edit-batch",data=json.dumps(batch).encode())
        inspect(next(out.glob("*.mp4")),True)
        assert sorted(p.name for p in (scratch/"LOCALAPPDATA").iterdir() if p.name.lower().startswith("rinachi"))==[]
        print("OK",flush=True)


if __name__=="__main__":
    main()
