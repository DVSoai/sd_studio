using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Net;
using System.Text;
using System.Text.RegularExpressions;
using System.Web.Script.Serialization;

// The source app translates catalog titles in batches and keeps the source title on failure.
internal static class VideoTitleTranslator {
    static readonly object Gate=new object();
    static Dictionary<string,string> cache;
    static readonly string CachePath=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
        "SD Studio","Downloads","state","title-translations.json");

    static void Load(){
        if(cache!=null)return;
        try{
            if(File.Exists(CachePath)&&new FileInfo(CachePath).Length<4194304)
                cache=new JavaScriptSerializer{MaxJsonLength=4194304}.Deserialize<Dictionary<string,string>>(File.ReadAllText(CachePath,Encoding.UTF8));
        }catch(Exception){cache=null;}
        if(cache==null)cache=new Dictionary<string,string>(StringComparer.Ordinal);
    }
    static void Save(){
        try{
            Directory.CreateDirectory(Path.GetDirectoryName(CachePath));
            string temp=CachePath+"."+Guid.NewGuid().ToString("N")+".tmp";
            try{
                File.WriteAllText(temp,new JavaScriptSerializer{MaxJsonLength=4194304}.Serialize(cache),Encoding.UTF8);
                if(File.Exists(CachePath))File.Replace(temp,CachePath,null);else File.Move(temp,CachePath);
            }finally{if(File.Exists(temp))File.Delete(temp);}
        }catch(IOException){}catch(UnauthorizedAccessException){}
    }
    internal static string[] Request(string[] values,string target="vi",System.Threading.CancellationToken cancel=default(System.Threading.CancellationToken)){
        var query=new StringBuilder("?client=dict-chrome-ex&sl=auto&tl=").Append(Uri.EscapeDataString(target));
        foreach(string value in values)query.Append("&q=").Append(Uri.EscapeDataString(value));
        var request=(HttpWebRequest)WebRequest.Create("https://translate.googleapis.com/translate_a/t"+query);
        request.Method="GET";request.Accept="application/json";request.UserAgent="SDStudio/Translation";
        request.Timeout=request.ReadWriteTimeout=6000;request.AllowAutoRedirect=false;
        using(cancel.Register(request.Abort))
        using(var response=(HttpWebResponse)request.GetResponse())
        using(var input=response.GetResponseStream()){
            var bytes=new byte[262145];int total=0,read;
            while(total<bytes.Length&&(read=input.Read(bytes,total,bytes.Length-total))>0)total+=read;
            if(total>262144)throw new InvalidDataException("Phản hồi dịch quá lớn.");
            var array=new JavaScriptSerializer().DeserializeObject(Encoding.UTF8.GetString(bytes,0,total)) as object[];
            if(array==null||array.Length!=values.Length)throw new InvalidDataException("Dịch vụ trả sai số tiêu đề.");
            return array.Select(item=>{
                var text=item as string;
                if(text==null){var nested=item as object[];text=nested!=null&&nested.Length>0?nested[0] as string:null;}
                if(String.IsNullOrWhiteSpace(text))throw new InvalidDataException("Bản dịch tiêu đề trống.");
                return Regex.Replace(WebUtility.HtmlDecode(text),@"\s+"," ").Trim();
            }).ToArray();
        }
    }
    internal static string TranslateSearch(string query){
        if(String.IsNullOrWhiteSpace(query)||query.Length>300)throw new ArgumentException("Nhập tên phim tối đa 300 ký tự.");
        return Request(new[]{query.Trim()},"zh-CN")[0];
    }
    internal static string OriginalTitle(string text){
        lock(Gate){
            Load();
            return cache.FirstOrDefault(x=>string.Equals(x.Value,text,StringComparison.OrdinalIgnoreCase)
                && Regex.IsMatch(x.Key,@"^[\u0000-\u024F\s]+$")).Key??text;
        }
    }
    internal static string KnownTitle(string value){
        lock(Gate){Load();string translated;return value!=null&&cache.TryGetValue(value,out translated)?translated:value;}
    }
    internal static void Translate(IList<HongguoSeries> series){
        var values=series.Select(s=>Regex.Replace(s.Title??"",@"\s+"," ").Trim()).ToArray();
        lock(Gate){
            Load();bool changed=false;
            var missing=values.Where(v=>v.Length>0&&v.Length<=500&&!cache.ContainsKey(v)).Distinct().ToArray();
            for(int offset=0;offset<missing.Length;offset+=16){
                var batch=missing.Skip(offset).Take(16).ToArray();
                try{
                    var translated=Request(batch);
                    for(int i=0;i<batch.Length;i++){cache[batch[i]]=translated[i];changed=true;}
                }catch(WebException){break;}catch(InvalidDataException){break;}
            }
            if(changed)Save();
            for(int i=0;i<series.Count;i++){
                string translated;
                if(cache.TryGetValue(values[i],out translated)&&!String.IsNullOrWhiteSpace(translated))series[i].Title=translated;
            }
        }
    }
}
