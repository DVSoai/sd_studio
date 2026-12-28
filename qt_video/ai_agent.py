"""Qt assistant controller. Only explicit actions in LABELS can reach the UI."""
import base64
import json
import re
import unicodedata
from threading import Thread
from PySide6.QtCore import QObject, Signal, QTimer
from ai_api import PROVIDERS, Provider, order, probe

PAGES={"open-auto":"Auto","open-download":"Tải video","open-editor":"Edit Video",
       "open-tts":"TTS","open-stt":"STT","open-subtitles":"Phụ đề","open-comic":"Dịch truyện",
       "open-manga":"Tải manga","open-manga-library":"Kho manga","open-voices":"Giọng clone"}
SETTINGS=("Cấu hình AI","Lồng tiếng","Dịch truyện","Review phim","Giọng đọc","Phụ đề","Tải xuống","AI MCP")
SOURCES=("Hongguo","Huolong","MangoTV","WeTV","iQIYI","DramaBox","Anime","Phim truyền hình","Douyin","BiliBili","Xiaohongshu")
LABELS={**PAGES,"open-library":"Kho video","audio-library":"Kho âm thanh","image-library":"Kho ảnh",
        "subtitle-library":"Kho phụ đề","settings":"Thiết lập chung","resources":"Trung tâm tài nguyên",
        "video-queue":"Hàng đợi","video-links":"Tải qua link","video-log":"Nhật ký tải video",
        "video-favorites":"Theo dõi phim","video-search":"Tìm kiếm video","video-quality":"Cấu hình tải video",
        "video-status":"Trạng thái tải video","video-cards":"Danh sách phim","app-state":"Trạng thái ứng dụng",
        "project-info":"Thông tin dự án","library-list":"Danh sách video trong kho",
        **{f"settings-{n}":"Thiết lập "+s for n,s in enumerate(SETTINGS)},
        **{"source-"+s.replace(" ","-"):s for s in SOURCES}}
ALIASES={"tai nguyen":"resources","hang doi tai video":"video-queue","thiet lap":"settings","kho":"open-library"}


def fold(text):
    text=unicodedata.normalize("NFD",text.casefold()).replace("đ","d")
    return " ".join("".join(c for c in text if not unicodedata.combining(c)).split())


def shortcut(text):
    value=fold(text).rstrip(".!?")
    if value in ("tro giup","help","cac lenh","ban lam duoc gi"):
        return "help"
    if value in ("xin chao","xin chao ban","hi","hey","chao","chao ban","chao sd studio","hello"):
        return "hello"
    match=re.fullmatch(r"(?:hay |giup toi )?(?:mo |xem |chuyen sang |chuyen den )(.+?)(?: giup toi| nhe| di)?",value)
    if not match:
        return None
    name=match[1].removeprefix("nguon ")
    if re.fullmatch(r"(?:kho(?: video)? va xem )?(?:danh sach )?(?:cac )?video da tai",name):
        return "open-library"
    return ALIASES.get(name) or next((k for k,v in LABELS.items() if fold(v)==name),None)


_PAGE_TO_GROUPS={
    "Edit Video":("editor","language"),"Fast Edit":("editor","language"),
    "Tải video":("download",),"Auto":("automation",),"Tải manga":("manga",),
    "Dịch truyện":("language","manga"),"TTS":("language",),"STT":("language",),
    "Phụ đề":("language",),"Thiết lập chung":("preferences",)}
_GROUPS={
    "editor":{"project-info","image-library","audio-library"},
    "language":{"subtitle-library","audio-library","settings-0","settings-1","settings-4","settings-5"},
    "download":{k for k in LABELS if k.startswith(("video-","source-"))}|{"settings-6"},
    "preferences":{k for k in LABELS if k.startswith("settings-")},
    "automation":{"library-list","video-status","project-info"},
    "manga":{"settings-2","image-library"}}


def request_tools(page,extra=()):
    actions=set(PAGES)|{"app-state","open-library","library-list","resources","settings","request_tools"}
    for group in (*_PAGE_TO_GROUPS.get(page,()),*extra):
        actions.update(_GROUPS.get(group,()))
    return sorted(actions)


def _tool_result_is_pending(data):
    if isinstance(data,str):
        try:data=json.loads(data)
        except (ValueError,RecursionError):return False
    if not isinstance(data,dict) or data.get("error") or data.get("isError"):return False
    if isinstance(data.get("content"),list):
        for block in data["content"]:
            if not isinstance(block,dict) or block.get("type")!="text":continue
            try:inner=json.loads(block.get("text",""))
            except (ValueError,TypeError,RecursionError):continue
            if isinstance(inner,dict):
                data=inner
                break
    if data.get("error") or data.get("isError"):return False
    state=str(data.get("status") or data.get("state") or "").strip().lower()
    if state in ("idle","completed","cancelled","failed","finished","done"):return False
    if any(data.get(k) is True for k in ("pending","busy","scheduled")):return True
    if state in ("opening","in_progress","running","scheduled","started","queued","processing","loading","pending"):return True
    jobs=data.get("ai_jobs")
    return isinstance(jobs,list) and any(_tool_result_is_pending(j) for j in jobs)


def decode_reply(raw):
    try:
        obj=json.loads(re.sub(r"^" + chr(96)*3 + r"(?:json)?\s*|\s*"+chr(96)*3+"$","",raw.strip(),flags=re.I))
    except ValueError:
        return raw,None,False
    if not isinstance(obj,dict):
        return raw,None,False
    action=obj.get("action")
    if not isinstance(action,str) or (action not in LABELS and action!="request_tools"):
        action=None
    text=obj.get("reply")
    return (text if isinstance(text,str) and text.strip() else ("Đã nhận yêu cầu." if action else raw)),action,obj.get("more") is True


def parse(raw):
    return decode_reply(raw)[:2]


def current(profile):
    keys=[profile.read("assistant-source"),*order(profile),*order(profile,True),*PROVIDERS]
    for key in dict.fromkeys(keys):
        if key in PROVIDERS:
            provider=Provider(profile,key)
            if provider.ready:
                return provider
    return None


class Agent(QObject):
    result=Signal(int,str,str)
    tested=Signal(dict)
    library_ready=Signal(dict)

    def __init__(self,shell):
        super().__init__(shell)
        self.shell=shell
        self.history=[]
        self.connection=None
        self.source=None
        self.serial=0
        self.pending=None
        self.waiting=False
        self.tools=None
        self.result.connect(self.completed)
        self.tested.connect(shell.apply_state)
        self.library_ready.connect(self.task_result)

    def publish(self,**data):
        self.shell.receive_state({"chat":data})

    def answer(self,text,**data):
        self.publish(busy=False,message=text,log=data.pop("log","Đã trả lời"),**data)

    def invalidate(self):
        self.serial+=1
        self.pending=None
        self.waiting=False
        self.more=False

    def refresh(self,show=False):
        profile=self.shell.profile
        source=current(profile) if profile.read("assistant-enabled")=="1" else None
        connection=(source.id,source.url,source.model) if source else None
        if profile.read("assistant-enabled")!="1" and self.tools:
            self.tools.close()
            self.tools.deleteLater()
            self.tools=None
        if connection!=self.connection or profile.read("assistant-enabled")!="1":
            self.invalidate()
            self.history.clear()
            if self.connection:
                self.publish(busy=False,log="Đã đổi cấu hình trợ lý.")
            self.connection=connection
        self.source=source
        self.publish(open=show,model=source.name+" · "+source.model if source else "",
                   automatic=profile.read("assistant-auto")!="0")

    def test(self,encoded):
        d=json.loads(base64.b64decode(encoded))
        profile=self.shell.profile
        def work():
            try:
                packet=dict(models=probe(profile,d))
            except Exception as exc:
                packet=dict(failed=str(exc) if type(exc) is ValueError else "Kiểm tra máy chủ, khóa API và model.")
            try:
                self.tested.emit(dict(probe=d["serial"],**packet))
            except RuntimeError:
                pass
        Thread(target=work,daemon=True).start()

    def command(self,cmd):
        try:
            self.handle(cmd)
        except (ValueError,OSError) as exc:
            self.invalidate()
            self.answer(str(exc),log="Không hoàn thành yêu cầu.")

    def handle(self,cmd):
        profile=self.shell.profile
        if cmd=="close":
            if self.waiting:self.shell.write(f"assistant-task {self.serial} stop")
            self.invalidate()
            self.history.clear()
            return
        if profile.read("assistant-enabled")!="1":
            return
        if cmd=="open":
            self.refresh(True)
            return
        if cmd in ("stop","cancel"):
            self.shell.write(f"assistant-task {self.serial} stop")
            self.invalidate()
            self.answer("Đã hủy yêu cầu.",log="Đã dừng")
            return
        if cmd=="tools":
            from mcp_tools import Inspector
            if not self.tools:
                self.tools=Inspector(self.shell,profile)
            self.tools.show()
            self.tools.raise_()
            return
        if cmd=="accept" and self.pending:
            action,self.pending=self.pending,None
            self.perform(action)
            return
        if self.waiting or self.pending:
            return
        if cmd=="clear":
            self.history.clear()
            self.publish(clear=True,log="Đã xóa lịch sử trò chuyện")
        elif cmd=="auto":
            enabled=profile.read("assistant-auto")=="0"
            profile.save({"assistant-auto":str(int(enabled))})
            self.shell.receive_state({"assistantAutomatic":enabled})
            self.refresh()
        elif cmd.startswith("ask "):
            self.ask(base64.b64decode(cmd[4:]).decode().strip())

    def remember(self,who,text):
        self.history.append(who+": "+text[:1600])
        del self.history[:-12]

    def ask(self,text):
        if not 1<=len(text)<=16000:
            raise ValueError("Nhập từ 1 đến 16.000 ký tự.")
        self.invalidate()
        action=shortcut(text)
        if action=="hello":
            return self.answer("Chào bạn! Bạn muốn mình giúp gì trong SD Studio?")
        if action=="help":
            return self.answer("Dùng “Mở” hoặc “Xem” trước tên mục:\n"+", ".join(LABELS.values())+
                               ".\nTìm video <từ khóa>. Xem danh sách phim, rồi nhập Chọn tập phim số 1.")
        if action:
            self.remember("Bạn",text)
            return self.perform(action)
        episode=re.fullmatch(r"(?:chon|xem|mo) (?:danh sach )?tap(?: phim)?(?: so)? ([0-9]{1,3})[.!]*",fold(text))
        if episode:
            return self.shell.video_command("episodes",episode[1])
        search=re.fullmatch(r"(?:tìm|tim)(?: kiếm| kiem)? video\s+(.{1,160})",text,re.I)
        if search and "://" not in text:
            self.shell.dispatch("Tải video")
            self.shell.video_command("search",search[1].strip())
            return self.answer("Đã gửi từ khóa tới nguồn video đang chọn.")
        self.refresh()
        if not self.source:
            return self.answer("Vui lòng kết nối nguồn API trong Cấu hình AI trước khi gửi yêu cầu.",setup=True)
        self.context="\n".join(self.history)
        self.latest=text
        self.remember("Bạn",text)
        self.steps=self.continued=0
        self.extra_groups=set()
        self.results=[]
        self.waiting=True
        self.publish(busy=True,log="Đang chờ "+self.source.name+"…")
        self.infer()

    def infer(self):
        if self.steps>=100:
            self.invalidate()
            return self.answer("Đã đạt giới hạn 100 bước. Hãy kiểm tra kết quả trước khi tiếp tục.")
        self.steps+=1
        serial,source=self.serial,self.source
        page=self.shell.view.get("page","")
        keys=request_tools(page,self.extra_groups)
        self.allowed=set(keys)
        snapshot=dict(page=page,editor=bool(self.shell.view.get("editor")),step=self.steps)
        if hasattr(self.shell,"speech_jobs"):
            snapshot["queues"]={name:bool(queue.busy) for name,queue in self.shell.speech_jobs.queues.items()}
        if getattr(self.shell,"automation",None):
            snapshot["auto"]=bool(self.shell.automation.active)
        snapshot["dialogs"]=[]
        for k in ("prefs","resource_center","library_dialog"):
            dialog=getattr(self.shell,k,None)
            try:
                if dialog and dialog.isVisible():snapshot["dialogs"].append(k)
            except RuntimeError:pass
        prompt=("Bạn là trợ lý chỉnh video SD Studio. Trả lời bằng tiếng Việt, hỏi khi thiếu thông tin. "
                "Trả JSON gồm reply, action và more. Chỉ đặt more=true nếu yêu cầu có nhiều bước và cần tiếp tục sau khi chuyển trang. Chỉ chọn một mã khi người dùng trực tiếp yêu cầu, nếu không để trống. "
                "Hoàn thành yêu cầu trong lượt này. Không chỉ hứa làm tiếp. Không nói đã tải hoặc xuất tệp. "
                "Nếu cần thêm thao tác, trả action=request_tools và groups là mảng các nhóm cần dùng trong "+", ".join(_GROUPS)+". "
                "Mã được phép: "+", ".join(k+" ("+LABELS.get(k,"Yêu cầu thêm công cụ")+")" for k in keys)+
                "\nTrạng thái hiện tại: "+json.dumps(snapshot,ensure_ascii=False)+"\nKết quả gần nhất: "+json.dumps(self.results[-6:],ensure_ascii=False)+
                "\nHội thoại:\n"+self.context+"\nYêu cầu mới:\n"+self.latest)
        def work():
            try:
                raw,error=(source.call(prompt,actions=keys) if getattr(source,"id","")=="claude" else source.call(prompt)),""
            except Exception as exc:
                raw,error="",str(exc) if type(exc) is ValueError else "Không nhận được phản hồi AI hợp lệ."
            try:
                self.result.emit(serial,raw,error)
            except RuntimeError:
                pass
        Thread(target=work,daemon=True).start()

    def completed(self,serial,raw,error):
        if serial!=self.serial or not self.waiting:
            return
        if error:
            self.invalidate()
            return self.answer(error,log="Không hoàn thành yêu cầu.")
        text,action,self.more=decode_reply(raw)
        if action and action not in self.allowed:
            self.invalidate()
            return self.answer("Hãy mở trang phù hợp trước khi dùng thao tác này.")
        if action=="request_tools":
            try:
                groups=json.loads(raw.strip().removeprefix(chr(96)*3+"json").strip(chr(96)))["groups"]
            except (TypeError,KeyError,ValueError):
                groups=[]
            new={g for g in groups if isinstance(g,str) and g in _GROUPS}-self.extra_groups if isinstance(groups,list) else set()
            if not new:
                self.invalidate()
                return self.answer("Không có nhóm công cụ mới phù hợp.")
            self.extra_groups.update(new)
            self.results.append(dict(action=action,groups=sorted(new)))
            return self.infer()
        incomplete=self.more or text.rstrip().endswith((":",",","…","...")) or re.search(
            r"(?:^|[.!] )(?:minh|toi|em) (?:se|dang) (?:lam tiep|tiep tuc|kiem tra|thuc hien|xu ly|tien hanh)(?: ngay| nhe)?[.!… ]*$",fold(text))
        if not action and self.continued<6 and self.steps<100 and incomplete:
            self.continued+=1
            self.latest+="\nPhản hồi trước: "+text[-600:]+"\nHãy hoàn thành yêu cầu ngay hoặc nêu rõ điều còn thiếu."
            return self.infer()
        self.waiting=False
        self.remember("SD Studio AI",text)
        if not action:
            return self.answer(text)
        if self.shell.profile.read("assistant-auto")=="0":
            self.pending=action
            return self.publish(busy=True,message=text,confirm="Thực hiện · "+LABELS[action],log="Chờ xác nhận")
        self.publish(message=text)
        self.perform(action)

    def perform(self,action):
        label=LABELS[action]
        if action=="app-state" and hasattr(self.shell,"speech_jobs"):
            queues=self.shell.speech_jobs.queues
            status=lambda k:"đang chạy" if queues[k].busy else "đang rảnh"
            self.answer(f"Đang mở {self.shell.view.get('page','')}. TTS {status('speech')}, STT {status('recognition')}.")
            return
        if action in PAGES:
            previous=self.shell.view.get("page","")
            self.shell.dispatch(label)
            if self.more:
                self.more=False
                self.waiting=True
                serial=self.serial
                def next_step():
                    if serial!=self.serial or not self.waiting:
                        return
                    page=self.shell.view.get("page","")
                    if page!=label:
                        self.invalidate()
                        return self.answer("Chưa chuyển được tới "+label+".")
                    self.results.append(dict(action=action,page=page,switched=page!=previous,
                                             dialogs=[k for k in ("prefs","resource_center") if getattr(self.shell,k,None)]))
                    if len(self.results)>1 and self.results[-2]["action"]==action:
                        self.invalidate()
                        return self.answer("Đã mở "+label+". Đã dừng yêu cầu lặp.")
                    self.infer()
                QTimer.singleShot(30,self,next_step)
                return
            return self.answer("Đã mở "+label+".")
        if action.startswith("settings"):
            self.shell.open_settings(int(action[9:]) if action!="settings" else 0)
        elif action=="library-list":
            from video_library import scan,state_folder
            self.waiting=True
            serial=self.serial
            root=state_folder()
            def listing():
                try:
                    rows=sorted(scan(root,0),key=lambda x:x["time"],reverse=True)
                    message=(f"{len(rows)} video · mới nhất\n"+"\n".join(x["path"].stem for x in rows[:10])) if rows else "Kho video đang trống."
                except OSError as error:
                    message=str(error)
                try:
                    self.library_ready.emit(dict(serial=serial,label=label,message=message))
                except RuntimeError:
                    pass
            Thread(target=listing,daemon=True).start()
            return
        elif action=="project-info":
            try:message=self.shell.edit_session.info()
            except (OSError,ValueError,KeyError,TypeError) as exc:message=str(exc)
            self.answer(message)
            return
        elif action in ("open-library","audio-library","image-library","subtitle-library"):
            self.shell.dispatch(label)
        elif action=="resources":
            self.shell.open_resources()
        elif action.startswith(("source-","video-")):
            if action in ("video-status","video-cards"):
                return self.shell.video_command(action[6:],"")
            self.shell.dispatch("Tải video")
            self.shell.video_command(label if action.startswith("source-") else action[6:],"")
        else:
            self.waiting=True
            self.shell.write(f"assistant-task {self.serial} {action}")
            return
        self.answer("Đã yêu cầu mở "+label+".")

    def task_result(self,data):
        if data["serial"]==self.serial and self.waiting:
            if _tool_result_is_pending(data):
                self.publish(busy=True,log=data.get("message") or "Đang chờ tác vụ hoàn tất…")
                return
            self.waiting=False
            self.answer(data["message"],log=data["label"])
