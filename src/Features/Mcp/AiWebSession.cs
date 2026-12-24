using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Net;
using System.Net.WebSockets;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using System.Web.Script.Serialization;

internal static class AiWebSession {
    internal const string Gemini="gemini-web", ChatGpt="chatgpt-web";
    static readonly string Root=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
        "Rinachi Studio-clone","AI-Web");

    internal static string Profile(string id,string root=null) {
        if(id!=Gemini&&id!=ChatGpt)throw new ArgumentException("Nguồn Web chưa được hỗ trợ.");
        return Path.Combine(root??Root,id);
    }

    internal static string FindBrowser() {
        foreach(var root in new[]{Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles),
            Environment.GetFolderPath(Environment.SpecialFolder.ProgramFilesX86),
            Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData)}) {
            if(string.IsNullOrWhiteSpace(root))continue;
            var chrome=Path.Combine(root,@"Google\Chrome\Application\chrome.exe");
            if(File.Exists(chrome))return chrome;
        }
        foreach(var root in new[]{Environment.GetFolderPath(Environment.SpecialFolder.ProgramFilesX86),
            Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles)}) {
            if(string.IsNullOrWhiteSpace(root))continue;
            var edge=Path.Combine(root,@"Microsoft\Edge\Application\msedge.exe");
            if(File.Exists(edge))return edge;
        }
        return null;
    }

    internal static void Open(AssistantSource source,int slot=1) {
        if(source==null||!source.Web)throw new ArgumentException("Chọn nguồn Web.");
        string folder=ProfileSlot(source.Id,slot);
        Directory.CreateDirectory(folder);
        using(var browser=Start(BrowserPath(),folder,source.Endpoint,false)){}
    }

    static string GuestFolder(string provider) {return Profile(provider)+"-guest-1";}

    internal static void OpenGuest() {
        var folder=GuestFolder(ChatGpt);
        Directory.CreateDirectory(folder);
        using(var marker=new FileStream(Path.Combine(folder,"rinachi-request.lock"),FileMode.OpenOrCreate,FileAccess.ReadWrite,FileShare.None))
        using(var process=Start(BrowserPath(),folder,AssistantSource.Find(ChatGpt).Endpoint,false)){}
    }

    static string ProfileSlot(string id,int slot) {
        if(slot<1||slot>99)throw new ArgumentOutOfRangeException("slot");
        string first=Profile(id);
        return slot==1?first:first+"-"+slot.ToString(System.Globalization.CultureInfo.InvariantCulture);
    }

    static int WebLimit(string key) {
        int value;
        return int.TryParse(StudioClone.ReadPreference(key),out value)?Math.Max(1,Math.Min(4,value)):4;
    }

    internal sealed class WebConfig {
        public int[] paused {get;set;}
        public int[] accounts {get;set;}
        public int[] lanes {get;set;}
        public Dictionary<string,string> names {get;set;}
    }
    static int geminiCursor=-1,chatCursor=-1;
    static readonly System.Collections.Concurrent.ConcurrentDictionary<string,DateTime> cooldown=new System.Collections.Concurrent.ConcurrentDictionary<string,DateTime>();
    static readonly SemaphoreSlim checks=new SemaphoreSlim(2);
    static readonly SemaphoreSlim geminiRun=new SemaphoreSlim(1),chatRun=new SemaphoreSlim(1);

    static bool Limited(string folder) {
        DateTime until;
        return cooldown.TryGetValue(folder,out until)&&until>DateTime.UtcNow;
    }

    internal static string Inspect(AssistantSource source,int slot,bool login) {
        var folder=ProfileSlot(source.Id,slot);
        if(login){
            Directory.CreateDirectory(folder);
            using(var process=Start(BrowserPath(),folder,source.Endpoint,false)){
                while(!process.WaitForExit(1000)){
                    process.Refresh();
                    if(process.MainWindowHandle==IntPtr.Zero&&process.StartTime<DateTime.Now.AddSeconds(-10))break;
                }
            }
        }
        if(!Directory.Exists(Path.Combine(folder,"Default")))return "guest";
        checks.Wait();
        try {
            string status="unknown";
            using(var timer=new CancellationTokenSource(TimeSpan.FromSeconds(35))){
                RunBrowser(BrowserPath(),folder,timer.Token,(tab,port,ct)=>{
                    tab.Call("Page.navigate",new{url=source.Endpoint});
                    status=ReadSession(tab,new Uri(source.Endpoint),source.Id,ct);
                });
            }
            return status=="ready"&&Limited(folder)?"quota":status;
        } finally {checks.Release();}
    }

    // Inspect only visible controls in the provider's page, never cookies or tokens.
    static string ReadSession(DevToolsTab tab,Uri page,string provider,CancellationToken ct){
        string origin=new JavaScriptSerializer().Serialize(page.GetLeftPart(UriPartial.Authority));
        string script=@"(()=>{
          if(location.origin!=="+origin+@"||document.readyState==='loading')return null;
          const visible=q=>Array.from(document.querySelectorAll(q)).some(n=>n.getClientRects().length);
          const gem="+(provider==Gemini?"true":"false")+@";
          if(visible(gem?'a[aria-label*=""Google Account""],a[aria-label*=""Tài khoản Google""],a[href*=""accounts.google.com/SignOutOptions""]':'[data-testid=""login-button""],[data-testid=""signup-button""]'))return gem?'ready':'guest';
          if(visible(gem?'a[href*=""accounts.google.com/ServiceLogin""],a[href*=""accounts.google.com/InteractiveLogin""],.sign-in-button':'[data-testid=""accounts-profile-button""],[data-testid=""profile-button""]'))return gem?'guest':'ready';
          if(gem&&[...document.querySelectorAll('button,a')].some(n=>n.getClientRects().length&&/^(Sign in|Đăng nhập)$/i.test(n.innerText.trim())))return 'guest';
          return null;
        })()";
        return Wait(ct,TimeSpan.FromSeconds(14),()=>tab.Eval(script) as string)??"unknown";
    }

    sealed class QuotaException:IOException {
        internal QuotaException():base("Phiên AI Web đã hết hạn mức."){}
    }
    sealed class ConversationException:IOException {
        internal readonly bool Full;
        internal ConversationException(bool full):base(full?"Hội thoại đã đầy. Không thể tiếp tục trong cuộc trò chuyện này.":"Phiên Web đã hết hạn. Kiểm tra đăng nhập trong Hồ sơ Web."){Full=full;}
    }

    // Only provider notices can cause a retry. A quoted message in the prompt
    // or answer is not a browser event.
    sealed class VerificationException : IOException {
        internal VerificationException():base("Dịch vụ yêu cầu xác minh trình duyệt. Mở hồ sơ Web để kiểm tra."){}
    }

    static void CheckSession(DevToolsTab tab,string guard,string stop) {
        string script=@"(()=>{
          if(!("+guard+@"))return '';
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
          if([...document.querySelectorAll("+new JavaScriptSerializer().Serialize(stop)+@")].some(visible))return '';
          if(full)return 'full';
          if(has(/(?:guest |web |your )?session (?:has |is )?expired|phiên (?:khách |làm việc |đăng nhập )?(?:đã )?hết hạn/i))return 'expired';
          return '';
        })()";
        switch(tab.Eval(script) as string){
            case "challenge":throw new VerificationException();
            case "offline":throw new IOException("Phiên Web bị mất kết nối.");
            case "quota":throw new QuotaException();
            case "full":throw new ConversationException(true);
            case "expired":throw new ConversationException(false);
        }
    }

    internal static string[] PlanProfiles(string id,WebConfig cfg,int limit,int cursor) {
        int[] paused=cfg.paused??new int[0];
        var slots=(cfg.names==null?Enumerable.Empty<int>():cfg.names.Keys.Select(k=>{int n;return int.TryParse(k,out n)?n:0;}))
            .Concat(cfg.accounts??new int[0]).Where(n=>n>=1&&n<=99&&!paused.Contains(n)).Distinct().OrderBy(n=>n).ToArray();
        if(slots.Length==0||!(cfg.lanes??new int[0]).Any(n=>n>=1&&n<=limit))return new string[0];
        int pos=(cursor&int.MaxValue)%slots.Length;
        return slots.Skip(pos).Concat(slots.Take(pos)).Select(n=>ProfileSlot(id,n)).ToArray();
    }

    internal static string[] ReplyConfigured(AssistantSource source,string[] prompts,CancellationToken token) {
        int limit=WebLimit("voiceover-web-browsers");
        string json=StudioClone.ReadPreference("ai-"+source.Id+"-profiles");
        var cfg=string.IsNullOrEmpty(json)?new WebConfig{accounts=Enumerable.Range(1,limit).ToArray(),lanes=Enumerable.Range(1,limit).ToArray()}:
            new JavaScriptSerializer().Deserialize<WebConfig>(json);
        var gate=source.Id==Gemini?geminiRun:chatRun;
        gate.Wait(token);
        try{
            int cursor=source.Id==Gemini?Interlocked.Increment(ref geminiCursor):Interlocked.Increment(ref chatCursor);
            var folders=PlanProfiles(source.Id,cfg,limit,cursor).Where(f=>Directory.Exists(Path.Combine(f,"Default"))).ToArray();
            int parallel=cfg.lanes.Distinct().Count(n=>n>=1&&n<=limit);
            return Rotate(BrowserPath(),folders,GuestFolder(source.Id),new Uri(source.Endpoint),source.Id,
                prompts,Math.Max(1,parallel),WebLimit("voiceover-web-tabs"),token);
        } finally {gate.Release();}
    }

    internal static string[] Rotate(string browser,string[] folders,string guest,Uri page,string provider,string[] prompts,int parallel,int tabs,CancellationToken token){
        var output=new string[prompts.Length];
        var candidates=new Queue<string>(folders.Distinct().Where(f=>!Limited(f)));
        while(output.Any(x=>x==null)){
            token.ThrowIfCancellationRequested();
            bool fallback=candidates.Count==0;
            if(fallback){
                if(Limited(guest))throw new QuotaException();
                candidates.Enqueue(guest);
            }
            var pending=Enumerable.Range(0,output.Length).Where(i=>output[i]==null).ToArray();
            int count=Math.Min(pending.Length,Math.Min(parallel,candidates.Count));
            var wave=Enumerable.Range(0,count).Select(i=>candidates.Dequeue()).ToArray();
            var tasks=wave.Select((folder,lane)=>Task.Run(()=>{
                var indices=pending.Where((v,j)=>j%count==lane).ToArray();
                try{
                    if(fallback&&provider==Gemini&&page.AbsoluteUri=="https://gemini.google.com/app"){
                        TranslateGeminiGuest(folder+"-qt",indices,output,prompts,tabs,token);
                        return true;
                    }
                    RunBrowser(browser,folder,token,(main,port,ct)=>{
                        if(!fallback){
                            main.Call("Page.navigate",new{url=page.AbsoluteUri});
                            string state=ReadSession(main,page,provider,ct);
                            if(state=="guest")return;
                            if(state!="ready")throw new IOException("Chưa xác minh được phiên "+provider+". Kiểm tra hồ sơ Web.");
                        }
                        RunBatch(main,port,ct,indices,output,page,provider,prompts,tabs,fallback);
                    });
                    return indices.All(i=>output[i]!=null);
                }catch(VerificationException){
                    if(fallback && provider==ChatGpt)
                        throw new IOException("ChatGPT Web yêu cầu xác minh. Vào Thiết lập chung → Cấu hình AI → Hồ sơ Web → ChatGPT Web → Mở phiên khách. Sau khi xác minh, đóng cửa sổ và thử lại.");
                    throw;
                }catch(QuotaException){
                    cooldown[folder]=DateTime.UtcNow.AddMinutes(15);
                    if(fallback)throw;
                    return false;
                }
            },token)).ToArray();
            var ready=Task.WhenAll(tasks).GetAwaiter().GetResult();
            for(int j=0;j<count;j++)if(ready[j])candidates.Enqueue(wave[j]);
        }
        return output;
    }

    internal static string[] ReplyMany(string browser,string[] folders,Uri page,string provider,string[] prompts,int tabs,CancellationToken token) {
        if(prompts.Length==0)return new string[0];
        var output=new string[prompts.Length];
        var active=folders.Take(prompts.Length).ToArray();
        if(active.Length==0||tabs<1)throw new ArgumentException("Thiếu hồ sơ hoặc tab dịch Web.");
        var tasks=active.Select((folder,slot)=>Task.Run(()=>{
            int[] indices=Enumerable.Range(0,prompts.Length).Where(i=>i%active.Length==slot).ToArray();
            RunBrowser(browser,folder,token,(main,port,cancel)=>{
                RunBatch(main,port,cancel,indices,output,page,provider,prompts,tabs);
            });
        },token)).ToArray();
        Task.WhenAll(tasks).GetAwaiter().GetResult();
        return output;
    }

    sealed class GeminiResult {
        public string status {get;set;}
        public string text {get;set;}
    }

    static void TranslateGeminiGuest(string folder,int[] indices,string[] output,string[] prompts,int tabs,CancellationToken token){
        string app=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"SDGeminiQt","SDGeminiQt.exe");
        if(!File.Exists(app))throw new IOException("Thiếu thành phần Gemini Qt trong thư mục SD Studio.");
        var json=new JavaScriptSerializer();
        Directory.CreateDirectory(folder);
        using(var marker=new FileStream(Path.Combine(folder,"request.lock"),FileMode.OpenOrCreate,FileAccess.ReadWrite,FileShare.None)){
            for(int offset=0;offset<indices.Length;offset+=tabs){
                var batch=indices.Skip(offset).Take(tabs).ToArray();
                var input=json.Serialize(batch.Select(i=>prompts[i]).ToArray());
                string result;
                using(var deadline=CancellationTokenSource.CreateLinkedTokenSource(token)){
                    deadline.CancelAfter(TimeSpan.FromSeconds(330));
                    try{result=SpeechProcess.Execute(app,new[]{folder},deadline.Token,input:input+"\n");}
                    catch(OperationCanceledException){
                        token.ThrowIfCancellationRequested();
                        throw new IOException("Gemini Qt chờ quá lâu.");
                    }
                }
                var rows=json.Deserialize<GeminiResult[]>(result);
                if(rows==null||rows.Length!=batch.Length)throw new IOException("Gemini Qt thiếu kết quả.");
                for(int i=0;i<batch.Length;i++){
                    var row=rows[i];
                    if(row!=null&&row.status=="ok"&&!string.IsNullOrWhiteSpace(row.text))output[batch[i]]=row.text;
                }
                foreach(var row in rows){
                    switch(row==null?null:row.status){
                        case "ok":if(!string.IsNullOrWhiteSpace(row.text))continue;break;
                        case "quota":throw new QuotaException();
                        case "verify":throw new IOException("Gemini Web cần xác minh trình duyệt.");
                        case "network":throw new IOException("Gemini Web mất kết nối.");
                        case "full":case "expired":throw new ConversationException(row.status=="full");
                    }
                    throw new IOException("Gemini Web chưa trả lời hoàn chỉnh.");
                }
            }
        }
    }

    static string SendInNewTab(int port,Uri page,string provider,string prompt,CancellationToken cancel){
        string targetId;
        var address=OpenTarget(port,out targetId);
        try{
            using(var socket=new ClientWebSocket()){
                socket.Options.Proxy=null;
                socket.ConnectAsync(address,cancel).GetAwaiter().GetResult();
                var tab=new DevToolsTab(socket,cancel);
                tab.Call("Page.navigate",new{url=page.AbsoluteUri});
                return SendPrompt(tab,page,provider,prompt,cancel);
            }
        }finally{
            try{CloseTarget(port,targetId);}catch(WebException){}
        }
    }

    static string SendWithRecovery(DevToolsTab main,int port,Uri page,string provider,string prompt,CancellationToken cancel,bool guest){
        cancel.ThrowIfCancellationRequested();
        try{
            if(main==null)return SendInNewTab(port,page,provider,prompt,cancel);
            main.Call("Page.navigate",new{url=page.AbsoluteUri});
            return SendPrompt(main,page,provider,prompt,cancel);
        }catch(ConversationException e){
            // Never silently downgrade an expired signed-in profile to guest.
            if(!guest&&!e.Full)throw;
            cancel.ThrowIfCancellationRequested();
            // One new conversation on the same browser profile. No recursive retry.
            return SendInNewTab(port,page,provider,prompt,cancel);
        }
    }

    static void RunBatch(DevToolsTab main,int port,CancellationToken cancel,int[] indices,string[] output,Uri page,string provider,string[] prompts,int tabs,bool guest=false){
        if(indices.Length==1){
            int index=indices[0];
            output[index]=SendWithRecovery(main,port,page,provider,prompts[index],cancel,guest);
            return;
        }
        for(int offset=0;offset<indices.Length;offset+=tabs) {
            var wave=indices.Skip(offset).Take(tabs).Select(index=>Task.Run(()=>{
                output[index]=SendWithRecovery(null,port,page,provider,prompts[index],cancel,guest);
            },cancel)).ToArray();
            try {Task.WhenAll(wave).GetAwaiter().GetResult();}
            catch(QuotaException){
                cancel.ThrowIfCancellationRequested();
                var other=wave.Where(t=>t.IsFaulted).SelectMany(t=>t.Exception.Flatten().InnerExceptions).FirstOrDefault(e=>!(e is QuotaException));
                if(other!=null)throw other;
                throw;
            }
        }
    }

    static string BrowserPath() {
        var browser=FindBrowser();
        if(browser==null)throw new IOException("Cần Chrome hoặc Microsoft Edge để mở phiên AI Web.");
        return browser;
    }

    static Process Start(string browser,string folder,string url,bool background) {
        var args=new List<string>{"--user-data-dir="+folder,"--no-first-run","--no-default-browser-check"};
        if(background)args.AddRange(new[]{"--headless=new","--window-size=1280,900","--remote-debugging-port=0","--remote-debugging-address=127.0.0.1"});
        else args.Add("--new-window");
        args.Add(url);
        return Process.Start(new ProcessStartInfo(browser,string.Join(" ",args.Select(SpeechProcess.Quote))){
            UseShellExecute=false,CreateNoWindow=background});
    }

    internal static string Reply(AssistantSource source,string prompt,CancellationToken token) {
        if(source==null||!source.Web)throw new ArgumentException("Chọn nguồn Web.");
        return ReplyConfigured(source,new[]{prompt},token)[0];
    }

    internal static string Reply(string browser,string folder,Uri page,string provider,string prompt,CancellationToken token) {
        return ReplyMany(browser,new[]{folder},page,provider,new[]{prompt},1,token)[0];
    }

    static void RunBrowser(string browser,string folder,CancellationToken token,Action<DevToolsTab,int,CancellationToken> run) {
        Directory.CreateDirectory(folder);
        using(var marker=new FileStream(Path.Combine(folder,"rinachi-request.lock"),FileMode.OpenOrCreate,FileAccess.ReadWrite,FileShare.None))
        using(var timeout=CancellationTokenSource.CreateLinkedTokenSource(token)) {
            timeout.CancelAfter(TimeSpan.FromSeconds(480));
            var cancel=timeout.Token;
            string portPath=Path.Combine(folder,"DevToolsActivePort");
            // A stale port file alone never authorizes a connection to another process.
            if(File.Exists(portPath))File.Delete(portPath);
            using(var process=Start(browser,folder,"about:blank",true))
            using(var socket=new ClientWebSocket()) {
                socket.Options.Proxy=null;
                try {
                    int debugPort=0;
                    var address=Wait(cancel,TimeSpan.FromSeconds(12),()=>{
                        if(process.HasExited)throw new IOException("Phiên Web đang mở. Đóng cửa sổ nguồn rồi chạy lại.");
                        int port;
                        if(!File.Exists(portPath)||!int.TryParse(File.ReadLines(portPath).FirstOrDefault(),out port))return null;
                        debugPort=port;
                        return DebugTarget(port);
                    });
                    if(address==null)throw new IOException("Không mở được phiên Web riêng.");
                    socket.ConnectAsync(address,cancel).GetAwaiter().GetResult();
                    run(new DevToolsTab(socket,cancel),debugPort,cancel);
                } catch(OperationCanceledException) {
                    token.ThrowIfCancellationRequested();
                    throw new IOException("Phiên AI Web chờ phản hồi quá lâu.");
                } catch(WebSocketException error) {throw new IOException("Mất kết nối với phiên AI Web.",error);}
                finally {
                    if(socket.State==WebSocketState.Open&&!process.HasExited) {
                        using(var finish=new CancellationTokenSource(TimeSpan.FromSeconds(2))) {
                            try{new DevToolsTab(socket,finish.Token).Call("Browser.close",new{});}catch(Exception){}
                        }
                    }
                    if(!process.WaitForExit(2000)){try{process.Kill();}catch(InvalidOperationException){}}
                }
            }
        }
    }

    static string DebugRequest(int port,string path,string method) {
        var request=(HttpWebRequest)WebRequest.Create("http://127.0.0.1:"+port+path);
        request.Proxy=null;request.AllowAutoRedirect=false;request.Timeout=request.ReadWriteTimeout=5000;
        request.Method=method;
        if(method=="PUT")request.ContentLength=0;
        using(var response=request.GetResponse())
        using(var input=new StreamReader(response.GetResponseStream()))return input.ReadToEnd();
    }

    static Uri OpenTarget(int port,out string id) {
        var target=new JavaScriptSerializer().Deserialize<Dictionary<string,object>>(DebugRequest(port,"/json/new?about:blank","PUT"));
        id=StringValue(target,"id");
        Uri address;
        if(id.Length==0||!Uri.TryCreate(StringValue(target,"webSocketDebuggerUrl"),UriKind.Absolute,out address)||
            !address.IsLoopback||address.Port!=port||address.Scheme!="ws")throw new IOException("Không mở được tab dịch Web.");
        return address;
    }

    static void CloseTarget(int port,string id) {
        if(id.Length>0)DebugRequest(port,"/json/close/"+Uri.EscapeDataString(id),"GET");
    }

    static Uri DebugTarget(int port) {
        var request=(HttpWebRequest)WebRequest.Create("http://127.0.0.1:"+port+"/json/list");
        request.Proxy=null;request.AllowAutoRedirect=false;request.Timeout=request.ReadWriteTimeout=1500;
        try {
            using(var response=request.GetResponse())
            using(var input=new StreamReader(response.GetResponseStream())) {
                var targets=Objects(new JavaScriptSerializer().DeserializeObject(input.ReadToEnd()));
                var target=targets.FirstOrDefault(item=>StringValue(item,"type")=="page"&&StringValue(item,"url")=="about:blank");
                Uri websocket;
                return target!=null&&Uri.TryCreate(StringValue(target,"webSocketDebuggerUrl"),UriKind.Absolute,out websocket)&&
                    websocket.IsLoopback&&websocket.Port==port&&websocket.Scheme=="ws"?websocket:null;
            }
        } catch(WebException){return null;}
    }

    static string SendPrompt(DevToolsTab tab,Uri page,string provider,string prompt,CancellationToken cancel) {
        var json=new JavaScriptSerializer();
        bool gemini=provider==Gemini;
        string composer=gemini?".ql-editor[contenteditable=true],rich-textarea [role=textbox][contenteditable=true]":"#prompt-textarea,textarea[data-testid=prompt-textarea]";
        string send=gemini?"button.send-button,button[aria-label='Send message']":"button[data-testid='send-button']";
        string results=gemini?"model-response .markdown,model-response .response-content,.response-container message-content,.response-container .markdown":"[data-message-author-role='assistant']";
        string stop=gemini?"button.stop-button,button[aria-label='Stop response']":"button[data-testid='stop-button']";
        string origin=page.GetLeftPart(UriPartial.Authority);
        string guard="location.origin==="+json.Serialize(origin);
        string focus="(()=>{if(!("+guard+"))return false;const node=[...document.querySelectorAll("+json.Serialize(composer)+")].find(n=>n.getClientRects().length);"+
            "if(!node||!node.getClientRects().length)return false;node.focus();return document.activeElement===node;})()";
        if(Wait(cancel,TimeSpan.FromSeconds(40),()=>{CheckSession(tab,guard,stop);return Equals(tab.Eval(focus),true)?"ready":null;})==null)
        {
            if(Equals(tab.Eval("/Just a moment|Attention Required|Verify you are human/i.test(document.title)"),true))
                throw new VerificationException();
            throw new IOException("Phiên AI Web chưa sẵn sàng. Mở phiên riêng để đăng nhập hoặc xác minh.");
        }
        // Only accept a visible response created after this submission.
        string visibleAnswers="[...document.querySelectorAll("+json.Serialize(results)+")].filter(n=>n.getClientRects().length)";
        var baseline=tab.Eval(visibleAnswers+".length");
        if(!(baseline is int))throw new IOException("Không đọc được trạng thái hội thoại.");
        string read="(()=>{if(!("+guard+"))return null;const nodes="+visibleAnswers+";"+
            "const answer=nodes[nodes.length-1];if(!answer||nodes.length<="+(int)baseline+")return null;"+
            "const user=[...document.querySelectorAll('[data-message-author-role=user]')].filter(n=>n.getClientRects().length).pop();"+
            "if(user&&!(user.compareDocumentPosition(answer)&Node.DOCUMENT_POSITION_FOLLOWING))return null;"+
            "return (answer.querySelector('.markdown')||answer).innerText;})()";
        if(!Equals(tab.Eval(focus),true))throw new IOException("Phiên AI Web đã đổi trang.");
        string draft="(()=>{if(!("+guard+"))return null;const e=document.activeElement;"+
            "if(!e.matches("+json.Serialize(composer)+"))return null;return e.value??e.innerText??'';})()";
        var existing=tab.Eval(draft) as string;
        if(existing==null)throw new IOException("Không tìm thấy ô nhập lời thoại.");
        if(existing.Trim().Length!=0)throw new IOException("Ô chat đang có bản nháp. Vui lòng kiểm tra trước khi gửi.");
        tab.Call("Input.insertText",new{text=prompt});
        string click="(()=>{if(!("+guard+"))return false;const button=document.querySelector("+json.Serialize(send)+");"+
            "if(!button||button.disabled||!button.getClientRects().length)return false;button.click();return true;})()";
        if(Wait(cancel,TimeSpan.FromSeconds(10),()=>{CheckSession(tab,guard,stop);return Equals(tab.Eval(click),true)?"sent":null;})==null)
            throw new IOException("Chưa gửi được câu hỏi trên phiên AI Web.");
        string candidate=null;
        DateTime updated=DateTime.UtcNow;
        var answer=Wait(cancel,TimeSpan.FromSeconds(90),()=>{
            if(!Equals(tab.Eval(guard),true))throw new IOException("Phiên AI Web đã chuyển hướng.");
            string current=tab.Eval(read) as string;
            if(string.IsNullOrWhiteSpace(current)){
                CheckSession(tab,guard,stop);
                return null;
            }
            if(candidate!=current){candidate=current;updated=DateTime.UtcNow;return null;}
            if(Equals(tab.Eval("[...document.querySelectorAll("+json.Serialize(stop)+")].some(n=>n.getClientRects().length)"),true))return null;
            return DateTime.UtcNow-updated>TimeSpan.FromSeconds(2)?candidate:null;
        });
        if(answer==null)throw new IOException("Phiên AI Web chưa trả lời hoàn chỉnh.");
        return answer;
    }

    static T Wait<T>(CancellationToken cancel,TimeSpan wait,Func<T> read) where T:class {
        var clock=Stopwatch.StartNew();
        while(clock.Elapsed<wait) {
            cancel.ThrowIfCancellationRequested();
            T value=read();
            if(value!=null)return value;
            if(cancel.WaitHandle.WaitOne(250))cancel.ThrowIfCancellationRequested();
        }
        return null;
    }

    static string StringValue(Dictionary<string,object> data,string name) {return At(data,name) as string??"";}
    static object At(Dictionary<string,object> data,string name) {
        object value;return data!=null&&data.TryGetValue(name,out value)?value:null;
    }
    static IEnumerable<Dictionary<string,object>> Objects(object value) {
        return (value as System.Collections.IEnumerable??new object[0]).Cast<object>().OfType<Dictionary<string,object>>();
    }

    internal sealed class DevToolsTab {
        readonly ClientWebSocket socket;
        readonly CancellationToken cancel;
        readonly JavaScriptSerializer serializer=new JavaScriptSerializer{MaxJsonLength=2*1024*1024};
        int next;
        internal DevToolsTab(ClientWebSocket socket,CancellationToken cancel){this.socket=socket;this.cancel=cancel;}
        internal object Eval(string expression) {
            var evaluation=Call("Runtime.evaluate",new{expression,returnByValue=true});
            if(At(evaluation,"exceptionDetails")!=null)return null;
            return At(At(evaluation,"result") as Dictionary<string,object>,"value");
        }
        internal Dictionary<string,object> Call(string method,object parameters) {
            var bytes=Encoding.UTF8.GetBytes(serializer.Serialize(new{id=++next,method,@params=parameters}));
            socket.SendAsync(new ArraySegment<byte>(bytes),WebSocketMessageType.Text,true,cancel).GetAwaiter().GetResult();
            var buffer=new byte[8192];
            while(true) {
                using(var data=new MemoryStream()) {
                    WebSocketReceiveResult chunk;
                    do {
                        chunk=socket.ReceiveAsync(new ArraySegment<byte>(buffer),cancel).GetAwaiter().GetResult();
                        if(chunk.MessageType==WebSocketMessageType.Close)throw new IOException("Phiên AI Web đã đóng.");
                        data.Write(buffer,0,chunk.Count);
                        if(data.Length>serializer.MaxJsonLength)throw new IOException("Phản hồi Web vượt giới hạn.");
                    } while(!chunk.EndOfMessage);
                    var packet=serializer.Deserialize<Dictionary<string,object>>(Encoding.UTF8.GetString(data.ToArray()));
                    if(!Equals(At(packet,"id"),next))continue;
                    if(At(packet,"error")!=null)throw new IOException("Trình duyệt không thực hiện được bước "+method+".");
                    return At(packet,"result") as Dictionary<string,object>;
                }
            }
        }
    }
}
