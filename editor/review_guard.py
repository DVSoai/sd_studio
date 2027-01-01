"""Validation shared by Web responses, review fragments and rendered captions."""
import re
import unicodedata

_TIP=re.compile(r"(?i)(?:\s*[(（]?\s*)(?:mẹo nhỏ|mẹo hữu ích|tip|quick tip)\s*[:：](?=.{0,130}(?:đăng nhập|tài khoản google|gemini|sign in|google account|chat history))",re.S)
_ERROR=re.compile(r"(?i)\b(?:i (?:seem to be encountering|encountered|ran into) an error|something went wrong|there was an error processing|please try again later|i (?:can't|cannot|can’t|am unable to) (?:help with|assist|fulfill|comply|provide|process|complete)|as an ai (?:language model|assistant)|tôi (?:không thể (?:hỗ trợ|đáp ứng|thực hiện yêu cầu|xử lý yêu cầu)|đã gặp lỗi)|đã xảy ra lỗi|gemini (?:can make mistakes|có thể mắc lỗi))\b")

_PROMO=re.compile(r"(?i)(?:đăng nhập|tài khoản google|sign in|log in|google account).{0,180}(?:lịch sử|trò chuyện|đoạn chat|cuộc hội thoại|chat history|save your|conversation history)|(?:lịch sử trò chuyện|lưu cuộc trò chuyện|chat history).{0,140}(?:đăng nhập|google account|sign in)")
_ASSISTANT_LABEL=re.compile(
    r"(?im)^[ \t]*(?:Gemini|ChatGPT)[ \t]+(?:said|đã nói|đã trả lời|đã phản hồi)(?=[\s:：]|$)[ \t]*[:：]?[ \t]*(?:\r?\n[ \t]*)*")

def strip_assistant_labels(text):
    return _ASSISTANT_LABEL.sub("",text)


# Match assistant self-identification and request-specific refusals. Generic
# dialogue such as "Tôi không thể giúp anh" is valid narration.
_REFUSAL = re.compile(
    r"\b(?:"
    r"(?:toi|minh|em) (?:chi )?la (?:mot )?(?:mo hinh ngon ngu|tro ly (?:ai|ao)|chatbot ai)"
    r"|(?:voi tu cach|tren cuong vi) (?:la )?(?:mot )?(?:mo hinh ngon ngu|tro ly ai)"
    r"|(?:nam )?ngoai (?:pham vi|muc dich) (?:ma )?(?:toi|minh) duoc (?:tao ra|thiet ke|lap trinh)"
    r"|(?:toi|minh) (?:rat tiec )?(?:khong the|khong duoc phep) "
    r"(?:(?:thuc hien|dap ung|hoan thanh|xu ly|ho tro) (?:duoc )?yeu cau"
    r"|(?:viet|tao|cung cap) (?:loi dan|kich ban|noi dung) (?:nay|theo yeu cau))"
    r"|i (?:am|m) (?:just |only )?(?:a |an )?(?:large )?(?:language model|ai assistant)"
    r"|(?:outside|beyond) (?:of )?(?:the scope of )?what i (?:was|am) (?:designed|trained|created) (?:for|to do)"
    r"|i (?:can t|cannot|am unable to) (?:fulfill|complete|comply with) (?:that|this|your) request"
    r")\b"
)


def is_review_refusal(text):
    folded=unicodedata.normalize("NFKD",text.casefold()).replace("đ","d")
    folded="".join(c for c in folded if unicodedata.category(c) not in ("Mn","Cf"))
    return bool(_REFUSAL.search(re.sub(r"[\W_]+"," ",folded)))


def clean_web_reply(text):
    text=strip_assistant_labels(text)
    text=_TIP.split(text,1)[0].rstrip()
    if _PROMO.search(" ".join(text.split())):
        sentences=re.split(r"(?<=[.!?])\s+|\n+",text)
        while sentences and _PROMO.search(sentences[-1]):sentences.pop()
        text=" ".join(sentences).strip()
    plain=" ".join(text.split())
    return "" if _ERROR.search(plain) or _PROMO.search(plain) else text

def validate_part(text,language="",minimum=1):
    text=" ".join(unicodedata.normalize("NFC",text).split())
    if is_review_refusal(text):
        raise ValueError("AI trả về lời từ chối thay cho lời dẫn.")
    if not text or clean_web_reply(text)!=text:
        raise ValueError("Phản hồi AI trống, bị từ chối hoặc chứa thông báo giao diện.")
    tokens=re.findall(r"[^\W_]+",text.lower())
    if len(tokens)<minimum and not re.search(r"[\u3040-\u9fff]",text):
        raise ValueError("Lời dẫn quá ngắn.")
    if language.lower().startswith("vi") and re.search(r"[\u3400-\u9fff]",text):
        raise ValueError("Lời dẫn tiếng Việt còn chữ Hán chưa phiên âm.")
    if language.lower().startswith("vi") and len(tokens)>=6:
        if not re.search("[àáảãạăâèéẻẽẹêìíỉĩịòóỏõọôơùúủũụưỳýỷỹỵđầ-ự]",text.lower()):
            raise ValueError("Lời dẫn không đúng tiếng Việt.")
        for sentence in re.split(r"[.!?]+",text.lower()):
            if len(sentence.split())>=6 and sentence.isascii() and re.search(r"\b(the|you|i|this|that|your|and|are|was|is|can|would)\b",sentence):
                raise ValueError("Lời dẫn lẫn câu tiếng Anh.")
    return " ".join(tokens)

VISUAL_STYLES=frozenset(("visual_scenes","visual_video_review","street_food_south_asia"))


_VISUAL_LABEL = re.compile(
    r"\b(?:cảnh (?:này|kia|tiếp theo|kế tiếp|đầu tiên|cuối cùng)|trong (?:cảnh|khung hình|bức ảnh)|"
    r"ở (?:cảnh|khung hình)|khung hình (?:này|tiếp theo)|theo (?:mô tả|quan sát)|mô tả cho (?:thấy|biết)|"
    r"model cục bộ|mô hình (?:AI|cục bộ)|(?:the|this|next) (?:scene|frame|image) (?:shows|depicts|contains)|"
    r"(?:we|you) can see|according to (?:the )?(?:description|observations))\b", re.I)
_VISUAL_REACTION = re.compile(
    r"\?|trời|ghê|vãi|tò mò|thú vị|ấn tượng|đáng chú ý|bất ngờ thật|đúng là|hết hồn|ai dám|"
    r"bạn|chúng ta|người xem|mình|tổ tiên|chạy toilet|không khỏi|thế này mà", re.I)


class VisualNarrationError(ValueError):
    """Only the affected visual narration section needs rewriting."""


def validate_visual(text, style, language=""):
    if style not in VISUAL_STYLES:
        return
    if _VISUAL_LABEL.search(text):
        raise VisualNarrationError("Viết lại thành lời bình tự nhiên theo hồ sơ đã chọn. Không đọc nhãn cảnh, "
                         "khung hình hay mô tả của mô hình. Không chỉ xóa nhãn hoặc thêm chi tiết suy đoán.")
    if (language.lower().split("-")[0]=="vi" and style!="street_food_south_asia"
            and not _VISUAL_REACTION.search(text)):
        raise VisualNarrationError("Lời dẫn chỉ liệt kê hình ảnh. Viết lại với nhận xét, cảm nhận hoặc câu hỏi "
                         "tự nhiên dựa trên hình ảnh và đúng phong cách đã chọn.")


def validate_script(script,language="",style=""):
    parts=script.words.split("\n\n") if script.windows else [script.words]
    if script.windows and len(parts)!=len(script.windows):
        raise ValueError("Số đoạn lời dẫn không khớp mốc cảnh.")
    seen=set()
    for i,text in enumerate(parts):
        validate_visual(text,style,language)
        window=script.windows[i] if script.windows else None
        key=validate_part(text,language,10 if window and window[1]-window[0]>=60000 and window[3]-window[2]>=5 and language.lower().startswith("vi") else 1)
        if key in seen:raise ValueError(f"Lời dẫn lặp ở phần {i+1}.")
        seen.add(key)
