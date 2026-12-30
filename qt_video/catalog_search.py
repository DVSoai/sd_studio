"""Search and topic normalization used by Qt and the video worker."""
import unicodedata
import re

GENRES=dict(zip(
    ("xuyen khong","trong sinh","tai sinh","tu tien","he thong","tong tai","co trang",
     "mat the","ngon tinh","tien hiep","vo hiep","huyen huyen","o re","bao thu","nu cuong","phim ngan"),
    ("穿越","重生","重生","修仙","系统","霸总","古装","末世","言情","仙侠","武侠","玄幻","赘婿","复仇","大女主","短剧")))


def folded(text):
    normalized=unicodedata.normalize("NFD",text.casefold().replace("đ","d"))
    return " ".join("".join(x for x in normalized if not unicodedata.combining(x)).split())


def chinese_hint(text):
    text=text.strip()
    return bool(text and not text.isdigit() and not re.search(r"[\u3400-\u9fff]|https?://",text,re.I))


def chinese_query(text,translate):
    text=text.strip()
    key=folded(text).strip(" .!?，。！？")
    if key in GENRES:return GENRES[key]
    if not text or re.match("https?://",text,re.I) or not re.search("[a-zA-ZÀ-ỹ]",text):
        return text
    return translate([text],"zh-CN",True)[0]
