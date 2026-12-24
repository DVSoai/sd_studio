using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;

partial class StudioClone {
    readonly List<string> chatHistory=new List<string>();
    CancellationTokenSource chatJob;
    string chatConnection, pendingChatAction;
    bool libraryOpen;

    void ChatEvent(object data) {
        if(!IsDisposed)workspace.Publish(new{chat=data});
    }

    void StopChat() {
        var job=chatJob;
        chatJob=null;
        if(job!=null)job.Cancel();
        pendingChatAction=null;
    }

    void RefreshAssistant(bool open=false) {
        var source=AssistantSource.Current;
        string connection=source==null?"":source.Id+"\n"+source.BaseUrl+"\n"+source.Model;
        if(!AssistantSource.Enabled || connection!=chatConnection) {
            StopChat();
            chatHistory.Clear();
            if(chatConnection!=null)ChatEvent(new{busy=false,log="Đã đổi cấu hình trợ lý."});
            chatConnection=connection;
        }
        if(AssistantSource.Enabled)
            ChatEvent(new{open,model=source==null?"":source.Name+" · "+source.Model,automatic=AssistantSource.Automatic});
    }

    void RememberChat(string who,string text) {
        chatHistory.Add(who+": "+text.Substring(0,Math.Min(text.Length,1600)));
        if(chatHistory.Count>12)chatHistory.RemoveAt(0);
    }

    void ChatAnswer(string message,bool setup=false) {
        if(!setup)RememberChat("SD Studio AI",message);
        ChatEvent(new{busy=false,message,setup,log=setup?"Cần thiết lập AI":"Đã trả lời"});
    }

    void ChatAction(string action) {
        if(!AssistantSource.Enabled)return;
        string label=AssistantReply.Labels[action];
        if(AssistantReply.Pages.ContainsKey(action)){
            commands[label]();
            PublishView();
            ChatAnswer("Đã mở "+label+".");
            return;
        }
        if(action.StartsWith("settings-")||action=="settings"){
            ShowSettingsStudio(action=="settings"?0:int.Parse(action.Substring(9)));
            ChatAnswer("Đã yêu cầu mở "+label+".");
            return;
        }
        if(action=="video-status"||action=="video-cards"){
            workspace.Publish(new{videoCommand=action.Substring(6)});
            return;
        }
        if(action.StartsWith("video-")||action.StartsWith("source-")){
            commands["Tải video"]();
            workspace.Publish(new{videoCommand=action.StartsWith("source-")?label:action.Substring(6)});
            ChatAnswer("Đã yêu cầu mở "+label+".");
            return;
        }
        switch(action) {
            case "app-state":
                ChatEvent(new{busy=false,message="Đang mở "+selectedPage+". TTS "+(ttsQueue.Busy?"đang chạy":"đang rảnh")+
                    ", STT "+(sttQueue.Busy?"đang chạy":"đang rảnh")+".",log=label});return;
            case "project-info":
                string info="Chưa mở dự án Edit Video.";
                if(videoEditor!=null){
                    var project=VideoProject.Load(videoEditor.ProjectPath);
                    info=project.Name+"\n"+System.IO.Path.GetFileName(project.Source);
                    if(project.Trim)info+="\nĐoạn cắt "+project.Start+" – "+project.End+" giây.";
                }
                ChatEvent(new{busy=false,message=info,log=label});return;
            case "library-list":ListChatVideos();return;
            case "resources":ShowResourceStudio();ChatAnswer("Đã yêu cầu mở "+label+".");return;
            case "open-library":case "audio-library":case "image-library":case "subtitle-library":
                if(libraryOpen){ChatAnswer("Kho đang mở.");return;}
                libraryOpen=true;
                try {
                    bool visible=false;
                    int kind=action=="open-library"?0:action=="audio-library"?1:action=="image-library"?2:3;
                    ShowMediaStudio(commands["Tải video"],kind,()=>{
                        visible=true;
                        ChatAnswer(kind==0?"Đã mở Kho video để bạn xem các video đã tải.":"Đã mở "+label+".");
                    });
                    if(!visible)ChatAnswer("Chưa mở được "+label+". Bạn có thể thử mở từ thanh công cụ.");
                } finally {libraryOpen=false;}
                break;
            default:throw new ArgumentException("Thao tác không khả dụng.");
        }
    }

    // Keep local titles out of prompts sent to providers.
    async void ListChatVideos(){
        var job=chatJob=new CancellationTokenSource();
        try {
            ChatEvent(new{busy=true,log="Đang đọc Kho video…"});
            var items=await Task.Run(()=>ReadShelf(0,job.Token));
            if(chatJob!=job||job.IsCancellationRequested)return;
            string message=items.Count==0?"Kho video đang trống.":items.Count+" video · mới nhất\n"+
                string.Join("\n",items.OrderByDescending(x=>x.Stamp).Take(10).Select(x=>x.Title));
            ChatEvent(new{busy=false,message,log="Đã đọc Kho video"});
        } catch(Exception e) {
            if(chatJob==job)ChatEvent(new{busy=false,message=e.Message,log="Không đọc được Kho"});
        } finally {if(chatJob==job)chatJob=null;job.Dispose();}
    }

    static string FoldChat(string input){
        string normalized=Regex.Replace(input.Trim().ToLowerInvariant().Normalize(NormalizationForm.FormD),@"\p{Mn}","").Replace('đ','d');
        return Regex.Replace(normalized,@"\s+"," ");
    }

    internal static string ChatShortcut(string input) {
        string normalized=FoldChat(input);
        if(Regex.IsMatch(normalized,@"^(?:tro giup|help|cac lenh|ban lam duoc gi)[.!?]*$"))return "help";
        var command=Regex.Match(normalized,@"^(?:hay |giup toi )?(?:mo |xem |chuyen sang |chuyen den )(.+?)(?: giup toi| nhe| di)?[.!?]*$");
        if(command.Success){
            string name=command.Groups[1].Value;
            if(name=="tai nguyen")return "resources";
            if(name=="hang doi tai video")return "video-queue";
            if(name=="thiet lap")return "settings";
            if(name.StartsWith("nguon "))name=name.Substring(6);
            foreach(var pair in AssistantReply.Labels)
                if(name==FoldChat(pair.Value))return pair.Key;
        }
        if(Regex.IsMatch(normalized,@"^(?:xin chao(?: ban)?|hi|hey|chao(?: ban| sd studio)?|hello)[.!?]*$"))return "hello";
        const string downloaded=@"(?:danh sach )?(?:cac )?video da tai";
        return Regex.IsMatch(normalized,@"^(?:hay |giup toi )?(?:mo kho(?: video)?(?: va xem "+downloaded+@")?|xem (?:kho video|"+downloaded+@"))(?: giup toi| nhe| di)?[.!]*$")?"open-library":null;
    }

    async void ChatCommand(string command) {
        try {
            if(command=="close"){StopChat();chatHistory.Clear();return;}
            if(!AssistantSource.Enabled)return;
            if(command=="open"){RefreshAssistant(true);return;}
            if(command=="stop"||command=="cancel"){
                StopChat();
                ChatEvent(new{busy=false,log="Đã dừng",message="Đã hủy yêu cầu."});
                return;
            }
            if(command=="tools"){
                using(var inspector=StudioDialog("Công cụ MCP",940,570)){
                    inspector.Controls.Add(Unwrap(McpPage.Create(value=>LibraryPage.SaveFolder(Preference("mcp-url"),value))));
                    inspector.ShowDialog(this);
                }
                return;
            }
            if(chatJob!=null)return;
            if(command=="accept" && pendingChatAction!=null) {
                string action=pendingChatAction;
                pendingChatAction=null;
                ChatAction(action);
                return;
            }
            if(pendingChatAction!=null)return;
            if(command=="clear"){
                chatHistory.Clear();
                ChatEvent(new{clear=true,log="Đã xóa lịch sử trò chuyện"});
                return;
            }
            if(command=="auto"){
                LibraryPage.SaveFolder(Preference("assistant-auto"),AssistantSource.Automatic?"0":"1");
                workspace.Publish(new{assistantAutomatic=AssistantSource.Automatic});
                RefreshAssistant();
                return;
            }
            if(!command.StartsWith("ask "))return;
            string input=Encoding.UTF8.GetString(Convert.FromBase64String(command.Substring(4))).Trim();
            if(input.Length==0||input.Length>16000)throw new ArgumentException("Nhập từ 1 đến 16.000 ký tự.");
            var prompt=AssistantReply.BuildPrompt(chatHistory,input,true);
            string shortcut=ChatShortcut(input);
            if(shortcut=="hello"){ChatAnswer("Chào bạn! Bạn muốn mình giúp gì trong SD Studio?");return;}
            if(shortcut=="help"){
                ChatEvent(new{busy=false,message="Dùng “Mở” hoặc “Xem” trước tên mục:\n"+
                    string.Join(", ",AssistantReply.Labels.Values)+".\nTìm video: Tìm video <từ khóa>. Xem danh sách phim, rồi nhập Chọn tập phim số 1.",log="Trợ giúp"});
                return;
            }
            if(shortcut!=null){RememberChat("Bạn",input);ChatAction(shortcut);return;}
            var episodes=Regex.Match(FoldChat(input),@"^(?:chon|xem|mo) (?:danh sach )?tap(?: phim)?(?: so)? ([0-9]{1,3})[.!]*$");
            if(episodes.Success){
                workspace.Publish(new{videoCommand="episodes",query=episodes.Groups[1].Value});
                return;
            }
            var search=Regex.Match(input,@"^(?:tìm|tim)(?: kiếm| kiem)? video\s+(.{1,160})$",RegexOptions.IgnoreCase);
            if(search.Success&&!search.Groups[1].Value.Contains("://")){
                commands["Tải video"]();
                workspace.Publish(new{videoCommand="search",query=search.Groups[1].Value.Trim()});
                ChatEvent(new{busy=false,message="Đã gửi từ khóa tới nguồn video đang chọn.",log="Tìm kiếm video"});
                return;
            }
            var source=AssistantSource.Current;
            if(source==null){ChatAnswer("Vui lòng kết nối nguồn API trong Cấu hình AI trước khi gửi yêu cầu.",true);return;}
            var job=chatJob=new CancellationTokenSource();
            ChatEvent(new{busy=true,log="Đang chờ "+source.Name+"…"});
            try {
                var raw=await Task.Run(()=>source.ReplyToAssistant(prompt,job.Token));
                if(chatJob!=job||IsDisposed||job.IsCancellationRequested)return;
                if(!AssistantSource.Enabled||source!=AssistantSource.Current){RefreshAssistant();return;}
                var reply=AssistantReply.Parse(raw);
                RememberChat("Bạn",input);
                if(reply.Action==null){ChatAnswer(reply.Text);return;}
                RememberChat("SD Studio AI",reply.Text);
                if(!AssistantSource.Automatic) {
                    pendingChatAction=reply.Action;
                    string confirm="Thực hiện · "+AssistantReply.Labels[reply.Action];
                    ChatEvent(new{busy=true,message=reply.Text,confirm,log="Chờ xác nhận"});
                } else {
                    ChatEvent(new{message=reply.Text});
                    chatJob=null;
                    ChatAction(reply.Action);
                }
            } catch(Exception) {
                if(!job.IsCancellationRequested)throw;
            } finally {if(chatJob==job)chatJob=null;job.Dispose();}
        } catch(Exception error) {
            ChatEvent(new{busy=false,message=error.Message,log="Không hoàn thành yêu cầu."});
            if(command=="auto")RefreshAssistant();
        }
    }
}
