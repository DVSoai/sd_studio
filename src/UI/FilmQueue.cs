using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Text.RegularExpressions;
using System.Web.Script.Serialization;
using System.Windows.Forms;
using System.Drawing;

partial class StudioClone {
    internal sealed class HongguoSeriesRequest {
        public string SeriesId, Title, Cover, Address, Source;
        public int[] Numbers;
    }
    internal sealed class HuolongFavorite {
        public long Followed;
        public string Id, Title, Cover, Address;
        public int Episodes;
    }
    internal static List<HuolongFavorite> RestoreHuolongFavorites(string path,bool mango=false,bool wetv=false){
        if(!File.Exists(path))return new List<HuolongFavorite>();
        if(new FileInfo(path).Length>1048576)throw new IOException("Danh sách yêu thích quá lớn.");
        var entries=new JavaScriptSerializer().Deserialize<List<HuolongFavorite>>(File.ReadAllText(path));
        if(entries==null||entries.Any(e=>e==null||string.IsNullOrWhiteSpace(e.Title)||(wetv?!WeTvCatalog.Valid(e.Id,e.Address):mango?!MangoCatalog.Valid(e.Id,e.Address):!Regex.IsMatch(e.Id??"",@"^[A-Za-z0-9]{15}$")||
            e.Address==null||!e.Address.StartsWith("https://m.manju.v.qq.com/",StringComparison.Ordinal))))
            throw new InvalidDataException("Danh sách yêu thích không hợp lệ.");
        return entries;
    }
    internal static void SaveHuolongFavorites(string path,List<HuolongFavorite> entries){
        Directory.CreateDirectory(Path.GetDirectoryName(path));
        string temp=path+"."+Guid.NewGuid().ToString("N")+".tmp";
        try{File.WriteAllText(temp,new JavaScriptSerializer().Serialize(entries));
            if(File.Exists(path))File.Replace(temp,path,null);else File.Move(temp,path);
        }finally{if(File.Exists(temp))File.Delete(temp);}
    }
    internal static List<HongguoSeriesRequest> RestoreHongguoSeriesQueue(string path) {
        if(!File.Exists(path))return new List<HongguoSeriesRequest>();
        if(new FileInfo(path).Length>1048576)throw new IOException("Hàng đợi phim quá lớn.");
        var entries=new JavaScriptSerializer().Deserialize<List<HongguoSeriesRequest>>(File.ReadAllText(path));
        if(entries==null)throw new InvalidDataException("Hàng đợi phim không hợp lệ.");
        foreach(var entry in entries){
            if(entry!=null&&(entry.Source=="MangoTV"||entry.Source=="WeTV")){
                if(!(entry.Source=="WeTV"?WeTvCatalog.Valid(entry.SeriesId,entry.Address):MangoCatalog.Valid(entry.SeriesId,entry.Address))||string.IsNullOrWhiteSpace(entry.Title)||
                   (entry.Numbers!=null&&(entry.Numbers.Length>10000||entry.Numbers.Any(n=>n<1||n>10000))))
                    throw new InvalidDataException("Mục "+entry.Source+" không hợp lệ.");
                continue;
            }
            bool huolong=entry!=null&&entry.Source=="Huolong";
            if(entry==null || !(huolong?Regex.IsMatch(entry.SeriesId??"",@"^[A-Za-z0-9]{15}$"):
                Regex.IsMatch(entry.SeriesId??"",@"^\d{8,24}$")) ||
               (huolong?entry.Address==null||!entry.Address.StartsWith("https://m.manju.v.qq.com/",StringComparison.Ordinal):
                entry.Address!="https://hongguoduanju.com/detail?series_id="+entry.SeriesId) ||
               string.IsNullOrWhiteSpace(entry.Title) ||
               (entry.Numbers!=null && (entry.Numbers.Length>10000 || entry.Numbers.Any(n=>n<1||n>10000))))
                throw new InvalidDataException("Mục phim chờ tải không hợp lệ.");
        }
        return entries;
    }
    // Both files live in the same directory. Rename in one operation without
    // the extra metadata-merge permissions required by ReplaceFile.
    [DllImport("kernel32.dll", CharSet=CharSet.Unicode, SetLastError=true)]
    static extern bool MoveFileEx(string source, string destination, int flags);

    static void CommitQueue(string temp, string path) {
        const int ReplaceExisting=1, WriteThrough=8;
        if(!MoveFileEx(temp,path,ReplaceExisting|WriteThrough))
            throw new IOException("Không lưu được hàng đợi.",new System.ComponentModel.Win32Exception(Marshal.GetLastWin32Error()));
    }

    internal static void SaveHongguoSeriesQueue(string path,List<HongguoSeriesRequest> entries) {
        Directory.CreateDirectory(Path.GetDirectoryName(path));
        var temp=path+"."+Guid.NewGuid().ToString("N")+".tmp";
        try{
            var text=new JavaScriptSerializer().Serialize(entries);
            if(System.Text.Encoding.UTF8.GetByteCount(text)>1048576)throw new IOException("Hàng đợi phim quá lớn.");
            File.WriteAllText(temp,text);
            CommitQueue(temp,path);
        }finally{if(File.Exists(temp))File.Delete(temp);}
    }
    internal sealed class VideoTransfer {
        public bool RequireFull;
        public double ExpectedSeconds;
        public string Url, Path, Quality, Status="Đang chờ", Error="", GroupKey="";
        [ScriptIgnore] internal bool Active {get{return Status=="Đang chờ"||Status=="Đang tải";}}
        public VideoTransfer(){}
    }
    internal static List<string> FilmLinks(string text) {
        var links=new List<string>();
        var seen=new HashSet<string>(StringComparer.Ordinal);
        foreach(Match m in Regex.Matches(text,@"https?://[^\s<>""']+",RegexOptions.IgnoreCase)) {
            Uri uri;
            if(!Uri.TryCreate(m.Value.TrimEnd(',',';','，','。'),UriKind.Absolute,out uri)||uri.UserInfo.Length!=0||uri.Host.Length==0)
                throw new ArgumentException("Liên kết HTTP(S) không hợp lệ hoặc chứa thông tin đăng nhập.");
            string address=uri.GetLeftPart(UriPartial.Query);
            if(seen.Add(address))links.Add(address);
            if(links.Count>500)throw new ArgumentException("Mỗi lần thêm tối đa 500 đường dẫn.");
        }
        if(links.Count==0)throw new ArgumentException("Không tìm thấy đường dẫn HTTP(S).");
        return links;
    }
    internal static List<VideoTransfer> RestoreFilmQueue(string path,bool resetInFlight=true) {
        if(!File.Exists(path))return new List<VideoTransfer>();
        if(new FileInfo(path).Length>10485760)throw new IOException("Tệp hàng đợi quá lớn.");
        var list=new JavaScriptSerializer{MaxJsonLength=10485760}.Deserialize<List<VideoTransfer>>(File.ReadAllText(path));
        if(list==null)throw new InvalidDataException("Hàng đợi không hợp lệ.");
        foreach(var item in list){
            Uri uri;
            if(item==null || !Uri.TryCreate(item.Url,UriKind.Absolute,out uri) || (uri.Scheme!="http"&&uri.Scheme!="https") ||
               uri.UserInfo.Length!=0 || !System.IO.Path.IsPathRooted(item.Path))throw new InvalidDataException("Mục tải không hợp lệ.");
            if(resetInFlight&&item.Active)item.Status="Đã dừng";
            if(item.Status=="Hoàn tất"&&!File.Exists(item.Path)){item.Status="Lỗi";item.Error="Tệp đã tải không còn trên ổ đĩa. Có thể tải lại.";}
        }
        return list;
    }
    internal static void SaveFilmQueue(string path,List<VideoTransfer> list) {
        Directory.CreateDirectory(Path.GetDirectoryName(path));
        var temp=path+"."+Guid.NewGuid().ToString("N")+".tmp";
        try{
            string text=new JavaScriptSerializer{MaxJsonLength=10485760}.Serialize(list);
            if(System.Text.Encoding.UTF8.GetByteCount(text)>10485760)throw new IOException("Hàng đợi quá lớn. Hãy bỏ các mục đã xong.");
            File.WriteAllText(temp,text);
            CommitQueue(temp,path);
        }finally{if(File.Exists(temp))File.Delete(temp);}
    }
    internal static List<VideoTransfer> PlanEpisodes(IEnumerable<HongguoEpisode> episodes,string title,string folder,string quality,IEnumerable<VideoTransfer> existing,string groupKey=""){
        var paths=new HashSet<string>(existing.Where(j=>j.Active||j.Status=="Đã dừng").Select(j=>j.Path),StringComparer.OrdinalIgnoreCase);
        var links=new HashSet<string>(existing.Where(j=>j.Active).Select(j=>j.Url),StringComparer.Ordinal);
        var result=new List<VideoTransfer>();
        foreach(var e in episodes){
            var url=FilmLinks(e.Address).Single();
            if(!links.Add(url))continue;
            var uri=new Uri(url);
            string suffix=Path.GetExtension(uri.AbsolutePath).ToLowerInvariant();
            if(!new[]{".mp4",".webm",".mov",".mkv",".ogv"}.Contains(suffix))suffix=".mp4";
            string name=CatalogFilename(title,"Video")+" - Tập "+e.Number.ToString("D3")+(PlatformVideo.SourceOf(url)=="Hongguo"&&!e.RequireFull?" - Xem trước":"");
            string path=Path.Combine(folder,name+suffix);
            if(File.Exists(path)||!paths.Add(path))continue;
            result.Add(new VideoTransfer{Url=url,Path=path,Quality=quality,ExpectedSeconds=e.DurationSeconds,RequireFull=e.RequireFull,GroupKey=groupKey});
        }
        return result;
    }
    void SelectFilmLinks(Action<List<HongguoEpisode>,string> add,string title){
        using(var d=StudioDialog("Tải qua link",700,455)){
            d.MinimumSize=new Size(600,350);
            var box=new TextBox{Dock=DockStyle.Fill,Multiline=true,ScrollBars=ScrollBars.Vertical,BorderStyle=BorderStyle.None,
                BackColor=Toolbar,ForeColor=Ink,AccessibleName="Liên kết video",Font=new Font("Segoe UI",10f)};
            var inputFrame=new Panel{Dock=DockStyle.Fill,Padding=new Padding(12),BackColor=Toolbar};inputFrame.Controls.Add(box);
            var p=new TableLayoutPanel{Dock=DockStyle.Fill,Padding=new Padding(18,14,18,14),ColumnCount=1,RowCount=4};
            p.RowStyles.Add(new RowStyle(SizeType.Absolute,40));p.RowStyles.Add(new RowStyle(SizeType.Absolute,28));
            p.RowStyles.Add(new RowStyle(SizeType.Percent,100));p.RowStyles.Add(new RowStyle(SizeType.Absolute,52));
            var actions=new FlowLayoutPanel{Dock=DockStyle.Fill,AutoSize=false,Padding=new Padding(0,7,0,0)};
            var read=DialogButton("Nhập TXT",110);var ok=DialogButton("Chọn video",125);var cancel=DialogButton("Hủy",78);
            cancel.DialogResult=DialogResult.Cancel;d.CancelButton=cancel;
            read.Click+=delegate{using(var f=new OpenFileDialog{Filter="Văn bản|*.txt"})if(f.ShowDialog(d)==DialogResult.OK)try{
                if(new FileInfo(f.FileName).Length>2097152)throw new IOException("Tệp TXT quá lớn.");
                box.Text=File.ReadAllText(f.FileName);
            }catch(Exception ex){MessageBox.Show(d,ex.Message);}};
            List<HongguoEpisode> result=null;
            ok.Click+=delegate{try{
                result=FilmLinks(box.Text).Select((u,i)=>new HongguoEpisode{Number=i+1,Address=u,RequireFull=PlatformVideo.SourceOf(u)=="Hongguo"}).ToList();
                d.DialogResult=DialogResult.OK;
            }catch(Exception ex){MessageBox.Show(d,ex.Message);}};
            actions.Controls.AddRange(new Control[]{read,cancel,ok});
            p.Controls.Add(Caption("Tải video qua liên kết",17,true));
            p.Controls.Add(Caption("Dán liên kết video công khai hoặc nhập TXT · tối đa 500 liên kết",9,false));
            p.Controls.Add(inputFrame);p.Controls.Add(actions);d.Controls.Add(p);
            if(d.ShowDialog(this)==DialogResult.OK)add(result,title);
        }
    }
}
