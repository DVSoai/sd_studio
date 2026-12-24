from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import threading,subprocess,os
subprocess.run([os.environ['WINDIR']+r'\Microsoft.NET\Framework64\v4.0.30319\csc.exe','/nologo',r'/out:bin\WebRecovery.exe',r'tools\AIWeb\WebRecovery.cs'],check=True)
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
try:subprocess.run(['bin/WebRecovery.exe','http://127.0.0.1:'+str(server.server_port)+'/','test'],check=True,timeout=210)
finally:print(events)
assert events==[id+'-'+p for id in ('gemini-web','chatgpt-web') for p in 'done expired expired full full complete repeat repeat challenge offline quota'.split()]
