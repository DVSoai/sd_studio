"""Keep SD browser processes warm, with one exclusive owner per profile."""
import json
import os
import subprocess
import threading
from contextlib import contextmanager, ExitStack

_enabled=False
_lock=threading.RLock()
_cache={}
_idle=590


def browser_env():
    return {k:v for k,v in os.environ.items() if k!=_ENV}


class Gemini:
    def __init__(self,exe,path):
        self.proc=subprocess.Popen([str(exe),str(path)+"-qt","--serve"],
                   env=browser_env(),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                   creationflags=subprocess.CREATE_NO_WINDOW)

    def send(self,batch):
        proc=self.proc
        timer=threading.Timer(330,proc.kill)
        timer.daemon=True
        timer.start()
        try:
            proc.stdin.write(json.dumps(batch).encode()+b"\n")
            proc.stdin.flush()
            raw=proc.stdout.readline()
            if not raw:raise ValueError("Trình duyệt Gemini đã đóng.")
            return json.loads(raw)
        finally:
            timer.cancel()

    def close(self):
        try:
            self.proc.stdin.close()
            self.proc.wait(4)
        except (OSError,subprocess.TimeoutExpired):
            self.proc.kill()
            self.proc.wait()
        finally:
            self.proc.stdout.close()


def enable():
    global _enabled
    _enabled=True


def release(path,expected=None):
    with _lock:
        item=_cache.get(path)
        if item is None or expected is not None and item is not expected:return
        del _cache[path]
        item[2].cancel()
    item[0].close()


def shutdown():
    global _enabled
    with _lock:
        _enabled=False
        keys=list(_cache)
    for path in keys:release(path)


@contextmanager
def lease(path,opener):
    with _lock:
        previous=_cache.pop(path,None)
    if previous:
        stack,service,timer=previous
        timer.cancel()
    else:
        stack=ExitStack()
        service=None
    try:
        if not previous:service=opener(stack,_enabled)
        yield service
        with _lock:
            if _enabled:
                idle=[stack,service]
                timer=threading.Timer(_idle,release,(path,idle))
                timer.daemon=True
                idle.append(timer)
                _cache[path]=idle
                timer.start()
                stack=None
    finally:
        if stack:stack.close()


# SD subprocesses share the desktop's browser pool via a local, authenticated
# Windows pipe. Only JSON text prompts cross it; never pickle or open client paths.
_ENV="SD_AI_WEB_PARENT"
_server=None


def start_desktop(root,release_dir):
    global _server
    enable()
    if os.name!="nt" or _server:return
    from multiprocessing.connection import Listener
    address=r"\\.\pipe\SDWeb-"+os.urandom(16).hex()
    secret=os.urandom(32)
    server=Listener(address,family="AF_PIPE",authkey=secret)
    _server=server
    os.environ[_ENV]=address+"|"+secret.hex()

    def handle(client):
        from profile_store import Profile
        from web_sessions import reply
        with client:
            try:
                key,prompts=json.loads(client.recv_bytes(8*1024*1024))
                if key not in ("gemini-web","chatgpt-web") or not isinstance(prompts,list) or not all(isinstance(p,str) for p in prompts):
                    raise ValueError("Yêu cầu AI Web không hợp lệ.")
                answer=reply(Profile(root),key,prompts,release_dir)
                data={"answers":answer}
            except ValueError as exc:
                data={"error":str(exc)}
                if hasattr(exc,"completed_prompts"):data["completed_prompts"]=exc.completed_prompts
            except Exception:
                data={"error":"Không kết nối được phiên Web."}
            try:client.send_bytes(json.dumps(data).encode())
            except OSError:pass

    def listen():
        from multiprocessing import AuthenticationError
        while _server is server:
            try:client=server.accept()
            except (AuthenticationError,EOFError):continue
            except OSError:return
            threading.Thread(target=handle,args=(client,),daemon=True).start()
    threading.Thread(target=listen,daemon=True).start()


def stop_desktop():
    global _server
    server,_server=_server,None
    os.environ.pop(_ENV,None)
    if server:server.close()
    shutdown()


def forward(key,prompts):
    if _server or not os.environ.get(_ENV) or os.name!="nt":return None
    from multiprocessing.connection import Client
    address,secret=os.environ[_ENV].split("|")
    if not address.startswith(r"\\.\pipe\SDWeb-"):raise ValueError("Phiên Web không hợp lệ.")
    with Client(address,family="AF_PIPE",authkey=bytes.fromhex(secret)) as client:
        client.send_bytes(json.dumps([key,prompts]).encode())
        result=json.loads(client.recv_bytes(32*1024*1024))
    if "error" in result:
        exc=ValueError(result["error"])
        if "completed_prompts" in result:exc.completed_prompts=result["completed_prompts"]
        raise exc
    return result["answers"]
