"""Isolated Qt WebEngine guest for Gemini. Input is plain text, never a URL or script."""
import json
import re
import sys
import time
from pathlib import Path
from PySide6.QtCore import QTimer, QUrl
from PySide6.QtWidgets import QApplication
from PySide6.QtWebEngineCore import QWebEngineProfile, QWebEnginePage
from PySide6.QtWebEngineWidgets import QWebEngineView

if not getattr(sys,"frozen",False):
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"editor"))

HOME="https://gemini.google.com/app"
EDITOR="""(()=>{const boxes=[...document.querySelectorAll('[contenteditable=true]')]
 .filter(n=>n.getClientRects().length&&getComputedStyle(n).visibility!=='hidden'&&!n.closest('model-response,[role=dialog]'));
 return boxes.find(n=>n.matches('.ql-editor'))||(boxes.length===1?boxes[0]:null)})()"""
STATE=r"""(()=>{
 if(location.origin!=='https://gemini.google.com')return {state:'wait'};
 const visible=n=>n.getClientRects().length&&getComputedStyle(n).visibility!=='hidden';
 const find=q=>[...document.querySelectorAll(q)].find(visible);
 const error=[...document.querySelectorAll('[role=alert],[role=dialog],.error-message,.response-error,.mat-mdc-snack-bar-label,.session-expired,.conversation-limit')]
   .filter(n=>visible(n)&&!n.closest('.user-query,model-response')&&!n.querySelector('.user-query,model-response')).map(n=>n.innerText).join(' ');
 if(!navigator.onLine||/network error|connection lost|mất kết nối|lỗi mạng/i.test(error))return {state:'network'};
 if(/verify you are human|security check|xác minh bạn là người/i.test(error))return {state:'verify'};
 const busy=!!find('button.stop-button,button[aria-label="Stop response"],button[aria-label="Dừng câu trả lời"]');
 const answers=[...document.querySelectorAll('model-response,.response-container')].filter(visible);
 const answer=answers.at(-1);
 const candidates=answer?[...answer.querySelectorAll('.markdown,message-content,.response-content')].filter(visible):[];
 const question=[...document.querySelectorAll('user-query,.user-query')].filter(visible).at(-1);
 const echo=question?.innerText?.match(/Tracking marker: ([a-f0-9]{12})/)?.[1]||'';
 const blocks=answer?[...answer.querySelectorAll('pre,code-block code')].filter(visible).slice(-12).map(n=>(n.querySelector('code')||n).innerText.trim()):[];
 function readBody(body){
   const ui='footer,button,[role=tooltip],.disclaimer,.response-footer,.login-tip,.sign-in-promo,[hidden],[aria-hidden=true],model-thoughts,.thoughts-container';
   if(!body.querySelector(ui+',ol'))return body.innerText.trim();
   const copy=body.cloneNode(true);
   copy.querySelectorAll(ui).forEach(n=>n.remove());
   copy.querySelectorAll('ol').forEach(list=>[...list.children].forEach((li,i)=>{
     if(!/^\s*\d+[.)]\s*/.test(li.textContent))li.prepend(String((list.start||1)+i)+'. ');
   }));
   copy.querySelectorAll('br,p,li,div').forEach(n=>n.append(document.createTextNode(String.fromCharCode(10))));
   return copy.textContent.trim();
 }
 let reply=candidates.length?readBody(candidates.at(-1)):'';
 const first=candidates.length?readBody(candidates[0]):'';
 if(!reply){
   const copy=find('article section button[aria-label="Copy response"],article section button[aria-label="Sao chép câu trả lời"]');
   const section=copy?.closest('section');
   if(section && !section.querySelector('[contenteditable=true]')){
     const body=section.firstElementChild;
     if(body && !body.contains(copy))reply=readBody(body);
   }
 }
 if(/quota (exceeded|exhausted)|rate limit|usage limit|daily limit|hết hạn mức/i.test(error))return {state:'quota'};
 if(busy)return {state:'wait'};
 if(reply && reply.toLowerCase()==='json')return {state:'wait'};
 if(reply)return {state:'answer',reply,first,blocks,echo};
 if(/maximum length.{0,40}(conversation|chat)|(conversation|chat|cuộc trò chuyện|hội thoại).{0,45}(full|too long|length limit|đã đầy|quá dài)/i.test(error))return {state:'full'};
 if(/reached.{0,50}limit|đã đạt.{0,40}giới hạn/i.test(error))return {state:'quota'};
 if(/session (has |is )?expired|phiên.{0,25}hết hạn/i.test(error))return {state:'expired'};
 return {state:__EDITOR__?'ready':'wait'};
})()""".replace("__EDITOR__",EDITOR)
INSERT="""(()=>{if(location.origin!=='https://gemini.google.com')return false;
const n=__EDITOR__;if(!n||n.innerText.trim())return false;
n.focus();return document.activeElement===n&&document.execCommand('insertText',false,%s)})()""".replace("__EDITOR__",EDITOR)
SEND="""(()=>{if(location.origin!=='https://gemini.google.com')return false;
const b=document.querySelector('button.send-button,button[aria-label="Send message"],button[aria-label="Send"],button[aria-label="Gửi"]');
if(!b||b.disabled||!b.getClientRects().length)return false;b.click();return true})()"""

class Page(QWebEnginePage):
    def javaScriptConsoleMessage(self,*args):
        pass

class Task:
    def __init__(self,index,prompt):
        self.index=index
        self.prompt=prompt
        marker=re.search(r"(?m)^Tracking marker: ([a-f0-9]{12})$",prompt)
        self.marker=marker[1] if marker else ""
        self.start(False)

    def start(self,retry):
        self.retry=retry
        self.view=QWebEngineView()
        self.view.setPage(Page(profile,self.view))
        self.view.resize(1280,900)
        self.view.load(QUrl(HOME))
        self.view.page().setVisible(True)
        self.phase="input"
        self.deadline=time.monotonic()+45
        self.last=""
        self.poll()

    def poll(self):
        if time.monotonic()>self.deadline:
            self.finish("timeout")
            return
        self.view.page().runJavaScript("JSON.stringify("+STATE+")",self.received)

    def received(self,result):
        info=json.loads(result) if result else {}
        state=info.get("state")
        if state in ("full","expired"):
            if self.retry:
                self.finish(state)
            else:
                self.view.deleteLater()
                self.start(True)
            return
        if state in ("verify","network","quota"):
            self.finish(state)
            return
        if state=="ready" and self.phase=="input":
            self.view.page().runJavaScript(INSERT%json.dumps(self.prompt),self.inserted)
            return
        if state=="ready" and self.phase=="send":
            self.view.page().runJavaScript(SEND,self.sent)
            return
        if state=="answer" and self.phase=="reply":
            answer=info["reply"]
            if self.marker:
                from review_package import select_reply
                answer=select_reply(info,self.marker,"1. KỊCH BẢN VOICE" in self.prompt)
                if not answer:
                    QTimer.singleShot(300,self.poll)
                    return
            if answer!=self.last:
                self.last=answer
                self.since=time.monotonic()
            elif time.monotonic()-self.since>=(1.2 if self.marker else 2):
                from review_guard import clean_web_reply
                answer=clean_web_reply(self.last)
                self.finish("ok" if answer else "invalid_response",answer)
                return
        QTimer.singleShot(300,self.poll)

    def inserted(self,ok):
        if ok:self.phase="send"
        QTimer.singleShot(300,self.poll)

    def sent(self,ok):
        if ok:
            self.phase="reply"
            self.deadline=time.monotonic()+100
        QTimer.singleShot(300,self.poll)

    def finish(self,status,text=""):
        self.view.deleteLater()
        results[self.index]=dict(status=status,text=text)
        if all(results):
            print(json.dumps(results,ensure_ascii=True),flush=True)
            QTimer.singleShot(0,app.quit)

if __name__=="__main__":
    prompts=json.loads(sys.stdin.buffer.readline())
    if not isinstance(prompts,list) or not 1<=len(prompts)<=4 or not all(isinstance(p,str) and p.strip() for p in prompts):
        sys.exit(2)
    app=QApplication([sys.argv[0]])
    app.setQuitOnLastWindowClosed(False)
    folder=Path(sys.argv[1]).resolve()
    profile=QWebEngineProfile("SDGeminiGuest",app)
    profile.setPersistentStoragePath(str(folder/"data"))
    profile.setCachePath(str(folder/"cache"))
    results=[None]*len(prompts)
    tasks=[Task(i,prompt) for i,prompt in enumerate(prompts)]
    app.exec()
