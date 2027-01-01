"""Arrange 24 kHz mono Review takes without modifying cached TTS files."""
import wave

RATE = 24000


def quiet_spans(raw, rate=RATE, channels=1):
    import numpy as np
    frames = np.frombuffer(raw, dtype="<i2").reshape(-1, channels)
    block = max(1, rate // 100)
    n = len(frames) // block
    if not n:
        return []
    peaks = np.abs(frames[:n*block].astype(np.int32)).reshape(n, -1).max(axis=1)
    threshold = max(65, min(200, int(peaks.max()) // 80))
    changes = np.flatnonzero(np.diff(peaks <= threshold, prepend=False, append=False))
    spans = [(int(a)*block, int(b)*block) for a,b in zip(changes[::2], changes[1::2])]
    if spans and spans[-1][1] == n*block:
        tail = frames[n*block:]
        if not len(tail) or np.abs(tail.astype(np.int32)).max() <= threshold:
            spans[-1] = (spans[-1][0], len(frames))
    return spans


def smooth_take(path, workspace, index, available):
    """Return a private take and the next relative anchor, both measured on the PCM clock."""
    with wave.open(str(path), "rb") as source:
        if (source.getframerate(), source.getsampwidth(), source.getnchannels()) != (RATE, 2, 1):
            return path, available
        raw = source.readframes(source.getnframes())
    spans = quiet_spans(raw)
    length = len(raw)//2
    end = spans[-1][0] if spans and spans[-1][1] == length else length
    if not end or available-end <= 220*24:
        return path, available
    room = [((a+b)//2, 380*24-(b-a)) for a,b in spans
            if a > 0 and b < end and 85*24 <= b-a < 380*24]
    capacity = sum(size for _,size in room)
    added = remaining = min(round(available-180*24)-end, capacity)
    keep = min(length, end+75*24)
    if added or keep < length:
        path = workspace / f"join-{index}.wav"
        with wave.open(str(path), "wb") as out:
            out.setparams((1,2,RATE,0,"NONE",""))
            offset = 0
            for middle, size in room:
                count = min(size, round(remaining*size/capacity))
                if count:
                    out.writeframesraw(raw[offset*2:middle*2])
                    out.writeframesraw(bytes(count*2))
                    offset = middle
                remaining -= count
                capacity -= size
            out.writeframes(raw[offset*2:keep*2])
    return path, min(available, end+added+180*24)


def arrange(paths, windows, workspace, anchor_frames=None):
    starts = [row[0]*24 for row in windows]
    # Older checkpoints only carry integer milliseconds. Never trust unrelated
    # offsets from an imported or subsequently edited project.
    if (isinstance(anchor_frames, list) and len(anchor_frames)==len(starts)
            and all(type(x) in (int,float) and x >= 0 and abs(x-ms)<=RATE//2000
                    for x,ms in zip(anchor_frames, starts))):
        starts = anchor_frames.copy()
    for i in range(len(paths)-1):
        if abs(windows[i][1]-windows[i+1][0]) <= 25:
            paths[i], delta = smooth_take(paths[i], workspace, i, starts[i+1]-starts[i])
            starts[i+1] = starts[i]+delta
    return [round(value) for value in starts]
