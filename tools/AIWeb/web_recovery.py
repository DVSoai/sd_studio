from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import threading, sys, tempfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"qt_video"))
from profile_store import Profile
from web_sessions import CHAT, GEM, PROVIDERS, folder, reply, run_lane, tab_request, browser
events=[]
class Handler(BaseHTTPRequestHandler):
 def log_message(self,*args):pass
 def do_GET(self):
  if self.path.startswith('/report?'):
   events.append(self.path.split('?')[1]);body=b'ok'
  elif self.path in ('/gemini-web','/chatgpt-web','/draft'):
   body=b'''<html><body>
   <div contenteditable="true" class="ql-editor" id="prompt-textarea"></div>
   <button class="send-button" data-testid="send-button">send</button>
   <div data-message-author-role="assistant">done</div>
   <script>
   if(location.pathname==='/draft')document.querySelector('div').innerText='existing draft';
   document.querySelector('button').onclick=()=>{
     const p=document.querySelector('div').innerText.trim();
     let r=new XMLHttpRequest();r.open('GET','/report?'+location.pathname.slice(1)+'-'+p,false);r.send();
     const first=!localStorage[p];localStorage[p]='yes';
     const alerts={expired:'Your session has expired',full:'You have reached the maximum length for this conversation',repeat:'Session expired',challenge:'Verify you are human. Session expired',offline:'Network error. Session expired',quota:'Quota exceeded. Session expired'};
     if(p==='complete'||(alerts[p]&&(first||!['expired','full'].includes(p))))document.body.innerHTML+='<div role="alert">'+(alerts[p]||'Session expired')+'</div>';
     if(p==='complete'||!alerts[p]||(!first&&['expired','full'].includes(p)))document.body.innerHTML+='<model-response><div class="markdown" data-message-author-role="assistant">'+p+'</div></model-response>';
   }</script></body></html>'''
  else:body=b''
  self.send_response(200);self.send_header('Content-Type','text/html');self.end_headers();self.wfile.write(body)
server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
threading.Thread(target=server.serve_forever,daemon=True).start()
base = "http://127.0.0.1:"+str(server.server_port)+"/"
try:
 with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
    profile = Profile(Path(d),d)
    for key in (GEM,CHAT):
        with patch.dict(PROVIDERS,{key:(key,"",base+key)}):
            with browser(folder(profile,key,0)) as (host,control):
                for word,status in [("done","ok"),("expired","ok"),("full","ok"),("complete","ok"),("repeat","expired"),("challenge","challenge"),("offline","offline"),("quota","quota")]:
                    def send():
                        return tab_request(host,control,key,word,True)
                    result = send()
                    if result[0] in ("expired","full"):
                        result = send()
                    assert result == (status,word if status=="ok" else ""), (key,word,result)
    with patch.dict(PROVIDERS,{CHAT:(CHAT,"",base+"draft")}):
        assert run_lane(folder(profile,CHAT,0),CHAT,0,["mine"],1,Path(d)) == [("draft","")]
finally:
 server.shutdown()
 print(events)
assert events==[id+'-'+p for id in ('gemini-web','chatgpt-web') for p in 'done expired expired full full complete repeat repeat challenge offline quota'.split()]
