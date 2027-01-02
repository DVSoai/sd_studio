"""Local language hints for a selected text layer. Never changes the source text."""
from functools import lru_cache
import re
import unicodedata

SCRIPTS = (("ko","가","\ud7af"), ("ja","\u3040","ヿ"), ("th","\u0e00","\u0e7f"),
           ("hi","ऀ","ॿ"), ("ru","Ѐ","ԯ"), ("zh","㐀","鿿"))
NAMES = dict(ko="Hàn", ja="Nhật", th="Thái", hi="Hindi", ru="Nga", zh="Trung",
             vi="Việt", en="Anh", de="Đức", es="Tây Ban Nha", fr="Pháp", id="Indonesia")
WORDS = {
    "vi": "tôi bạn được và là một không có trong những từ của đã rồi chúng người khi mình anh em xin chào đây với thì này sẽ tại sao chưa cô ấy họ nhé ứng dụng",
    "en": "the is you she he it they that this to we my of for with our in on a an have had your their can will his her what are and as has was were from no do not hello thanks goodbye chapter yes please wait sorry good night morning thank go stop hi help said says look right wrong listen run come mom dad okay",
    "fr": "je vous nous les un une et la le des est sont dans avec de pas pour que qui ce cette merci bonjour café demain chapitre où",
    "de": "das die der ein eine und ist sind nicht von mit ich zu du er sie wir ihr hallo kapitel",
    "es": "es son los las la el un una y para con en que quien yo tú usted nosotros hola capítulo",
    "id": "yang dan di ke dari untuk dengan ini itu tidak adalah saya kamu dia mereka bab halo",
}
LEXICON = {key: set(words.split()) for key, words in WORDS.items()}
DISTINCT = {"vi":{"chào","được","không","vâng"}, "en":{"hello","thanks","goodbye"},
            "fr":{"bonjour","merci"}, "de":{"hallo"}, "es":{"hola","capítulo"}}


@lru_cache(maxsize=1024)
def detect(text):
    text = unicodedata.normalize("NFC", text).lower()
    letters = [c for c in text if c.isalpha()]
    counts = {code:sum(a <= c <= b for c in letters) for code,a,b in SCRIPTS}
    if letters and sum(counts.values()) * 3 >= len(letters):
        if counts["ja"]:
            counts["ja"] += counts.pop("zh")
        return max(counts, key=counts.get)
    words = set(re.findall(r"[^\W\d_]+", text))
    scores = {code:len(words & vocab) for code,vocab in LEXICON.items()}
    scores["vi"] += 2 * sum(c in "ăđơư" or "ạ" <= c <= "ỹ" for c in letters)
    for code, symbols in (("de","ßäöü"), ("es","ñ¿¡"), ("fr","œæ")):
        if any(c in text for c in symbols):
            scores[code] += 2
    best = max(scores, key=scores.get)
    if list(scores.values()).count(scores[best]) != 1:
        return ""
    return best if scores[best] > 1 or words.intersection(DISTINCT.get(best, ())) else ""


def layer_language(texts):
    languages = {detect(text) for text in texts} - {""}
    if not languages:
        return "Chưa đủ nội dung để nhận diện"
    if len(languages) > 1:
        return "Đa ngôn ngữ · tự xử lý từng đối tượng"
    return f"Tiếng {NAMES[languages.pop()]} · tự nhận diện"
