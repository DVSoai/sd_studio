from dataclasses import dataclass
import re

MAX_MS = 359999999


@dataclass(frozen=True)
class Cue:
    start: int
    end: int
    text: str

    def __post_init__(self):
        if self.end-self.start<20 or not 0 <= self.start < self.end <= MAX_MS:
            raise ValueError("Mốc Ra phải sau mốc Vào ít nhất 20 ms và thời gian phải nằm trong 00–99 giờ.")


def stamp(ms, ass=False):
    if ass:
        ms = min(MAX_MS-9, round(ms/10)*10)
    h, rest = divmod(int(ms),3600000)
    m, rest = divmod(rest,60000)
    s, frac = divmod(rest,1000)
    return (f"{h:02}:{m:02}:{s:02}.{frac:03}")[:11 if ass else 12]


def parse_time(text):
    match = re.fullmatch(r'(\d{1,2}):([0-5]\d):([0-5]\d)(?:[.,](\d{1,3}))?',text.strip())
    if not match:
        raise ValueError("Nhập mốc dạng 00:00:00.000")
    h,m,s = map(int,match.groups()[:3])
    f = int((match[4] or "").ljust(3,"0"))
    return ((h*60+m)*60+s)*1000+f


def read_srt(text):
    result = []
    for i,block in enumerate(re.split(r'\n[ \t]*\n+',text.lstrip('\ufeff').replace('\r','').strip()),1):
        lines = block.splitlines()
        if lines and lines[0].isdigit():
            lines.pop(0)
        if len(lines)<2 or '-->' not in lines[0]:
            raise ValueError(f"Đoạn SRT thứ {i} bị thiếu thời gian hoặc nội dung.")
        a,b = lines[0].split('-->',1)
        start,end=parse_time(a),parse_time(b)
        if end<=start:raise ValueError(f"Đoạn SRT thứ {i} có mốc kết thúc không hợp lệ.")
        start=min(MAX_MS-20,start)
        result.append(Cue(start,max(start+20,end),'\n'.join(lines[1:])))
    return sorted(result,key=lambda c:c.start)


def caption_text(rows, style=None):
    cues = sorted((c for c in rows if c.text.strip()),key=lambda c:c.start)
    if not cues:
        raise ValueError("Hãy thêm ít nhất một đoạn có nội dung trước khi xuất.")
    if style is None:
        blocks = []
        for n,c in enumerate(cues,1):
            timing = f"{stamp(c.start)} --> {stamp(c.end)}".replace('.',',')
            lines = '\n'.join(line for line in c.text.strip().splitlines() if line.strip())
            blocks.append(f"{n}\n{timing}\n{lines}")
        return '\n\n'.join(blocks)+'\n'
    def color(rgb):
        return '&H00'+(rgb[5:7]+rgb[3:5]+rgb[1:3]).upper()
    font = re.sub('[,\r\n]',' ',style['font']).strip() or 'Arial'
    preset = (f"Default,{font},{style['size']},{color(style['fill'])},&H00FFFFFF,{color(style['stroke'])},"
              f"&H80000000,{-int(style['bold'])},0,0,0,100,100,0,0,1,{style['outline']},0,"
              f"{style['alignment']},54,54,{style['margin']},1")
    lines = ['[Script Info]','ScriptType: v4.00+','PlayResX: 1920','PlayResY: 1080',
             'ScaledBorderAndShadow: yes','WrapStyle: 0','','[V4+ Styles]',
             'Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding',
             'Style: '+preset,'','[Events]','Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text']
    for c in cues:
        text = r'\N'.join(c.text.strip().translate(str.maketrans('\\{}','＼｛｝')).splitlines())
        lines.append(f"Dialogue: 0,{stamp(c.start,True)},{stamp(c.end,True)},Default,,0,0,0,,{text}")
    return '\n'.join(lines)+'\n'
