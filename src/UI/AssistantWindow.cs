using System;
using System.IO;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;

partial class StudioClone {
    bool libraryOpen;
    CancellationTokenSource shelfRequest;

    // Only these operations still depend on the native editor, queues or shelf.
    async void AssistantTask(string command) {
        var args=command.Split(' ');
        int serial;
        if(args.Length!=3 || !int.TryParse(args[1],out serial))return;
        Action<string,string> report=(label,message)=>{
            if(!IsDisposed)workspace.Publish(new{assistantResult=new{serial,label,message}});
        };
        try {
            if(args[2]=="stop"){
                if(shelfRequest!=null)shelfRequest.Cancel();
                return;
            }
            if(!AssistantSource.Enabled){report("AI MCP","Trợ lý đã tắt.");return;}
            switch(args[2]){
                case "library-list":
                    using(var job=shelfRequest=new CancellationTokenSource()){
                        try{
                            var items=await Task.Run(()=>ReadShelf(0,job.Token));
                            if(!job.IsCancellationRequested)report("Đã đọc Kho video",items.Count==0?"Kho video đang trống.":
                                items.Count+" video · mới nhất\n"+string.Join("\n",items.OrderByDescending(x=>x.Stamp).Take(10).Select(x=>x.Title)));
                        } finally {if(job==shelfRequest)shelfRequest=null;}
                    }
                    return;
                case "open-library":case "audio-library":case "image-library":case "subtitle-library":
                    if(libraryOpen){report("Kho","Kho đang mở.");return;}
                    libraryOpen=true;
                    try{
                        bool visible=false;
                        int kind=Array.IndexOf(new[]{"open-library","audio-library","image-library","subtitle-library"},args[2]);
                        string label=new[]{"Kho video","Kho âm thanh","Kho ảnh","Kho phụ đề"}[kind];
                        ShowMediaStudio(commands["Tải video"],kind,()=>{
                            visible=true;
                            report(label,kind==0?"Đã mở Kho video để bạn xem các video đã tải.":"Đã mở "+label+".");
                        });
                        if(!visible)report(label,"Chưa mở được "+label+".");
                    } finally {libraryOpen=false;}
                    return;
                default:report("AI MCP","Thao tác không khả dụng.");return;
            }
        }catch(Exception e){report("Không hoàn thành yêu cầu",e.Message);}
    }
}
