"""Compare stereo PCM16 exports for the same SRT. Times use 10 ms RMS windows."""
import argparse
import csv
from pathlib import Path
import re
import wave

import numpy as np


def cues(path):
    def ms(parts):
        h, m, s, frac = map(int, parts)
        return ((h*60+m)*60+s)*1000+frac
    stamp = r"(\d+):(\d+):(\d+)[,.](\d{3})"
    pattern = re.compile(stamp + r"\s*-->\s*" + stamp)
    for match in pattern.findall(path.read_text(encoding="utf-8-sig")):
        yield ms(match[:4]), ms(match[4:])


def db(value):
    return round(float(20*np.log10(max(1e-10, value))), 2)


def measure(path, spans):
    with wave.open(str(path), "rb") as f:
        rate = f.getframerate()
        if (rate, f.getnchannels(), f.getsampwidth()) != (44100, 2, 2):
            raise ValueError(f"{path} must be 44.1 kHz stereo PCM16")
        if f.getnframes() != round(max(end for _, end in spans)*rate/1000):
            raise ValueError(f"{path} duration mismatch")
        for start, end in spans:
            pos = round(start*rate/1000)
            f.setpos(pos)
            samples = np.frombuffer(f.readframes(round(end*rate/1000)-pos), "<i2").astype(float)/32768
            frames = np.pad(samples, (0, -len(samples)%882)).reshape(-1, 882)
            active = np.flatnonzero(np.mean(frames**2, axis=1) > 10**(-45/10))
            if not active.size:
                raise ValueError(f"No speech in {path} at {start} ms")
            yield (start+10*int(active[0]), min(end, start+10*(int(active[-1])+1)),
                   db(np.sqrt(np.mean(samples**2))), db(np.max(np.abs(samples))),
                   int(np.count_nonzero(np.abs(samples) >= 32767/32768)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("srt", "reference", "release", "output"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    spans = list(cues(args.srt))
    if not spans:
        parser.error("No SRT cues")
    with args.output.open("w", newline="", encoding="utf-8-sig") as out:
        writer = csv.writer(out)
        fields = ["start_ms", "end_ms", "rms_dbfs", "peak_dbfs", "clipped_samples"]
        writer.writerow(["source", "cue", "srt_start_ms", "srt_end_ms"] +
                        [p+f for p in ("ref_", "sd_") for f in fields] +
                        ["delta_start_ms", "delta_end_ms", "delta_rms_db"])
        for name in ("edge", "capcut", "google", "vieneu"):
            runs = [measure(folder/(name+".wav"), spans) for folder in (args.reference, args.release)]
            for i, (ref, sd) in enumerate(zip(*runs)):
                writer.writerow([name, i+1, *spans[i], *ref, *sd,
                                 sd[0]-ref[0], sd[1]-ref[1], round(sd[2]-ref[2], 2)])


if __name__ == "__main__":
    main()
