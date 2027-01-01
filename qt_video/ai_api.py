"""API providers shared by the desktop assistant and connection dialog."""
import base64
import ctypes as ct
import json
import os
from urllib.error import HTTPError
import re
import zlib
from urllib.parse import urlencode, urlsplit, urlunsplit
from ai_catalog import fetch
from urllib.request import build_opener, HTTPRedirectHandler, Request

from profile_store import chat_model, validate_url

PROVIDERS = {
    "gemini-web":("Gemini Web","","https://gemini.google.com/app"),
    "chatgpt-web":("ChatGPT Web","","https://chatgpt.com/"),
    "gemini":("Gemini API","GEMINI_API_KEY","https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"),
    "deepseek":("DeepSeek API","DEEPSEEK_API_KEY","https://api.deepseek.com/chat/completions"),
    "openai":("OpenAI","OPENAI_API_KEY","https://api.openai.com/v1/chat/completions"),
    "claude":("Anthropic · Claude","ANTHROPIC_API_KEY","https://api.anthropic.com/v1/messages"),
    "groq":("Groq","GROQ_API_KEY","https://api.groq.com/openai/v1/chat/completions"),
    "mistral":("Mistral AI","MISTRAL_API_KEY","https://api.mistral.ai/v1/chat/completions"),
    "openrouter":("OpenRouter","OPENROUTER_API_KEY","https://openrouter.ai/api/v1/chat/completions"),
    "compatible":("API tương thích OpenAI","SD_STUDIO_AI_API_KEY",""),
    "lmstudio":("LM Studio","LM_STUDIO_API_KEY","http://127.0.0.1:1234/v1"),
    "ollama":("Ollama","OLLAMA_API_KEY","http://127.0.0.1:11434/v1"),
}
LIMIT=1024*1024


def normalize_openai_endpoint(url):
    raw=url.strip()
    validate_url(raw)
    parts=urlsplit(raw)
    path=parts.path.rstrip("/").removesuffix("/models") or "/v1"
    if not path.endswith("/chat/completions"):path+="/chat/completions"
    return urlunsplit(parts._replace(path=path))


class SameOriginRedirect(HTTPRedirectHandler):
    @staticmethod
    def origin(url):
        u=urlsplit(url)
        if u.username is not None or u.scheme not in ("http","https") or not u.hostname:
            raise ValueError("Địa chỉ chuyển hướng API không hợp lệ.")
        return u.scheme,u.hostname,u.port if u.port is not None else (443 if u.scheme=="https" else 80)

    def redirect_request(self,req,fp,code,msg,headers,newurl):
        if self.origin(req.full_url)!=self.origin(newurl):
            raise ValueError("API chuyển hướng sang máy chủ khác. Kiểm tra URL dịch vụ.")
        if req.data is not None and code in (301,302,307,308):
            return Request(newurl,req.data,dict(req.header_items()),method=req.get_method())
        return super().redirect_request(req,fp,code,msg,headers,newurl)


def decode_body(response,size):
    data=response.read(size+1)
    if len(data)>size:raise ValueError("Phản hồi vượt giới hạn.")
    encoding=(getattr(response,"headers",{}) or {}).get("Content-Encoding","").lower()
    if encoding in ("gzip","deflate","zlib") or data.startswith(b"\x1f\x8b"):
        try:
            decoder=zlib.decompressobj(47)
            try:out=decoder.decompress(data,size+1)
            except zlib.error:
                if encoding!="deflate":raise
                decoder=zlib.decompressobj(-15)
                out=decoder.decompress(data,size+1)
        except zlib.error:
            raise ValueError("Không giải nén được phản hồi API.") from None
        if len(out)>size:raise ValueError("Phản hồi vượt giới hạn.")
        if not decoder.eof:raise ValueError("Phản hồi nén chưa hoàn tất.")
        data=out
    return data.decode("utf-8-sig","replace").strip()


def parse_sse_chat(text):
    parts=[]
    tools={}
    reason=None
    model=""
    for line in text.splitlines():
        line=line.strip()
        if not line.startswith("data:"):continue
        payload=line[5:].strip()
        if payload=="[DONE]":break
        if not payload:continue
        record=json.loads(payload)
        if not isinstance(record,dict) or record.get("error"):raise ValueError("Lỗi dữ liệu SSE từ API.")
        if not model and isinstance(record.get("model"),str):
            model=record["model"]
        for choice in record.get("choices") or []:
            if choice.get("index",0)!=0:continue
            delta=choice.get("delta") or choice.get("message") or {}
            reason=choice.get("finish_reason") or reason
            if isinstance(delta.get("content"),str):parts.append(delta["content"])
            for call in delta.get("tool_calls") or []:
                item=tools.setdefault(int(call.get("index",0)),dict(type="function",function=dict(name="",arguments="")))
                if call.get("id"):item["id"]=call["id"]
                for field in ("name","arguments"):
                    item["function"][field]+=(call.get("function") or {}).get(field) or ""
    message=dict(role="assistant",content="".join(parts))
    if tools:message["tool_calls"]=[tools[i] for i in sorted(tools)]
    if not parts and not tools:raise ValueError("API không trả nội dung SSE.")
    return dict(model=model,choices=[dict(index=0,message=message,finish_reason=reason or "stop")])


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args):
        return None


XAI_URL="https://api.x.ai/v1/chat/completions"


def http_failure(code,raw,retry):
    text=raw.decode("utf8","replace").lower()
    if code in (401,403):return "Khóa API không hợp lệ hoặc chưa đủ quyền."
    if code in (408,502,503,504,529):return "Máy chủ AI đang bận. Vui lòng thử lại sau."
    if code==402 or any(v in text for v in ("insufficient_quota","insufficient_balance","billing_hard_limit_reached","credit balance is too low","monthly_spend_limit_exceeded")):
        return "Tài khoản API hết hạn mức hoặc số dư. Kiểm tra thanh toán."
    if code==429:
        if "perday" in text:return "Đã hết hạn mức API trong ngày."
        delay=f" sau {int(retry)} giây" if retry and retry.isdecimal() and len(retry)<=6 else " sau"
        return "Quá nhiều yêu cầu API. Thử lại"+delay+"."
    if code==404:return "Không tìm thấy model hoặc đường dẫn API."
    return f"Máy chủ trả HTTP {code}. Kiểm tra kết nối và cấu hình."


def request(url,headers,body=None,timeout=20,*,params=None):
    validate_url(url)
    if params:url+="?"+urlencode(params)
    data=json.dumps(body,ensure_ascii=False).encode() if body is not None else None
    try:
        return build_opener(SameOriginRedirect).open(Request(url,data,{"Content-Type":"application/json",
            "Accept-Encoding":"identity","User-Agent":"SDStudio/1.0",**headers}),timeout=timeout)
    except HTTPError as exc:
        with exc:raw=exc.read(16384)
        if exc.code in (400,404,422) and body and body.get("tools") and any(
                k in raw.lower() for k in (b"tool",b"function",b"does not support",b"unsupported",b"not supported")):
            raise ValueError("API chưa hỗ trợ gọi công cụ.") from None
        if exc.code==400 and "x-api-key" in headers and b"signature" in raw.lower():
            raise ValueError("Anthropic signature") from None
        raise ValueError(f"HTTP {exc.code} · "+http_failure(exc.code,raw,(exc.headers or {}).get("Retry-After"))) from None
    except OSError:
        raise ValueError("Không kết nối được máy chủ.") from None


def decode(response,*,catalog=False):
    size=16*LIMIT if catalog else LIMIT
    text=decode_body(response,size)
    if text.lower().startswith(("<!doctype","<html")):
        raise ValueError("Địa chỉ API trả về trang web (HTML). Kiểm tra URL dịch vụ, ví dụ https://…/v1.")
    obj=parse_sse_chat(text) if re.search(r"(?m)^[ \t]*data:",text) else json.loads(text)
    if catalog and isinstance(obj,list):return obj
    if not isinstance(obj,dict):
        raise ValueError("Phản hồi không hợp lệ.")
    return obj


def unprotect(value):
    if not value or os.name!="nt":
        return ""
    class Blob(ct.Structure):
        _fields_=[("length",ct.c_uint32),("data",ct.c_void_p)]
    try:
        raw=base64.b64decode(value,validate=True)
        buf=ct.create_string_buffer(raw)
        src,out=Blob(len(raw),ct.addressof(buf)),Blob()
        if not ct.windll.crypt32.CryptUnprotectData(ct.byref(src),None,None,None,None,1,ct.byref(out)):
            return ""
        try:
            return ct.string_at(out.data,out.length).decode()
        finally:
            ct.windll.kernel32.LocalFree(ct.c_void_p(out.data))
    except ValueError:
        return ""


def order(profile,local=False):
    default=["m2m100"] if local else ["gemini-web","chatgpt-web","google"]
    csv=profile.read("ai-local-order" if local else "ai-online-order")
    if not local and csv=="off":
        return []
    allowed=set(default) if local else (set(PROVIDERS)-{"lmstudio","ollama"})|{"google"}
    if local:
        allowed.update(("lmstudio","ollama"))
    return list(dict.fromkeys(i for i in csv.split(",") if i in allowed)) or default


class Provider:
    def __init__(self,profile,key):
        self.id=key
        self.name,env,self.endpoint=PROVIDERS[key]
        self.model_key="review-model" if key=="gemini" else "assistant-model-"+key
        self.secret="assistant-key-"+key
        self.web=key.endswith("-web")
        self.local=key in ("lmstudio","ollama")
        self.editable=self.local or key=="compatible"
        self.required=not (self.web or self.editable)
        self.url=(profile.read("assistant-"+key+"-url") if self.editable else "") or self.endpoint
        self.model=profile.read(self.model_key)
        if key=="compatible" and self.url:self.url=normalize_openai_endpoint(self.url)
        if key=="compatible" and self.url.rstrip("/")==XAI_URL:env="XAI_API_KEY"
        self.key=(unprotect(profile.read(self.secret)) or os.getenv(env,"")).strip() if env else ""
        needs_key=self.required or self.url.rstrip("/")==XAI_URL
        self.ready=bool(not self.web and self.url and chat_model(key,self.model) and (not needs_key or self.key))

    def metadata(self):
        return dict(id=self.id,name=self.name,local=self.local,web=self.web,editable=self.editable,
                    endpoint=self.endpoint+("/chat/completions" if self.local else ""),
                    model=self.model_key,secret=self.secret,hasKey=bool(self.key),required=self.required,ready=self.ready)

    def catalog(self,cancelled=None):
        headers={"Accept":"application/json"}
        if self.id=="gemini":headers["x-goog-api-key"]=self.key
        elif self.id=="claude":headers.update({"x-api-key":self.key,"anthropic-version":"2023-06-01"})
        elif self.key:headers["Authorization"]="Bearer "+self.key
        def page(url,params):
            with request(url,headers,params=params) as response:
                return decode(response,catalog=True)
        return fetch(self.id,self.url,page,cancelled)

    def call(self,prompt=None,instruction="",*,actions=None,translation=False):
        if prompt is None:return list(self.catalog())
        if getattr(self,"text_only",False):actions=None
        url=self.url.rstrip("/")
        headers={"Accept":"application/json"}
        if self.id=="claude":
            headers.update({"x-api-key":self.key,"anthropic-version":"2023-06-01"})
            body=dict(model=self.model,max_tokens=8192 if translation else 4096,messages=[dict(role="user",content=prompt)])
            if instruction:body["system"]=instruction
        else:
            if self.key:headers["Authorization"]="Bearer "+self.key
            url=normalize_openai_endpoint(url)
            messages=[dict(role="system",content=instruction)] if instruction else []
            body=dict(model=self.model,messages=messages+[dict(role="user",content=prompt)],stream=False)
            if translation and self.id not in ("ollama","lmstudio"):body["response_format"]={"type":"json_object"}
            if self.id=="deepseek":body["thinking"]={"type":"disabled"}
        if self.id=="claude" and actions:
            body["tools"]=[dict(name="sd_action",description="Một thao tác SD Studio do người dùng yêu cầu",
                cache_control={"type":"ephemeral"},input_schema=dict(type="object",properties={
                    "action":dict(type="string",enum=list(actions)),"reply":dict(type="string"),
                    "more":dict(type="boolean"),"groups":dict(type="array",items=dict(type="string")),
                    "names":dict(type="array",items=dict(type="string")),"arguments":dict(type="object")},required=["action","reply"]))]
        elif actions and self.id not in ("lmstudio","ollama","compatible"):
            body["tools"]=[dict(type="function",function=dict(name="sd_action",
                description="Một thao tác trong SD Studio",
                parameters=dict(type="object",properties={
                    "action":dict(type="string",enum=list(actions)),"reply":dict(type="string"),
                    "more":dict(type="boolean"),"groups":dict(type="array",items=dict(type="string")),
                    "names":dict(type="array",items=dict(type="string")),"arguments":dict(type="object")},
                    required=["action"])))]
            body["tool_choice"]="auto"
        try:
            with request(url,headers,body,55 if translation else 90) as response:
                data=decode(response)
        except ValueError as exc:
            if "response_format" in body and str(exc).startswith(("HTTP 400 ","HTTP 422 ")):
                body.pop("response_format")
            elif not actions or "tools" not in body:raise
            elif str(exc)=="API chưa hỗ trợ gọi công cụ.":
                self.text_only=True
            elif self.id!="claude" or str(exc)!="Anthropic signature":raise
            body.pop("tools",None)
            body.pop("tool_choice",None)
            with request(url,headers,body,90) as response:
                data=decode(response)
        if self.id=="gemini" and "candidates" in data:
            if data["candidates"][0].get("finishReason") not in (None,"STOP"):raise ValueError("Gemini chưa hoàn tất phản hồi.")
            answer="".join(p.get("text","") for p in data["candidates"][0]["content"]["parts"] if not p.get("thought"))
        elif self.id=="claude":
            allowed={"end_turn","stop_sequence"}
            if actions:allowed.add("tool_use")
            if not translation:allowed.add(None)
            if data.get("stop_reason") not in allowed:
                raise ValueError("Claude chưa hoàn tất phản hồi. Rút gọn yêu cầu rồi thử lại.")
            if not isinstance(data.get("content"),list):raise ValueError("Claude trả lời sai định dạng.")
            for block in data["content"]:
                if actions and block.get("type")=="tool_use" and block.get("name")=="sd_action":
                    return json.dumps(block["input"],ensure_ascii=False)
            answer="".join(p.get("text","") for p in data["content"] if p.get("type")=="text")
        else:
            choices=data.get("choices")
            if not isinstance(choices,list) or not choices or not isinstance(choices[0],dict):
                raise ValueError("API trả phản hồi không đúng giao thức AI đã chọn.")
            message=choices[0].get("message") or {}
            calls=message.get("tool_calls")
            if actions and calls and choices[0].get("finish_reason") in (None,"stop","tool_calls"):
                if len(calls)!=1 or calls[0]["function"]["name"]!="sd_action":
                    raise ValueError("Mỗi bước chỉ nhận một thao tác SD Studio.")
                values=calls[0]["function"]["arguments"]
                if isinstance(values,str):values=json.loads(values)
                if not isinstance(values,dict) or values.get("action") not in actions:
                    raise ValueError("Nguồn AI trả thao tác không hợp lệ.")
                return json.dumps(values,ensure_ascii=False)
            if choices[0].get("finish_reason") in ("length","content_filter","error","max_tokens","tool_calls") or calls:
                raise ValueError("Phản hồi AI chưa hoàn tất. Rút gọn yêu cầu rồi thử lại.")
            answer=message.get("content")
        if not isinstance(answer,str) or not answer.strip():
            raise ValueError("Nguồn AI trả nội dung trống.")
        return answer.strip()


def translated_rows(answer,count):
    answer=answer.strip()
    block=re.fullmatch(r"\x60{3}(?:json)?\s*\n(.*?)\n\x60{3}",answer,re.S|re.I)
    try:
        rows=json.loads(block[1] if block else answer)["translations"]
        if not isinstance(rows,list) or len(rows)!=count:raise ValueError
        result=[None]*count
        for row in rows:
            index,text=row["id"],row["text"]
            if type(index)!=int or not 0<=index<count or result[index] is not None:raise ValueError
            if not isinstance(text,str) or not text.strip():raise ValueError
            result[index]=text.strip()
        return result
    except (TypeError,KeyError,ValueError):
        raise ValueError("Model chưa trả được kết quả dịch hợp lệ. Chọn model khác hoặc thử lại.") from None


def translate_cues(provider,rows,instruction):
    payload={"cues":[{"id":i,"text":row} for i,row in enumerate(rows)]}
    system=instruction+' Return only JSON {"translations":[{"id":0,"text":"translated text"}]}. Preserve each id exactly once.'
    answer=provider.call(json.dumps(payload,ensure_ascii=False),system,translation=True)
    return translated_rows(answer,len(rows))


def probe(profile,d,*,details=False,cancelled=None):
    p=Provider(profile,d["id"])
    if p.web:raise ValueError("Nguồn API không hợp lệ.")
    url=d["url"].strip() if p.editable else p.endpoint
    validate_url(url)
    if p.id=="compatible":url=normalize_openai_endpoint(url)
    if p.local and not url.rstrip("/").endswith(("/chat/completions","/v1")):
        raise ValueError("URL tùy chỉnh phải kết thúc bằng /chat/completions hoặc /v1.")
    if d["key"].strip():
        p.key=d["key"].strip()
    elif p.key and url.rstrip("/").removesuffix("/chat/completions")!=p.url.rstrip("/").removesuffix("/chat/completions"):
        raise ValueError("Địa chỉ đã thay đổi. Nhập lại khóa cho máy chủ mới.")
    elif p.id=="compatible" and url.rstrip("/")==XAI_URL and not p.key:
        p.key=os.getenv("XAI_API_KEY","").strip()
    if (p.required or url.rstrip("/")==XAI_URL) and not p.key:
        raise ValueError("Nhập khóa API của nhà cung cấp này.")
    if "\r" in p.key or "\n" in p.key:raise ValueError("Khóa API không được chứa ký tự xuống dòng.")
    p.url=url
    if d["mode"]=="models":
        items=p.catalog(cancelled)
        return items if details else list(items)
    p.model=d["model"].strip()
    if not p.model:raise ValueError("Tải danh sách rồi chọn model, hoặc nhập mã model.")
    if not chat_model(p.id,p.model):raise ValueError("Chọn model hỗ trợ hội thoại.")
    translate_cues(p,["Hello"],"Translate cues into Vietnamese.")
    return []
