using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
using System.Web.Script.Serialization;

internal sealed class ExpandedCatalog {
    internal static readonly ExpandedCatalog WeTV=new ExpandedCatalog("WeTV","https://wetv.vip/en/play/","wetv.cjs");
    internal static readonly ExpandedCatalog IQ=new ExpandedCatalog("iQIYI","https://www.iq.com/album/","iqiyi.cjs");
    internal static readonly ExpandedCatalog Drama=new ExpandedCatalog("DramaBox","https://www.dramaboxdb.com/vi/movie/","dramabox.cjs");
    internal static readonly ExpandedCatalog Anime=new ExpandedCatalog("Anime","https://hianime.fm/","anime.cjs");
    internal static readonly ExpandedCatalog TV=new ExpandedCatalog("Phim truyền hình","https://www.tvmaze.com/shows/","tv.cjs");
    internal double DownloadTV(string address,string quality,string stage,Action<string> report){
        var match=Regex.Match(address,@"shows/(\d+)\?season=(\d+)&episode=(\d+)\z");
        if(!match.Success)throw new IOException("Địa chỉ tập phim không hợp lệ.");
        string dir=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"HongguoBridge");
        double seconds=0;
        using(var timeout=new System.Threading.CancellationTokenSource(TimeSpan.FromMinutes(30))){
            SpeechProcess.Execute(Path.Combine(dir,"node.exe"),new[]{Path.Combine(dir,module),"download",
                match.Groups[1].Value,match.Groups[2].Value,match.Groups[3].Value,DownloadPreferences.NormalizeQuality(quality),stage},
                timeout.Token,outputLine:line=>{
                    if(report!=null&&line.StartsWith("SD_PROGRESS "))report(line.Substring(12));
                    if(line.StartsWith("SD_DURATION "))double.TryParse(line.Substring(12),System.Globalization.NumberStyles.Float,System.Globalization.CultureInfo.InvariantCulture,out seconds);
                });
        }
        if(!(seconds>0))throw new IOException("Không đọc được thời lượng danh sách phát.");
        return seconds;
    }
    internal string ResolveAnime(string address){
        var match=Regex.Match(address,@"\?ep=(\d+)&number=[0-9.]+&mode=(sub|dub)\z");
        if(!match.Success)throw new IOException("Địa chỉ tập Anime không hợp lệ.");
        var media=Read<Media>("player",match.Groups[1].Value,match.Groups[2].Value);
        if(String.IsNullOrEmpty(media.url))throw new IOException("Nguồn chưa có luồng phát cho tập này. Hãy thử bản Sub hoặc Dub khác.");
        return media.url;
    }
    sealed class Media { public string url; public double duration; public bool vip; }
    internal string Resolve(string address,ref double duration){
        var match=Regex.Match(address,@"^https://www\.dramaboxdb\.com/vi/ep/(\d{1,20})_[^/]+/(\d{1,20})(?:_[^/]*)?\z");
        if(!match.Success)throw new ArgumentException("Địa chỉ tập DramaBox không hợp lệ.");
        var media=Read<Media>("media",match.Groups[1].Value,match.Groups[2].Value);
        if(media.vip)throw new IOException("Tập này trên DramaBox yêu cầu VIP/mở khóa trên ứng dụng, chưa có luồng công khai.");
        if(media.duration>0)duration=media.duration;
        return media.url;
    }
    readonly string name,root,module;
    ExpandedCatalog(string name,string root,string module){this.name=name;this.root=root;this.module=module;}
    internal static ExpandedCatalog For(string source){
        if(source=="Phim truyền hình")return TV;
        if(source=="Anime")return Anime;
        if(source=="DramaBox")return Drama;
        if(source=="WeTV")return WeTV;
        if(source=="iQIYI")return IQ;
        throw new ArgumentException("Nguồn không hợp lệ.");
    }
    internal bool Valid(string id,string address){
        if(this==TV)return Regex.IsMatch(id??"",@"^[1-9]\d{0,8}\z") && address==root+id;
        if(this==Anime)return Regex.IsMatch(id??"",@"^[A-Za-z0-9_-]{1,220}-[0-9]+\z") &&
            (address==root+id || address==root+id+"?mode=dub");
        if(this==Drama)return Regex.IsMatch(id??"",@"^[0-9]{1,20}\z") && address==root+id+"/watch";
        return Regex.IsMatch(id??"",this==IQ?@"^[a-z0-9]{6,24}\z":@"^[a-z0-9]{8,24}\z") && address==root+id;
    }
    T Read<T>(params string[] args) {
        string dir=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"HongguoBridge");
        using(var timeout=new System.Threading.CancellationTokenSource(TimeSpan.FromSeconds(this==TV?50:25))){
            string data=SpeechProcess.Execute(Path.Combine(dir,"node.exe"),
                new[]{Path.Combine(dir,module)}.Concat(args).ToArray(),timeout.Token);
            return new JavaScriptSerializer{MaxJsonLength=4000000}.Deserialize<T>(data);
        }
    }
    sealed class Film {public string id,title,story,cover,address; public int episodes;}
    sealed class Topic {public string slug,label;}
    sealed class Page {public List<Film> series;public List<Topic> topics;public bool hasNext;}
    internal object Browse(int category,int page,string topic,string query,bool translate){
        if(category<0||category>(this==Drama?4:3)||page<1||page>(this==Drama?200:1000)||query.Length>300||topic.Length>120||(this==WeTV&&!Regex.IsMatch(topic,@"^[0-9,]*$")))
            throw new ArgumentException("Bộ lọc "+name+" không hợp lệ.");
        var data=Read<Page>("browse",category.ToString(),page.ToString(),topic,this==Drama?query:VideoTitleTranslator.OriginalTitle(query));
        var names=data.series.Select(x=>new HongguoSeries{Title=x.title}).ToList();
        if(translate && this!=Drama)VideoTitleTranslator.Translate(names);
        return new {ok=true,data.hasNext,data.topics,series=data.series.Select((x,i)=>new {
            x.id,x.address,x.story,x.cover,x.episodes,title=names[i].Title,original=x.title,badge=this==Anime||this==TV?x.episodes+" tập":name,source=name}).ToArray()};
    }
    internal List<MangoCatalog.Episode> Episodes(string id,string address,string title){
        if(!Valid(id,address))throw new ArgumentException("Địa chỉ phim "+name+" không hợp lệ.");
        var rows=this!=Anime?Read<List<MangoCatalog.Episode>>("episodes",id):Read<List<MangoCatalog.Episode>>("episodes",id,address.EndsWith("?mode=dub")?"dub":"sub");
        foreach(var e in rows){
            if(PlatformVideo.SourceOf(e.address)!=name || (this==TV?e.address!=address+"?season="+e.season+"&episode="+e.episode:this==Anime?!e.address.StartsWith(root+"watch/"+id+"?",StringComparison.Ordinal):this==Drama?!e.address.StartsWith("https://www.dramaboxdb.com/vi/ep/"+id+"_watch/",StringComparison.Ordinal):this==IQ?!e.address.EndsWith("?r_series="+id,StringComparison.Ordinal):!e.address.StartsWith(address+"/",StringComparison.Ordinal)))
                throw new InvalidDataException("Địa chỉ tập "+name+" không hợp lệ.");
            if(string.IsNullOrEmpty(e.title))e.title="Tập "+e.number+" · "+title;
        }
        return rows;
    }
}
