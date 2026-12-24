"""Word-aligned captions for the subtitle editor only."""
import re
from types import SimpleNamespace

RATE = 16000
STOP = re.compile(r'[.!?。！？；…]["”’）】]*$')


def phrases(segment):
    words = [w for w in segment.words or () if w.end > w.start and w.word.strip()]
    if not words or ''.join(''.join(w.word for w in words).split()) != ''.join(segment.text.split()):
        parts = [s.strip() for s in re.split(r'(?<=[.!?。！？；…])\s*', segment.text) if s.strip()]
        parts = [s[i:i+90] for s in parts for i in range(0, len(s), 90)]
        count = sum(map(len, parts))
        start = segment.start
        for s in parts:
            end = start + (segment.end - segment.start) * len(s) / count
            yield start, end, s
            start = end
        return
    chunk = ''
    for w in words:
        if chunk and (w.start - end >= .45 or w.end - start > 6.5 or len(chunk)+len(w.word)>90):
            yield start, end, chunk.strip()
            chunk = ''
        if not chunk:
            start = w.start
        chunk += w.word
        end = w.end
        if STOP.search(chunk.strip()):
            yield start, end, chunk.strip()
            chunk = ''
    if chunk:
        yield start, end, chunk.strip()


def captions(model, audio, language):
    options = dict(language=language or None, beam_size=5, word_timestamps=True,
                   condition_on_previous_text=False)
    segments, info = model.transcribe(audio, vad_filter=False, **options)
    result, spans = [], []

    def collect(stream, offset=0, limit=None):
        for segment in stream:
            if limit is not None and segment.avg_logprob < -1.1:
                continue
            if limit is None:
                ranges = [(w.start,w.end) for w in segment.words or () if w.end>w.start]
                spans.extend(ranges or [(segment.start,segment.end)])
            for a,b,text in phrases(segment):
                a += offset
                b = min(b+offset, limit if limit is not None else len(audio)/RATE)
                stop = round(b*RATE)
                for i in range(max(0,round(a*RATE)), stop, 160):
                    if abs(audio[i:min(i+160,stop)]).max() >= .008:
                        a = max(a, (i-160)/RATE)
                        break
                # Reject hallucinated sentences from tiny tails between known words.
                if limit is not None and (b-a < .15 or len(text.split()) > (b-a)*8+1):
                    continue
                if text and b>a:
                    result.append(SimpleNamespace(start=a,end=b,text=text))

    collect(segments)
    last = 0
    duration = len(audio)/RATE
    for start,end in sorted(spans)+[(duration,duration)]:
        if start-last >= .9:
            gap = audio[round(last*RATE):round(start*RATE)]
            if len(gap) and max(abs(gap.min()),abs(gap.max())) >= .004:
                try:
                    extra,_ = model.transcribe(gap, vad_filter=True, vad_parameters={
                        'threshold':.35,'min_speech_duration_ms':150}, **options)
                    collect(extra,last,start)
                except Exception as exc:
                    print("Không thể kiểm tra lại khoảng trống:",exc,flush=True)
        last = max(end,last)
    return sorted(result,key=lambda x:(x.start,x.end)),info
