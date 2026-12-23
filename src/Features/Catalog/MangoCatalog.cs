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
        VerifyLength(path,expected);
    }
    internal static void VerifyLength(string path,double expected,bool roundedUp=false){
        using(var timeout=new System.Threading.CancellationTokenSource(TimeSpan.FromSeconds(20))){
            string probe=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"HongguoBridge","ffprobe.exe");
            string info=SpeechProcess.Execute(probe,new[]{"-v","error","-select_streams","v:0","-show_entries",
                "stream=duration","-of","default=nw=1:nk=1",path},timeout.Token);
            double actual;
            if(!double.TryParse(info.Trim(),System.Globalization.NumberStyles.Float,System.Globalization.CultureInfo.InvariantCulture,out actual)
                ||!(actual>0)||double.IsInfinity(actual))
                throw new IOException("Không đọc được thời lượng video.");
            // BiliBili lists a 15.2 s clip as 16 s. Only accept a fractional
            // difference within the same advertised whole second.
            if(actual+Math.Min(3,expected*0.02)<expected && !(roundedUp && Math.Ceiling(actual)==expected))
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
    sealed class Config {public List<Filter> listItems{get;set;}}
    sealed class Filter {public string eName{get;set;} public List<Tag> items{get;set;}}
    sealed class Tag {public string tagName{get;set;} public string tagId{get;set;}}
    static readonly Dictionary<string,string> Labels=new Dictionary<string,string>{
        {"爱情","Tình cảm"},{"都市","Đô thị"},{"青春","Thanh xuân"},{"奇幻","Kỳ ảo"},{"军旅","Quân đội"},
        {"武侠","Võ hiệp"},{"古装","Cổ trang"},{"科幻","Khoa học viễn tưởng"},{"竞技","Thi đấu"},{"传奇","Truyền kỳ"},
        {"家庭","Gia đình"},{"历史","Lịch sử"},{"仙侠","Tiên hiệp"},{"喜剧","Hài"},{"革命","Cách mạng"},
        {"悬疑","Bí ẩn"},{"民国","Dân quốc"},{"现实","Hiện thực"},{"乡村","Nông thôn"},{"权谋","Quyền mưu"},
        {"商战","Thương chiến"},{"逆袭","Nghịch tập"},{"年代剧","Phim thời kỳ"},{"神话","Thần thoại"},
        {"剧情","Chính kịch"},{"动作","Hành động"},{"战争","Chiến tranh"},{"冒险","Phiêu lưu"},{"搞笑","Hài"}
    };
    static string Label(string name){return Labels.ContainsKey(name)?Labels[name]:name;}
    static Dictionary<string,Dictionary<int,string>> Topics(int category,int channel){
        var channels=category==0?new[]{2,3,50}:new[]{channel};
        var sets=new Filter[channels.Length];
        System.Threading.Tasks.Parallel.For(0,channels.Length,i=>{
            var config=Read<Config>("https://pianku.api.mgtv.com/rider/config/channel/v1?allowedRC=1&platform=pcweb&_support=10000000&channelId="+channels[i]);
            sets[i]=config.listItems.FirstOrDefault(f=>f.eName=="kind");
        });
        var result=new Dictionary<string,Dictionary<int,string>>();
        for(int i=0;i<sets.Length;i++){
            if(sets[i]==null||sets[i].items==null)continue;
            foreach(var tag in sets[i].items){
                if(tag.tagId=="a1"||String.IsNullOrWhiteSpace(tag.tagName)||String.IsNullOrEmpty(tag.tagId))continue;
                var key=Label(tag.tagName.Trim());
                if(!result.ContainsKey(key))result[key]=new Dictionary<int,string>();
                result[key][channels[i]]=tag.tagId;
            }
        }
        return result;
    }
    internal static object Browse(int category,int page,string topic,string query,int limit,bool translate){
        if(category<0||category>3||page<1||page>1000)throw new ArgumentException("Trang MangoTV không hợp lệ.");
        int channel=new[]{2,2,3,50}[category];
        var filters=Topics(category,channel);
        if(topic.Length>0&&!filters.ContainsKey(topic))throw new ArgumentException("Chủ đề MangoTV không còn khả dụng.");
        bool filtered=query.Length>0;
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
            var selected=topic.Length>0?filters[topic]:new Dictionary<int,string>{{channel,"a1"}};
            // Each channel uses its own tag IDs. Keep a stable, round-robin order across pages.
            var list=selected.ToArray();
            var pages=new Listing[list.Length];
            int offsetInChannels=(page-1)*16;
            System.Threading.Tasks.Parallel.For(0,list.Length,i=>{
                int start=(offsetInChannels+list.Length-1-i)/list.Length;
                int count=(offsetInChannels+16+list.Length-1-i)/list.Length-start;
                var docs=new List<Movie>();
                bool next=false;
                for(int pn=start/16+1;docs.Count<count;pn++){
                    var part=Read<Listing>("https://pianku.api.mgtv.com/rider/list/pcweb/v3?platform=pcweb&channelId="+list[i].Key+
                        "&pn="+pn+"&pc=16&hudong=1&_support=10000000&area=a1&year=all&sort=all&chargeInfo=all&kind="+Uri.EscapeDataString(list[i].Value));
                    if(part.hitDocs==null)throw new IOException("Không đọc được danh mục MangoTV.");
                    docs.AddRange(part.hitDocs.Skip(pn==start/16+1?start%16:0));
                    next=part.hasMore||docs.Count>count;
                    if(!part.hasMore||part.hitDocs.Count==0)break;
                }
                pages[i]=new Listing{hitDocs=docs.Take(count).ToList(),hasMore=next};
            });
            for(int n=0;n<16;n++){
                var docs=pages[(offsetInChannels+n)%list.Length].hitDocs;
                if(docs.Count>n/list.Length)items.Add(docs[n/list.Length]);
            }
            more=pages.Any(d=>d.hasMore);
        }
        var rows=items.Take(filtered?limit:16).Where(x=>Valid(x.clipId,x.Address)&&!string.IsNullOrEmpty(x.title))
            .GroupBy(x=>x.clipId).Select(x=>x.First()).ToList();
        var matched=rows;
        var names=matched.Select(x=>new HongguoSeries{Title=x.title}).ToList();
        if(translate)VideoTitleTranslator.Translate(names);
        var results=matched.Select((x,i)=>new {id=x.clipId,title=names[i].Title,original=x.title,
            address=x.Address,cover=(x.img??"").Replace("http://","https://"),story=x.story,
            episodes=Count(x.updateInfo),badge="MangoTV"+(string.IsNullOrEmpty(x.updateInfo)?"":" · "+x.updateInfo)})
            .Where(x=>query.Length==0||x.id==query||x.title.IndexOf(query,StringComparison.OrdinalIgnoreCase)>=0||
                       x.original.IndexOf(query,StringComparison.OrdinalIgnoreCase)>=0).ToList();
        return new {ok=true,series=results.Skip(offset).Take(16).ToArray(),hasNext=filtered?results.Count>offset+16:more,
            topics=new[]{new{slug="",label="Tất cả chủ đề"}}.Concat(filters.Keys.Select(t=>new{slug=t,label=t})).ToArray()};
    }

    internal sealed class Episode {
        public int number,season,episode; public string address,title; public double durationSeconds; public bool vip;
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
