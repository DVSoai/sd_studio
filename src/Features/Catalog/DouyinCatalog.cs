using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using System.Web.Script.Serialization;
using System.Threading;

internal static class DouyinCatalog {
    static readonly string Dir=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"HongguoBridge");
    sealed class Clip {public string id,address,title,cover,badge,author;}
    sealed class Page {public List<Clip> series; public bool hasNext;}
    internal static object Browse(int category,string query,int skip,int limit,bool translate){
        if(category<0||category>16||query.Length>2048||skip<0||skip>=limit)
            throw new ArgumentException("Bộ lọc Douyin không hợp lệ.");
        int count=Math.Min(limit-skip,query.Length==0?(category==0?6:12):limit);
        Page data;
        using(var timeout=new CancellationTokenSource(TimeSpan.FromSeconds(75))){
            string raw=SpeechProcess.Execute(Path.Combine(Dir,"node.exe"),new[]{Path.Combine(Dir,"douyin.cjs"),
                "browse",query.Length==0?"-":query,category.ToString(),count.ToString(),skip.ToString()},timeout.Token);
            data=new JavaScriptSerializer{MaxJsonLength=4000000}.Deserialize<Page>(raw);
        }
        var names=data.series.Select(x=>new HongguoSeries{Title=x.title}).ToList();
        if(translate)VideoTitleTranslator.Translate(names);
        return new {ok=true,hasNext=data.hasNext&&data.series.Count>0&&skip+data.series.Count<limit,series=data.series.Select((x,i)=>new {
            x.id,x.address,x.cover,x.author,x.badge,title=names[i].Title,original=x.title,source="Douyin"}).ToArray()};
    }
    internal static double Download(string url,string quality,string stage,Action<string> report){
        double seconds=0;
        using(var timeout=new CancellationTokenSource(TimeSpan.FromMinutes(30))){
            SpeechProcess.Execute(Path.Combine(Dir,"node.exe"),new[]{Path.Combine(Dir,"douyin.cjs"),"download",
                url,DownloadPreferences.NormalizeQuality(quality),stage},timeout.Token,outputLine:line=>{
                if(report!=null&&line.StartsWith("SD_PROGRESS "))report(line.Substring(12));
                if(line.StartsWith("SD_DURATION "))double.TryParse(line.Substring(12),System.Globalization.NumberStyles.Float,
                    System.Globalization.CultureInfo.InvariantCulture,out seconds);
            });
        }
        if(!(seconds>0))throw new IOException("Không xác định được thời lượng Douyin.");
        return seconds;
    }
}
