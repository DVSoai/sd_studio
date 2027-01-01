"""Private MCP gateway. No listening socket or arbitrary widget/file access."""
import json
import mcp_advanced as advanced
import re
import time
from copy import deepcopy
from pathlib import Path
from dataclasses import replace
from threading import Thread

from PySide6.QtCore import QObject, Signal, QTimer, Qt


_PRIVATE = re.compile(r'^(?:key|sig)$|password|passphrase|secret|token|apikey|authorization|cookie|signingkey|sessionid|systemprompt|developerprompt|privatekey|credential|signature|enginepath|runtimepath|^(?:xgorgon|xladon|xargus|sign)$')
_MASK = "[đã ẩn]"


def scrub_text(text):
    text = re.sub(r"(?i)([?&](?:sign|x-signature|x-argus|x-gorgon|x-ladon)=)[^\s&\"']+", r'\1'+_MASK, text)
    text = re.sub(r'(?i)\b(?:sk-[\w-]{8,}|AIza[\w-]{12,}|Bearer\s+[^\s,;"]+)', _MASK, text)
    text = re.sub(r'(?i)(https?://)[^/\s@]+@', r'\1'+_MASK+'@', text)
    return re.sub(r'''(?ix)(["']?(?:[\w-]*(?:password|secret|token|api[_-]?key|cookie|authorization|session[_-]?id|signature|credential)|key|sig)["']?\s*[:=]\s*)(?:"[^"]*"|'[^']*'|[^\s,;&]+)''', r'\1'+_MASK, text)


def public_data(value, depth=0):
    if depth >= 20:
        return _MASK
    if isinstance(value, dict):
        return {str(k): _MASK if _PRIVATE.search(re.sub('[^a-z]', '', str(k).lower()))
                else public_data(v, depth+1) for k, v in list(value.items())[:100]}
    if isinstance(value, (list, tuple)):
        return [public_data(v, depth+1) for v in value[:100]]
    if isinstance(value, str):
        if len(value)<=100000 and value.lstrip().startswith(("{", "[")):
            try:
                return json.dumps(public_data(json.loads(value), depth+1), ensure_ascii=False)
            except (ValueError, RecursionError):
                pass
        return scrub_text(value[:16000])
    return value if type(value) in (int, float, bool, type(None)) else None


def plain(limit):
    return dict(type="string", minLength=1, maxLength=limit)


def choice(*values):
    return dict(type="string", enum=list(values))


def number(lo=1, hi=5000):
    return dict(type="integer", minimum=lo, maximum=hi)


# The gateway can open these existing dialogs, never submit their actions.
SYSTEM_PANELS = dict(appearance="Giao diện", storage="Dọn rác", support="Hỗ trợ",
                     account="Account", updates="Cập nhật")
DIALOG_ROUTES = ("preferences", *SYSTEM_PANELS)


def build_tools(pages, sources):
    specs = {}
    def add(name, group, description, write=False, **fields):
        schema = dict(type="object", properties=fields, required=list(fields), additionalProperties=False)
        specs[name] = dict(name=name, group=group, description=description,
                           annotations=dict(readOnlyHint=not write), inputSchema=schema)

    add("app_state", "core", "Trang hiện tại và các hàng đợi")
    add("app_wait", "core", "Chờ ứng dụng rảnh", timeout_ms=number(0,15000))
    add("navigate", "core", "Chuyển trang", True, page=choice(*dict.fromkeys([*pages,*DIALOG_ROUTES])))
    add("job_status", "core", "Trạng thái tác vụ")
    add("job_wait", "core", "Chờ các tác vụ hoàn tất", timeout_ms=number(0,15000))
    add("job_cancel", "core", "Dừng hàng đợi đang chạy", True, queue=choice("speech","recognition","auto"))
    add("ui_inspect", "ui", "Các mục có thể thao tác")
    controls=choice("language","target","voice","video","provider","local_model")
    add("ui_choices", "ui", "Đọc lựa chọn theo điều khiển",target=controls)
    add("ui_item","ui","Chọn một mục theo số thứ tự",True,target=controls,index=number())
    add("ui_set","ui","Thay đổi lựa chọn trên trang",True,target=controls,index=number())
    add("project_new","editor","Tạo dự án mới trong thư mục Edit Video",True,title=plain(100))
    add("project_open","editor","Mở dự án trong thư mục Edit Video theo tên tệp không đuôi",True,title=plain(100))
    add("fast_edit_project","fast_edit","Tạo hoặc mở dự án Fast Edit",True,action=choice("create","open"),title=plain(100))
    add("fast_edit_add","fast_edit","Thêm video từ Kho bằng mã item",True,item=plain(64))
    add("editor_import","editor","Nhập phương tiện từ Kho bằng mã item",True,item=plain(64))
    add("editor_place_media","editor","Đặt phương tiện đã nhập vào timeline",True,index=number())
    add("editor_style","editor","Đổi màu và cỡ chữ của clip văn bản",True,index=number(),color=plain(7),size=number(8,200))
    add("workflow_edit_node","automation","Sửa nội dung khối văn bản hoặc ghi chú",True,index=number(),text=plain(4000))
    add("transcribe","language","Mở bảng xuất nhận dạng từ video hoặc âm thanh trong Kho",True,item=plain(64))
    add("download_add","download","Điền liên kết vào hộp Tải qua link để người dùng kiểm tra",True,url=plain(2000))
    add("ui_click", "ui", "Mở bảng chức năng", True, target=choice("library","resources","settings","queue",*DIALOG_ROUTES))
    add("library_list", "core", "Liệt kê tên tệp trong Kho", kind=choice("video","audio","image","subtitle"))
    add("preferences_read", "preferences", "Đọc cấu hình giọng và phụ đề công khai")
    add("preferences_update", "preferences", "Cập nhật một thiết lập giọng", True,
        key=choice("review-density","review-rate","voiceover-speed","voiceover-gap-ms"), value=number(0,1000))
    add("project_info", "editor", "Thông tin dự án Edit Video đang mở")
    add("project_save", "editor", "Lưu dự án Edit Video đang mở", True)
    add("editor_info", "editor", "Danh sách lớp và clip, đơn vị mili giây")
    add("editor_seek", "editor", "Tua timeline", True, position_ms=number(0,86400000))
    add("editor_select", "editor", "Chọn clip theo số thứ tự", True, index=number())
    add("editor_add_text", "editor", "Thêm lớp chữ ở vị trí hiện tại", True, text=plain(1000))
    add("editor_move", "editor", "Di chuyển clip", True,index=number(),track=number(),position_ms=number(0,86400000))
    add("editor_trim", "editor", "Cắt đầu hoặc cuối clip", True,index=number(),edge=choice("before","after"),position_ms=number(0,86400000))
    add("editor_track", "editor", "Đặt thuộc tính lớp", True, track=number(),field=choice("visible","muted","locked"),value=choice("on","off"))
    add("editor_action", "editor", "Điều khiển timeline", True, action=choice("undo","redo","add_track"))
    add("fast_edit_info", "fast_edit", "Hàng đợi và chế độ Fast Edit")
    add("fast_edit_configure", "fast_edit", "Chọn chế độ Fast Edit", True,
        mode=choice("voiceover","review","review_summary"))
    add("fast_edit_action", "fast_edit", "Chọn video trong hàng đợi", True, index=number())
    add("download_source", "download", "Chuyển nguồn video", True, source=choice(*sources))
    add("download_search", "download", "Tìm phim ở nguồn đang chọn", True, query=plain(160))
    add("download_cards", "download", "Các phim trên trang hiện tại")
    add("download_status", "download", "Trạng thái tải video")
    add("download_card_action", "download", "Mở danh sách tập theo số thứ tự", True, index=number())
    add("download_action", "download", "Mở chức năng tải video", True, action=choice("queue","links","log","favorites","quality"))
    add("translate","language","Dịch văn bản bằng API đã chọn của trợ lý",text=plain(4000),target=plain(40))
    add("tts_prepare", "language", "Điền bản nháp TTS, chưa tạo giọng", True, text=plain(8000))
    add("subtitles_info", "language", "Số câu và dòng đang chọn")
    add("subtitles_apply", "language", "Sửa nội dung một câu, giữ mốc thời gian", True, index=number(1,100000), text=plain(2000))
    add("workflow_read", "automation", "Các bước Auto và loại bước khả dụng")
    add("workflow_add_node", "automation", "Thêm bước vào quy trình đang sửa", True, kind=plain(48))
    add("workflow_load", "automation", "Mở mẫu Auto theo số thứ tự", True, index=number())
    add("workflow_run", "automation", "Chạy quy trình Auto đang mở", True)
    add("workflow_stop", "automation", "Dừng quy trình Auto", True)
    add("workflow_template", "automation", "Liệt kê các mẫu Auto")
    advanced.extend(specs,add,plain,choice,number)
    return specs


def validate(schema, args):
    if "oneOf" in schema and isinstance(args,dict):
        schema=next((v for v in schema["oneOf"] if set(v["properties"])==set(args)),None)
    if not schema or not isinstance(args,dict) or set(args) != set(schema["properties"]):
        raise ValueError("Sai trường tham số.")
    out = {}
    for key, field in schema["properties"].items():
        v = args[key]
        if field["type"] == "integer":
            if isinstance(v,str) and re.fullmatch(r"[0-9]{1,9}",v):
                v = int(v)
            if type(v) is not int or not field["minimum"] <= v <= field["maximum"]:
                raise ValueError("Số không hợp lệ.")
        elif field["type"]=="boolean":
            if type(v)!=bool:raise ValueError("Cần true hoặc false.")
        elif field["type"]=="array":
            if not isinstance(v,list) or not 1<=len(v)<=field["maxItems"] or not all(isinstance(t,str) and 0<len(t.strip())<=4000 for t in v):
                raise ValueError("Danh sách câu không hợp lệ.")
        elif isinstance(field["type"],list):
            if type(v) not in (str,bool,int,float) or len(str(v))>4000:raise ValueError("Giá trị không hợp lệ.")
        elif (not isinstance(v,str) or (not v.strip() and field.get("minLength",1)) or len(v)>field.get("maxLength",256)
              or ("enum" in field and v not in field["enum"])):
            raise ValueError("Giá trị không hợp lệ.")
        out[key] = v
    return out


def result(data, error=False):
    return dict(isError=error,content=[dict(type="text",text=json.dumps(public_data(data),ensure_ascii=False))])


class McpGateway(QObject):
    """Both inbound requests and worker completions run in the GUI event loop."""
    incoming = Signal(object, object, object)
    ready = Signal(object, object)

    def __init__(self, shell, pages, sources):
        super().__init__(shell)
        self.shell = shell
        self.specs = build_tools(pages, sources)
        self.items = {}
        self.pending_editor = {}
        self.sequence = 0
        self.started_flow = None
        self.jobs = {}
        from collections import deque
        self.actions = deque(maxlen=30)
        self.incoming.connect(self.handle, Qt.QueuedConnection)
        self.ready.connect(self.deliver, Qt.QueuedConnection)

    def deliver(self, callback, data):
        callback(data)

    def handle(self, request, callback, cancelled=lambda:False):
        if cancelled():
            return
        def reply(**payload):
            if not cancelled():
                callback(dict(jsonrpc="2.0",id=request.get("id") if isinstance(request,dict) else None,**payload))
        def fail(code,msg):
            reply(error=dict(code=code,message=msg))
        if not isinstance(request,dict) or request.get("jsonrpc")!="2.0" or not isinstance(request.get("method"),str):
            return fail(-32600,"Yêu cầu MCP không hợp lệ.")
        method = request["method"]
        if method == "notifications/initialized":
            return
        if method == "initialize":
            return reply(result=dict(protocolVersion="2025-11-25",serverInfo=dict(name="SD Studio",version="1.0"),capabilities=dict(tools={})))
        if method == "ping":
            return reply(result={})
        if method == "tools/list":
            return reply(result=dict(tools=deepcopy(list(self.specs.values()))))
        if method != "tools/call":
            return fail(-32601,"Phương thức không hỗ trợ.")
        params = request.get("params")
        if not isinstance(params,dict) or not isinstance(params.get("name"),str) or params["name"] not in self.specs:
            return fail(-32602,"Không có công cụ này.")
        name = params["name"]
        try:
            args = validate(self.specs[name]["inputSchema"],params.get("arguments",{}))
        except ValueError as exc:
            return fail(-32602,str(exc))
        def done(data):
            if not cancelled() and not self.specs[name]["annotations"]["readOnlyHint"]:
                self.actions.append(dict(name=name,status="failed" if "error" in data else "completed"))
            reply(result=result(data, "error" in data))
        try:
            if name in ("job_status","job_wait","job_cancel") and "job_id" in args:
                return advanced.job_control(self,name,args,done,cancelled)
            if (name=="transcribe" and "model" in args) or (name=="translate" and "text" not in args):
                return done(advanced.begin(self,name,args))
            if name=="subtitles_apply" and "job_id" in args:
                return advanced.apply_job(self,args,done)
            if name in ("app_wait","job_wait"):
                deadline = time.monotonic()+args.get("timeout_ms",args.get("seconds",0)*1000)/1000
                def poll():
                    if cancelled():return
                    state = self.state()
                    if state["busy"] and time.monotonic()<deadline:
                        QTimer.singleShot(30,self,poll)
                    else:
                        done(state)
                return poll()
            if name == "translate":
                from ai_api import translate_cues
                source=self.shell.agent.source
                if not source or not re.fullmatch(r"[\w -]+",args["target"]):
                    raise ValueError("Kiểm tra nguồn API và tên ngôn ngữ.")
                def translate():
                    try:
                        lines=translate_cues(source,[scrub_text(args["text"])],"Translate to "+args["target"]+".")
                        response=dict(translation=lines[0])
                    except Exception:
                        response=dict(error="Không nhận được bản dịch hợp lệ.")
                    try:self.ready.emit(done,response)
                    except RuntimeError:pass
                Thread(target=translate,daemon=True).start()
                return
            if name == "library_list":
                return self.library(args["kind"],done,args.get("query",""),args.get("offset",0))
            if name.startswith("editor_") or name=="project_save":
                return self.editor(name,args,done)
            done(self.run(name,args))
        except ValueError as exc:
            done(dict(error=scrub_text(str(exc)[:240])))
        except Exception:
            done(dict(error="Không thực hiện được thao tác trên trang hiện tại."))

    def state(self):
        s = self.shell
        jobs = {k:bool(q.busy) for k,q in getattr(getattr(s,"speech_jobs",None),"queues",{}).items()}
        jobs["assistant"]=any(j["status"]=="running" for j in self.jobs.values())
        jobs["auto"] = bool(getattr(getattr(s,"automation",None),"active",False))
        jobs["fast_edit"] = bool(getattr(getattr(s,"fast_edit",None),"busy",False))
        video = getattr(s,"video",None)
        jobs["catalog"] = bool(getattr(video,"catalog_pending",False))
        jobs["download"] = bool(getattr(getattr(video,"queue_dialog",None),"running",False))
        e=getattr(s,"edit_session",None)
        jobs["editor"]=bool(getattr(e,"proc",None) and not getattr(e,"ready",False))
        dialogs = []
        for key in ("prefs","resource_center","library_dialog"):
            w = getattr(s,key,None)
            try:
                if w and w.isVisible():dialogs.append(key)
            except RuntimeError:pass
        for key, label in SYSTEM_PANELS.items():
            dialog=getattr(s,"_system_dialogs",{}).get(label)
            try:
                if dialog is not None and dialog.isVisible():dialogs.append(key)
            except RuntimeError:
                pass
        # No text, job payload, model settings, file names or credentials in snapshots.
        usage={}
        for key, (bar, _) in getattr(s,"stats",{}).items():
            if key in ("cpu","ram","gpu") and bar is not None and bar.value()>=0:
                usage[key]=bar.value()
        ai_jobs=[dict(id=jid,title=job.get("kind",""),status=job["status"],
                      progress=scrub_text(job.get("progress",""))[:160])
                 for jid,job in list(self.jobs.items())[-30:]]
        return dict(page=s.view.get("page",""),editor=bool(s.view.get("editor")),dialogs=dialogs,
                    queues=jobs,busy=any(jobs.values()),actions=list(self.actions),ai_jobs=ai_jobs,usage=usage)

    def library(self,kind,done,query="",offset=0):
        from video_library import scan,state_folder
        root = state_folder()
        def receive(data):
            if "paths" in data:
                from uuid import uuid4
                paths=data.pop("paths")
                rows=[]
                for path in paths:
                    item=kind+"-"+uuid4().hex[:12]
                    self.items[item]=path
                    rows.append(dict(item=item,name=path.name))
                data["items"]=rows
                while len(self.items)>120:self.items.pop(next(iter(self.items)))
            done(data)
        def work():
            try:
                rows = sorted(scan(root,("video","audio","image","subtitle").index(kind)),key=lambda x:x["time"],reverse=True)
                rows=[x for x in rows if query.casefold() in x["path"].name.casefold()]
                data = dict(total=len(rows),offset=offset,paths=[x["path"] for x in rows[offset:offset+30]])
            except Exception:
                data = dict(error="Không đọc được Kho.")
            try:self.ready.emit(receive,data)
            except RuntimeError:pass
        Thread(target=work,daemon=True).start()

    def clear_jobs(self):
        for job in self.jobs.values():job["stop"].set()
        self.jobs.clear()

    def cancel_own(self):
        for job in self.jobs.values():
            if job["status"]=="running":job["stop"].set()
        w=getattr(self.shell,"automation",None)
        if self.started_flow is not None and getattr(w,"active",None) is self.started_flow:
            w.cancel()
        self.started_flow=None

    def editor(self,name,args,done):
        e = self.shell.edit_session
        if not e.proc or not e.ready or self.shell.view.get("page")!="Edit Video":
            raise ValueError("Hãy mở dự án Edit Video trước.")
        self.sequence += 1
        seq = self.sequence
        if name=="editor_import":
            if args["item"].startswith("subtitle-"):raise ValueError("Hãy chọn video, ảnh hoặc âm thanh.")
            args={"path":self.media(args)}
        data = json.dumps([seq,name,args],ensure_ascii=True)
        if e.proc.write(("mcp "+data+"\n").encode("ascii"))<0:
            raise ValueError("Mất kết nối Edit Video.")
        self.pending_editor[seq] = done
        QTimer.singleShot(30000,self,lambda:self.editor_result(seq,dict(error="Edit Video chưa xác nhận thao tác.")))

    def editor_result(self,seq,data):
        done = self.pending_editor.pop(seq,None)
        if done:done(data)

    def controls(self):
        from PySide6.QtWidgets import QLineEdit,QWidget
        entry=advanced.PAGE_WIDGETS.get(self.shell.view.get("page",""))
        if not entry:return {}
        attr,fields=entry
        page=getattr(self.shell,attr,None)
        result={}
        for key,field in fields.items():
            w=getattr(page,field,None)
            if not isinstance(w,QWidget) or not w.isVisible() or not w.isEnabled():continue
            if isinstance(w,QLineEdit) and w.echoMode()!=QLineEdit.Normal:continue
            parent=w
            while parent and not parent.property("aiPrivate"):
                parent=parent.parentWidget()
            if parent is None:result[key]=w
        return result

    def control_action(self,name,a):
        from PySide6.QtWidgets import (QComboBox,QListWidget,QAbstractButton,QPlainTextEdit,
            QTableWidget,QTreeWidget,QTabWidget,QTabBar,QLineEdit,QTextEdit,QDoubleSpinBox)
        indexed=(QComboBox,QTabWidget,QTabBar)
        text_fields=(QPlainTextEdit,QTextEdit,QLineEdit)
        widgets=self.controls()
        if name=="ui_inspect":
            descriptions=[]
            for key,w in widgets.items():
                row=dict(id=key,type=type(w).__name__,enabled=w.isEnabled())
                if isinstance(w,indexed):row.update(count=w.count(),index=w.currentIndex())
                elif isinstance(w,QListWidget):row.update(count=w.count(),index=w.currentRow())
                elif isinstance(w,QTableWidget):row.update(count=w.rowCount(),columns=w.columnCount(),index=w.currentRow())
                elif isinstance(w,QTreeWidget):
                    row.update(count=w.topLevelItemCount(),columns=w.columnCount(),
                               index=w.indexOfTopLevelItem(w.currentItem()) if w.currentItem() else -1)
                elif isinstance(w,QAbstractButton):row.update(checked=w.isChecked())
                elif isinstance(w,text_fields):row.update(readonly=w.isReadOnly())
                else:row.update(value=w.value(),minimum=w.minimum(),maximum=w.maximum())
                descriptions.append(row)
            return dict(page=self.shell.view.get("page",""),targets=list(widgets),widgets=descriptions,
                        panels=["library","resources","settings","queue",*DIALOG_ROUTES])
        target=a.get("id") or a.get("target")
        if target not in widgets:raise ValueError("Điều khiển chưa hiển thị ở trang hiện tại.")
        w=widgets[target]
        is_list=isinstance(w,QListWidget)
        def label(i):
            if is_list:return w.item(i).text()
            if isinstance(w,QComboBox):return w.itemText(i)
            return w.tabText(i)
        if name=="ui_choices":
            if not (is_list or isinstance(w,indexed)):raise ValueError("Không có danh sách lựa chọn.")
            offset=a.get("offset",0)
            query=a.get("query","").casefold()
            rows=[dict(index=i,text=label(i)[:100]) for i in range(w.count()) if query in label(i).casefold()]
            batch=rows[offset:offset+100]
            if "id" in a:return dict(choices=batch,total=len(rows),offset=offset)
            return dict(choices=[r["text"] for r in batch],indices=[r["index"]+1 for r in batch],
                        total=len(rows),selected=(w.currentRow() if is_list else w.currentIndex())+1)
        if self.shell.view.get("page")=="Fast Edit":
            f=self.shell.fast_edit
            if f.busy or f.delete_selection is not None:raise ValueError("Đang xử lý Fast Edit.")
        value=a.get("value",a.get("row",a.get("index",1)-1))
        if isinstance(w,(QListWidget,QTableWidget,QTreeWidget)):
            tree=isinstance(w,QTreeWidget)
            col=a.get("column",0)
            count=w.count() if is_list else w.topLevelItemCount() if tree else w.rowCount()
            if type(value)!=int or not 0<=value<count or not 0<=col<(1 if is_list else w.columnCount()):
                raise ValueError("Hàng hoặc cột không tồn tại.")
            item=w.item(value) if is_list else w.topLevelItem(value) if tree else w.item(value,col)
            if not (tree or is_list):
                if w.isRowHidden(value) or w.isColumnHidden(col):raise ValueError("Hàng hoặc cột đang ẩn.")
                if name=="ui_set" and "id" in a:
                    w.selectRow(value)
                    return dict(status="applied",id=target)
            if item is None or not item.flags()&Qt.ItemIsEnabled:raise ValueError("Mục không khả dụng.")
            if (tree or is_list) and item.isHidden():raise ValueError("Hàng đang ẩn.")
            action=a.get("action","select")
            if action in ("check","uncheck"):
                checked=item.data(col,Qt.CheckStateRole) if tree else item.data(Qt.CheckStateRole)
                if not item.flags()&Qt.ItemIsUserCheckable or checked is None:
                    raise ValueError("Mục không có ô chọn.")
                state=Qt.Checked if action=="check" else Qt.Unchecked
                if tree:item.setCheckState(col,state)
                else:item.setCheckState(state)
            else:
                if tree:w.setCurrentItem(item,col)
                else:w.setCurrentItem(item)
                if action=="double_click":
                    def activate():
                        if self.controls().get(target) is not w:return
                        current=w.item(value) if is_list else w.topLevelItem(value) if tree else w.item(value,col)
                        if current is not item or not item.flags()&Qt.ItemIsEnabled:return
                        if tree:w.itemDoubleClicked.emit(item,col)
                        else:w.itemDoubleClicked.emit(item)
                    QTimer.singleShot(0,w,activate)
            if "id" not in a:return dict(target=target,selected=value+1)
            if name=="ui_item" and action=="select":return dict(status="selected",id=target)
        elif isinstance(w,indexed):
            if isinstance(value,str):
                query=value.strip().casefold()
                labels=[label(i) for i in range(w.count())]
                matches=[i for i,s in enumerate(labels) if s==value] or [i for i,s in enumerate(labels) if query and query in s.casefold()]
                if not matches:raise ValueError("Không có lựa chọn phù hợp.")
                value=matches[0]
            if type(value)!=int or not 0<=value<w.count():raise ValueError("Mục đã chọn không tồn tại.")
            if isinstance(w,QComboBox):
                if not w.model().index(value,w.modelColumn(),w.rootModelIndex()).flags()&Qt.ItemIsEnabled:
                    raise ValueError("Mục không khả dụng.")
            elif not w.isTabEnabled(value):raise ValueError("Tab không khả dụng.")
            w.setCurrentIndex(value)
            if target=="voice":self.shell.speech.choose()
            if target in ("local_model","provider"):w.activated.emit(value)
            if "id" not in a:return dict(target=target,selected=value+1)
        elif isinstance(w,text_fields):
            if w.isReadOnly():raise ValueError("Không thể nhập văn bản.")
            value=str(value)
            if isinstance(w,QLineEdit):w.setText(value)
            else:w.setPlainText(value)
        elif isinstance(w,QAbstractButton):
            if type(value)!=bool or not w.isCheckable():raise ValueError("Cần trạng thái bật/tắt.")
            w.setChecked(value)
        else:
            if type(value) not in (int,float) or not w.minimum()<=value<=w.maximum():
                raise ValueError("Giá trị ngoài khoảng cho phép.")
            w.setValue(float(value) if isinstance(w,QDoubleSpinBox) else int(value))
        return dict(status="applied",id=target)

    def project(self,name,a):
        from timeline_project import TimelineProject
        s=self.shell
        fast=name=="fast_edit_project"
        if s.view.get("page")!=("Fast Edit" if fast else "Edit Video"):
            raise ValueError("Hãy chuyển tới trang dựng tương ứng.")
        if fast:
            f=s.fast_edit
            if f.busy or f.dirty:raise ValueError("Hãy lưu dự án trước.")
            folder=f.data/"Projects"
            suffix=".sdfast"
        else:
            if s.edit_session.proc:raise ValueError("Đã có dự án mở.")
            folder=s.edit_session.folder
            suffix=".rncclone"
        title=a["title"].strip()
        if (not re.fullmatch(r"[\w ().-]{1,100}",title) or title.startswith(".") or title.endswith(".")
                or re.fullmatch(r"(?i)(?:con|prn|aux|nul|com[0-9]|lpt[0-9])(?:\..*)?",title)):
            raise ValueError("Tên dự án không hợp lệ.")
        folder.mkdir(parents=True,exist_ok=True)
        p=folder/(title+suffix)
        if p.is_symlink() or p.resolve().parent!=folder.resolve():raise ValueError("Đường dẫn không hợp lệ.")
        if name=="project_new" or a.get("action")=="create":
            if p.exists():raise ValueError("Tên dự án đã tồn tại.")
            if fast:
                from fast_edit import DEFAULT,save,home,state_folder
                save(p,dict(version=1,records=[],options=DEFAULT|f.speech_defaults("voiceover"),output=str(home(state_folder())/"Fast Edit")))
            else:
                doc=TimelineProject(title)
                doc.add_track()
                doc.save(p)
        if not p.is_file():raise ValueError("Dự án không tồn tại trong thư mục dự án.")
        if fast:
            f.load(p)
            if f.path!=p:raise ValueError("Không mở được dự án.")
            return dict(opened=title)
        s.edit_session.open(p)
        return dict(status="opening",title=title)

    def media(self,a):
        token=a["item"]
        path=self.items.get(token)
        if not path or not path.is_file() or path.is_symlink():
            raise ValueError("Hãy xem lại danh sách trong Kho trước.")
        return str(path)

    def run(self,name,a):
        s = self.shell
        page = s.view.get("page","")
        def require(expected):
            if page != expected:
                raise ValueError("Hãy mở "+expected+" trước.")
        if name in ("app_state","job_status"):
            return self.state()
        if name in ("job_cancel","workflow_stop"):
            k=a.get("queue","auto")
            if k=="auto":
                w=s.automation
                if not w.active:raise ValueError("Auto đang rảnh.")
                w.cancel()
            else:
                q=s.speech_jobs.queues[k]
                if not q.busy:raise ValueError("Hàng đợi đang rảnh.")
                q.control({"action":"stop"})
            return dict(status="stopping",queue=k)
        if name in ("ui_inspect","ui_choices","ui_item","ui_set"):return self.control_action(name,a)
        if name in ("fast_edit_project","project_new","project_open"):return self.project(name,a)
        if name=="fast_edit_add":
            require("Fast Edit")
            f=s.fast_edit
            if not a["item"].startswith("video-") or f.busy or not f.path:raise ValueError("Hãy mở dự án và chọn video trong Kho.")
            before=len(f.records)
            f.add([self.media(a)])
            if len(f.records)==before:
                return dict(added=False,total=before,reason="Tệp đã có hoặc hàng đợi đã đầy.")
            return dict(added=True,total=len(f.records))
        if name=="transcribe":
            require("STT")
            if not a["item"].startswith(("video-","audio-")) or s.recognition.direct:
                raise ValueError("Cần âm thanh hoặc video và STT đang rảnh.")
            s.recognition.load(self.media(a))
            s.recognition.export(False)
            return self.state()
        if name=="download_add":
            require("Tải video")
            if not re.fullmatch(r"https://[^\s]+",a["url"]):raise ValueError("Cần một liên kết HTTPS.")
            s.video.link_text=a["url"]
            s.video.show_links()
            return self.state()
        if name in ("navigate","ui_click"):
            route=a["page" if name=="navigate" else "target"]
            if route in DIALOG_ROUTES:
                if route=="preferences":
                    s.open_settings(0)
                else:
                    s.dispatch(SYSTEM_PANELS[route])
                return self.state()
        if name == "navigate":
            s.dispatch(a["page"])
            if s.view.get("page")!=a["page"]:raise ValueError("Chưa chuyển được trang.")
            return self.state()
        if name == "ui_click":
            k = a["target"]
            if k=="resources":s.open_resources()
            elif k=="settings":s.open_settings(0)
            elif k=="library":s.dispatch("Kho video")
            else:
                require("Tải video")
                s.video_command("queue","")
            return self.state()
        if name == "project_info":
            return dict(info=s.edit_session.info())
        if name.startswith("preferences_"):
            limits = {"review-density":(25,100),"review-rate":(50,200),"voiceover-speed":(50,200),"voiceover-gap-ms":(0,1000)}
            if name=="preferences_update":
                key, value = a["key"],a["value"]
                lo,hi = limits[key]
                if not lo<=value<=hi:raise ValueError(f"Giá trị phải từ {lo} đến {hi}.")
                if "prefs" in self.state()["dialogs"]:raise ValueError("Hãy đóng Thiết lập chung trước.")
                delta = {key:str(value)}
                s.profile.save(delta)
                s.speech_jobs.reload(delta)
                s.write("settings-applied "+key)
            return {k:s.profile.read(k) for k in (*limits,"stt-model","stt-language","voiceover-engine","review-voice-engine")}
        if name.startswith("fast_edit_"):
            require("Fast Edit")
            f=s.fast_edit
            if "action" in a or "config_json" in a:return advanced.fast(f,name,a)
            if name!="fast_edit_info":
                if f.busy or not f.records or f.delete_selection is not None:
                    raise ValueError("Hàng đợi chưa sẵn sàng.")
                if name=="fast_edit_configure":f.switch_mode(a["mode"])
                else:
                    if a["index"]>len(f.records):raise ValueError("Không có video này.")
                    f.queue.setCurrentRow(a["index"]-1)
            from fast_edit import TOOLS
            return dict(config=advanced.config(f),drawers=TOOLS,presets=list(advanced.presets(f))[:40],
                        videos=[dict(index=i+1,name=Path(r["source"]).name,checked=r.get("checked",True)) for i,r in enumerate(f.records[:50])],
                        total=len(f.records),selected=f.index+1,checked=sum(bool(r.get("checked",True)) for r in f.records),
                        mode=f.options.get("mode"),apply_all=f.all.isChecked(),busy=f.busy)
        if name=="tts_prepare":
            require("TTS")
            t=s.speech
            if t.srt or t.editor.toPlainText().strip():raise ValueError("Ô TTS đã có nội dung, hãy kiểm tra bản nháp trước.")
            t.editor.setPlainText(a["text"])
            return dict(prepared=len(t.editor.toPlainText()))
        if name.startswith("subtitles_"):
            require("Phụ đề")
            c=s.captions
            if name=="subtitles_apply":
                i=a["index"]-1
                if i>=len(c.rows):raise ValueError("Câu không tồn tại.")
                rows=list(c.rows)
                rows[i]=replace(rows[i],text=a["text"])
                c.change(rows,i)
            return dict(total=len(c.rows),selected=c.selected+1)
        if name.startswith("workflow_"):
            require("Auto")
            from auto_graph import NAMES,RECIPES,IO,graph
            w=s.automation
            if name=="workflow_read":return advanced.workflow_info(w)
            if set(a)&{"node_id","workflow_json","after_id"}:return advanced.workflow(w,name,a)
            if name=="workflow_template":return dict(templates=[r[1] for r in RECIPES])
            if name=="workflow_load":
                if w.active or w.stack.currentIndex()==4:raise ValueError("Hãy về danh sách quy trình trước.")
                if a["index"]>len(RECIPES):raise ValueError("Mẫu không tồn tại.")
                _,title,recipe=RECIPES[a["index"]-1]
                w.edit(graph(title,recipe))
            if name=="workflow_run":
                if not w.g or w.stack.currentIndex()!=4 or w.active:raise ValueError("Hãy mở quy trình ở chế độ sửa.")
                if w.live(w.g):raise ValueError("Xác nhận đăng trực tiếp ở trang Auto.")
                w.run_current()
                if not w.active:raise ValueError("Không thể chạy. Kiểm tra cấu hình trong Auto.")
                self.started_flow=w.active
                return dict(status="started",busy=True)
            allowed=sorted(set(IO)&set(NAMES)-{"start","schedule"})
            if name=="workflow_edit_node":
                if not w.g or w.stack.currentIndex()!=4 or w.active or a["index"]>len(w.g["nodes"]):
                    raise ValueError("Chọn khối trong quy trình đang sửa.")
                node=w.g["nodes"][a["index"]-1]
                if node["kind"] not in ("text","note"):raise ValueError("Chỉ sửa được lời thoại và ghi chú.")
                node["value"]=a["text"]
                w.commit()
            if name=="workflow_add_node":
                if not w.g or w.stack.currentIndex()!=4 or w.active:raise ValueError("Hãy mở quy trình ở chế độ sửa.")
                if a["kind"] not in allowed:raise ValueError("Loại bước không hợp lệ.")
                n=len(w.g["nodes"])
                w.add_node(a["kind"])
                if len(w.g["nodes"])!=n+1:raise ValueError("Chưa thêm được bước.")
            return dict(nodes=[x["kind"] for x in w.g["nodes"]] if w.g else [],available=allowed,busy=bool(w.active))
        if name.startswith("download_"):
            require("Tải video")
            v=s.video
            if name=="download_quality":
                if "prefs" in self.state()["dialogs"]:raise ValueError("Hãy đóng Thiết lập chung trước.")
                s.profile.save({"download-quality":a["quality"]})
                s.write("settings-applied download-quality")
                return dict(quality=s.profile.read("download-quality"))
            if name=="download_source":
                if a["source"] not in v.sources:raise ValueError("Nguồn không khả dụng.")
                s.video_command(a["source"],"")
            if name=="download_search":
                if "://" in a["query"]:raise ValueError("Chỉ nhập từ khóa.")
                s.video_command("search",a["query"])
            if name=="download_action":s.video_command(a["action"],"")
            if name in ("download_cards","download_card_action"):
                if v.catalog_pending:return dict(status="loading")
                cards=[v.grid.itemAt(i).widget() for i in range(v.grid.count())]
                series=[x.series for x in cards if hasattr(x,"series") and x.isVisible()]
                if name=="download_cards":
                    return dict(items=[str(x.get("title") or x.get("original") or "Video")[:90] for x in series])
                if a["index"]>len(series) or v.source in ("Douyin","BiliBili","Xiaohongshu","Links"):
                    raise ValueError("Không có danh sách tập.")
                card=series[a["index"]-1]
                action=a.get("action","episodes")
                if action=="queue":v.toggle_queue(card)
                elif action=="follow":v.toggle_favorite(card)
                else:v.show_episodes(card,quick=action=="download")
                return dict(status="requested",action=action)
            return dict(source=v.source,queued=v.queue_button.count,busy=bool(v.catalog_pending))
        raise ValueError("Công cụ chưa khả dụng.")
