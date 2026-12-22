using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
using System.Web.Script.Serialization;

internal static class WeTvCatalog {
    internal static bool Valid(string id,string address){
        return Regex.IsMatch(id??"", @"^[a-z0-9]{8,24}\z") && address=="https://wetv.vip/en/play/"+id;
    }
    static T Read<T>(params string[] args) {
        string dir=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"HongguoBridge");
        using(var timeout=new System.Threading.CancellationTokenSource(TimeSpan.FromSeconds(25))){
            string data=SpeechProcess.Execute(Path.Combine(dir,"node.exe"),
                new[]{Path.Combine(dir,"wetv.cjs")}.Concat(args).ToArray(),timeout.Token);
            return new JavaScriptSerializer{MaxJsonLength=4000000}.Deserialize<T>(data);
        }
    }
    sealed class Film {public string id,title,story,cover,address; public int episodes;}
    sealed class Topic {public string slug,label;}
    sealed class Page {public List<Film> series;public List<Topic> topics;public bool hasNext;}
    internal static object Browse(int category,int page,string topic,string query,bool translate){
        if(category<0||category>3||page<1||page>1000||query.Length>300||!Regex.IsMatch(topic,@"^[0-9,]*$"))
            throw new ArgumentException("Bộ lọc WeTV không hợp lệ.");
        var data=Read<Page>("browse",category.ToString(),page.ToString(),topic,VideoTitleTranslator.OriginalTitle(query));
        var names=data.series.Select(x=>new HongguoSeries{Title=x.title}).ToList();
        if(translate)VideoTitleTranslator.Translate(names);
        return new {ok=true,data.hasNext,data.topics,series=data.series.Select((x,i)=>new {
            x.id,x.address,x.story,x.cover,x.episodes,title=names[i].Title,original=x.title,badge="WeTV",source="WeTV"}).ToArray()};
    }
    internal static List<MangoCatalog.Episode> Episodes(string id,string address,string title){
        if(!Valid(id,address))throw new ArgumentException("Địa chỉ phim WeTV không hợp lệ.");
        var rows=Read<List<MangoCatalog.Episode>>("episodes",id);
        foreach(var e in rows){
            if(PlatformVideo.SourceOf(e.address)!="WeTV"||!e.address.StartsWith(address+"/",StringComparison.Ordinal))
                throw new InvalidDataException("Địa chỉ tập WeTV không hợp lệ.");
            if(string.IsNullOrEmpty(e.title))e.title="Tập "+e.number+" · "+title;
        }
        return rows;
    }
}
