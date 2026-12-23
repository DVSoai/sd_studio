using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading.Tasks;
using System.Web.Script.Serialization;

internal static class PlatformVideo {
    internal static readonly string[] Sources={"Hongguo","Huolong","MangoTV","WeTV","iQIYI","DramaBox","Anime","BiliBili","Douyin","Xiaohongshu"};

    static string ToolLocation {
        get {
            string project=Path.GetFullPath(Path.Combine(AppDomain.CurrentDomain.BaseDirectory,@"..\.."));
            return Path.Combine(project,"tools","yt-dlp.exe");
        }
    }

    internal static string SourceOf(string value) {
        Uri uri;
        if(!Uri.TryCreate(value,UriKind.Absolute,out uri)||uri.Scheme!="https"||!uri.IsDefaultPort||uri.UserInfo.Length!=0)return null;
        string domain=uri.IdnHost;
        if(Regex.IsMatch(value,@"^https://www\.tvmaze\.com/shows/[1-9]\d{0,8}\?season=[1-9]\d{0,8}&episode=[1-9]\d{0,8}\z"))return "Phim truyền hình";
        if(Regex.IsMatch(value,@"^https://hianime\.fm/watch/[A-Za-z0-9_-]+-\d+\?ep=\d+&number=\d+(?:\.\d+)?&mode=(?:sub|dub)\z"))return "Anime";
        if(Host(domain,"hainanyuyue.com"))return "Manju";
        if(domain=="hongguoduanju.com" && Regex.IsMatch(uri.AbsolutePath,@"^/player/[0-9]{8,24}(?:/(?:[0-9]{1,24}|v1_[a-zA-Z0-9_-]{1,100}))?/?$"))return "Hongguo";
        if(Regex.IsMatch(value,@"^https://www\.dramaboxdb\.com/vi/ep/[0-9]{1,20}_[^/?#]+/[0-9]{1,20}(?:_[^/?#]*)?\z"))return "DramaBox";
        if(domain=="www.iq.com" && Regex.IsMatch(value,@"^https://www\.iq\.com/play/(?:[\w%-]+-)?[a-z0-9]{6,24}(?:\?(?:r_series=[a-z0-9]{6,24}|lang=[A-Za-z_]+))?\z"))return "iQIYI";
        if(domain=="wetv.vip" && Regex.IsMatch(value,@"^https://wetv\.vip/en/play/[a-z0-9]{8,24}/[a-z0-9]{8,24}\z"))return "WeTV";
        if(domain=="www.mgtv.com" && Regex.IsMatch(value,@"^https://www\.mgtv\.com/b/[0-9]{1,14}/[0-9]{1,14}\.html$"))return "MangoTV";
        if(domain=="v.qq.com" && Regex.IsMatch(uri.AbsolutePath,@"^/x/cover/[A-Za-z0-9]{15}/[A-Za-z0-9]{11}\.html$"))return "Huolong";
        if(Host(domain,"bilibili.com")||Host(domain,"bilibili.tv")||Host(domain,"b23.tv"))return "BiliBili";
        if(Host(domain,"douyin.com")||Host(domain,"iesdouyin.com"))return "Douyin";
        if(Host(domain,"xiaohongshu.com")||Host(domain,"xhslink.com")||Host(domain,"rednote.com"))return "Xiaohongshu";
        return PublicSource(domain);
    }

    static readonly Dictionary<string,string> PublicHosts=new Dictionary<string,string>{
        {"facebook.com","Facebook"},{"fb.watch","Facebook"},{"fb.com","Facebook"},
        {"tiktok.com","TikTok"},{"youtube.com","YouTube"},{"youtu.be","YouTube"},
        {"instagram.com","Instagram"},{"twitter.com","X"},{"x.com","X"},{"vimeo.com","Vimeo"},
        {"dailymotion.com","Dailymotion"},{"dai.ly","Dailymotion"},{"kuaishou.com","Kuaishou"},
        {"weibo.com","Weibo"},{"weibo.cn","Weibo"},{"youku.com","Youku"},{"reddit.com","Reddit"},
        {"twitch.tv","Twitch"},{"pinterest.com","Pinterest"},{"pin.it","Pinterest"},
        {"rumble.com","Rumble"},{"nicovideo.jp","Niconico"},{"acfun.cn","AcFun"}
    };
    static string PublicSource(string host){
        foreach(var pair in PublicHosts)if(Host(host,pair.Key))return pair.Value;
        return null;
    }
    internal static object ScanLinks(string url,int limit,bool translate){
        string source=SourceOf(url);
        if(source==null||!PublicHosts.ContainsValue(source))
            throw new ArgumentException("Chưa nhận diện được kênh hoặc danh sách công khai này.");
        string raw;
        if(source=="Facebook" && Regex.IsMatch(new Uri(url).GetLeftPart(UriPartial.Path),@"\Ahttps://(?:www\.)?facebook\.com/[a-zA-Z0-9._-]+/(?:videos|reels)/?\z")){
            string dir=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"HongguoBridge");
            using(var timeout=new System.Threading.CancellationTokenSource(TimeSpan.FromSeconds(100))){
                raw=SpeechProcess.Execute(Path.Combine(dir,"node.exe"),
                    new[]{Path.Combine(dir,"facebook.cjs"),new Uri(url).GetLeftPart(UriPartial.Path),limit.ToString()},timeout.Token);
            }
        }else raw=Run("--yes-playlist --flat-playlist --skip-download --dump-json --playlist-end "+limit+" -- "+Quote(url),150);
        var json=new JavaScriptSerializer{MaxJsonLength=8388608};
        var seen=new HashSet<string>();
        var clips=new List<Dictionary<string,object>>();
        var names=new List<HongguoSeries>();
        foreach(string line in raw.Split(new[]{'\r','\n'},StringSplitOptions.RemoveEmptyEntries)){
            var item=json.Deserialize<Dictionary<string,object>>(line);
            string link=Value(item,"webpage_url");
            if(SourceOf(link)!=source)link=Value(item,"url");
            if(SourceOf(link)!=source||!seen.Add(link))continue;
            string cover=Value(item,"thumbnail");
            object thumbs;
            if(cover==""&&item.TryGetValue("thumbnails",out thumbs)&&thumbs is System.Collections.IEnumerable)
                foreach(var t in ((System.Collections.IEnumerable)thumbs).OfType<Dictionary<string,object>>()){
                    cover=Value(t,"url");if(cover.StartsWith("https://"))break;
                }
            if(!cover.StartsWith("https://"))cover="";
            double duration;
            double.TryParse(Value(item,"duration"),out duration);
            int sec=(int)Math.Max(0,Math.Min(864000,duration));
            string title=Value(item,"title");
            if(title=="")title=source+" · "+Value(item,"id");
            names.Add(new HongguoSeries{Title=title});
            clips.Add(new Dictionary<string,object>{{"source",source},{"id",link},{"address",link},
                {"original",title},{"cover",cover},{"duration",sec},{"badge",sec>0?(sec/60).ToString("00")+":"+(sec%60).ToString("00"):source}});
            if(clips.Count>=limit)break;
        }
        if(clips.Count==0)throw new IOException("Không tìm thấy video công khai có thể đọc từ nguồn này.");
        if(translate)VideoTitleTranslator.Translate(names);
        for(int i=0;i<clips.Count;i++)clips[i]["title"]=names[i].Title;
        return new {ok=true,series=clips,hasNext=false};
    }

    static bool Host(string host,string domain) {
        return host.Equals(domain,StringComparison.OrdinalIgnoreCase)||host.EndsWith("."+domain,StringComparison.OrdinalIgnoreCase);
    }

    static bool IsDirectVideo(string url) {
        Uri uri;
        if(!Uri.TryCreate(url,UriKind.Absolute,out uri))return false;
        return new[]{".mp4",".webm",".mov",".mkv",".ogv"}.Contains(Path.GetExtension(uri.AbsolutePath),StringComparer.OrdinalIgnoreCase);
    }

    internal static bool CanHandle(string url) {
        return SourceOf(url)!=null && !IsDirectVideo(url);
    }

    static string Run(string arguments,int seconds,Action<string> report=null) {
        if(!File.Exists(ToolLocation))throw new FileNotFoundException("Thiếu yt-dlp.exe trong thư mục tools của project.");
        const string standard="--ignore-config --no-plugin-dirs --no-cache-dir --no-js-runtimes --no-remote-components --no-cookies --no-cookies-from-browser --no-playlist --color never --encoding utf-8 --socket-timeout 15 --retries 1 ";
        var start=new ProcessStartInfo(ToolLocation,standard+arguments){
            UseShellExecute=false,CreateNoWindow=true,RedirectStandardError=true,RedirectStandardOutput=true,
            StandardErrorEncoding=Encoding.UTF8,StandardOutputEncoding=Encoding.UTF8
        };
        if(arguments.Contains("https://www.iq.com/play/")){
            string tools=Path.GetDirectoryName(ToolLocation);
            if(!File.Exists(Path.Combine(tools,"phantomjs.exe")))throw new IOException("Thiếu công cụ đọc video iQIYI trong thư mục tools.");
            // Keep Qt host paths and the test platform out of the standalone reader.
            foreach(string key in new[]{"QT_QPA_PLATFORM","QT_PLUGIN_PATH","QT_QPA_PLATFORM_PLUGIN_PATH"})
                start.EnvironmentVariables.Remove(key);
            start.EnvironmentVariables["PATH"]=tools+";"+start.EnvironmentVariables["PATH"];
        }
        using(var process=Process.Start(start)) {
            Task<string> output=report==null?process.StandardOutput.ReadToEndAsync():Task.Run(async ()=>{
                string line;
                while((line=await process.StandardOutput.ReadLineAsync())!=null)
                    if(line.StartsWith("SD_PROGRESS "))report(line.Substring(12));
                return "";
            });
            Task<string> error=process.StandardError.ReadToEndAsync();
            if(!process.WaitForExit(seconds*1000)){
                process.Kill();process.WaitForExit();
                throw new IOException("Nguồn video không phản hồi trong thời gian chờ.");
            }
            if(process.ExitCode!=0){
                string text=error.GetAwaiter().GetResult().Trim();
                if(text.Length>1200)text=text.Substring(text.Length-1200);
                throw new IOException(text.Length==0?"Nguồn video chưa trả tệp công khai.":text);
            }
            return output.GetAwaiter().GetResult();
        }
    }

    internal static string BiliIds(string query,int offset,int count,bool profile) {
        int end=offset+count;
        string target=profile?query:"bilisearch"+end+":"+query;
        string rows=Run("--yes-playlist --flat-playlist --skip-download --dump-json --playlist-items "+
            (offset+1)+":"+end+" -- "+Quote(target),42);
        return String.Join(",",Parse(rows,"BiliBili").Select(x=>new Uri(x.Uri).AbsolutePath.TrimEnd('/').Split('/').Last()));
    }

    internal static List<CatalogEntry> Lookup(string source,string input,int page) {
        if(page<1 || page>10)throw new ArgumentOutOfRangeException("page");
        if(string.IsNullOrWhiteSpace(input)||input.Length>300)throw new ArgumentException("Nhập tối đa 300 ký tự.");
        string kind=SourceOf(input);
        if(kind!=null) {
            if(kind!=source)throw new ArgumentException("Liên kết không thuộc nguồn đã chọn.");
            return Parse(Run("--skip-download --dump-json -- "+Quote(input),45),source);
        }
        if(source!="BiliBili")throw new ArgumentException("Nguồn này nhận liên kết video công khai.");
        if(Uri.IsWellFormedUriString(input,UriKind.Absolute))throw new ArgumentException("Liên kết BiliBili không hợp lệ.");
        int start=(page-1)*12+1;
        int end=page*12;
        string expression="bilisearch"+end+":"+input;
        return Parse(Run("--yes-playlist --flat-playlist --skip-download --dump-json --playlist-items "+
            start+":"+end+" -- "+Quote(expression),55),source);
    }

    static List<CatalogEntry> Parse(string output,string source) {
        var json=new JavaScriptSerializer{MaxJsonLength=4194304};
        var results=new List<CatalogEntry>();
        foreach(string line in output.Split(new[]{'\r','\n'},StringSplitOptions.RemoveEmptyEntries)){
            var entry=json.Deserialize<Dictionary<string,object>>(line);
            string url=Value(entry,"webpage_url");
            if(SourceOf(url)!=source)url=Value(entry,"url");
            string id=Value(entry,"id");
            if(source=="BiliBili" && SourceOf(url)!=source){
                Uri page;
                if(Uri.TryCreate(url,UriKind.Absolute,out page) &&
                   Host(page.IdnHost,"bilibili.com") && page.IsDefaultPort && page.UserInfo.Length==0){
                    var key=Regex.Match(page.AbsolutePath,@"^/video/(BV[0-9A-Za-z]{10}|av[0-9]+)/?$");
                    if(key.Success)url="https://www.bilibili.com/video/"+key.Groups[1].Value+"/";
                }
                if(SourceOf(url)!=source && Regex.IsMatch(id,@"^(?:BV[0-9A-Za-z]{10}|av[0-9]+|[0-9]+)$"))
                    url="https://www.bilibili.com/video/"+(char.IsDigit(id[0])?"av":"")+id+"/";
            }
            if(SourceOf(url)!=source || results.Any(item=>item.Uri==url))continue;
            string title=Value(entry,"title");
            if(title.Length==0)title=id.Length>0?id:new Uri(url).AbsolutePath;
            string cover=Value(entry,"thumbnail");
            Uri image;
            if(source=="BiliBili" && Uri.TryCreate(cover,UriKind.Absolute,out image) && image.Scheme=="http" &&
                image.UserInfo.Length==0 && image.IsDefaultPort && Host(image.IdnHost,"hdslb.com"))
                cover=new UriBuilder(image){Scheme="https",Port=-1}.Uri.AbsoluteUri;
            results.Add(new CatalogEntry{Title=title,Detail=source,Uri=url,Cover=cover});
        }
        return results;
    }

    static string Value(Dictionary<string,object> data,string key) {
        object value;
        return data!=null && data.TryGetValue(key,out value)?Convert.ToString(value):"";
    }

    internal static void Download(string url,string output) {
        Download(url,output,DownloadPreferences.Quality);
    }

    internal static void Download(string url,string output,string quality,bool requireFull=false,double expected=0,Action<string> report=null) {
        if(!CanHandle(url))throw new ArgumentException("Cần liên kết video công khai thuộc nguồn hỗ trợ.");
        if(File.Exists(output))throw new IOException("Hãy chọn tên tệp mới.");
        string targetFolder=Path.GetDirectoryName(Path.GetFullPath(output));
        string stage=Path.Combine(targetFolder,".rinachi-video-"+Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(stage);
        try {
            string format="bv*+ba/b";
            if(SourceOf(url)=="MangoTV"){
                int height;
                if(int.TryParse(DownloadPreferences.NormalizeQuality(quality),out height))
                    format=String.Join("/",new[]{2160,1440,1080,720,576,540,480,360,270}.Where(n=>n<=height)
                        .Select(n=>"b[format_note*="+n+"P]").Concat(new[]{"b"}));
            }
            string result=Path.Combine(stage,"result.mp4");
            if(SourceOf(url)=="Hongguo")HongguoCatalog.DownloadEpisode(new Uri(url).GetLeftPart(UriPartial.Path),result,requireFull,quality,report);
            else if(SourceOf(url)=="Douyin"||SourceOf(url)=="Xiaohongshu")expected=ShortVideoCatalog.Download(url,quality,stage,report);
            else if(SourceOf(url)=="Phim truyền hình")expected=ExpandedCatalog.TV.DownloadTV(url,quality,stage,report);
            else try {
                bool drama=SourceOf(url)=="DramaBox";
                bool anime=SourceOf(url)=="Anime";
                string media=anime?ExpandedCatalog.Anime.ResolveAnime(url):drama?ExpandedCatalog.Drama.Resolve(url,ref expected):url;
                bool wetv=SourceOf(url)=="WeTV";
                string plugins=wetv?"--plugin-dirs "+Quote(Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"VideoPlugins"))+" --abort-on-unavailable-fragments --concurrent-fragments 4 ":"";
                bool iq=SourceOf(url)=="iQIYI";
                if(iq)plugins="--abort-on-unavailable-fragments --concurrent-fragments 4 ";
                if(drama)plugins="--abort-on-unavailable-fragments --referer https://www.dramaboxdb.com/ ";
                if(anime)plugins="--abort-on-unavailable-fragments --referer https://zokoanime.video/ ";
                if(SourceOf(url)=="BiliBili")plugins="--abort-on-unavailable-fragments ";
                if(PublicSource(new Uri(url).IdnHost)!=null)plugins="--abort-on-unavailable-fragments ";
                Run(plugins+"--ffmpeg-location "+Quote(Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"HongguoBridge"))+" "+(report==null?"--no-progress ":"--newline --progress --progress-delta 0.25 --progress-template "+Quote("download:SD_PROGRESS %(progress._percent_str)s %(progress._speed_str)s")+" ")+"-f "+Quote(format)+" -S "+Quote(DownloadPreferences.FormatSort(quality))+
                    " --merge-output-format mp4 --remux-video mp4 "+
                    "--paths "+Quote(stage)+" --output \"result.%(ext)s\" -- "+Quote(media),600,report);
            } catch(IOException error) {
                if(!BiliPublicMp4.CanUse(url) ||
                    !Regex.IsMatch(error.Message,@"unable to download video data|requested format is not available|fragment .*not found|connection reset|timed out|incomplete read",RegexOptions.IgnoreCase))throw;
                File.Delete(result);
                BiliPublicMp4.Download(url,result,quality);
            }
            if(!File.Exists(result)||new FileInfo(result).Length==0)throw new IOException("Nguồn chưa cấp được video để xuất MP4.");
            if(SourceOf(url)=="MangoTV")MangoCatalog.Verify(url,result,expected);
            if(SourceOf(url)=="BiliBili" || (PublicSource(new Uri(url).IdnHost)!=null && expected>0))MangoCatalog.VerifyLength(result,expected,true);
            else if(SourceOf(url)=="Douyin"||SourceOf(url)=="Xiaohongshu"||SourceOf(url)=="Phim truyền hình"||SourceOf(url)=="Anime"||SourceOf(url)=="DramaBox"||SourceOf(url)=="WeTV"||SourceOf(url)=="iQIYI")MangoCatalog.VerifyLength(result,expected);
            File.Move(result,output);
        } finally {
            foreach(string file in Directory.GetFiles(stage))File.Delete(file);
            Directory.Delete(stage);
        }
    }

    static string Quote(string value) {
        if(value.IndexOfAny(new[]{'"','\r','\n','\0'})>=0 || value.EndsWith("\\",StringComparison.Ordinal))
            throw new ArgumentException("Tham số có ký tự không hợp lệ.");
        return "\""+value+"\"";
    }
}





