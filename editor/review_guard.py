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

def validate_visual(text,style):
    if style not in {"visual_scenes","street_food_south_asia"}:return
    if re.search(r"\b(?:trong (?:cảnh|khung hình|bức ảnh)|khung hình này|cảnh tiếp theo|theo mô tả|mô hình cục bộ|the (?:scene|frame|image) shows|according to the description)\b",text,re.I):
        raise ValueError("Viết lời kể tự nhiên, không đọc nhãn cảnh, khung hình hay mô tả của mô hình.")


def validate_script(script,language=""):
    parts=script.words.split("\n\n") if script.windows else [script.words]
    if script.windows and len(parts)!=len(script.windows):
        raise ValueError("Số đoạn lời dẫn không khớp mốc cảnh.")
    seen=set()
    for i,text in enumerate(parts):
        window=script.windows[i] if script.windows else None
        key=validate_part(text,language,10 if window and window[1]-window[0]>=60000 and window[3]-window[2]>=5 and language.lower().startswith("vi") else 1)
        if key in seen:raise ValueError(f"Lời dẫn lặp ở phần {i+1}.")
        seen.add(key)
