"""Structured Fast Edit copy. Only the VOICE section is synthesized."""
import json
import re

from review_guard import validate_part,strip_assistant_labels,is_review_refusal


def web_prompt(prompt,data,package):
    from uuid import uuid4
    instructions=prompt.removesuffix(data)
    if package:
        instructions=instructions.replace("Return only spoken prose.", "").replace("Chỉ trả về lời kể.","")
        instructions=instructions.replace("Omit headings, captions, hooks outside the narration, timestamps and stage directions.","")
        instructions+=("Begin with the first heading. Put each heading and each spoken sentence on its own line. "
                       "The length target is for the narration only. Follow these three sections exactly:\n"
                       "1. KỊCH BẢN VOICE\nWrite the spoken narration here with final punctuation.\n"
                       "2. CAPTION\nOne short factual caption.\n"
                       "3. GỢI Ý 3 HOOK KHÁC\nThree distinct openings, each starting with 1., 2. or 3. on its own line.\n")
    instructions+=("Use plain text only, no JSON, code, calculations, or commentary about length. "
                   "Do not echo the tracking marker or source fields. Follow the requested language and tone.\n")
    return instructions+"Tracking marker: "+uuid4().hex[:12]+"\n\n"+data


def select_reply(info,marker,package):
    if info.get("echo") and info["echo"]!=marker:return ""
    for text in [info.get("first"),info.get("reply"),*reversed(info.get("blocks",[]))]:
        if not text or marker in text:continue
        # A refusal has no VOICE/CAPTION/HOOKS. Surface it to the part retry
        # loop rather than polling until timeout or accepting an older block.
        if is_review_refusal(text):return text
        try:
            if package:
                voice,_=unpack(text,"")
                body_only(voice)
                return text
            return body_only(text)
        except ValueError:continue
    return ""


def response_json(text):
    """Only accept an actual data object. Never interpret code in a web response."""
    decoder=json.JSONDecoder(strict=False)
    for m in reversed(list(re.finditer(r'\{\s*"(?:voice|caption|hooks)"\s*:',text,re.I))[-12:]):
        try:
            value,_=decoder.raw_decode(text,m.start())
        except ValueError:
            continue
        if isinstance(value,dict):
            value={k.casefold():v for k,v in value.items()}
            if isinstance(value.get("voice"),str) and value["voice"].strip():return value
    return None


def body_only(text):
    text=strip_assistant_labels(text)
    parsed=response_json(text)
    if parsed:return strip_assistant_labels(parsed["voice"])
    if re.search(r'(?im)^\s*(?:python\b|import\s+\w+|print\(|def\s+\w+\(|\x60{3}|\{)',text):
        raise ValueError("Phản hồi kèm mã hoặc JSON không hợp lệ.")
    return text


def unpack(text,language):
    text=strip_assistant_labels(text)
    text=re.sub(r"^\s*\x60{3}(?:text|markdown|json)?|\x60{3}\s*$","",text,flags=re.I).strip()
    data=response_json(text)
    if data:
        voice,caption,hooks=(data.get(k) for k in ("voice","caption","hooks"))
    else:
        # Qt can expose an ordered-list marker both as text and as the <li> value.
        # Gemini sometimes numbers the hooks 4–6 after the three section headings.
        text=re.sub(r"(?m)^[ \t]*([1-6])[.)](?:[ \t]+\1[.)])?[ \t]*\r?\n\s*(?=\S)",r"\1. ",text)
        text=re.sub(r"(?m)^[ \t]*([1-6])[.)][ \t]+\1[.)][ \t]+",r"\1. ",text)
        clean=re.sub(r"(?m)^[ \t#*]*(?:[123][.)]\s*)?(?:KỊCH BẢN )?(VOICE|CAPTION|(?:GỢI Ý )?(?:3 )?(?:HOOKS?|TIÊU ĐỀ)(?: KHÁC)?)[ \t:*]*$",
                     lambda m:"\n@@"+("HOOKS" if m[1].upper() not in ("VOICE","CAPTION") else m[1].upper())+"\n",text,flags=re.I)
        sections=re.fullmatch(r"\s*@@VOICE\s+(.*?)\s+@@CAPTION\s+(.*?)\s+@@HOOKS\s+(.*)",clean,re.S)
        if not sections and "@@VOICE" in clean:
            sections=re.fullmatch(r"@@VOICE\s+(.*?)\s+@@CAPTION\s+(.*?)\s+@@HOOKS\s+(.*)",clean[clean.rindex("@@VOICE"):],re.S)
        if not sections:
            sections=re.fullmatch(r"\s*(?:1[.)]\s*)?(?:KỊCH BẢN )?VOICE[:*\s]+(.+?)\s+(?:2[.)]\s*)?CAPTION[:*\s]+(.+?)\s+(?:3[.)]\s*)?(?:GỢI Ý )?(?:3 )?HOOKS?(?: KHÁC)?[:*\s]+(.+)",text,re.I|re.S)
        if not sections:raise ValueError("Thiếu VOICE, CAPTION hoặc HOOKS.")
        voice,caption,raw=sections.groups()
        hooks=[x.strip() for x in re.split(r"(?m)(?:^\s*[-•]|(?<!\S)[1-6][.)])\s+",raw) if x.strip()]
    if not isinstance(hooks,list) or len(hooks)!=3 or not isinstance(voice,str):
        raise ValueError("Cần lời dẫn và ba hook.")
    for index,value in enumerate([caption,*hooks]):
        if not isinstance(value,str) or len(value)>(600 if index else 1200):raise ValueError("Caption hoặc hook không hợp lệ.")
        validate_part(value,language)
    if len({x.strip().casefold() for x in hooks})!=3:raise ValueError("Hook bị trùng.")
    return strip_assistant_labels(voice).strip(),dict(caption=caption.strip(),hooks=hooks)


def save_package(path,words,package):
    if not package:return
    lines=["1. KỊCH BẢN VOICE",words,"","2. CAPTION",package["caption"],"","3. GỢI Ý 3 HOOK KHÁC"]
    lines.extend(f"{i}. {hook}" for i,hook in enumerate(package["hooks"],1))
    temp=path.with_suffix(".tmp")
    temp.write_text("\n".join(lines)+"\n","utf8")
    temp.replace(path)


def repeated_phrases(text):
    keys=set()
    for sentence in re.split(r"[.!?。！？…\n]+",text):
        words=re.findall(r"\w+",sentence.casefold())
        if len(words)>=6:keys.add(tuple(words))
        keys.update(tuple(words[i:i+12]) for i in range(len(words)-11))
    return keys
