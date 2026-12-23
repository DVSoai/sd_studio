using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Net;
using System.Text.RegularExpressions;

internal sealed class HongguoTopic {
    public string Slug, Label;
    public override string ToString() { return Label; }
}

internal sealed class HongguoSeries {
    public string Title, Cover, Address;
    public int Episodes;
    public string[] Tags;
}

internal sealed class HongguoCatalogPage {
    public List<HongguoTopic> Topics=new List<HongguoTopic>();
    public List<HongguoSeries> Series=new List<HongguoSeries>();
    public bool HasNext;
}

internal sealed class HongguoEpisode {
    internal int Number;
    internal bool RequireFull;
    internal string Address;
    internal string Title;
    internal double DurationSeconds;
    public override string ToString() {return "Tập "+Number;}
}

internal static class HongguoCatalog {
    const string Origin="https://hongguoduanju.com";
    static readonly string[] Categories={"comic-drama","real-drama","ai-drama"};
    static readonly Regex Links=new Regex(@"<a\b(?<attrs>[^>]*?)>(?<body>.*?)</a\s*>",
        RegexOptions.IgnoreCase|RegexOptions.Singleline);
    static readonly Regex Pictures=new Regex(@"<img\b(?<attrs>[^>]*?)>",RegexOptions.IgnoreCase);
    static readonly Dictionary<string,string> TopicLabels=new Dictionary<string,string>{
        {"玄幻","Huyền huyễn"},{"剧情","Chính kịch"},{"奇幻","Kỳ ảo"},{"科幻","Khoa học viễn tưởng"},
        {"冒险","Phiêu lưu"},{"动作","Hành động"},{"综艺","Giải trí"},{"爱情","Tình cảm"},
        {"年代","Phim thời kỳ"},{"传奇","Truyền kỳ"},{"成长","Trưởng thành"},{"家庭","Gia đình"},
        {"家族","Gia tộc"},{"萌宝","Em bé"},{"悬疑","Bí ẩn"},{"惊悚","Giật gân"},{"恐怖","Kinh dị"},
        {"志怪","Chí quái"},{"古装","Cổ trang"},{"都市","Đô thị"},{"青春","Thanh xuân"},
        {"喜剧","Hài kịch"},{"灾难","Thảm họa"},{"战争","Chiến tranh"},{"魔幻","Ma huyễn"}
    };

    sealed class SearchResult {
        public bool more {get;set;}
        public List<SearchRow> rows {get;set;}
    }
    sealed class SearchRow {
        public string id {get;set;}
        public string title {get;set;}
        public string cover {get;set;}
        public int count {get;set;}
    }
    internal static HongguoCatalogPage Search(string query,int page,string folder) {
        if(page<1||page>50||query.Length>80)throw new ArgumentException("Hongguo hỗ trợ tối đa 80 ký tự và 50 trang.");
        Directory.CreateDirectory(folder);
        string output=Path.Combine(folder,"search-"+Guid.NewGuid().ToString("N")+".json");
        string tools=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"HongguoBridge");
        try {
            using(var timeout=new System.Threading.CancellationTokenSource(TimeSpan.FromSeconds(50))){
                SpeechProcess.Execute(Path.Combine(tools,"node.exe"),new[]{Path.Combine(tools,"search.cjs"),
                    Convert.ToBase64String(System.Text.Encoding.UTF8.GetBytes(query)),page.ToString(),output},
                    timeout.Token,info=>info.WorkingDirectory=tools);
            }
            var data=new System.Web.Script.Serialization.JavaScriptSerializer().Deserialize<SearchResult>(File.ReadAllText(output));
            if(data==null||data.rows==null)throw new IOException("Không đọc được kết quả Hongguo.");
            var result=new HongguoCatalogPage{HasNext=data.more&&page<50};
            foreach(var row in data.rows){
                if(!Regex.IsMatch(row.id??"",@"^\d{8,24}$")||String.IsNullOrWhiteSpace(row.title))continue;
                result.Series.Add(new HongguoSeries{Title=row.title,Address=Origin+"/detail?series_id="+row.id,
                    Cover=PublicCover(row.cover),Episodes=row.count,Tags=new string[0]});
            }
            return result;
        } catch(OperationCanceledException){throw new IOException("Tìm kiếm Hongguo quá thời gian chờ.");}
        catch(IOException e){throw new IOException("Không tìm được phim trên Hongguo. "+e.Message,e);}
        finally{if(File.Exists(output))File.Delete(output);}
    }

    internal static HongguoCatalogPage Read(int category,string topic,int page) {
        if(category<0 || category>=Categories.Length || page<1)throw new ArgumentOutOfRangeException();
        if(!String.IsNullOrEmpty(topic) && !Regex.IsMatch(topic,@"^[a-z0-9-]+$"))
            throw new ArgumentException("Chủ đề Hongguo không hợp lệ.");
        string root="/category/"+Categories[category];
        string path=String.IsNullOrEmpty(topic)?root:root+"/"+topic;
        string url=Origin+path+(page==1?"":"?page="+page);
        Func<HongguoCatalogPage> fetch=()=>Parse(ReadHtml(url),root,path,page);
        return page==1?CatalogDiskCache.FirstPage("hongguo\n"+url,fetch):fetch();
    }

    // The site and desktop paginate independently. Do not discard the remaining web rows.
    internal static HongguoCatalogPage DisplayPage(int category,string topic,int page){
        var first=Read(category,topic,1);
        int size=first.Series.Count;
        if(size==0)return first;
        int start=checked((page-1)*16),web=start/size+1,offset=start%size;
        var result=new HongguoCatalogPage{Topics=first.Topics};
        do{
            var data=web==1?first:Read(category,topic,web);
            int wanted=16-result.Series.Count;
            result.Series.AddRange(data.Series.Skip(offset).Take(wanted));
            result.HasNext=data.HasNext||data.Series.Count>offset+wanted;
            if(!data.HasNext||data.Series.Count==0)break;
            offset=0;web++;
        }while(result.Series.Count<16);
        return result;
    }

    internal static HongguoCatalogPage Parse(string html,string root,string path,int page) {
        var result=new HongguoCatalogPage();
        result.Topics.Add(new HongguoTopic{Slug="",Label="Tất cả chủ đề"});
        var seenTopics=new HashSet<string>(StringComparer.Ordinal);
        var seenSeries=new HashSet<string>(StringComparer.Ordinal);
        foreach(Match anchor in Links.Matches(html)) {
            string href=Attribute(anchor.Groups["attrs"].Value,"href");
            string body=anchor.Groups["body"].Value;
            if(href==path+"?page="+(page+1))result.HasNext=true;
            if(href.StartsWith(root+"/",StringComparison.Ordinal)) {
                string slug=href.Substring(root.Length+1);
                if(!Regex.IsMatch(slug,@"^[a-z0-9-]+$") || !seenTopics.Add(slug))continue;
                string name=Plain(body), translated;
                if(name.Length>0)result.Topics.Add(new HongguoTopic{Slug=slug,Label=TopicLabels.TryGetValue(name,out translated)?translated:name});
                continue;
            }
            if(!Regex.IsMatch(href,@"^/detail\?series_id=[0-9]{8,24}$") || !seenSeries.Add(href))continue;
            string title=TextWithClass(body,"p","pc-title-").FirstOrDefault();
            if(String.IsNullOrWhiteSpace(title))continue;
            string episodeText=TextWithClass(body,"p","pc-episode-").FirstOrDefault()??"";
            int count;
            Int32.TryParse(Regex.Match(episodeText,@"[0-9]+").Value,out count);
            string cover=Pictures.Matches(body).Cast<Match>().Select(match=>match.Groups["attrs"].Value)
                .OrderByDescending(attrs=>Attribute(attrs,"alt")==title)
                .Select(attrs=>PublicCover(Attribute(attrs,"src"))??PublicCover(Attribute(attrs,"data-src")))
                .FirstOrDefault(value=>value!=null);
            result.Series.Add(new HongguoSeries{Address=Origin+href,Title=title,Cover=PublicCover(cover),Episodes=count,
                Tags=TextWithClass(body,"span","pc-tag-text-").ToArray()});
        }
        if(result.Series.Count==0 && result.Topics.Count==1)
            throw new IOException("Hongguo chưa trả danh mục có thể đọc.");
        return result;
    }

    internal static List<HongguoEpisode> ReadEpisodes(HongguoSeries series) {
        if(!Regex.IsMatch(series.Address,@"^https://hongguoduanju\.com/detail\?series_id=[0-9]{8,24}$"))
            throw new ArgumentException("Địa chỉ bộ phim Hongguo không hợp lệ.");
        if(HongguoBridge.Available){
            string appTitle;
            var appRows=HongguoBridge.ListEpisodes(series.Address.Split('=')[1],out appTitle);
            series.Episodes=appRows.Count;
            if(!String.IsNullOrWhiteSpace(appTitle))series.Title=appTitle;
            return appRows;
        }
        var html=ReadHtml(series.Address);
        string id=series.Address.Split('=')[1];
        var rows=ParseEpisodes(html,id);
        if(rows.Count==0&&!html.Contains("accessible_episode_cnt")){
            html=PublicRender.Read(series.Address);
            rows=ParseEpisodes(html,id);
        }
        if(series.Episodes==0){
            int.TryParse(Regex.Match(html,@"""(?:numberOfEpisodes|episode_total_cnt|episode_cnt)""\s*:\s*(\d+)").Groups[1].Value,out series.Episodes);
            var name=Regex.Match(html,@"<title>([^<_]{1,140})").Groups[1].Value;
            if(name.Length>0)series.Title=WebUtility.HtmlDecode(name);
        }
        return rows;
    }

    internal static List<HongguoEpisode> ParseEpisodes(string html,string expected=null) {
        var episodes=new SortedDictionary<int,HongguoEpisode>();
        var seen=new HashSet<string>();
        int i=html.IndexOf("\"seriesDetail\"",StringComparison.Ordinal);
        string data=i<0?html:html.Substring(i,Math.Min(2097152,html.Length-i));
        var ids=new Dictionary<string,int>();
        string list=Regex.Match(data,@"""vid_list""\s*:\s*\[([^\]]*)\]").Groups[1].Value;
        int index=0,limit;
        foreach(Match item in Regex.Matches(list,@"""([^""]+)"""))ids[item.Groups[1].Value]=++index;
        if(!int.TryParse(Regex.Match(data,@"""accessible_episode_cnt""\s*:\s*(\d+)").Groups[1].Value,out limit))limit=int.MaxValue;
        foreach(Match anchor in Links.Matches(html)) {
            string attrs=anchor.Groups["attrs"].Value;
            string href=Attribute(attrs,"href");
            var match=Regex.Match(href,@"^(?:https://hongguoduanju\.com)?/player/([0-9]{8,24})(?:/([0-9]{1,24}|v1_[a-zA-Z0-9_-]{1,100}))?/?(?:[?#].*)?$");
            if(!match.Success || (expected!=null&&match.Groups[1].Value!=expected))continue;
            string video=match.Groups[2].Value;
            string url=Origin+"/player/"+match.Groups[1].Value+(video==""?"":"/"+video);
            if(!seen.Add(url))continue;
            int n;
            if(video!=""&&ids.Count>0){
                if(!ids.TryGetValue(video,out n))continue;
            } else {
                string text=Plain(anchor.Groups["body"].Value)+" "+Attribute(attrs,"title")+" "+Attribute(attrs,"aria-label")+" "+Attribute(attrs,"data-title");
                if(!int.TryParse(Regex.Match(text,@"(?<!\d)\d{1,5}(?!\d)").Value,out n))n=episodes.Count+1;
            }
            if(n<1||n>limit)continue;
            if(!episodes.ContainsKey(n)||video!="")episodes[n]=new HongguoEpisode{Number=n,Address=url};
        }
        return episodes.Values.ToList();
    }

    internal static double PublishedDuration(string html,string src) {
        foreach(Match block in Regex.Matches(html,@"<script\b[^>]*application/ld\+json[^>]*>(.*?)</script>",RegexOptions.IgnoreCase|RegexOptions.Singleline)){
            string data=block.Groups[1].Value.Replace("\\/","/");
            if(!data.Contains(src))continue;
            var durations=Regex.Matches(data,@"""duration""\s*:\s*""PT(?:(\d{1,3})H)?(?:(\d{1,4})M)?(?:(\d{1,6}(?:\.\d+)?)S)?""");
            if(durations.Count!=1)continue;
            var g=durations[0].Groups;
            double total=0;
            for(int i=1;i<=3;i++)
                total=total*60+(g[i].Success?double.Parse(g[i].Value,System.Globalization.CultureInfo.InvariantCulture):0);
            return total;
        }
        return 0;
    }

    internal static int CheckFull(string file,double expected){
        double duration;
        string ignored; return MeasureFull(file,expected,out duration,out ignored);
    }

    internal static string ReadVideoIdentity(Dictionary<string,object> info){
        // Embedded media tag only. Never pass this to the catalog or the network.
        object node;
        foreach(string name in new[]{"format","tags"}){
            if(info==null || !info.TryGetValue(name,out node))return null;
            info=node as Dictionary<string,object>;
        }
        if(info==null || !info.TryGetValue("comment",out node))return null;
        var match=Regex.Match(node as string ?? "",@"\Avid:([a-zA-Z0-9_-]{32})\z");
        return match.Success?match.Groups[1].Value:null;
    }

    internal static bool SameMedia(string reference,string candidate){
        return reference==null || String.Equals(reference,candidate,StringComparison.Ordinal);
    }

    static int MeasureFull(string file,double expected,out double videoSeconds,out string mediaId){
        videoSeconds=0;
        if(!(expected>0)||double.IsInfinity(expected))throw new IOException("Không xác minh được thời lượng tập do Hongguo công bố.");
        string json=SpeechProcess.Execute("ffprobe.exe",new[]{"-v","error","-protocol_whitelist","file","-show_entries",
            "stream=codec_type,duration,width,height:format_tags=comment","-of","json",file},System.Threading.CancellationToken.None);
        var info=new System.Web.Script.Serialization.JavaScriptSerializer().Deserialize<Dictionary<string,object>>(json);
        object value;
        mediaId=ReadVideoIdentity(info);
        var streams=info.TryGetValue("streams",out value)?value as System.Collections.IEnumerable:null;
        double tolerance=Math.Max(.8,Math.Min(3,expected*.02));
        int pixels=0;
        foreach(string type in new[]{"video","audio"}){
            double actual=0;
            if(streams!=null)foreach(var stream in streams.OfType<Dictionary<string,object>>()){
                double seconds;
                if(stream.TryGetValue("codec_type",out value)&&Convert.ToString(value)==type&&stream.TryGetValue("duration",out value)
                    &&double.TryParse(Convert.ToString(value),System.Globalization.NumberStyles.Float,System.Globalization.CultureInfo.InvariantCulture,out seconds)&&seconds>actual)
                {
                    actual=seconds;
                    if(type=="video" && stream.ContainsKey("width") && stream.ContainsKey("height"))
                        pixels=Math.Min(Convert.ToInt32(stream["width"]),Convert.ToInt32(stream["height"]));
                }
            }
            if(type=="video")videoSeconds=actual;
            if(actual<=0||Math.Abs(actual-expected)>tolerance)
                throw new IOException(String.Format("Hongguo trả {0} dài {1:0.0} giây, tập công bố {2:0.0} giây. Không lưu vào thư mục phim.",type=="video"?"hình":"tiếng",actual,expected));
        }
        if(pixels<=0)throw new IOException("Không xác minh được độ phân giải video.");
        return pixels;
    }

    // Some public player pages have no SEO preview. Require agreement between
    // the catalog, canonical URL, active episode, title and rendered player.
    // A public numeric player link may have a v1_ alias in the catalog.
    // Keep the catalog eligibility, canonical address, active number, title and clock checks.
    internal static int CatalogPlayerSeconds(string html,string address,IEnumerable<HongguoEpisode> episodes){
        var rows=episodes.ToList();
        var exact=rows.FirstOrDefault(e=>e.Address==address);
        if(exact!=null)return PlayerSeconds(html,address,exact.Number);
        var match=Regex.Match(address,@"\A(https://hongguoduanju\.com/player/\d{8,24}/)\d{19}\z");
        if(!match.Success)return 0;
        var active=Regex.Match(html,@"<span[^>]*\bpc-episode-text-active-[^>]*>\s*(\d+)\s*<").Groups[1].Value;
        int n;
        if(!int.TryParse(active,out n) || !rows.Any(e=>e.Number==n &&
            e.Address.StartsWith(match.Groups[1].Value+"v1_",StringComparison.Ordinal)))return 0;
        return PlayerSeconds(html,address,n);
    }

    internal static int PlayerSeconds(string html,string address,int number){
        if(number<1 || html.Contains("\"publicVideoSeo\""))return 0;
        var canonical=Regex.Match(html,@"<link\b[^>]*\brel=""canonical""[^>]*>",RegexOptions.IgnoreCase);
        if(Attribute(canonical.Value,"href")!=address)return 0;
        string vid=new Uri(address).Segments.Last();
        if(!Regex.IsMatch(html,@"""vid""\s*:\s*"""+Regex.Escape(vid)+@""""))return 0;
        string active=Regex.Match(html,@"<span[^>]*\bpc-episode-text-active-[^>]*>\s*(\d+)\s*<").Groups[1].Value;
        if(active!=number.ToString() || !Regex.IsMatch(html,@"<title>[^<]*第\s*"+number+@"\s*集"))return 0;
        var stamp=Regex.Match(html,@"<span\s+class=""time-duration"">\s*(?:(\d{1,2}):)?(\d{1,3}):([0-5]\d)\s*<");
        if(!stamp.Success)return 0;
        var g=stamp.Groups;
        int seconds=(g[1].Success?int.Parse(g[1].Value)*3600:0)+int.Parse(g[2].Value)*60+int.Parse(g[3].Value);
        return seconds>10?seconds:0;
    }

    // Only consider sources published for the current episode, never synthesize CDN URLs.
    internal static IEnumerable<string> PublishedVariants(string html,string item,int target){
        if(!Regex.IsMatch(item,@"\A[a-zA-Z0-9_-]{1,110}\z"))yield break;
        var paths=Regex.Matches(html,@"/video/public/"+Regex.Escape(item)+@"/([0-9]{2,4})p\.mp4(?=[""'])")
            .Cast<Match>().Select(m=>new {Height=int.Parse(m.Groups[1].Value),Path=m.Value})
            .Where(x=>DownloadPreferences.QualityIds.Contains(x.Height.ToString()))
            // Prefer the requested resolution, then the closest higher one. For best, rank highest first.
            .OrderBy(x=>x.Height<target ? 1 : 0)
            .ThenBy(x=>x.Height<target ? -x.Height : x.Height)
            .Select(x=>x.Path).Distinct();
        foreach(var path in paths)yield return path;
    }

    // Compare measured durations against the first complete file, not rounded page metadata.
    internal static bool CanUpgrade(int best,double reference,int candidate,double seconds){
        return PreferResolution(best,candidate,int.MaxValue) && SameDuration(best,reference,seconds);
    }

    static bool SameDuration(int best,double reference,double seconds){
        return best==0 || Math.Abs(reference-seconds)<=0.5;
    }

    // Match the closest source at or above the target, regardless of player order.
    internal static bool PreferResolution(int best,int candidate,int target){
        if(best<target)return candidate>best;
        return candidate>=target && candidate<best;
    }

    // Only inspect the current player. A picture or a second video may be unrelated.
    internal static IEnumerable<string> PlayerSources(string html){
        var video=Regex.Match(html,@"<video\b([^>]*)>(.*?)</video\s*>",RegexOptions.IgnoreCase|RegexOptions.Singleline);
        if(!video.Success)yield break;
        var seen=new HashSet<string>(StringComparer.Ordinal);
        var tags=new[]{video.Groups[1].Value}.Concat(
            Regex.Matches(video.Groups[2].Value,@"<source\b([^>]*)>",RegexOptions.IgnoreCase)
                .Cast<Match>().Select(m=>m.Groups[1].Value));
        foreach(string tag in tags){
            string type=Attribute(tag,"type").Split(';')[0].Trim();
            if(type.Length>0&&!type.Equals("video/mp4",StringComparison.OrdinalIgnoreCase))continue;
            Uri candidate;
            if(Uri.TryCreate(Attribute(tag,"src"),UriKind.Absolute,out candidate) && candidate.Scheme=="https" &&
                candidate.IsDefaultPort && candidate.UserInfo.Length==0 &&
                Regex.IsMatch(candidate.IdnHost,@"\Av[0-9]+-hgweb\.qznovelvod\.com\z",RegexOptions.IgnoreCase) &&
                seen.Add(candidate.AbsoluteUri))yield return candidate.AbsoluteUri;
        }
    }

    static void FetchFull(string html,string item,string[] players,string address,string path,double expected,string quality){
        int target;
        if(!int.TryParse(DownloadPreferences.NormalizeQuality(quality),out target))target=int.MaxValue;
        if(Regex.IsMatch(item??"",@"^\d{19}$") && HongguoBridge.Available){
            HongguoBridge.Download(item,path,expected,target==int.MaxValue?0:target);
            return;
        }
        int best=0;
        double reference=0;
        string referenceId=null;
        IOException failure=null;
        foreach(string source in players.Concat(PublishedVariants(html,item,target))){
            if(best==target)break;
            bool relative=source.StartsWith("/video/public/",StringComparison.Ordinal);
            if(relative && !PreferResolution(best,int.Parse(Path.GetFileNameWithoutExtension(source).TrimEnd('p')),target))continue;
            string temp=path+".candidate.mp4";
            try{
                string type=PublicCatalogHttp.Fetch(relative?Origin+source:source,temp,"video/mp4",relative,
                    512L*1024*1024,180,relative?address:null);
                ValidateMp4(temp,type);
                double seconds;
                string candidateId;
                int actual=MeasureFull(temp,expected,out seconds,out candidateId);
                if(!SameMedia(referenceId,candidateId))continue;
                if(PreferResolution(best,actual,target) && SameDuration(best,reference,seconds)){
                    if(best==0)File.Move(temp,path);
                    else File.Replace(temp,path,null);
                    if(best==0)reference=seconds;
                    if(referenceId==null)referenceId=candidateId;
                    best=actual;
                }
            }catch(IOException ex){failure=relative?ex:new IOException("Không tải hoặc xác minh được tập đầy đủ từ trình phát Hongguo.");}
            finally{File.Delete(temp);}
        }
        if(best==0)throw failure??new IOException("Hongguo chưa cung cấp video đầy đủ phù hợp.");
    }

    internal static void DownloadEpisode(string address,string path,bool requireFull,string quality,Action<string> report=null) {
        var appEpisode=Regex.Match(address??"",@"^https://hongguoduanju\.com/player/\d{8,24}/(\d{19})/?$");
        if(requireFull && appEpisode.Success && HongguoBridge.Available){
            int height;
            if(!int.TryParse(DownloadPreferences.NormalizeQuality(quality),out height))height=0;
            HongguoBridge.Download(appEpisode.Groups[1].Value,path,-1,height,report);
            return;
        }
        string html=null,src=null;
        string[] players=new string[0];
        // The rendered player can switch from a short SEO preview to a full rendition.
        for(int attempt=0;attempt<(requireFull?2:1);attempt++){
            try { html=PublicRender.Render(address,attempt>0); }
            catch(IOException) {
                if(!requireFull || attempt>0)throw;
                continue;
            }
            src=Attribute(Regex.Match(html,@"<video\b([^>]*)>",RegexOptions.IgnoreCase).Groups[1].Value,"src");
            if(!requireFull)break;
            if(!html.Contains("\"publicVideoSeo\"") && !Regex.IsMatch(html,@"class=""time-duration"">\s*\d+:\d+"))continue;
            players=PlayerSources(html).Take(8).ToArray();
            if(players.Length>0)break;
        }
        if(!src.StartsWith("/video/public/")&&!src.StartsWith(Origin+"/video/public/"))
            src=Regex.Match(html,@"""contentUrl""\s*:\s*""(https://hongguoduanju\.com/video/public/[^""]+)""").Groups[1].Value;
        if(src.StartsWith(Origin+"/",StringComparison.Ordinal))src=src.Substring(Origin.Length);
        var media=Regex.Match(src,@"\A/video/public/([a-zA-Z0-9_-]{1,110})/[0-9]+p\.mp4\z");
        string[] parts=new Uri(address).AbsolutePath.Trim('/').Split('/');
        string seo=Regex.Match(html,@"""publicVideoSeo""\s*:\s*\{([^{}]{1,16000})\}").Groups[1].Value;
        if(requireFull && players.Length>0 && parts.Length==3 && !html.Contains("\"publicVideoSeo\"")){
            var series=new HongguoSeries{Address=Origin+"/detail?series_id="+parts[1]};
            int seconds=CatalogPlayerSeconds(html,address,ReadEpisodes(series));
            if(seconds==0)throw new IOException("Không xác nhận được tập và thời lượng từ danh sách công khai Hongguo.");
            FetchFull(html,parts[2],players,address,path,seconds,quality);
            return;
        }
        if(!Regex.IsMatch(seo,@"""available""\s*:\s*true\b")||
            Regex.Match(seo,@"""seriesId""\s*:\s*""(\d+)""").Groups[1].Value!=parts[1])
            throw new IOException("Hongguo chưa xác nhận video công khai cho tập này.");
        if(!media.Success || Regex.Match(seo,@"""itemId""\s*:\s*""([^""]+)""").Groups[1].Value!=media.Groups[1].Value || (parts.Length==3&&parts[2]!=media.Groups[1].Value))
            throw new IOException("Trang Hongguo chưa cung cấp MP4 công khai đúng tập này.");
        if(requireFull){
            double expected=PublishedDuration(html,src);
            if(expected<=0)throw new IOException("Trang phát thiếu thời lượng để kiểm tra tập đầy đủ.");
            try { FetchFull(html,media.Groups[1].Value,players,address,path,expected,quality); }
            catch(IOException) {
                // The numbered page may only carry a 10 s trailer. Use the series landing page
                // only if the public catalog explicitly identifies it as episode one.
                if(File.Exists(path) || parts.Length!=3 || !Regex.IsMatch(parts[2],@"^\d{19}$") ||
                    !Regex.IsMatch(html,@"<title>[^<]*第\s*1\s*集") ||
                    !Regex.IsMatch(html,@"<span[^>]*\bpc-episode-text-active-[^>]*>\s*1\s*<"))throw;
                var home=Origin+"/player/"+parts[1];
                var firstPage=new HongguoSeries{Address=Origin+"/detail?series_id="+parts[1]};
                if(!ReadEpisodes(firstPage).Any(e=>e.Number==1 && e.Address==home))throw;
                string alternate=path+"."+Guid.NewGuid().ToString("N")+".mp4";
                try {
                    DownloadEpisode(home,alternate,true,quality);
                    CheckFull(alternate,expected);
                    File.Move(alternate,path);
                } finally { File.Delete(alternate); }
            }
            return;
        }
        string type=PublicCatalogHttp.Fetch(Origin+src,path,"video/mp4",true,512L*1024*1024,180,address);
        ValidateMp4(path,type);
    }

    static void ValidateMp4(string path,string type){
        using(var input=File.OpenRead(path)){
            var header=new byte[12];
            if(!type.StartsWith("video/mp4",StringComparison.OrdinalIgnoreCase)||input.Read(header,0,12)!=12||
                System.Text.Encoding.ASCII.GetString(header,4,4)!="ftyp")throw new IOException("Tệp Hongguo không phải MP4 hợp lệ.");
        }

    }

    static IEnumerable<string> TextWithClass(string body,string tag,string prefix) {
        foreach(Match item in Regex.Matches(body,"<"+tag+@"\b(?<attrs>[^>]*?)>(?<text>.*?)</"+tag+">",RegexOptions.Singleline))
            if(Attribute(item.Groups["attrs"].Value,"class").Split(' ').Any(name=>name.StartsWith(prefix,StringComparison.Ordinal)))
                yield return Plain(item.Groups["text"].Value);
    }

    static string Attribute(string attrs,string key) {
        return WebUtility.HtmlDecode(Regex.Match(attrs,@"(?:^|\s)"+key+@"\s*=\s*[""']([^""']*)[""']",RegexOptions.IgnoreCase).Groups[1].Value);
    }

    static string Plain(string html) {
        return Regex.Replace(WebUtility.HtmlDecode(Regex.Replace(html,"<[^>]*>"," ")),@"\s+"," ").Trim();
    }

    static string PublicCover(string address) {
        Uri uri;
        if(!Uri.TryCreate(address,UriKind.Absolute,out uri) || uri.Scheme!="https" || !uri.IsDefaultPort || uri.UserInfo.Length!=0)
            return null;
        return uri.IdnHost.EndsWith(".byteimg.com",StringComparison.OrdinalIgnoreCase)?uri.AbsoluteUri:null;
    }

    static string ReadHtml(string address) {
        const int max=2097152;
        string file=Path.Combine(Path.GetTempPath(),"rinachi-hongguo-"+Guid.NewGuid().ToString("N")+".html");
        try {
            string type=PublicCatalogHttp.Fetch(address,file,"text/html",false,max,22);
            if(!type.StartsWith("text/html",StringComparison.OrdinalIgnoreCase)||new FileInfo(file).Length>max)
                throw new IOException("Hongguo trả nội dung danh mục không hợp lệ.");
            return File.ReadAllText(file);
        } finally {File.Delete(file);}
    }
}
