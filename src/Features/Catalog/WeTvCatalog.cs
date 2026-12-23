using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
using System.Web.Script.Serialization;

internal sealed class ExpandedCatalog {
    internal static readonly ExpandedCatalog WeTV=new ExpandedCatalog("WeTV","https://wetv.vip/en/play/","wetv.cjs");
    internal static readonly ExpandedCatalog IQ=new ExpandedCatalog("iQIYI","https://www.iq.com/album/","iqiyi.cjs");
    readonly string name,root,module;
    ExpandedCatalog(string name,string root,string module){this.name=name;this.root=root;this.module=module;}
    internal static ExpandedCatalog For(string source){
        if(source=="WeTV")return WeTV;
        if(source=="iQIYI")return IQ;
        throw new ArgumentException("Nguồn không hợp lệ.");
    }
    internal bool Valid(string id,string address){
        return Regex.IsMatch(id??"",this==IQ?@"^[a-z0-9]{6,24}\z":@"^[a-z0-9]{8,24}\z") && address==root+id;
    }
    T Read<T>(params string[] args) {
        string dir=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"HongguoBridge");
        using(var timeout=new System.Threading.CancellationTokenSource(TimeSpan.FromSeconds(25))){
            string data=SpeechProcess.Execute(Path.Combine(dir,"node.exe"),
                new[]{Path.Combine(dir,module)}.Concat(args).ToArray(),timeout.Token);
            return new JavaScriptSerializer{MaxJsonLength=4000000}.Deserialize<T>(data);
        }
    }
    sealed class Film {public string id,title,story,cover,address; public int episodes;}
    sealed class Topic {public string slug,label;}
    sealed class Page {public List<Film> series;public List<Topic> topics;public bool hasNext;}
    internal object Browse(int category,int page,string topic,string query,bool translate){
        if(category<0||category>3||page<1||page>1000||query.Length>300||topic.Length>120||(this==WeTV&&!Regex.IsMatch(topic,@"^[0-9,]*$")))
            throw new ArgumentException("Bộ lọc "+name+" không hợp lệ.");
        var data=Read<Page>("browse",category.ToString(),page.ToString(),topic,VideoTitleTranslator.OriginalTitle(query));
        var names=data.series.Select(x=>new HongguoSeries{Title=x.title}).ToList();
        if(translate)VideoTitleTranslator.Translate(names);
        return new {ok=true,data.hasNext,data.topics,series=data.series.Select((x,i)=>new {
            x.id,x.address,x.story,x.cover,x.episodes,title=names[i].Title,original=x.title,badge=name,source=name}).ToArray()};
    }
    internal List<MangoCatalog.Episode> Episodes(string id,string address,string title){
        if(!Valid(id,address))throw new ArgumentException("Địa chỉ phim "+name+" không hợp lệ.");
        var rows=Read<List<MangoCatalog.Episode>>("episodes",id);
        foreach(var e in rows){
            if(PlatformVideo.SourceOf(e.address)!=name || (this==IQ?!e.address.EndsWith("?r_series="+id,StringComparison.Ordinal):!e.address.StartsWith(address+"/",StringComparison.Ordinal)))
                throw new InvalidDataException("Địa chỉ tập "+name+" không hợp lệ.");
            if(string.IsNullOrEmpty(e.title))e.title="Tập "+e.number+" · "+title;
        }
        return rows;
    }
}
