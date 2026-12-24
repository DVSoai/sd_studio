using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;

partial class StudioClone {
    sealed class SpeechQueue : IDisposable {
        internal sealed class Item {
            internal readonly string Id=Guid.NewGuid().ToString("N");
            internal string Output,Description;
            internal readonly List<string> Log=new List<string>();
            internal void Record(string line){
                if(string.IsNullOrWhiteSpace(line))return;
                Log.Add(line);
                if(Log.Count>500)Log.RemoveAt(0);
            }
            internal string Name, State="Đang chờ", Details;
            internal Func<CancellationToken,string> Work;
        }
        readonly List<Item> items=new List<Item>();
        CancellationTokenSource running;
        internal bool Busy {get{return running!=null;}}
        internal event Action Changed;
        internal int Count {get{return items.Count(item=>item.State!="Hoàn tất");}}
        internal IEnumerable<Item> Entries {get{return items.AsReadOnly();}}
        internal void Remove(string id) {
            if(id==null){if(!Busy)items.Clear();}
            else items.RemoveAll(x=>x.Id==id&&x.State!="Đang xử lý");
            Refresh();
        }
        internal void Progress(Item item,string message){
            if(item.State!="Đang xử lý")return;
            item.Details=message;
            item.Record(message);
            Refresh();
        }
        internal bool Full {get{return Count>=5;}}
        void Refresh(){if(Changed!=null)Changed();}
        internal void Add(Item item) {
            if(Full)throw new InvalidOperationException("Hàng đợi đã đủ 5 mục.");
            if(item.Output!=null) {
                foreach(var old in items.Where(x=>x.State=="Hoàn tất").Reverse().Skip(19).ToArray())items.Remove(old);
            }
            items.Add(item);Refresh();
        }
        internal async Task Execute(Item direct=null) {
            if(Busy)return;
            var job=new CancellationTokenSource();running=job;Refresh();
            try {
                var work=direct==null?items.Where(x=>x.State=="Đang chờ" || x.State=="Lỗi" || x.State=="Đã dừng").ToArray():new[]{direct};
                foreach(var item in work) {
                    if(job.IsCancellationRequested)break;
                    if(direct==null&&!items.Contains(item))continue;
                    item.State="Đang xử lý";item.Details=null;Refresh();
                    try {
                        item.Details=await Task.Run(()=>item.Work(job.Token));
                        item.State="Hoàn tất";
                    } catch(OperationCanceledException){item.State=item.Output==null?"Đang chờ":"Đã dừng";item.Details="Tác vụ đã được dừng.";}
                      catch(Exception error){item.State="Lỗi";item.Details=error.Message;}
                    if(item.Output!=null){
                        item.Record(item.State=="Hoàn tất"?"Đã tạo tệp "+item.Output:item.Details);
                        if(item.State=="Hoàn tất")item.Work=null;
                    }
                    Refresh();
                }
            } finally {running=null;job.Dispose();Refresh();}
        }
        internal void Stop(){if(running!=null)running.Cancel();}
        public void Dispose(){Stop();}

    }
    void PublishQueue(SpeechQueue queue){
        var state=new{jobs=queue.Entries.Select(x=>new{
            id=x.Id,name=x.Name,state=x.State,output=x.Output,detail=x.Description,
            log=string.Join("\n",x.Log),
            message=x.State=="Hoàn tất"?"Đã tạo tệp thành công.":x.Details??(x.State=="Đang xử lý"?(queue==ttsQueue?"Đang tạo giọng đọc…":"Đang nhận dạng…"):"Sẵn sàng xử lý")
        }).ToArray(),busy=queue.Busy,count=queue.Count};
        if(queue==ttsQueue)SpeechEvent(state);else RecognitionEvent(state);
    }
}
