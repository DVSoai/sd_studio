"""Translation model catalogs. Pagination always stays on the configured endpoint."""
from profile_store import chat_model


def candidate(record, provider, identifier):
    if not isinstance(identifier,str) or not identifier or len(identifier)>512 or not chat_model(provider,identifier):
        return False
    if record.get("active") is False or record.get("is_deprecated") is True:
        return False
    capabilities=record.get("capabilities")
    if isinstance(capabilities,dict) and capabilities.get("completion_chat") is False:return False
    kind=str(record.get("type") or record.get("model_type") or "").lower()
    if kind in {"transcription","audio","image","video","moderation","embedding","embeddings","reranker","rerank"}:
        return False
    methods=record.get("supportedGenerationMethods")
    if isinstance(methods,list) and "generateContent" not in methods:return False
    architecture=record.get("architecture")
    if isinstance(architecture,dict):
        outputs=architecture.get("output_modalities")
        if isinstance(outputs,list) and "text" not in outputs:return False
    modalities=record.get("output_modalities")
    if isinstance(modalities,list) and "text" not in modalities:return False
    return True


def records(body):
    if isinstance(body,dict):
        for k in ("data","models","output","items"):
            if k in body and isinstance(body[k],(dict,list)):
                body=body[k]
                break
        if isinstance(body,dict):
            body=next((body[k] for k in ("models","data","items") if isinstance(body.get(k),list)),None)
    if not isinstance(body,list):raise ValueError("Không đọc được danh sách model từ API của nhà cung cấp.")
    return body


def fetch(provider,endpoint,read_page,cancelled=None):
    base=endpoint.rstrip("/").removesuffix("/chat/completions").removesuffix("/messages")
    url=base if base.endswith("/models") else base+"/models"
    params={}
    if provider=="gemini":
        url="https://generativelanguage.googleapis.com/v1beta/models"
        params["pageSize"]=1000
    if provider=="claude":params["limit"]=1000
    if provider=="openrouter":url+="/user"
    models={}
    seen=set()
    for _ in range(20):
        if cancelled and cancelled():raise ValueError("Đã dừng tải danh sách model.")
        data=read_page(url,params)
        for row in records(data):
            if not isinstance(row,dict):continue
            key=row.get("id") or row.get("model_id") or row.get("model") or row.get("name")
            if not isinstance(key,str):continue
            key=key.strip().removeprefix("models/")
            if not candidate(row,provider,key):continue
            title=row.get("display_name") or row.get("displayName") or row.get("name")
            models.setdefault(key,title[:512] if isinstance(title,str) else key)
            if len(models)>10000:raise ValueError("Danh sách API vượt giới hạn 10.000 model.")
        if not isinstance(data,dict):break
        token=data.get("next_page_token") or data.get("nextPageToken")
        param="page_token" if data.get("next_page_token") else "pageToken"
        if not token and data.get("has_more") is True:
            token=data.get("last_id")
            param="after_id" if provider=="claude" else "after"
            if not token:raise ValueError("API báo còn model nhưng không trả mã trang tiếp theo.")
        if not token:break
        if not isinstance(token,str) or len(token)>4096 or token in seen:
            raise ValueError("API trả mã phân trang model không hợp lệ.")
        seen.add(token)
        params[param]=token
    else:raise ValueError("API có quá nhiều trang model. Chưa tải đủ.")
    if not models:raise ValueError("API chưa trả model chat phù hợp. Kiểm tra quyền của khóa và khu vực dịch vụ.")
    return dict(sorted(models.items(),key=lambda pair:pair[0].casefold()))
