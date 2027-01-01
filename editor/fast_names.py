"""Corrections confirmed by the editor, scoped to a single source video."""
import math
import re
from unicodedata import normalize


def _matcher(table):
    if not table:
        return lambda text: text
    def term(key):
        literal = re.escape(key)
        if re.search(r"[\u3040-\u9fff]", key):
            return literal
        return r"(?<!\w)" + literal + r"(?!\w)"
    pattern = re.compile("|".join(map(term, sorted(table, key=len, reverse=True))), re.I)
    return lambda text: pattern.sub(lambda m: table.get(m[0].lower(), m[0]), normalize("NFC", text))


class FilmNames:
    def __init__(self, raw=""):
        if not isinstance(raw, str) or len(raw)>16000:
            raise ValueError("Bảng tên tối đa 16.000 ký tự.")
        source, target, pairs = {}, {}, {}
        self.end = None
        self.overrides = []
        for n, row in enumerate(normalize("NFC", raw).splitlines(), 1):
            row = row.strip()
            if not row or row.startswith("#"):
                continue
            if row.startswith("@cue "):
                try:
                    _, first, last, text = row.split(None, 3)
                    a,b = float(first),float(last)
                    if not 0<=a<b<=86400 or len(text)>600:
                        raise ValueError
                except ValueError:
                    raise ValueError(f"Sai khoảng lời thoại ở dòng {n}.") from None
                self.overrides.append((a,b,text))
                continue
            if row.startswith("@end "):
                try:
                    end = float(row[5:])
                except ValueError:
                    end = 0
                if self.end is not None or not math.isfinite(end) or not 0 < end <= 86400:
                    raise ValueError(f"Mốc hết lời thoại không hợp lệ ở dòng {n}.")
                self.end = end
                continue
            parts = row.split("=>")
            if len(parts)>2 or row.startswith("@"):
                raise ValueError(f"Sai cú pháp ở dòng {n}.")
            names = []
            for table, part in zip((source, target), parts):
                aliases = [s.strip() for s in part.split("|")]
                canonical = aliases[0]
                names.append(canonical)
                for alias in aliases:
                    if not alias or len(alias)>120 or table.setdefault(alias.lower(), canonical)!=canonical:
                        raise ValueError(f"Tên trống, quá dài hoặc mâu thuẫn ở dòng {n}.")
            if len(names)==2 and pairs.setdefault(names[0], names[1])!=names[1]:
                raise ValueError(f"Hai bản dịch khác nhau ở dòng {n}.")
        self.overrides.sort()
        if any(a<b for (_,b,_),(a,_,_) in zip(self.overrides,self.overrides[1:])):
            raise ValueError("Khoảng sửa lời thoại bị chồng nhau.")
        self.source, self.target = _matcher(source), _matcher(target)
        self._confirmed=tuple(source)
        self._set_hints(pairs)

    def protected(self,text):
        normalized=normalize("NFC",text).lower()
        return any(alias in normalized for alias in self._confirmed)

    def hints_for(self, texts, candidates, language):
        # Do not feed the whole film's OCR vocabulary to an unrelated scene.
        evidence="\n".join(texts)
        present=list(dict.fromkeys(w for w in candidates if isinstance(w,str)
                                    and re.fullmatch(r"[一-鿿]{2,4}",w)
                                    and w in evidence and not self.protected(w)))[:24]
        if not present:
            return self.hint
        reading=" Use Sino-Vietnamese readings, not pinyin." if language.lower().startswith("vi") else ""
        return (self.hint+" Names observed in the current dialogue only: "+", ".join(present)+
                ". Follow manual spellings first. Omit uncertain identities."+reading).strip()

    def _set_hints(self,pairs):
        self.hint = ""
        if pairs:
            self.hint = "Use these exact spellings only when mentioned. Do not introduce new characters. " + "; ".join(
                f"{a} = {b}" for a,b in pairs.items())
            if len(self.hint)>3000:
                raise ValueError("Danh sách tên dịch quá dài. Hãy rút gọn.")

    def align(self, rows, start, speed, limit=None):
        # Project cuts and speed are applied before Whisper. Rules use original seconds.
        def ms(t):
            return round((t-start)*1000/speed)
        stop = limit if limit is not None else float("inf")
        if self.end:
            stop=min(stop,ms(self.end))
        edits=[(max(0,ms(a)),min(stop,ms(b)),t) for a,b,t in self.overrides
               if ms(b)>0 and ms(a)<stop and ms(a)<ms(b)]
        result=[]
        for a,b,text in rows:
            b=min(b,stop)
            # Replace whole cues whose midpoint falls in a verified interval.
            # Trim adjacent cues instead of losing their dialogue.
            mid=(a+b)/2
            for left,right,_ in edits:
                if left>=b:break
                if left<=mid<right:
                    b=a
                    break
                if mid<left:b=min(b,left)
                elif right>a:a=right
            if a<b:result.append((a,b,self.source(text)))
        yield from sorted(result+edits,key=lambda row:row[0])
