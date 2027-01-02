"""SD Studio's dedicated browser profiles. Never open the system browser profile."""
import json
import os
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlsplit

from PySide6.QtCore import QLockFile, QSettings
import websocket
import web_pool
from web_images import checked_images, confirmation_script

from ai_api import PROVIDERS

GEM = "gemini-web"
CHAT = "chatgpt-web"


def folder(profile, key, slot):
    if key not in (GEM, CHAT) or not 0 <= slot <= 99:
        raise ValueError("Hồ sơ không hợp lệ.")
    suffix = "-guest-1" if not slot else "" if slot == 1 else f"-{slot}"
    return profile.root / "AI-Web" / (key + suffix)


@contextmanager
def exclusive(path, wait=0):
    path.parent.mkdir(parents=True, exist_ok=True)
    lock = QLockFile(str(path))
    lock.setStaleLockTime(0)
    if not lock.tryLock(wait):
        raise ValueError("Hồ sơ AI Web đang bận.")
    try:
        yield
    finally:
        lock.unlock()


def launch(path, url, hidden, *, minimized=False):
    path.mkdir(parents=True, exist_ok=True)
    for name in (r"Google\Chrome\Application\chrome.exe", r"Microsoft\Edge\Application\msedge.exe"):
        for var in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
            if var not in os.environ:
                continue
            exe = Path(os.environ[var]) / name
            if exe.is_file():
                args = [str(exe), "--user-data-dir="+str(path), "--no-default-browser-check", "--no-first-run"]
                if hidden:
                    if minimized:
                        # ChatGPT uses a regular, minimized window, separate from the
                        # personal profile. Never click or retry a verification screen.
                        args += ["--start-minimized", "--mute-audio", "--window-size=1280,800",
                                 "--disable-background-mode"]
                    else:
                        args += ["--headless=new", "--window-size=1280,900"]
                    args += ["--remote-debugging-port=0", "--remote-debugging-address=127.0.0.1"]
                startup=None
                if hidden and minimized and os.name=="nt":
                    startup=subprocess.STARTUPINFO()
                    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                    startup.wShowWindow = subprocess.SW_HIDE
                return subprocess.Popen(args+[url], startupinfo=startup, env=web_pool.browser_env(),stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                        stderr=subprocess.DEVNULL)
    raise ValueError("Không tìm thấy Chrome hoặc Edge.")


class Connection:
    def __init__(self, address):
        self.socket = websocket.create_connection(address, timeout=10, suppress_origin=True,
                                                   http_no_proxy=["127.0.0.1"])
        self.serial = 0

    def call(self, method, **params):
        self.serial += 1
        self.socket.send(json.dumps(dict(id=self.serial, method=method, params=params)))
        while True:
            data = json.loads(self.socket.recv())
            if data.get("id") == self.serial:
                if "error" in data:
                    raise ValueError("Không thể thao tác trên phiên Web.")
                return data["result"]


def _safe_unlink(path):
    for delay in (0,.05,.15,.4,.8):
        if delay:time.sleep(delay)
        try:
            path.unlink(missing_ok=True)
            return
        except PermissionError:
            if delay==.8:raise


@contextmanager
def browser(path,check_cancel=None,*,minimized=False):
    portfile = path / "DevToolsActivePort"
    _safe_unlink(portfile)
    proc = launch(path, "about:blank", True, minimized=minimized)
    control = None
    try:
        for _ in range(150):
            if check_cancel:
                check_cancel()
            if proc.poll() is not None:
                if check_cancel:
                    raise ValueError("Trình duyệt khách MangoTV đã đóng khi khởi động.")
                raise ValueError("Hãy đóng cửa sổ hồ sơ trước khi dùng.")
            if portfile.exists():
                lines = portfile.read_text().splitlines()
                if len(lines) >= 2 and lines[1].startswith("/devtools/browser/"):
                    host = "127.0.0.1:"+str(int(lines[0]))
                    control = Connection("ws://"+host+lines[1])
                    yield host, control
                    return
            time.sleep(.1)
        raise ValueError("Không mở được trình duyệt.")
    finally:
        if control:
            try:
                if check_cancel:
                    control.socket.settimeout(1)
                control.call("Browser.close")
            except Exception:
                pass
            control.socket.close()
        try:
            proc.wait(1.5 if check_cancel else 5)
        except subprocess.TimeoutExpired:
            proc.terminate()
            proc.wait(5)
        try:_safe_unlink(portfile)
        except OSError:pass


# Keep provider notices separate from user input and model output.
NOTICE = r"""(()=>{
          if(!($guard))return '';
          if(!navigator.onLine)return 'offline';
          const visible=n=>n.getClientRects().length&&getComputedStyle(n).visibility!=='hidden';
          const notices=[...document.querySelectorAll('[role=alert],[role=dialog],.error-message,.response-error,[data-testid*=limit],.mat-mdc-snack-bar-label,[data-testid=conversation-turn-error],.conversation-limit,.session-expired')]
            .filter(n=>visible(n)&&!n.closest('[data-message-author-role],.user-query,model-response')&&!n.querySelector('[data-message-author-role],.user-query,model-response'))
            .map(n=>n.innerText.replace(/\s+/g,' '));
          const has=pattern=>notices.some(t=>pattern.test(t));
          if(has(/verify you are human|security check|xác minh bạn là người/i))return 'challenge';
          if(has(/network error|connection lost|mất kết nối|lỗi mạng/i))return 'offline';
          if(has(/rate limit (?:reached|exceeded)|quota (?:exceeded|exhausted)|out of (?:free )?messages|(?:message|usage|daily) limit (?:reached|exceeded)|hết hạn mức/i))return 'quota';
          const full=has(/(?:conversation|chat).{0,48}(?:is full|too long|length limit|maximum length)|maximum length.{0,40}(?:conversation|chat)|(?:cuộc trò chuyện|đoạn chat|hội thoại).{0,42}(?:đã đầy|quá dài|độ dài tối đa)|(?:giới hạn độ dài|độ dài tối đa).{0,40}(?:cuộc trò chuyện|đoạn chat|hội thoại)/i);
          if(!full&&has(/you(?:'ve| have|’ve)? (?:reached|hit|exceeded).{0,65}limit|(?:đã |bạn )(?:đạt|vượt|hết|chạm).{0,45}(?:giới hạn|hạn mức|lượt)/i))return 'quota';
          if([...document.querySelectorAll($stop)].some(visible))return '';
          if(full)return 'full';
          if(has(/(?:guest |web |your )?session (?:has |is )?expired|phiên (?:khách |làm việc |đăng nhập )?(?:đã )?hết hạn/i))return 'expired';
          return '';
        })()"""
SESSION = r"""(()=>{
          if(location.origin!==$origin||document.readyState==='loading')return null;
          const visible=q=>Array.from(document.querySelectorAll(q)).some(n=>n.getClientRects().length);
          const gem=$gem;
          if(visible(gem?'a[aria-label*="Google Account"],a[aria-label*="Tài khoản Google"],a[href*="accounts.google.com/SignOutOptions"]':'[data-testid="login-button"],[data-testid="signup-button"]'))return gem?'ready':'guest';
          if(visible(gem?'a[href*="accounts.google.com/ServiceLogin"],a[href*="accounts.google.com/InteractiveLogin"],.sign-in-button':'[data-testid="accounts-profile-button"],[data-testid="profile-button"]'))return gem?'guest':'ready';
          if(gem&&[...document.querySelectorAll('button,a')].some(n=>n.getClientRects().length&&/^(Sign in|Đăng nhập)$/i.test(n.innerText.trim())))return 'guest';
          return null;
        })()"""


def tab_request(host, control, key, prompt, guest):
    images=[]
    if isinstance(prompt,dict):
        images=checked_images(prompt["image_paths"])
        prompt=prompt["prompt"]
    url = PROVIDERS[key][2]
    gem = key == GEM
    origin = urlsplit(url).scheme + "://" + urlsplit(url).netloc
    guard = "location.origin===" + json.dumps(origin)
    stop = "button.stop-button,button[aria-label='Stop response']" if gem else ("button[data-testid=stop-button],[data-composer-submit][data-stop-generating],"
            "button#composer-submit-button[aria-label^='Stop' i],button#composer-submit-button[aria-label^='Dừng' i]")
    notice = NOTICE.replace("$guard", guard).replace("$stop", json.dumps(stop))
    session = SESSION.replace("$origin", json.dumps(origin)).replace("$gem", json.dumps(gem))
    target = control.call("Target.createTarget", url="about:blank")["targetId"]
    tab = Connection("ws://"+host+"/devtools/page/"+target)

    def evaluate(script):
        result = tab.call("Runtime.evaluate", expression=script, returnByValue=True)
        if "exceptionDetails" in result:
            raise ValueError("Không đọc được giao diện Web.")
        return result["result"].get("value")

    try:
        tab.call("Page.navigate", url=url)
        if gem:
            composer = ".ql-editor[contenteditable=true],rich-textarea [role=textbox][contenteditable=true]"
            send = "button.send-button,button[aria-label='Send message']"
            answers = "model-response .markdown,model-response .response-content,.response-container message-content"
        else:
            composer = ("[data-mobile-composer-prompt],#mobile-composer-prompt,#prompt-textarea,"
                        "textarea[data-testid=prompt-textarea],div.ProseMirror[contenteditable=true],main form textarea")
            send = ("[data-composer-submit],button[data-testid=send-button],button#composer-submit-button,"
                    "button[aria-label='Send prompt'],button[aria-label='Send message'],"
                    "button[aria-label='Gửi lời nhắc'],button[aria-label='Gửi tin nhắn']")
            answers = ("[data-message-author-role=assistant],[data-message-role=assistant],"
                       "[data-chatgpt-search-unit-key$=':assistant'],[data-assistant-stream-block]")
        def visible(selector):
            return f"[...document.querySelectorAll({json.dumps(selector)})].filter(n=>n.getClientRects().length)"
        focus = f"(()=>{{if(!({guard}))return false;const n={visible(composer)}[0];if(!n)return false;n.focus();return document.activeElement===n}})()"
        deadline = time.monotonic() + (35 if prompt else 16)
        while time.monotonic() < deadline:
            time.sleep(.3)
            if evaluate("""/Just a moment|Attention Required|Verify you are human|Checking your browser|Xác minh.*con người/i.test(document.title)
                         ||[...document.querySelectorAll('#challenge-running,iframe[src*="challenges.cloudflare.com"]')]
                            .some(n=>n.getClientRects().length&&getComputedStyle(n).visibility!=='hidden')"""):
                return "challenge", ""
            state = evaluate(notice)
            if state:
                return state, ""
            status = evaluate(session)
            if not prompt and status:
                return status, ""
            if not guest and status == "guest":
                return "expired", ""
            if guest and status == "ready":
                return "unexpected_login", ""
            if prompt and (guest or status == "ready") and evaluate(focus):
                break
        else:
            return "unknown", ""
        baseline = evaluate(visible(answers)+".length")
        if not evaluate(focus):
            return "unknown", ""
        if evaluate("document.activeElement.value ?? document.activeElement.innerText ?? ''").strip():
            return "draft", ""
        if images:
            doc=tab.call("DOM.getDocument")["root"]["nodeId"]
            node=tab.call("DOM.querySelector",nodeId=doc,selector='input[type=file][accept*=image],input[type=file]')["nodeId"]
            if not node or not evaluate(guard):return "attachment",""
            tab.call("DOM.setFileInputFiles",nodeId=node,files=images)
            confirm=confirmation_script(images,origin)
            for _ in range(100):
                time.sleep(.3)
                state=evaluate(notice)
                if state:return state,""
                if evaluate(confirm):break
            else:return "attachment",""
            if not evaluate(focus):return "attachment",""
        tab.call("Input.insertText", text=prompt)
        for _ in range(50):
            time.sleep(.2)
            if evaluate(f"(()=>{{if(!({guard}))return false;const b={visible(send)}[0];if(!b||b.disabled||b.getAttribute('aria-disabled')==='true'||b.matches({json.dumps(stop)}))return false;b.click();return true}})()"):
                break
        else:
            return evaluate(notice) or "unknown", ""
        last, changed = "", time.monotonic()
        deadline = changed + 110
        while time.monotonic() < deadline:
            time.sleep(.4)
            state = evaluate(notice)
            if state and state not in ("full","expired"):
                return state, ""
            current = evaluate(f"""(()=>{{if(!({guard}))return '';const nodes={visible(answers)};
                if(nodes.length<={baseline})return '';const node=nodes.at(-1);
                const u=[...document.querySelectorAll("[data-message-author-role=user],[data-message-role=user],[data-chatgpt-search-unit-key$=':user'],user-query")].filter(n=>n.getClientRects().length).at(-1);
                if(u&&!(u.compareDocumentPosition(node)&Node.DOCUMENT_POSITION_FOLLOWING))return '';
                const source=node.querySelector('.markdown')||node;
                const ui='footer,button,[role=tooltip],.disclaimer,.response-footer,.login-tip,.sign-in-promo';
                if(!source.querySelector(ui))return source.innerText;
                const copy=source.cloneNode(true);
                copy.querySelectorAll(ui).forEach(n=>n.remove());
                copy.querySelectorAll('br,p,li,div').forEach(n=>n.append(document.createTextNode(String.fromCharCode(10))));
                return copy.textContent;}})()""")
            if state and not current:
                return state, ""
            if last != current:
                last, changed = current, time.monotonic()
            elif last and time.monotonic()-changed > 2 and not evaluate(visible(stop)+".length"):
                from review_guard import clean_web_reply
                answer=clean_web_reply(last)
                return ("ok",answer) if answer else ("invalid_response","")
        return "timeout", ""
    finally:
        tab.socket.close()
        control.call("Target.closeTarget", targetId=target)


# Only SD Studio's own logged-in slots are snapshotted. Never write back a
# worker's transient browser state over the user's login profile.
@contextmanager
def worker_profile(path,key,slot):
    import shutil
    import tempfile
    if not slot:
        yield path
        return
    from studio_preferences import profile_home
    root=profile_home()/"AI-Web"
    if key not in (GEM,CHAT) or not 1<=slot<=99:raise ValueError("Hồ sơ không hợp lệ.")
    expected=root/(key if slot==1 else f"{key}-{slot}")
    if (path!=expected or not path.is_dir() or path.is_symlink() or path.is_junction()
            or path.resolve().parent!=root.resolve() or root.is_symlink() or root.is_junction()):
        raise ValueError("Hồ sơ AI Web không hợp lệ.")
    excluded={"crash reports","dawncache","cache","singletonlock","singletonsocket",
              "crashpad","gpucache","grshadercache","browsermetrics","code cache",
              "devtoolsactiveport","shadercache","history","history-journal","singletoncookie",
              "lock","browsermetrics-spare.pma","component_crx_cache","extensions_crx_cache"}
    def ignore(directory,names):
        return [name for name in names if name.casefold() in excluded
                or name.casefold().endswith((".lock",".tmp"))
                or Path(directory,name).is_symlink() or Path(directory,name).is_junction()]
    def copy_file(src,dst):
        dst=Path(dst)
        for attempt in range(3):
            temp=dst.with_name("."+os.urandom(10).hex()+".tmp")
            try:
                shutil.copyfile(src,temp)
                os.replace(temp,dst)
                return str(dst)
            except PermissionError:
                if attempt==2:raise
                time.sleep(.08*(attempt+1))
            finally:
                _safe_unlink(temp)
    with tempfile.TemporaryDirectory(prefix=".sd-worker-",dir=root) as tmp:
        stage=Path(tmp)/"copying"
        ready=Path(tmp)/"profile"
        try:
            shutil.copytree(path,stage,ignore=ignore,copy_function=copy_file)
            stage.rename(ready)
        except OSError as exc:
            raise ValueError("Không sao chép được hồ sơ AI Web. Hãy đóng cửa sổ đang dùng hồ sơ.") from exc
        yield ready


def run_lane(path, key, slot, prompts, tabs, release):
    output = []
    qt = key == GEM and not slot
    def open_service(stack,keep):
        stack.enter_context(exclusive(path.with_suffix(".lock"), 30000))
        if not qt:
            work=stack.enter_context(worker_profile(path,key,slot))
            return stack.enter_context(browser(work,minimized=key==CHAT))
        exe = release / "SDGeminiQt" / "SDGeminiQt.exe"
        if keep:
            worker=web_pool.Gemini(exe,path)
            stack.callback(worker.close)
            return worker.send
        def once(batch):
            data=subprocess.run([str(exe),str(path)+"-qt"],input=json.dumps(batch).encode()+b"\n",
                                capture_output=True,timeout=330,check=True,creationflags=subprocess.CREATE_NO_WINDOW)
            return json.loads(data.stdout)
        return once
    with web_pool.lease(path,open_service) as service:
        if qt:
            def request_group(batch):
                items=service(batch)
                if len(items)!=len(batch):raise ValueError("Thiếu phản hồi Gemini.")
                return items
            while len(output)<len(prompts):
                batch=prompts[len(output):len(output)+tabs]
                items=request_group(batch)
                # Qt can stall one background tab under load. Keep the other replies,
                # and never retry challenges, quota or login prompts here.
                if len(batch)>1 and all(item["status"] in ("ok","timeout") for item in items):
                    for index,item in enumerate(items):
                        if item["status"]=="timeout":
                            tabs=1
                            items[index]=request_group([batch[index]])[0]
                            if items[index]["status"]!="ok":
                                break
                output.extend((item["status"], item["text"]) for item in items)
                if any(item["status"] != "ok" for item in items):
                    break
        else:
            host,control=service
            # One control connection per tab group, serialized target creation/closure.
            mutex = threading.Lock()
            class Control:
                def call(self, *args, **kwargs):
                    with mutex:
                        return control.call(*args, **kwargs)
            def submit(prompt):
                result = tab_request(host, Control(), key, prompt, not slot)
                if result[0] == "full" or (not slot and result[0] == "expired"):
                    result = tab_request(host, Control(), key, prompt, not slot)
                return result
            with ThreadPoolExecutor(tabs) as pool:
                for i in range(0, len(prompts), tabs):
                    output.extend(pool.map(submit, prompts[i:i+tabs]))
                    if any(status != "ok" for status, _ in output):
                        break
    if any(status!="ok" for status,_ in output):web_pool.release(path)
    return output


def state_file(profile, key):
    return QSettings(str(profile.ini.parent/(key+"-rotation.ini")), QSettings.IniFormat)


def _health(state,slot,status):
    errors=int(state.value(f"errors/{slot}",0))+1
    seconds=0
    if status=="ok":errors=0
    elif status in ("challenge","verify","verification"):seconds=300 if slot else 120
    elif status in ("quota","login"):seconds=300 if slot else 30
    elif slot and status in ("expired","session_expired"):seconds=300
    elif errors>=2:seconds=(90 if errors==2 else 180 if errors==3 else 300) if slot else 15
    state.setValue(f"errors/{slot}",errors)
    state.setValue(f"reason/{slot}",status)
    state.setValue(f"until/{slot}",time.time()+seconds if seconds else 0)
    state.sync()


def clear_session(profile,key,slot,delete=False):
    import shutil
    if slot<1 or delete and slot==1:raise ValueError("Không thể xóa tài khoản mặc định.")
    path=folder(profile,key,slot)
    root=path.parent
    if root.is_symlink() or root.is_junction() or path.is_symlink() or path.is_junction() or path.resolve().parent!=root.resolve():
        raise ValueError("Đường dẫn hồ sơ không hợp lệ.")
    with exclusive(root/(key+".batch.lock")):
        web_pool.release(path)
        with exclusive(path.with_suffix(".lock")):
            if path.exists():
                trash=root/(".sd-signout-"+os.urandom(10).hex())
                path.rename(trash)
                shutil.rmtree(trash)
            _health(state_file(profile,key),slot,"ok")


class StaleWebSource(Exception):
    """Another worker put the selected profile on hold before admission."""


class WebWindow:
    def __init__(self,ceiling):
        self.ceiling=max(1,min(8,ceiling))
        self.limit=min(4,self.ceiling)
        self.successes=0
        self.cooldown=self.recovery_until=self.next_start=0.
        self.last_reduction=float("-inf")
        self.lock=threading.Lock()

    def admit(self):
        with self.lock:
            now=time.monotonic()
            if self.cooldown>now:
                raise ValueError("Nguồn Web đang tạm nghỉ. Vui lòng thử lại sau.")
            start=max(now,self.next_start)
            self.next_start=start+(.9 if start<self.recovery_until else .65)
        if start>now:time.sleep(start-now)

    def success(self):
        if time.monotonic()<self.cooldown:return
        self.successes+=1
        if self.successes>=self.limit:
            self.limit=min(self.ceiling,self.limit+(self.limit+1)//2)
            self.successes=0

    def failed(self,status,*,isolated=False,retry_after=0):
        if isolated or status not in ("network","timeout","offline","quota"):return
        now=time.monotonic()
        if now-self.last_reduction>=1:
            self.limit=max(1,self.limit//2)
            self.successes=0
            self.last_reduction=now
        delay=retry_after or (300 if status=="quota" else 1)
        self.cooldown=max(self.cooldown,now+max(1,delay))
        self.recovery_until=self.cooldown+30


# All changes to a provider window run under its profile's batch lock.
_windows={}


def available_sources(state,accounts,attempted):
    state.sync()
    now=time.time()
    ready=lambda n:n not in attempted and float(state.value(f"until/{n}",0))<=now
    cursor=int(state.value("last",0))
    ordered=sorted((n for n in accounts if ready(n)),key=lambda n:(n<=cursor,n))
    if ordered:return ordered
    if any(state.value(f"reason/{n}") in ("challenge","verification","verify")
           and float(state.value(f"until/{n}",0))>now for n in accounts):return []
    return [0] if ready(0) else []


def reply(profile, key, prompts, release, *, image_paths=()):
    if image_paths:
        if len(prompts)!=1:raise ValueError("Chỉ đính kèm ảnh cho một yêu cầu.")
        prompts=[dict(prompt=prompts[0],image_paths=checked_images(image_paths))]
    elif prompts:
        forwarded=web_pool.forward(key,prompts)
        if forwarded is not None:return forwarded
    root = folder(profile, key, 1).parent
    def limit(name):
        try:
            return max(1, min(4, int(profile.read("voiceover-web-"+name))))
        except (TypeError, ValueError):
            return 2 if name=="browsers" else 4
    count, tabs = limit("browsers"), limit("tabs")
    lanes = set(range(1, count+1))
    raw = profile.read("ai-"+key+"-profiles")
    cfg = json.loads(raw) if raw else dict(accounts=list(lanes), lanes=list(lanes))
    lanes.intersection_update(cfg.get("lanes", []))
    slots = set(cfg.get("accounts", []))
    slots.update(int(k) for k in cfg.get("names", {}) if k.isdecimal())
    slots.difference_update(cfg.get("paused", []))
    with exclusive(root/(key+".batch.lock"), 180000):
        state = state_file(profile, key)
        accounts=sorted(n for n in slots if lanes and type(n) is int and 1<=n<=99
                        and (folder(profile,key,n)/"Default").is_dir())
        ceiling=min(8,max(1,len(lanes))*tabs)
        window=_windows.setdefault((str(root),key,ceiling),WebWindow(ceiling))
        attempted=set()
        output=[None]*len(prompts)
        challenges=("challenge","verification","verify")
        errors={"image_login":"Phiên khách yêu cầu đăng nhập để đính kèm ảnh. Hãy đăng nhập trong Hồ sơ Web.","attachment":"Phiên Web không nhận được ảnh đính kèm.",
                "invalid_response":"Phản hồi AI không hợp lệ.","draft":"Có bản nháp chưa gửi. Kiểm tra hồ sơ Web.",
                "timeout":"Quá thời gian chờ phản hồi.","offline":"Mất kết nối.","network":"Lỗi kết nối.",
                "browser":"Không đồng bộ được hồ sơ Web.","expired":"Phiên đã hết hạn.","full":"Hội thoại đã đầy.",
                "unexpected_login":"Hồ sơ khách đã đăng nhập.","quota":"Hết hạn mức AI Web. Vui lòng thử lại sau."}

        def work(job):
            slot,indices,lane=job
            path=folder(profile,key,slot) if slot else root/f"{key}-guest-{lane+1}"
            try:
                window.admit()
                local=state_file(profile,key)
                if slot not in available_sources(local,accounts,attempted):
                    raise StaleWebSource()
                return run_lane(path,key,slot,[prompts[i] for i in indices],len(indices),release)
            except StaleWebSource:
                return [("stale","")]
            except (OSError,ValueError) as exc:
                if not isinstance(exc,OSError) and not isinstance(exc.__cause__,OSError):raise
                return [("browser","")]

        def incomplete(message):
            exc=ValueError(message)
            if any(output):exc.completed_prompts=list(output)
            return exc

        last_error=""
        while None in output:
            candidates=available_sources(state,accounts,attempted)
            if not candidates:
                if any(state.value(f"reason/{n}") in challenges and float(state.value(f"until/{n}",0))>time.time()
                       for n in accounts+[0]):
                    raise incomplete(PROVIDERS[key][0]+" yêu cầu xác minh trong Hồ sơ Web.")
                reason=last_error or state.value("reason/0")
                raise incomplete(errors.get(reason,"Phiên Web tạm nghỉ. Vui lòng thử lại sau."))
            pending=[i for i,text in enumerate(output) if text is None][:window.limit]
            if candidates==[0]:
                size=min(max(1,len(lanes)),(len(pending)+tabs-1)//tabs)
                wave=[0]*size
            else:
                wave=candidates[:min(len(lanes),len(pending))]
                size=len(wave)
            pending=pending[:size*tabs]
            jobs=[(slot,pending[lane::size],lane) for lane,slot in enumerate(wave)]
            with ThreadPoolExecutor(size) as pool:
                batches=list(pool.map(work,jobs))
            failures={}
            completed=0
            for (slot,indices,lane),results in zip(jobs,batches):
                if not results or len(results)>len(indices):raise incomplete("Phản hồi Web trống hoặc sai số lượng.")
                if len(results)<len(indices) and all(status=="ok" for status,_ in results):
                    raise incomplete("Thiếu phản hồi Web.")
                for index,(status,text) in zip(indices,results):
                    if status=="ok" and text.strip():
                        output[index]=text
                        completed+=1
                        continue
                    if status=="ok":status="invalid_response"
                    if status in challenges or slot not in failures:failures[slot]=status
                    if status=="browser":
                        path=folder(profile,key,slot) if slot else root/f"{key}-guest-{lane+1}"
                        state.setValue(f"profile_dir/{slot}",str(path))
            if wave[-1]:state.setValue("last",wave[-1])
            state.sync()
            for slot in set(wave):
                failure=failures.get(slot,"ok")
                if failure not in ("stale","image_login"):
                    if failure!="ok" or float(state.value(f"until/{slot}",0))<=time.time():
                        _health(state,slot,failure)
                if failure!="ok":attempted.add(slot)
            if any(f in challenges for f in failures.values()):
                raise incomplete(PROVIDERS[key][0]+" yêu cầu xác minh trong Hồ sơ Web.")
            for slot,status in failures.items():
                if status=="stale":continue
                if status=="image_login":
                    # A guest upload restriction is not a failure of text chat.
                    raise incomplete(PROVIDERS[key][0]+" · "+errors[status])
                last_error=status
                others=available_sources(state,accounts,attempted)
                # A quota scoped to one account (or the guest) does not disable fresh logins.
                window.failed(status,isolated=bool(others) or status=="quota")
                if status not in ("quota","expired","login","network","offline","unknown","timeout","browser","not_ready"):
                    raise incomplete(PROVIDERS[key][0]+" · "+errors.get(status,"Kiểm tra phiên và kết nối."))
            for _ in range(completed):window.success()
        return output


class WebChecks:
    def __init__(self, profile, emit):
        self.profile, self.emit = profile, emit
        self.serial = {}
        self.gate = threading.Semaphore(2)

    def command(self, command):
        _, key, number, action = command.split()
        slot = 0 if number == "guest" else int(number)
        path = folder(self.profile, key, slot)
        ticket = self.serial[key,slot] = object()
        def inspect():
            status = "unknown"
            try:
                if action in ("login","open","check"):web_pool.release(path)
                if action in ("login","open"):
                    with exclusive(path.with_suffix(".lock")):
                        launch(path, PROVIDERS[key][2], False).wait()
                        if not slot:_health(state_file(self.profile,key),slot,"ok")
                if not slot:
                    return
                if not (path/"Default").is_dir():
                    status = "guest"
                else:
                    with self.gate, exclusive(path.with_suffix(".lock")), browser(path,minimized=key==CHAT) as (host,control):
                        status,_ = tab_request(host,control,key,None,False)
                        if status=="ready" and action=="login":_health(state_file(self.profile,key),slot,"ok")
                        if status == "ready" and float(state_file(self.profile,key).value(f"until/{slot}",0)) > time.time():
                            status = "quota"
            except Exception:
                if not slot:
                    self.emit(dict(settingsError="Không mở được phiên khách."))
            if slot and ticket is self.serial[key,slot]:
                self.emit(dict(provider=key,slot=slot,sessionState=status,explicitLogin=action=="login"))
        threading.Thread(target=inspect,daemon=True).start()
