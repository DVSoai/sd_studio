from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import threading, sys, tempfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"qt_video"))
from profile_store import Profile
from web_sessions import CHAT, GEM, PROVIDERS, folder, reply, run_lane, tab_request, browser
events=[]
profiles=[]
class Handler(BaseHTTPRequestHandler):
 def log_message(self,*args):pass
 def do_GET(self):
  if self.path.startswith('/report'):
   events.append(self.path.split('?')[1]);body=b'ok'
  elif self.path=='/id':
   profiles.append(1);body=str(len(profiles)).encode()
  elif self.path=='/':
   body=b'''<html><body><button data-testid="accounts-profile-button">Account</button>
   <div contenteditable="true" id="prompt-textarea"></div>
   <button data-testid="send-button">send</button>
   <script>
   let r=new XMLHttpRequest();if(!localStorage.id){r.open('GET','/id',false);r.send();localStorage.id=r.responseText}
   if(localStorage.id==1||localStorage.id==4)document.querySelector('button').dataset.testid='login-button';
   document.querySelector('[data-testid=send-button]').onclick=()=>{
   const p=document.querySelector('div').innerText.trim(),id=Number(localStorage.id)-1;
   r.open('GET','/report?'+id+'-'+p,false);r.send();
   if((id==1 && p=='two')||(id==2&&p=='three'))document.body.innerHTML+='<div role="alert">You have reached the message limit</div>';
   else document.body.innerHTML+='<div data-message-author-role="assistant">'+p+'</div>';
   }</script></body></html>'''
  else:body=b''
  self.send_response(200);self.send_header('Content-Type','text/html');self.end_headers();self.wfile.write(body)
server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
threading.Thread(target=server.serve_forever,daemon=True).start()
base = "http://127.0.0.1:"+str(server.server_port)+"/"
try:
 with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
    profile = Profile(Path(d),d)
    profile.saved.update({"voiceover-web-tabs":"1","ai-chatgpt-web-profiles":'{"accounts":[1,2,3],"lanes":[1]}'})
    for slot in (1,2,3):
        (folder(profile,CHAT,slot)/"Default").mkdir(parents=True)
    prompts = ["one","two","three","four"]
    with patch.dict(PROVIDERS,{CHAT:("ChatGPT Web","",base)}):
        assert reply(profile,CHAT,prompts,Path(d)) == prompts
finally:
 server.shutdown()
 print(events)
assert events==['1-one','1-two','2-two','2-three','3-three','3-four']
