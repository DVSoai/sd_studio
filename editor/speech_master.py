"""Level one mono 24 kHz s16 take without shifting its endpoints."""
import subprocess

def master_pcm(pcm):
    import numpy as np
    data=np.frombuffer(pcm,dtype="<i2")
    count=len(data)
    if not count:raise ValueError("Giọng trống.")
    power=np.square(data,dtype=np.float64)
    bins=np.arange(0,count,480)
    energy=np.add.reduceat(power,bins)/np.minimum(480,count-bins)
    active=energy[energy>energy.max()/64]
    if not active.size:raise ValueError("Đoạn giọng không có âm thanh.")
    gain=min(100,13107.2/float(active.mean())**.5)
    chain=(f"volume={gain:.8f},acompressor=threshold=0.55:ratio=3:attack=2:release=45,"
           f"alimiter=limit=0.88:attack=3:release=50:level=disabled:latency=1,apad=whole_len={count},atrim=end_sample={count}")
    proc=subprocess.run(["ffmpeg","-v","error","-f","s16le","-ac","1","-ar","24000","-i","pipe:0",
                         "-af",chain,"-f","s16le","pipe:1"],input=pcm,capture_output=True,timeout=120,
                         creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    if proc.returncode or len(proc.stdout)!=len(pcm):
        raise ValueError("Không thể cân âm lượng giọng. "+proc.stderr.decode("utf8","replace")[-200:])
    return proc.stdout
