using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Net;
using System.Text;
using System.Text.RegularExpressions;
using System.Web.Script.Serialization;

internal static class MangoCatalog {
    const string Web="https://www.mgtv.com/b/";
    // Validate before publication so a preview can never occupy the final path.
    internal static void Verify(string url,string path,double expected) {
        if(expected<=0){
            var episode=Episodes(new Uri(url).AbsolutePath.Split('/')[2],url).FirstOrDefault(e=>e.address==url);
            if(episode!=null)expected=episode.durationSeconds;
        }
        if(!(expected>0))throw new IOException("Không xác định được thời lượng gốc của tập MangoTV.");
        using(var timeout=new System.Threading.CancellationTokenSource(TimeSpan.FromSeconds(20))){
            string probe=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"HongguoBridge","ffprobe.exe");
            string info=SpeechProcess.Execute(probe,new[]{"-v","error","-select_streams","v:0","-show_entries",
                "stream=duration","-of","default=nw=1:nk=1",path},timeout.Token);
            double actual;
            if(!double.TryParse(info.Trim(),System.Globalization.NumberStyles.Float,System.Globalization.CultureInfo.InvariantCulture,out actual)
                ||!(actual>0)||double.IsInfinity(actual))
                throw new IOException("Không đọc được thời lượng video MangoTV.");
            if(actual+Math.Min(3,expected*0.02)<expected)
                throw new IOException("Nguồn chỉ trả một phần tập; chưa tính là tải hoàn tất.");
        }
    }
    internal static bool Valid(string id,string address) {
        return Regex.IsMatch(id??"", @"^[0-9]{1,14}$") &&
            Regex.IsMatch(address??"", @"^https://www\.mgtv\.com/b/"+id+@"/[0-9]{1,14}\.html$");
    }
    sealed class Reply<T>{public T data{get;set;}}
    sealed class Listing{public List<Movie> hitDocs{get;set;} public bool hasMore{get;set;}}
    sealed class Movie{
        public string clipId{get;set;} public string playPartId{get;set;}
        public string title{get;set;} public string img{get;set;} public string story{get;set;}
        public string updateInfo{get;set;} public string[] kind{get;set;}
        internal string Address{get{return Web+clipId+"/"+playPartId+".html";}}
    }
    sealed class EpisodesReply{public int total_page{get;set;} public List<Row> list{get;set;}}
    sealed class Row{
        public string t3{get;set;} public string time{get;set;} public string video_id{get;set;}
        public string isIntact{get;set;} public string isvip{get;set;} public string clip_id{get;set;}
    }
    static T Read<T>(string url) where T:class {
        var request=(HttpWebRequest)WebRequest.Create(url);
        request.Timeout=15000;request.ReadWriteTimeout=15000;
        request.AutomaticDecompression=DecompressionMethods.GZip|DecompressionMethods.Deflate;
        request.UserAgent="Mozilla/5.0";request.Referer="https://www.mgtv.com/";
        using(var response=request.GetResponse())
        using(var reader=new StreamReader(response.GetResponseStream(),Encoding.UTF8)){
            var data=new JavaScriptSerializer{MaxJsonLength=4000000}.Deserialize<Reply<T>>(reader.ReadToEnd());
            if(data==null||data.data==null)throw new IOException("MangoTV chưa trả dữ liệu. Vui lòng thử lại.");
            return data.data;
        }
    }
    static int Count(string text){
        int n;return int.TryParse(Regex.Match(text??"",@"\d+(?=集)").Value,out n)?n:1;
    }
    internal static object Browse(int category,int page,string topic,string query,int limit,bool translate){
        if(category<0||category>3||page<1||page>1000)throw new ArgumentException("Trang MangoTV không hợp lệ.");
        int channel=new[]{2,2,3,50}[category];
        bool filtered=query.Length>0||topic.Length>0;
        int offset=filtered?(page-1)*16:0;
        var items=new List<Movie>();
        bool more=false;
        var link=Regex.Match(query,@"^https://www\.mgtv\.com/b/(\d{1,14})/(\d{1,14})\.html(?:[?#].*)?$");
        if(link.Success){
            var detail=Episodes(link.Groups[1].Value,link.Value.Split('?','#')[0]);
            items.Add(new Movie{clipId=link.Groups[1].Value,playPartId=link.Groups[2].Value,
                title=Regex.Replace(detail[0].title??query,@"\s*第\d+集$",""),updateInfo="全"+detail.Count+"集"});
            query="";
        }else if(query.Length>0){
            // Search the configured sample across series, movies and anime.
            int[] channels={2,3,50};
            var pages=new List<Movie>[channels.Length];
            System.Threading.Tasks.Parallel.For(0,channels.Length,i=>{
                var part=new List<Movie>();
                int quota=limit/3+(i<limit%3?1:0);
                int batch=Math.Min(100,quota);
                for(int n=1;part.Count<quota;n++){
                    var data=Read<Listing>("https://pianku.api.mgtv.com/rider/list/pcweb/v3?channelId="+channels[i]+"&pn="+n+"&pc="+batch);
                    if(data.hitDocs==null||data.hitDocs.Count==0)break;
                    part.AddRange(data.hitDocs.Take(quota-part.Count));
                    if(!data.hasMore)break;
                }
                pages[i]=part;
            });
            items.AddRange(pages.SelectMany(x=>x));
        }else{
            int size=filtered?Math.Min(limit,100):16;
            for(int n=filtered?1:page;items.Count<(filtered?limit:16);n++){
                var data=Read<Listing>("https://pianku.api.mgtv.com/rider/list/pcweb/v3?channelId="+channel+"&pn="+n+"&pc="+size);
                if(data.hitDocs==null)throw new IOException("Không đọc được danh mục MangoTV.");
                items.AddRange(data.hitDocs);
                more=data.hasMore;
                if(!filtered||!more||data.hitDocs.Count==0||n>=5)break;
            }
        }
        var rows=items.Take(filtered?limit:16).Where(x=>Valid(x.clipId,x.Address)&&!string.IsNullOrEmpty(x.title))
            .GroupBy(x=>x.clipId).Select(x=>x.First()).ToList();
        var tags=rows.SelectMany(x=>x.kind??new string[0]).Distinct().ToList();
        if(topic.Length>0&&!tags.Contains(topic))tags.Add(topic);
        var labels=tags.Select(t=>new HongguoSeries{Title=t}).ToList();
        if(translate)VideoTitleTranslator.Translate(labels);
        var matched=rows.Where(x=>topic.Length==0||(x.kind??new string[0]).Contains(topic)).ToList();
        var names=matched.Select(x=>new HongguoSeries{Title=x.title}).ToList();
        if(translate)VideoTitleTranslator.Translate(names);
        var results=matched.Select((x,i)=>new {id=x.clipId,title=names[i].Title,original=x.title,
            address=x.Address,cover=(x.img??"").Replace("http://","https://"),story=x.story,
            episodes=Count(x.updateInfo),badge="MangoTV"+(string.IsNullOrEmpty(x.updateInfo)?"":" · "+x.updateInfo)})
            .Where(x=>query.Length==0||x.id==query||x.title.IndexOf(query,StringComparison.OrdinalIgnoreCase)>=0||
                       x.original.IndexOf(query,StringComparison.OrdinalIgnoreCase)>=0).ToList();
        return new {ok=true,series=results.Skip(offset).Take(16).ToArray(),hasNext=filtered?results.Count>offset+16:more,
            topics=new[]{new{slug="",label="Tất cả chủ đề"}}.Concat(tags.Select((t,i)=>new{slug=t,label=labels[i].Title})).ToArray()};
    }

    internal sealed class Episode {
        public int number; public string address,title; public double durationSeconds; public bool vip;
    }
    internal static List<Episode> Episodes(string id,string address){
        if(!Valid(id,address))throw new ArgumentException("Liên kết MangoTV không hợp lệ.");
        var result=new List<Episode>();
        var seen=new HashSet<string>();
        string vid=Path.GetFileNameWithoutExtension(address);
        for(int page=1;page<=100;page++){
            var data=Read<EpisodesReply>("https://pcweb.api.mgtv.com/episode/list?video_id="+vid+"&page="+page+"&size=50");
            int before=result.Count;
            foreach(var row in data.list??new List<Row>()){
                string url=Web+id+"/"+row.video_id+".html";
                if(row.isIntact!="1"||row.clip_id!=id||!Valid(id,url)||!seen.Add(url))continue;
                int seconds=0;
                foreach(var part in (row.time??"").Split(':')){
                    int n;if(!int.TryParse(part,out n)){seconds=0;break;}
                    seconds=seconds*60+n;
                }
                result.Add(new Episode{number=result.Count+1,address=url,title=row.t3,durationSeconds=seconds,vip=row.isvip=="1"});
            }
            if(page>=data.total_page)break;
            if(before==result.Count)throw new IOException("MangoTV không trả trang tập tiếp theo.");
        }
        if(result.Count==0)throw new IOException("Không có danh sách tập MangoTV.");
        return result;
    }
}