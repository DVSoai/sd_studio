"""Word-aligned captions for Fast Edit and the subtitle editor."""
import re
from types import SimpleNamespace

RATE = 16000
STOP = re.compile(r'[.!?。！？；…]["”’）】]*$')


_SONG = re.compile(r"[\[【(（]\s*(?:singing|sings|song lyrics|lyrics|hát|đang hát|lời bài hát|唱歌|歌唱|歌声|歌词)\s*[\]】)）]",re.I)
_MUSIC = re.compile(r"[\[【(（]\s*(?:music|background music|instrumental|nhạc|nhạc nền|音乐|背景音乐|純音樂|纯音乐)\s*[\]】)）]",re.I)
_NOTES = "♪♫♬♩♭♮♯🎵🎶"


def mask_lyrics(text):
    """Preserve offsets so removing singing never moves neighbouring speech."""
    def blank(m):
        return " "*len(m[0])
    def line(m):
        s=m[0]
        if not (_SONG.search(s) or _MUSIC.search(s) or any(c in s for c in _NOTES)):return s
        s=re.sub(r"</?(?:i|b|u|font)(?:\s+[^<>]*)?>",blank,s,flags=re.I)
        singing=_SONG.search(s)
        if singing:s=s[:singing.start()]+" "*(len(s)-singing.start())
        s=_MUSIC.sub(blank,s)
        s=re.sub(f"[{_NOTES}]+[^{_NOTES}]+[{_NOTES}]+",blank,s)
        note=re.search(f"[{_NOTES}]+",s)
        if note:
            if not s[note.end():].strip():return blank(m)
            return s[:note.start()]+" "*(len(s)-note.start())
        return s
    return re.sub(r"[^\r\n]+",line,text)


def sustained(samples):
    import numpy as np
    if len(samples)<17600:return False
    mono=samples[:len(samples)//2*2].reshape(-1,2).mean(axis=1)
    frames=np.lib.stride_tricks.sliding_window_view(mono,512)[::240]
    x=frames-frames.mean(axis=1,keepdims=True)
    corr=np.fft.irfft(abs(np.fft.rfft(x,n=1024))**2)[:,:102]
    energy=np.pad(np.cumsum(x*x,axis=1),((0,0),(1,0)))
    lag=np.arange(102)
    norm=np.sqrt(energy[:,512-lag]*(energy[:,[-1]]-energy[:,lag]))
    corr/=np.maximum(norm,1e-8)
    center=corr[:,14:101]
    peaks=(center>=.78)&(center>corr[:,13:100])&(center>=corr[:,15:102])
    valid=peaks.any(axis=1)&(energy[:,-1]>512*.000016)
    pitch=np.where(valid,12*np.log2(8000/(14+peaks.argmax(axis=1))/440),np.nan)
    notes=[]
    run=[]
    for v in [*pitch,np.nan]:
        if run and (not np.isfinite(v) or abs(v-np.median(run))>.7):
            if len(run)>=9:notes.append((float(np.median(run)),len(run)))
            run=[]
        if np.isfinite(v):run.append(v)
    return (len(notes)>=2 and sum(n for _,n in notes)>=.48*len(frames)
            and max(notes)[0]-min(notes)[0]>=1.4)


class SongFilter:
    def __init__(self,audio,vad=None):
        self.audio=audio
        self.vad=vad
        self.failed=False

    def singing(self,a,b):
        if self.failed or b-a<1.1:return False
        import numpy as np
        x=self.audio[max(0,round(a*RATE)):round(b*RATE)]
        if not sustained(x):return False
        try:
            if self.vad is None:
                from faster_whisper.vad import get_vad_model
                self.vad=get_vad_model()
            prob=np.asarray(self.vad(np.pad(x,(0,-len(x)%512))))
            return bool(prob.size and (prob>=.65).mean()<.35)
        except (ImportError,RuntimeError,OSError,ValueError):
            self.failed=True
            return False


def phrases(segment,skip_lyrics=False):
    if skip_lyrics:
        original=segment.words or ()
        joined="".join(w.word for w in original)
        masked=mask_lyrics(joined)
        text=mask_lyrics(segment.text)
        if not text.strip():return
        words=[]
        pos=0
        for w in original:
            piece=masked[pos:pos+len(w.word)]
            pos+=len(w.word)
            if piece.strip():words.append(SimpleNamespace(start=w.start,end=w.end,word=piece))
        segment=SimpleNamespace(words=words,text=text,start=segment.start,end=segment.end)
    words = [w for w in segment.words or () if w.end > w.start and w.word.strip()]
    if not words or ''.join(''.join(w.word for w in words).split()) != ''.join(segment.text.split()):
        parts = [s.strip() for s in re.split(r'(?<=[.!?。！？；…])\s*', segment.text) if s.strip()]
        parts = [s[i:i+90] for s in parts for i in range(0, len(s), 90)]
        count = sum(map(len, parts))
        start = segment.start
        for s in parts:
            end = start + (segment.end - segment.start) * len(s) / count
            yield start, end, s, end < segment.end - 1e-6 and not STOP.search(s)
            start = end
        return
    chunk = ''
    for w in words:
        if chunk and (w.start - end >= .45-1e-9 or w.end - start > 6.5+1e-9 or len(chunk)+len(w.word)>90):
            yield start, end, chunk.strip(), w.start - end < .45-1e-9
            chunk = ''
        if not chunk:
            start = w.start
        chunk += w.word
        end = w.end
        if STOP.search(chunk.strip()):
            yield start, end, chunk.strip(), False
            chunk = ''
    if chunk:
        yield start, end, chunk.strip(), False


def speech_onset(audio,start,end,text,detect=None):
    """Whisper can attach several seconds of background to a short utterance."""
    if end-start < 2 or len(text.strip())>3:
        return start
    left=round(start*RATE)
    try:
        if detect is None:
            from faster_whisper.vad import get_speech_timestamps as detect
        spans=detect(audio[left:round(end*RATE)],threshold=.35,min_speech_duration_ms=150)
    except (ImportError,RuntimeError,ValueError,OSError):
        return start
    if len(spans)==1 and spans[0]["start"]>=RATE:
        onset=(left+spans[0]["start"])/RATE
        if end-onset>=.15:
            return onset
    return start


def check_repetitions(cues,audio,detect=None):
    """Keep repeated speech, but discard decoder loops over non-speech."""
    from itertools import groupby
    for _,items in groupby(cues,key=lambda c:c.text.strip().casefold()):
        run=list(items)
        if len(run)<4:
            yield from run
            continue
        left=round(run[0].start*RATE)
        right=round(run[-1].end*RATE)
        try:
            if detect is None:
                from faster_whisper.vad import get_speech_timestamps as detect
            spans=detect(audio[left:right],threshold=.35,min_speech_duration_ms=150)
        except (ImportError,RuntimeError,ValueError,OSError):
            yield from run
            continue
        for cue in run:
            if any(min(cue.end*RATE-left,s["end"])>max(cue.start*RATE-left,s["start"]) for s in spans):
                yield cue


def captions(model, audio, language, *, recheck_missing=True, skip_lyrics=False):
    songs=SongFilter(audio) if skip_lyrics else None
    options = dict(language=language or None, beam_size=5, word_timestamps=True,
                   condition_on_previous_text=False)
    segments, info = model.transcribe(audio, vad_filter=False, **options)
    result, spans = [], []

    def collect(stream, offset=0, limit=None):
        for segment in stream:
            if limit is not None and segment.avg_logprob < -1.1:
                continue
            if recheck_missing and limit is None:
                ranges = [(w.start,w.end) for w in segment.words or () if w.end>w.start]
                spans.extend(ranges or [(segment.start,segment.end)])
            for a,b,text,continues in phrases(segment,skip_lyrics):
                a += offset
                b = min(b+offset, limit if limit is not None else len(audio)/RATE)
                if songs and songs.singing(a,b):continue
                if not recheck_missing:
                    a=speech_onset(audio,a,b,text)
                stop = round(b*RATE)
                for i in range(max(0,round(a*RATE)), stop, 160):
                    if abs(audio[i:min(i+160,stop)]).max() >= .008:
                        a = max(a, (i-160)/RATE)
                        break
                # Reject hallucinated sentences from tiny tails between known words.
                if limit is not None and (b-a < .15 or len(text.split()) > (b-a)*8+1):
                    continue
                if text and b>a:
                    yield SimpleNamespace(start=a,end=b,text=text,continues=continues)

    if not recheck_missing:
        return check_repetitions(collect(segments),audio), info
    result.extend(collect(segments))
    last = 0
    duration = len(audio)/RATE
    for start,end in sorted(spans)+[(duration,duration)]:
        if start-last >= .9:
            gap = audio[round(last*RATE):round(start*RATE)]
            if len(gap) and max(abs(gap.min()),abs(gap.max())) >= .004:
                try:
                    extra,_ = model.transcribe(gap, vad_filter=True, vad_parameters={
                        'threshold':.35,'min_speech_duration_ms':150}, **options)
                    result.extend(collect(extra,last,start))
                except Exception as exc:
                    print("Không thể kiểm tra lại khoảng trống:",exc,flush=True)
        last = max(end,last)
    return sorted(result,key=lambda x:(x.start,x.end)),info
