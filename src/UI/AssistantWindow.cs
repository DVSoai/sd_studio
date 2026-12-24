using System;
using System.Collections.Generic;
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
        switch(action) {
            case "open-library":
                if(libraryOpen){ChatAnswer("Kho video đang mở.");return;}
                libraryOpen=true;
                try {
                    bool visible=false;
                    ShowMediaStudio(commands["Tải video"],0,()=>{
                        visible=true;
                        ChatAnswer("Đã mở Kho video để bạn xem các video đã tải.");
                    });
                    if(!visible)ChatAnswer("Chưa mở được Kho video. Bạn có thể thử mở từ thanh công cụ.");
                } finally {libraryOpen=false;}
                break;
            case "open-auto":commands["Auto"]();PublishView();ChatAnswer("Đã mở Auto.");break;
            case "open-download":commands["Tải video"]();PublishView();ChatAnswer("Đã mở Tải video.");break;
            case "open-editor":commands["Edit Video"]();PublishView();ChatAnswer("Đã mở Edit Video.");break;
            default:throw new ArgumentException("Thao tác không khả dụng.");
        }
    }

    internal static string ChatShortcut(string input) {
        string normalized=Regex.Replace(input.Trim().ToLowerInvariant().Normalize(NormalizationForm.FormD),@"\p{Mn}","").Replace('đ','d');
        normalized=Regex.Replace(normalized,@"\s+"," ");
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
            if(shortcut=="open-library"){RememberChat("Bạn",input);ChatAction(shortcut);return;}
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
                    string confirm=new[]{"Mở Auto","Mở Tải video","Mở Kho video","Mở Edit Video"}[Array.IndexOf(AssistantReply.Actions,reply.Action)];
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
