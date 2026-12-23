using System;
using System.IO;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Text.RegularExpressions;
using System.Web.Script.Serialization;

internal static class BiliCatalog {
    sealed class Clip { public string id,address,title,cover,author,badge; public int duration; }
    sealed class Page { public List<Clip> series; public bool hasNext; }

    internal static object Browse(string query,int category,int page,int limit,bool translate,bool scan) {
        if(page<1||page>1000||category<0||category>9||query.Length>2048)
            throw new ArgumentException("Bộ lọc BiliBili không hợp lệ.");
        string mode="category",arg=category.ToString();
        int offset=(page-1)*16;
        bool direct=false,limited=false;
        if(query.Length>0){
            if(Regex.IsMatch(query,@"^(BV[A-Za-z0-9]{10}|av\d+)(\?p=\d+)?\z"))
                query="https://www.bilibili.com/video/"+query;
            if(query.StartsWith("http://",StringComparison.OrdinalIgnoreCase))query="https://"+query.Substring(7);
            bool profile=Regex.IsMatch(query,@"^https://space\.bilibili\.com/[0-9]+(?:[/?#].*)?\z");
            if(!profile&&!Uri.IsWellFormedUriString(query,UriKind.Absolute)){
                if(query.Length>200)throw new ArgumentException("Nhập tối đa 200 ký tự.");
                mode="search";arg=query;
            }else if(profile){

                limited=true;
                arg="https://space.bilibili.com/"+new Uri(query).Segments[1].TrimEnd('/')+"/video";
                if(offset>=limit)throw new ArgumentException("Đã đạt giới hạn quét.");
                mode=scan?"channel-batch":"channel";
            }else{
                if(PlatformVideo.SourceOf(query)!="BiliBili")throw new ArgumentException("Hãy nhập liên kết BiliBili.");
                direct=!scan;
                mode=scan?"scan":"video";
                arg=query;
            }
        }
        Page data;
        try { data=ReadPage(mode,arg,page,limit); }
        catch(IOException) {
            if(!limited)throw;
            string keys=PlatformVideo.BiliIds(arg,offset,Math.Min(limit-offset,16),true);
            if(keys.Length==0)throw;
            data=ReadPage("ids",keys,page,limit);
        }
        var titles=data.series.Select(x=>new HongguoSeries{Title=x.title}).ToList();
        if(translate)VideoTitleTranslator.Translate(titles);
        return new {ok=true,direct,hasNext=data.hasNext&&(!limited||offset+data.series.Count<limit),
            series=data.series.Select((x,i)=>new {x.id,x.address,x.cover,x.author,x.duration,x.badge,
                original=x.title,title=titles[i].Title,source="BiliBili"}).ToArray()};
    }
    static Page ReadPage(string mode,string arg,int page,int limit) {
        string dir=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"HongguoBridge");
        using(var timeout=new CancellationTokenSource(TimeSpan.FromSeconds(50))){
            string json=SpeechProcess.Execute(Path.Combine(dir,"node.exe"),new[]{Path.Combine(dir,"bilibili.cjs"),
                mode,arg.Length==0?"-":arg,page.ToString(),limit.ToString()},timeout.Token);
            return new JavaScriptSerializer().Deserialize<Page>(json);
        }
    }
}
