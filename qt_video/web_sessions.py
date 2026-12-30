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


def launch(path, url, hidden):
    path.mkdir(parents=True, exist_ok=True)
    for name in (r"Google\Chrome\Application\chrome.exe", r"Microsoft\Edge\Application\msedge.exe"):
        for var in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
            if var not in os.environ:
                continue
            exe = Path(os.environ[var]) / name
            if exe.is_file():
                args = [str(exe), "--user-data-dir="+str(path), "--no-default-browser-check", "--no-first-run"]
                if hidden:
                    args += ["--headless=new", "--window-size=1280,900", "--remote-debugging-port=0",
                             "--remote-debugging-address=127.0.0.1"]
                return subprocess.Popen(args+[url], env=web_pool.browser_env(),stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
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
def browser(path):
    portfile = path / "DevToolsActivePort"
    _safe_unlink(portfile)
    proc = launch(path, "about:blank", True)
    control = None
    try:
        for _ in range(150):
            if proc.poll() is not None:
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
                control.call("Browser.close")
            except Exception:
                pass
            control.socket.close()
        try:
            proc.wait(5)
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
    stop = "button.stop-button,button[aria-label='Stop response']" if gem else "button[data-testid=stop-button]"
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
        composer = ".ql-editor[contenteditable=true],rich-textarea [role=textbox][contenteditable=true]" if gem else "#prompt-textarea,textarea[data-testid=prompt-textarea]"
        send = "button.send-button,button[aria-label='Send message']" if gem else "button[data-testid=send-button]"
        answers = "model-response .markdown,model-response .response-content,.response-container message-content" if gem else "[data-message-author-role=assistant]"
        def visible(selector):
            return f"[...document.querySelectorAll({json.dumps(selector)})].filter(n=>n.getClientRects().length)"
        focus = f"(()=>{{if(!({guard}))return false;const n={visible(composer)}[0];if(!n)return false;n.focus();return document.activeElement===n}})()"
        deadline = time.monotonic() + (35 if prompt else 16)
        while time.monotonic() < deadline:
            time.sleep(.3)
            if evaluate("/Just a moment|Attention Required|Verify you are human/i.test(document.title)"):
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
            if evaluate(f"(()=>{{if(!({guard}))return false;const b={visible(send)}[0];if(!b||b.disabled)return false;b.click();return true}})()"):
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
                const u=[...document.querySelectorAll('[data-message-author-role=user]')].filter(n=>n.getClientRects().length).at(-1);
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
            return stack.enter_context(browser(work))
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
    elif status in ("quota","expired","login"):seconds=300 if slot else 30
    elif errors>=2:seconds=60 if slot else 15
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
        candidates = sorted(n for n in slots if lanes and isinstance(n,int) and 1 <= n <= 99
                            and (folder(profile,key,n)/"Default").is_dir())
        cursor = int(state.value("last", 0))
        candidates.sort(key=lambda n: (n <= cursor, n))
        blocked=candidates+[0]
        candidates = [n for n in blocked if float(state.value(f"until/{n}",0)) <= time.time()]
        if candidates==[0] and any(state.value(f"reason/{n}") in ("challenge","verification","verify") for n in blocked if n):
            raise ValueError(PROVIDERS[key][0]+" yêu cầu xác minh trong Hồ sơ Web.")
        output = [None]*len(prompts)
        def work(job):
            slot,indices,lane=job
            path=folder(profile,key,slot) if slot else root/f"{key}-guest-{lane+1}"
            capacity=min(tabs,8//size+int(lane<8%size))
            return run_lane(path,key,slot,[prompts[i] for i in indices],capacity,release)
        while None in output:
            if not candidates:
                if any(state.value(f"reason/{n}") in ("challenge","verification","verify") for n in blocked):
                    raise ValueError(PROVIDERS[key][0]+" yêu cầu xác minh trong Hồ sơ Web.")
                if state.value("reason/0")=="quota":
                    raise ValueError("Hết hạn mức AI Web. Vui lòng thử lại sau.")
                raise ValueError("Phiên Web tạm nghỉ. Vui lòng thử lại sau.")
            pending = [i for i, value in enumerate(output) if value is None]
            size = min(len(pending),len(lanes),sum(bool(n) for n in candidates)) or 1
            wave, candidates = candidates[:size], candidates[size:]
            if wave==[0]:
                size=min(count,(min(len(pending),8)+tabs-1)//tabs)
                wave=[0]*size
            jobs = [(n,pending[i::size],i) for i,n in enumerate(wave)]
            if wave[-1]:
                state.setValue("last",wave[-1])
                state.sync()
            with ThreadPoolExecutor(size) as pool:
                batches=list(pool.map(work,jobs))
                if wave[0]==0:
                    statuses={s for batch in batches for s,_ in batch}
                    reason=next((v for v in ("challenge","verify","verification","quota","expired","login") if v in statuses),None)
                    _health(state,0,reason or next((v for v in statuses if v!="ok"),"ok"))
                for (slot, indices,_), results in zip(jobs,batches):
                    if not results:
                        raise ValueError("Phản hồi Web trống.")
                    failure=next((status for status,_ in results if status in ("challenge","verification","verify")),None)
                    failure=failure or next((status for status,_ in results if status!="ok"),"ok")
                    if slot:_health(state,slot,failure)
                    for index,(status,text) in zip(indices,results):
                        if status == "ok" and text.strip():
                            output[index] = text
                        elif status=="quota" or slot and status in ("expired","login","network","offline","unknown","timeout"):
                            continue
                        elif status in ("challenge","verification","verify"):
                            raise ValueError(PROVIDERS[key][0]+" yêu cầu xác minh trong Hồ sơ Web.")
                        else:
                            reason = {"image_login":"Cần đăng nhập để đính kèm ảnh.","attachment":"Phiên Web không nhận được ảnh đính kèm.","invalid_response":"Phản hồi AI không hợp lệ.","draft":"Có bản nháp chưa gửi. Kiểm tra hồ sơ Web.",
                                      "timeout":"Quá thời gian chờ phản hồi.",
                                      "offline":"Mất kết nối.", "network":"Lỗi kết nối.",
                                      "expired":"Phiên đã hết hạn.", "full":"Hội thoại đã đầy.",
                                      "unexpected_login":"Hồ sơ khách đã đăng nhập."}
                            raise ValueError(PROVIDERS[key][0]+" · "+reason.get(status,"Kiểm tra phiên và kết nối."))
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
                    with self.gate, exclusive(path.with_suffix(".lock")), browser(path) as (host,control):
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
