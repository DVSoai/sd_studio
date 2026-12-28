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


def dialogue_filter(path, room_ms, speed):
    """Fast Edit fragments are normalized to mono PCM 24 kHz before fitting."""
    import wave
    import numpy as np
    with wave.open(str(path), "rb") as src:
        if src.getparams()[:3] != (1,2,24000):
            raise ValueError("Cần âm thanh mono PCM 24 kHz.")
        count=src.getnframes()
        samples=np.frombuffer(src.readframes(24000),dtype="<i2").astype(np.int32)
    active=np.flatnonzero(np.abs(samples)>260)
    trim=max(0,(int(active[0])//240-1)*240) if active.size else 0
    remaining=count-trim
    target=max(1,min(round(room_ms*24),round(remaining/speed)))
    ratio=remaining/target
    chain=[f"atrim=start_sample={trim}","asetpts=PTS-STARTPTS"]
    while ratio>2:
        chain.append("atempo=2")
        ratio/=2
    if ratio!=1:
        chain.append(f"atempo={ratio:.10f}")
    chain.extend([f"apad=whole_len={target}", f"atrim=end_sample={target}"])
    return ",".join(chain)
