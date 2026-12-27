"""API providers shared by the desktop assistant and connection dialog."""
import base64
import ctypes as ct
import json
import os
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import build_opener, HTTPRedirectHandler, Request

from profile_store import chat_model, validate_url

PROVIDERS = {
    "gemini-web":("Gemini Web","","https://gemini.google.com/app"),
    "chatgpt-web":("ChatGPT Web","","https://chatgpt.com/"),
    "gemini":("Gemini API","GEMINI_API_KEY","https://generativelanguage.googleapis.com/v1beta/models/"),
    "deepseek":("DeepSeek API","DEEPSEEK_API_KEY","https://api.deepseek.com/v1"),
    "openai":("OpenAI","OPENAI_API_KEY","https://api.openai.com/v1"),
    "claude":("Anthropic · Claude","ANTHROPIC_API_KEY","https://api.anthropic.com/v1/messages"),
    "groq":("Groq","GROQ_API_KEY","https://api.groq.com/openai/v1"),
    "mistral":("Mistral AI","MISTRAL_API_KEY","https://api.mistral.ai/v1"),
    "openrouter":("OpenRouter","OPENROUTER_API_KEY","https://openrouter.ai/api/v1"),
    "compatible":("API tương thích OpenAI","RINACHI_AI_API_KEY",""),
    "lmstudio":("LM Studio","LM_STUDIO_API_KEY","http://127.0.0.1:1234/v1"),
    "ollama":("Ollama","OLLAMA_API_KEY","http://127.0.0.1:11434/v1"),
}
LIMIT=1024*1024


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args):
        return None


def request(url,headers,body=None,timeout=20):
    validate_url(url)
    data=json.dumps(body,ensure_ascii=False).encode() if body is not None else None
    try:
        return build_opener(NoRedirect).open(Request(url,data,{"Content-Type":"application/json",**headers}),timeout=timeout)
    except HTTPError as exc:
        signature=exc.code==400 and "x-api-key" in headers and b"signature" in exc.read(4096).lower()
        exc.close()
        if signature:raise ValueError("Anthropic signature")
        raise ValueError(f"Máy chủ trả HTTP {exc.code}. Kiểm tra kết nối và cấu hình.") from None
    except OSError:
        raise ValueError("Không kết nối được máy chủ.") from None


def decode(response):
    data=response.read(LIMIT+1)
    if len(data)>LIMIT:
        raise ValueError("Phản hồi vượt giới hạn.")
    obj=json.loads(data)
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
        self.key=(unprotect(profile.read(self.secret)) or os.getenv(env,"")) if env else ""
        self.ready=bool(not self.web and self.url and chat_model(key,self.model) and (not self.required or self.key.strip()))

    def metadata(self):
        return dict(id=self.id,name=self.name,local=self.local,web=self.web,editable=self.editable,
                    endpoint=self.endpoint+("/chat/completions" if self.local else ""),
                    model=self.model_key,secret=self.secret,hasKey=bool(self.key),required=self.required,ready=self.ready)

    def call(self,prompt=None,instruction="",*,actions=None):
        url=self.url.rstrip("/")
        headers={"Accept":"application/json"}
        if self.id=="gemini":
            headers["x-goog-api-key"]=self.key
        elif self.id=="claude":
            headers.update({"x-api-key":self.key,"anthropic-version":"2023-06-01"})
        elif self.key:
            headers["Authorization"]="Bearer "+self.key
        if prompt is None:
            url=url.removesuffix("/chat/completions").removesuffix("/messages")
            with request(url if url.endswith("/models") else url+"/models",headers) as response:
                result=decode(response)
            names=[]
            for entry in result.get("models" if self.id=="gemini" else "data",[]):
                if self.id=="gemini" and "generateContent" not in entry.get("supportedGenerationMethods",["generateContent"]):
                    continue
                name=(entry.get("id") or entry.get("name") or "").removeprefix("models/")
                if chat_model(self.id,name) and name not in names:
                    names.append(name)
            return names
        combined=instruction+"\n"+prompt if instruction else prompt
        if self.id=="gemini":
            url+="/"+quote(self.model.removeprefix("models/"),safe="")+":generateContent"
            body=dict(contents=[dict(role="user",parts=[dict(text=combined)])],generationConfig={"responseMimeType":"application/json"})
        elif self.id=="claude":
            body=dict(model=self.model,max_tokens=1536,messages=[dict(role="user",content=combined)])
        else:
            if not url.endswith("/chat/completions"):
                url+="/chat/completions"
            messages=[dict(role="system",content=instruction)] if instruction else []
            body=dict(model=self.model,messages=messages+[dict(role="user",content=prompt)],stream=False)
        if self.id=="claude" and actions:
            body["tools"]=[dict(name="sd_action",description="Một thao tác SD Studio do người dùng yêu cầu",
                cache_control={"type":"ephemeral"},input_schema=dict(type="object",properties={
                    "action":dict(type="string",enum=list(actions)),"reply":dict(type="string"),
                    "more":dict(type="boolean"),"groups":dict(type="array",items=dict(type="string"))},required=["action","reply"]))]
        try:
            with request(url,headers,body,90) as response:
                data=decode(response)
        except ValueError as exc:
            if self.id!="claude" or str(exc)!="Anthropic signature":raise
            body.pop("tools",None)
            with request(url,headers,body,90) as response:
                data=decode(response)
        if self.id=="gemini":
            answer="".join(p.get("text","") for p in data["candidates"][0]["content"]["parts"] if not p.get("thought"))
        elif self.id=="claude":
            for block in data["content"]:
                if actions and block.get("type")=="tool_use" and block.get("name")=="sd_action":
                    return json.dumps(block["input"],ensure_ascii=False)
            answer="".join(p.get("text","") for p in data["content"] if p.get("type")=="text")
        else:
            answer=data["choices"][0]["message"]["content"]
        if not isinstance(answer,str) or not answer.strip():
            raise ValueError("Nguồn AI trả nội dung trống.")
        return answer.strip()


def probe(profile,d):
    p=Provider(profile,d["id"])
    if p.web:
        raise ValueError("Nguồn API không hợp lệ.")
    url=d["url"] if p.editable else p.endpoint
    validate_url(url)
    if d["key"]:
        p.key=d["key"]
    elif p.key and url.rstrip("/").removesuffix("/chat/completions")!=p.url.rstrip("/").removesuffix("/chat/completions"):
        raise ValueError("Địa chỉ đã thay đổi. Nhập lại khóa cho máy chủ mới.")
    if p.required and not p.key:
        raise ValueError("Cần nhập khóa API cho nguồn này.")
    p.url=url
    if d["mode"]=="models":
        return p.call()
    p.model=d["model"]
    if not chat_model(p.id,p.model):
        raise ValueError("Chọn model hỗ trợ hội thoại.")
    answer=p.call('{"cues":[{"id":0,"text":"Hello"}]}',
                  'Translate cues into Vietnamese. Return only JSON {"translations":[{"id":0,"text":"translated text"}]}. Preserve each id.')
    try:
        row,=json.loads(answer[answer.index("{"):answer.rindex("}")+1])["translations"]
        if type(row["id"]) is int and row["id"]==0 and isinstance(row["text"],str) and row["text"].strip():
            return []
    except (TypeError,KeyError,ValueError):
        pass
    raise ValueError("Model chưa trả được kết quả dịch hợp lệ. Chọn model khác hoặc thử lại.")
