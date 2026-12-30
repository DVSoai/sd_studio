"""Voice choices and compatibility with SD Studio voice preferences."""
import json
import os
from pathlib import Path
import sys
import locale
from PySide6.QtCore import QStandardPaths
from profile_store import atomic
from speech_engine import EDGE, LOCAL, Audio, python_for

MODELS = [["vieneu","VieNeu-TTS v3 Turbo"],["chatterbox","Chatterbox đa ngôn ngữ"],["piper","Piper · tiếng Việt"],
          ["kokoro","Kokoro v1.1 INT8 · tiếng Anh và Trung"],["windows","Windows · giọng hệ thống"],["profile","Giọng clone"]]
LANGUAGES = list(zip("en zh ja ko es fr de it pt ru hi".split(),"English 中文 日本語 한국어 Español Français Deutsch Italiano Português Русский हिन्दी".split()))


def windows():
    import winreg
    result = []
    for hive in (winreg.HKEY_LOCAL_MACHINE,winreg.HKEY_CURRENT_USER):
        try:
            with winreg.OpenKey(hive,r"SOFTWARE\Microsoft\Speech\Voices\Tokens") as tokens:
                for i in range(winreg.QueryInfoKey(tokens)[0]):
                    try:
                        with winreg.OpenKey(tokens,winreg.EnumKey(tokens,i)) as entry:
                            name = winreg.QueryValueEx(entry,"")[0]
                            with winreg.OpenKey(entry,"Attributes") as attr:
                                code = int(winreg.QueryValueEx(attr,"Language")[0].split(";")[0],16)
                                gender = winreg.QueryValueEx(attr,"Gender")[0].lower()
                                result.append(dict(name=name,language=locale.windows_locale.get(code,"").replace("_","-"),gender=gender))
                    except (OSError,ValueError):
                        continue
        except OSError:
            continue
    return result


def save(profile,key,value):
    profile.root.mkdir(parents=True,exist_ok=True)
    atomic(profile.root/(key+".txt"),value.encode())


def records(profile,key):
    try:
        data = json.loads(profile.read(key))
        return data if isinstance(data,list) else []
    except ValueError:
        return []


def speed(profile):
    try:
        value = int(profile.read("tts-speed") or 100+8*int(profile.read("voice-rate") or 0))
    except ValueError:
        value = 100
    return max(50,min(150,value))


def endpoint(profile):
    mode = profile.read("tts-capcut-private")
    if mode=="0":
        return ""
    if mode=="1":
        return profile.read("tts-capcut-url").strip()
    return (os.getenv("RINACHI_CAPCUT_TTS_URL") or profile.read("review-capcut-url")).strip()


def installed(profile):
    root = profile.models()
    def has(path,*files):
        return all((path/name).is_file() for name in files)
    v = root/"vieneu"
    c = root/"chatterbox"
    k = root/"kokoro"
    return dict(windows=True,
                piper=has(root/"piper-vi","vi_VN-vais1000-medium.onnx","vi_VN-vais1000-medium.onnx.json")
                      or has(root/"piper-vi","vi_VN-vais1000-medium.onnx","tokens.txt","espeak-ng-data/phondata"),
                chatterbox=has(c,"ve.pt","s3gen.pt","grapheme_mtl_merged_expanded_v1.json") and any(c.glob("*.safetensors")),
                kokoro=has(k,"model.int8.onnx","tokens.txt","voices.bin","espeak-ng-data/phondata","lexicon-us-en.txt",
                           "lexicon-zh.txt","phone-zh.fst","date-zh.fst","number-zh.fst")
                       or has(k,"kokoro-v1.1-zh.int8.onnx","voices-v1.1-zh.bin") or has(k,"kokoro-v1.0.onnx","voices-v1.0.bin"),
                vieneu=any(has(d,"vieneu_prefill.onnx","vieneu_decode_step.onnx","vieneu_acoustic_cached.onnx")
                           for d in (v,v/"onnx_int8",v/"onnx_update")))


def local_choices(root,profile):
    meta = json.loads((root/"editor/vieneu_voice_catalog.json").read_text("utf-8-sig"))
    styles = [["__vieneu_style__:"+x["id"],x["label"]] for x in meta["styles"]]
    presets = [["__vieneu_preset__:"+n,n+" · "+d] for n,d in meta["presets"]]
    kokoro = [[str(i),n+" · "+("tiếng Anh" if i<3 else "tiếng Trung")] for i,n in zip(
        [0,1,2,3,5,14,58,74,102],["Maple","Sol","Vale","ZF 001","ZF 003","ZF 021","ZM 009","ZM 037","ZM 100"])]
    if (profile.models()/"kokoro/kokoro-v1.0.onnx").is_file() and not (profile.models()/"kokoro/kokoro-v1.1-zh.int8.onnx").is_file():
        kokoro = [["af_heart","Heart · tiếng Anh"],["am_michael","Michael · tiếng Anh"],["zf_001","Giọng nữ 001 · tiếng Trung"]]
    return dict(vieneu=[["__vieneu_random__","Ngẫu nhiên · preset VieNeu"],*styles,*presets],
                chatterbox=[["__chatterbox_random__","Ngẫu nhiên · giọng gốc Chatterbox"]],
                piper=[["vi_VN-vais1000-medium","VAIS1000 · vi-VN"]],kokoro=kokoro)


def profiles(profile):
    return [p for p in records(profile,"tts-voice-profiles") if isinstance(p,dict) and
            p.get("Model") in ("vieneu","chatterbox") and p.get("Name") and p.get("Id") and p.get("Audio")]


def cap_list(root):
    data = json.loads((root/"bin/Release/capcut-voice-catalog.json").read_text("utf-8-sig"))
    return [[v["id"],v["label"]] for v in data]


def catalog(root,profile):
    read = profile.read
    engine = read("tts-engine")
    model = read("tts-local-model")
    if model not in LOCAL:
        model = "windows" if engine=="windows" else "vieneu"
    ident,legacy = read("tts-clone-profile"),read("tts-reference")
    clone = read("tts-clone-model")
    if clone not in ("vieneu","chatterbox"):
        clone = "chatterbox" if not ident and legacy and model=="chatterbox" else "vieneu"
    lang = read("tts-clone-language")
    if lang not in (("vi","en") if clone=="vieneu" else dict(LANGUAGES)):
        lang = "vi" if clone=="vieneu" else "en"
    refs = {p["Id"]:(p["Name"],p["Audio"]) for p in profiles(profile) if p.get("Language")==lang and p["Model"]==clone}
    for meta in (profile.ini.parent/"TTS/create voice").glob("*/profile.json"):
        audio = meta.with_name("reference.wav")
        try:
            if audio.is_file() and audio.resolve()==audio:
                refs[str(audio)] = (json.loads(meta.read_text("utf-8-sig"))["name"],str(audio))
        except (OSError,ValueError,TypeError,KeyError):
            continue
    if not ident and legacy:
        refs[""] = ("Giọng mẫu đã lưu",legacy)
    if read("tts-use-reference")=="1":
        model="profile"
        if ident not in refs:
            refs = {ident:("Chọn lại hồ sơ giọng clone",""),**refs}
    url = endpoint(profile)
    cap = "capcut" if url else "capcut-web"
    voices = local_choices(root,profile)
    def cached(key):
        return [v for v in records(profile,"tts-catalog-"+key) if isinstance(v,list) and len(v)==2 and v[0]]
    edge = cached("edge")
    voices["windows"] = [[v["name"],v["name"]] for v in windows()]
    voices["edge"] = edge or [["vi-VN-HoaiMyNeural","Hoài My · vi-VN"],["vi-VN-NamMinhNeural","Nam Minh · vi-VN"]]
    voices["google"] = [["google:vi","Google · Tiếng Việt"],["google:en","Google · Tiếng Anh"],["google:zh","Google · Tiếng Trung"]]
    voices[cap] = cap_list(root) if not url else cached(cap) if read("tts-capcut-catalog-url")==url.rstrip("/") else []
    voices["profile"] = [[i,v[0]] for i,v in refs.items()]
    selected = {}
    for key,items in voices.items():
        val = read("tts-voice-"+key) or (read("voice-name") if key=="windows" else "")
        if key=="vieneu" and not val.startswith("__"):
            val = "__vieneu_preset__:"+(val or "Adam bựa")
        if key=="google" and not val.startswith("google:"):
            val = "google:"+val.replace("zh-CN","zh")
        if items:
            selected[key] = next((a for a,b in items if a==val or key=="capcut-web" and b==val),items[0][0])
    selected["profile"] = ident
    folder = read("tts-output-folder") or str(Path(QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation))/"SD Studio/Voiceovers")
    return dict(catalog=voices,selected=selected,engine=engine,model=model,models=MODELS,languages=LANGUAGES,
                language=read("tts-chatter-language"),capcut=cap,edgeLoaded=bool(edge),accepted=read(EDGE)=="1",
                speed=speed(profile),folder=folder,filename=read("tts-output-filename"),format=read("tts-output-format"),
                endpoint=url,profileEngine=clone,profileLanguage=lang,references={k:v[1] for k,v in refs.items()},installed=installed(profile))


def refresh(root,profile,key):
    if key=="capcut-web":
        return cap_list(root)
    url = endpoint(profile)
    if key=="edge" and profile.read(EDGE)!="1":
        raise ValueError("Hãy xác nhận điều khoản Edge ở TTS.")
    if key not in ("capcut","edge"):
        raise ValueError("Nguồn không hỗ trợ tải thêm giọng.")
    args = ["--edge-voices"] if key=="edge" else ["--capcut-voices"]
    data = Audio(root,profile).run([python_for(root),"-X","utf8",root/"editor/studio_tts.py",*args],url)
    items = [[v["id"]," · ".join(filter(None,[v["name"],v["language"],v.get("gender") if key=="edge" else ""]))] for v in json.loads(data)]
    if not items or endpoint(profile)!=url:
        raise ValueError("Danh sách giọng chưa sẵn sàng.")
    if key=="capcut":
        rank = {v:i for i,(_,v) in enumerate(cap_list(root))}
        items = sorted(dict(items).items(),key=lambda v:(rank.get(v[1],len(rank)),v[1].lower()))
        save(profile,"tts-capcut-catalog-url",url.rstrip("/"))
    save(profile,"tts-catalog-"+key,json.dumps(items))
    return items
