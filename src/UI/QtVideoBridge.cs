using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using System.Web.Script.Serialization;

// File based requests let the Qt process use the same catalog and queue data as
// the existing application without depending on the installed original program.
internal static class QtVideoBridge {
    static readonly JavaScriptSerializer Json=new JavaScriptSerializer{MaxJsonLength=10485760};
    static string Value(Dictionary<string,object> request,string key) {
        object value;
        return request.TryGetValue(key,out value)&&value!=null?Convert.ToString(value):"";
    }
    static int Number(Dictionary<string,object> request,string key,int fallback) {
        int value;
        return int.TryParse(Value(request,key),out value)?value:fallback;
    }
    static string Setting(string key) {
        string file=Path.Combine(StateFolder(),key+".txt");
        return File.Exists(file)?File.ReadAllText(file).Trim():"";
    }
    static int BoundedSetting(string key,int fallback,int maximum) {
        int n;
        return int.TryParse(Setting(key),out n)&&n>=1&&n<=maximum?n:fallback;
    }
    static int Parallelism {get{return BoundedSetting("video-parallel",3,10);}}
    static int ScanLimit {get{return BoundedSetting("video-scan-limit",100,500);}}
    static bool TranslateTitles {get{return Setting("video-translate-titles")!="0";}}
    static string Quality {get{return DownloadPreferences.NormalizeQuality(Setting(DownloadPreferences.QualityKey));}}
    static void SaveSetting(string key,string value) {
        LibraryPage.SaveFolder(Path.Combine(StateFolder(),key+".txt"),value);
    }
    // Held by the worker through the final queue save. Windows releases the
    // handle even when the worker is killed. Readers can still see progress.
    static FileStream QueueLease(string action) {
        if(action!="queue" && !action.StartsWith("queue-") && action!="download-next" && action!="links-add" && action!="links-plan")return null;
        string folder=StateFolder();
        Directory.CreateDirectory(folder);
        // A simultaneous status refresh may briefly own the lease after planning.
        for(int attempt=0;;attempt++)try {
            return File.Open(Path.Combine(folder,"film-queue.lock"),FileMode.OpenOrCreate,FileAccess.ReadWrite,FileShare.None);
        } catch(IOException e) {
            if((e.HResult&65535)!=32)throw;
            if(action=="queue")return null;
            if(attempt<12){System.Threading.Thread.Sleep(40);continue;}
            throw new IOException("Hàng đợi đang được xử lý. Vui lòng chờ tập hiện tại hoàn tất.");
        }
    }
    static List<StudioClone.VideoTransfer> LoadJobs(string path,bool recover=true) {
        var jobs=StudioClone.RestoreFilmQueue(path,false);
        if(recover)foreach(var job in jobs.Where(j=>j.Status=="Đang tải")) {
            // Downloads publish their final path only after the transfer is complete.
            if(File.Exists(job.Path) && new FileInfo(job.Path).Length>0)job.Status="Hoàn tất";
            else job.Status="Đã dừng";
            job.Error="";
        }
        return jobs;
    }
    internal static void Run(string requestPath,string responsePath) {
        object result;
        string action="";
        try {
            if(new FileInfo(requestPath).Length>2097152)throw new InvalidDataException("Yêu cầu Qt quá lớn.");
            var request=Json.Deserialize<Dictionary<string,object>>(File.ReadAllText(requestPath));
            if(request==null)throw new InvalidDataException("Yêu cầu Qt không hợp lệ.");
            action=Value(request,"action");
            if(action.EndsWith("-page"))WriteLog("Đang lấy danh sách video...");
            using(var lease=QueueLease(action))
            switch(action) {
                case "translate-search": {
                    string query=Value(request,"query").Trim();
                    if(query.Length==0)throw new ArgumentException("Nhập tên phim để dịch.");
                    result=new {ok=true,query=VideoTitleTranslator.TranslateSearch(query)};
                    break;
                }
                case "hongguo-page": {
                    string query=Value(request,"query").Trim();
                    var page=FindHongguo(Number(request,"category",0),Value(request,"topic"),Number(request,"page",1),query);
                    WriteLog("Hồng Quả · "+page.Series.Count+" phim.");
                    result=new {ok=true,hasNext=page.HasNext,
                        topics=page.Topics.Select(t=>new {slug=t.Slug,label=t.Label}).ToArray(),
                        series=page.Series.Select(s=>new {id=SeriesId(s.Address),title=s.Title,cover=s.Cover,
                            address=s.Address,episodes=s.Episodes,tags=s.Tags}).ToArray()};
                    break;
                }
                case "bili-page":
                    result=BiliCatalog.Browse(Value(request,"query").Trim(),Number(request,"category",0),Number(request,"page",1),
                        ScanLimit,TranslateTitles,Value(request,"scan")=="True");
                    WriteLog("BiliBili · Đã quét danh sách video.");
                    break;
                case "xhs-page":
                    result=ShortVideoCatalog.Browse(Number(request,"category",0),Value(request,"query").Trim(),Number(request,"skip",0),ScanLimit,TranslateTitles,true);
                    WriteLog("Xiaohongshu · Đã quét danh sách video.");
                    break;
                case "douyin-page":
                    result=ShortVideoCatalog.Browse(Number(request,"category",0),Value(request,"query").Trim(),Number(request,"skip",0),ScanLimit,TranslateTitles);
                    WriteLog("Douyin · Đã quét danh sách video.");
                    break;
                case "tv-page":
                    result=ExpandedCatalog.TV.Browse(0,Number(request,"page",1),"",Value(request,"query").Trim(),TranslateTitles);
                    WriteLog("Phim truyền hình · Đã lấy danh sách video.");
                    break;
                case "anime-page":
                    result=ExpandedCatalog.Anime.Browse(0,Number(request,"page",1),"",Value(request,"query").Trim(),TranslateTitles);
                    WriteLog("Anime · Đã lấy danh sách video.");
                    break;
                case "dramabox-page":
                    result=ExpandedCatalog.Drama.Browse(Number(request,"category",0),Number(request,"page",1),
                        Value(request,"topic"),Value(request,"query").Trim(),false);
                    WriteLog("DramaBox · Đã lấy danh sách video.");
                    break;
                case "iqiyi-page":
                    result=ExpandedCatalog.IQ.Browse(Number(request,"category",0),Number(request,"page",1),
                        Value(request,"topic"),Value(request,"query").Trim(),TranslateTitles);
                    WriteLog("iQIYI · Đã lấy danh sách video.");
                    break;
                case "wetv-page":
                    result=ExpandedCatalog.WeTV.Browse(Number(request,"category",0),Number(request,"page",1),
                        Value(request,"topic"),Value(request,"query").Trim(),TranslateTitles);
                    WriteLog("WeTV · Đã lấy danh sách video.");
                    break;
                case "mango-page":
                    result=MangoCatalog.Browse(Number(request,"category",0),Number(request,"page",1),
                        Value(request,"topic"),Value(request,"query").Trim(),ScanLimit,TranslateTitles);
                    WriteLog("MangoTV · Đã lấy danh sách video.");
                    break;
                case "huolong-page": {
                    int pageNumber=Number(request,"page",1);
                    string query=Value(request,"query");
                    if(query.Length>0&&Value(request,"translate").Equals("True",StringComparison.OrdinalIgnoreCase))
                        query=VideoTitleTranslator.TranslateSearch(query);
                    query=query.Trim();
                    var page=query.Length>0?HuolongCatalog.Search(pageNumber,query):HuolongCatalog.Browse(pageNumber,Value(request,"genre"));
                    WriteLog("Huolong · "+page.Series.Count+" video.");
                    var localized=page.Series.Select(s=>new HongguoSeries{Title=s.Title}).ToList();
                    if(TranslateTitles)VideoTitleTranslator.Translate(localized);
                    result=new {ok=true,hasNext=page.HasNext,
                        series=page.Series.Select((s,index)=>new {id=s.Id,title=localized[index].Title,cover=s.Cover,
                            address=s.Address,episodes=s.Episodes}).ToArray()};
                    break;
                }
                case "source-page": {
                    string source=Value(request,"source"),query=Value(request,"query");
                    int page=Number(request,"page",1);
                    List<CatalogEntry> entries;
                    if(new[]{"BiliBili","Douyin","Xiaohongshu"}.Contains(source))
                        entries=PlatformVideo.Lookup(source,query,page);
                    else if(new[]{"Internet Archive","Wikimedia Commons"}.Contains(source))
                        entries=VideoCatalogBackend.Search(source,query,page);
                    else throw new ArgumentException("Nguồn chưa được hỗ trợ.");
                    WriteLog(source+" · "+entries.Count+" video.");
                    result=new {ok=true,hasNext=entries.Count>=(source=="BiliBili"?12:
                        source=="Internet Archive"?8:source=="Wikimedia Commons"?16:24),
                        series=entries.Select(e=>new {id=e.Uri,title=e.Title,cover=e.Cover,
                            address=e.Uri,episodes=1}).ToArray()};
                    break;
                }
                case "episodes": {
                    string source=Value(request,"source");
                    if(source=="WeTV"||source=="iQIYI"||source=="DramaBox"||source=="Anime"||source=="Phim truyền hình"){
                        result=new {ok=true,episodes=ExpandedCatalog.For(source).Episodes(Value(request,"id"),Value(request,"address"),Value(request,"title"))};
                    } else if(source=="MangoTV"){
                        result=new {ok=true,episodes=MangoCatalog.Episodes(Value(request,"id"),Value(request,"address"))};
                    } else if(source=="Huolong") {
                        var links=HuolongCatalog.EpisodeLinks(Value(request,"id"));
                        result=new {ok=true,episodes=links.Select((link,index)=>new {number=index+1,address=link,
                            title="Tập "+(index+1),durationSeconds=0.0,requireFull=true}).ToArray()};
                    } else if(source=="Hongguo") {
                        var episodes=HongguoCatalog.ReadEpisodes(new HongguoSeries{Address=Value(request,"address"),Title=Value(request,"title")});
                        result=new {ok=true,episodes=episodes.Select(e=>new {number=e.Number,address=e.Address,
                            title=e.Title,durationSeconds=e.DurationSeconds,requireFull=e.RequireFull}).ToArray()};
                    } else throw new ArgumentException("Nguồn phim không hợp lệ.");
                    break;
                }
                case "queue": {
                    string folder=StateFolder();
                    var series=StudioClone.RestoreHongguoSeriesQueue(Path.Combine(folder,"hongguo-series-queue.json"));
                    var jobs=LoadJobs(Path.Combine(folder,"film-queue.json"),lease!=null);
                    int positionCount=series.Count+jobs.Where(j=>j.Status!="Hoàn tất").Select(JobGroupKey).Distinct().Count();
                    result=new {ok=true,positionCount=positionCount,series=series.Select(s=>new {id=s.SeriesId,title=s.Title,cover=s.Cover,
                        address=s.Address,source=s.Source,numbers=s.Numbers}).ToArray(),
                        jobs=jobs.Select(j=>new {url=j.Url,path=j.Path,quality=j.Quality,status=j.Status,error=j.Error,
                            source=PlatformVideo.SourceOf(j.Url)??"Video",groupKey=JobGroupKey(j),groupTitle=JobGroupTitle(j)}).ToArray()};
                    break;
                }
                case "queue-add": {
                    string source=Value(request,"source"),id=Value(request,"id");
                    string title=Value(request,"title"),cover=Value(request,"cover"),address=Value(request,"address");
                    if(source!="Hongguo"&&source!="Huolong"&&source!="MangoTV"&&source!="WeTV"&&source!="iQIYI"&&source!="DramaBox"&&source!="Anime"&&source!="Phim truyền hình")throw new ArgumentException("Nguồn phim không hợp lệ.");
                    var proposed=new StudioClone.HongguoSeriesRequest{Source=source=="Hongguo"?null:source,
                        SeriesId=id,Title=title,Cover=cover,Address=address,Numbers=SelectedNumbers(request)};
                    string folder=StateFolder();
                    string path=Path.Combine(folder,"hongguo-series-queue.json");
                    var series=StudioClone.RestoreHongguoSeriesQueue(path);
                    // Reuse the existing validator before changing the persistent queue.
                    var candidate=new List<StudioClone.HongguoSeriesRequest>(series){proposed};
                    string validation=Path.Combine(folder,"qt-video-validation-"+Guid.NewGuid().ToString("N")+".json");
                    try {
                        StudioClone.SaveHongguoSeriesQueue(validation,candidate);
                        StudioClone.RestoreHongguoSeriesQueue(validation);
                    } finally {if(File.Exists(validation))File.Delete(validation);}
                    int index=series.FindIndex(s=>s.Source==proposed.Source&&s.SeriesId==id);
                    if(index<0) {
                        var jobs=LoadJobs(Path.Combine(folder,"film-queue.json"),lease!=null);
                        string key=source+":"+id;
                        var active=jobs.Where(j=>j.Status!="Hoàn tất").Select(JobGroupKey).Distinct().ToList();
                        if(!active.Contains(key)&&active.Count+series.Count>=5)
                            throw new InvalidOperationException("Hàng đợi đã đủ 5 vị trí.");
                        if(jobs.Any(j=>JobGroupKey(j)==key)) {
                            var extra=PlanSelection(proposed,jobs,VideoOutput());
                            if(extra.Count>0) {
                                jobs.AddRange(extra);
                                StudioClone.SaveFilmQueue(Path.Combine(folder,"film-queue.json"),jobs);
                            }
                            result=new {ok=true,added=extra.Count,message="Đã thêm "+extra.Count+" tập mới."};
                            break;
                        }
                        series.Add(proposed);
                    } else if(Value(request,"direct")=="True") {
                        // A direct selection must not discard previously queued episodes.
                        var previous=series[index].Numbers;
                        if(previous!=null && previous.Length>0)
                            series[index].Numbers=previous.Union(proposed.Numbers).ToArray();
                    } else series[index]=proposed;
                    StudioClone.SaveHongguoSeriesQueue(path,series);
                    result=new {ok=true,count=series.Count,message="Đã thêm vào hàng đợi: "+title};
                    break;
                }
                case "queue-remove": {
                    string source=Value(request,"source"),id=Value(request,"id");
                    string path=Path.Combine(StateFolder(),"hongguo-series-queue.json");
                    var series=StudioClone.RestoreHongguoSeriesQueue(path);
                    int removed=series.RemoveAll(s=>(s.Source??"Hongguo")==source&&s.SeriesId==id);
                    if(removed>0)StudioClone.SaveHongguoSeriesQueue(path,series);
                    result=new {ok=true,removed=removed,count=series.Count};
                    break;
                }
                case "favorites": {
                    string source=Value(request,"source");
                    if(source=="Hongguo") {
                        var entries=StudioClone.RestoreHongguoFavorites(Path.Combine(StateFolder(),"hongguo-favorites.json"));
                        result=new {ok=true,series=entries.Select(s=>new {id=s.SeriesId,title=s.Title,cover=s.Cover,
                            address=s.Address,episodes=s.Episodes,followed=s.Followed}).ToArray()};
                    } else if(source=="Huolong"||source=="MangoTV"||source=="WeTV"||source=="iQIYI"||source=="DramaBox"||source=="Anime"||source=="Phim truyền hình") {
                        bool mango=source=="MangoTV",expanded=source=="WeTV"||source=="iQIYI"||source=="DramaBox"||source=="Anime"||source=="Phim truyền hình";
                        var entries=StudioClone.RestoreHuolongFavorites(Path.Combine(StateFolder(),source=="Phim truyền hình"?"tv-favorites.json":source=="Anime"?"anime-favorites.json":source=="DramaBox"?"dramabox-favorites.json":source=="iQIYI"?"iqiyi-favorites.json":source=="WeTV"?"wetv-favorites.json":mango?"mango-favorites.json":"huolong-favorites.json"),mango,expanded?ExpandedCatalog.For(source):null);
                        result=new {ok=true,series=entries.Select(s=>new {id=s.Id,title=s.Title,cover=s.Cover,
                            address=s.Address,episodes=s.Episodes,followed=s.Followed}).ToArray()};
                    } else throw new ArgumentException("Nguồn phim không hợp lệ.");
                    break;
                }
                case "favorite-toggle": {
                    string source=Value(request,"source"),id=Value(request,"id"),title=Value(request,"title"),
                        cover=Value(request,"cover"),address=Value(request,"address");
                    if(String.IsNullOrWhiteSpace(title))throw new ArgumentException("Tên phim không hợp lệ.");
                    if(source=="Hongguo") {
                        if(!System.Text.RegularExpressions.Regex.IsMatch(id??"",@"^\d{8,24}$")||
                            address!="https://hongguoduanju.com/detail?series_id="+id)
                            throw new ArgumentException("Phim Hongguo không hợp lệ.");
                        string path=Path.Combine(StateFolder(),"hongguo-favorites.json");
                        var entries=StudioClone.RestoreHongguoFavorites(path);
                        int index=entries.FindIndex(s=>s.SeriesId==id);
                        if(index<0 && Value(request,"removeOnly")=="True"){
                            result=new {ok=true,added=false,count=entries.Count};
                            break;
                        }
                        bool added=index<0;
                        if(added)entries.Add(new StudioClone.HongguoFavorite{SeriesId=id,Title=title,Cover=cover,
                            Address=address,Followed=DateTime.UtcNow.Ticks, Episodes=Number(request,"episodes",0)});
                        else entries.RemoveAt(index);
                        StudioClone.SaveHongguoFavorites(path,entries);
                        StudioClone.RestoreHongguoFavorites(path);
                        result=new {ok=true,added=added,count=entries.Count};
                    } else if(source=="Huolong"||source=="MangoTV"||source=="WeTV"||source=="iQIYI"||source=="DramaBox"||source=="Anime"||source=="Phim truyền hình") {
                        bool mango=source=="MangoTV",expanded=source=="WeTV"||source=="iQIYI"||source=="DramaBox"||source=="Anime"||source=="Phim truyền hình";
                        if(expanded?!ExpandedCatalog.For(source).Valid(id,address):mango?!MangoCatalog.Valid(id,address):!System.Text.RegularExpressions.Regex.IsMatch(id??"",@"^[A-Za-z0-9]{15}$")||
                            !address.StartsWith("https://m.manju.v.qq.com/",StringComparison.Ordinal))
                            throw new ArgumentException("Phim "+source+" không hợp lệ.");
                        string path=Path.Combine(StateFolder(),source=="Phim truyền hình"?"tv-favorites.json":source=="Anime"?"anime-favorites.json":source=="DramaBox"?"dramabox-favorites.json":source=="iQIYI"?"iqiyi-favorites.json":source=="WeTV"?"wetv-favorites.json":mango?"mango-favorites.json":"huolong-favorites.json");
                        var entries=StudioClone.RestoreHuolongFavorites(path,mango,expanded?ExpandedCatalog.For(source):null);
                        int index=entries.FindIndex(s=>s.Id==id);
                        if(index<0 && Value(request,"removeOnly")=="True"){
                            result=new {ok=true,added=false,count=entries.Count};
                            break;
                        }
                        bool added=index<0;
                        if(added)entries.Add(new StudioClone.HuolongFavorite{Id=id,Title=title,Cover=cover,
                            Address=address,Followed=DateTime.UtcNow.Ticks, Episodes=Number(request,"episodes",0)});
                        else entries.RemoveAt(index);
                        StudioClone.SaveHuolongFavorites(path,entries);
                        StudioClone.RestoreHuolongFavorites(path,mango,expanded?ExpandedCatalog.For(source):null);
                        result=new {ok=true,added=added,count=entries.Count};
                    } else throw new ArgumentException("Nguồn phim không hợp lệ.");
                    break;
                }
                case "queue-plan": {
                    string id=Value(request,"id"),source=Value(request,"source");
                    string folder=StateFolder(),seriesPath=Path.Combine(folder,"hongguo-series-queue.json"),
                        queuePath=Path.Combine(folder,"film-queue.json");
                    var series=StudioClone.RestoreHongguoSeriesQueue(seriesPath);
                    var entries=series.Where(s=>id.Length==0 || (s.SeriesId==id&&(s.Source??"Hongguo")==source)).ToList();
                    var jobs=LoadJobs(queuePath);
                    int planned=0;
                    var errors=new List<string>();
                    foreach(var entry in entries) {
                        try {
                            var additions=PlanSelection(entry,jobs,VideoOutput());
                            jobs.AddRange(additions);planned+=additions.Count;series.Remove(entry);
                        } catch(Exception error) {errors.Add(entry.Title+": "+error.Message);}
                    }
                    StudioClone.SaveFilmQueue(queuePath,jobs);
                    StudioClone.SaveHongguoSeriesQueue(seriesPath,series);
                    result=new {ok=true,planned=planned,
                        existing=jobs.Where(j=>id.Length>0 && JobGroupKey(j)==source+":"+id && (j.Status=="Hoàn tất" || j.Status=="Lỗi"))
                            .Select(j=>new {url=j.Url,status=j.Status,error=j.Error,path=j.Path}).ToArray(),parallel=Parallelism,quality=Quality,folder=VideoOutput(),errors=errors.ToArray(),remaining=series.Count};
                    break;
                }
                case "download-next": {
                    string path=Path.Combine(StateFolder(),Value(request,"directLinks")=="True"?"direct-links.json":"film-queue.json");
                    string group=Value(request,"groupKey");
                    var jobs=LoadJobs(path);
                    var selectedUrls=new HashSet<string>(Value(request,"episodeUrls").Split('\n'));
                    bool scoped=Value(request,"episodeUrls").Length>0;
                    var outputs=new HashSet<string>(Value(request,"outputPaths").Split('\n'),StringComparer.OrdinalIgnoreCase);
                    bool matchPaths=Value(request,"outputPaths").Length>0;
                    string retryPath=Value(request,"retryPath");
                    bool retry=retryPath.Length>0;
                    if(retry && group.Length==0)throw new ArgumentException("Thiếu mã bộ phim cần thử lại.");
                    Func<StudioClone.VideoTransfer,bool> eligible=j=>
                        (group.Length==0||JobGroupKey(j)==group) && (!scoped||selectedUrls.Contains(j.Url)) && (!matchPaths||outputs.Contains(j.Path)) &&
                        (retry ? j.Status=="Lỗi" && String.Equals(j.Path,retryPath,StringComparison.OrdinalIgnoreCase)
                               : j.Status=="Đang chờ"||j.Status=="Đã dừng");
                    int count=!retry && Value(request,"batch")=="True"?Parallelism:1;
                    var batch=jobs.Where(eligible).OrderByDescending(j=>j.Status=="Đã dừng").Take(count).ToList();
                    if(batch.Count==0){result=new {ok=true,skipped=true,remaining=0,message=retry?"Tập không còn ở trạng thái lỗi.":"Hàng đợi không còn tác vụ tải."};break;}
                    var errors=new List<string>();
                    var warnings=new List<string>();
                    var pending=new List<StudioClone.VideoTransfer>();
                    var paths=new HashSet<string>(StringComparer.OrdinalIgnoreCase);
                    string quality=Quality;
                    Action<StudioClone.VideoTransfer,string> update=(item,progress)=>{
                        lock(paths){
                            try {
                                File.AppendAllText(responsePath+".progress",Json.Serialize(new {url=item.Url,progress=progress})+Environment.NewLine);
                            } catch(IOException){} // UI telemetry must not fail a transfer.
                        }
                    };
                    foreach(var job in batch) {
                        if(File.Exists(job.Path)||!paths.Add(Path.GetFullPath(job.Path))) {
                            job.Status="Lỗi";
                            job.Error="Không ghi đè tệp đích: "+job.Path;
                            errors.Add(job.Error);
                            continue;
                        }
                        if(!retry && Value(request,"batch")=="True")job.Quality=quality;
                        job.Status="Đang tải";job.Error="";
                        pending.Add(job);
                        update(job,"start");
                        WriteLog("Đang tải "+Path.GetFileName(job.Path));
                    }
                    StudioClone.SaveFilmQueue(path,jobs);
                    // One process owns the queue lease. Only transfers run concurrently.
                    System.Threading.Tasks.Parallel.ForEach(pending,
                        new System.Threading.Tasks.ParallelOptions{MaxDegreeOfParallelism=count},job=>{
                        string failure=null,warning="";
                        try {
                            Directory.CreateDirectory(Path.GetDirectoryName(job.Path));
                            if(PlatformVideo.CanHandle(job.Url))PlatformVideo.Download(job.Url,job.Path,job.Quality,job.RequireFull,job.ExpectedSeconds,
                                line=>update(job,line));
                            else VideoDownloadPage.Download(job.Url,job.Path);
                            warning=DownloadPreferences.InspectVideo(job.Quality,job.Path);
                        } catch(Exception error) {failure=error.Message;}
                        lock(jobs) {
                            if(failure==null) {
                                job.Status="Hoàn tất";
                                if(!String.IsNullOrEmpty(warning))warnings.Add(warning);
                                try {
                                    string history=Path.Combine(StateFolder(),"video-history.txt");
                                    if(!File.Exists(history)||!File.ReadLines(history).Contains(job.Path,StringComparer.OrdinalIgnoreCase))
                                        File.AppendAllText(history,job.Path+Environment.NewLine);
                                } catch(Exception e) {WriteLog("Không ghi được lịch sử: "+e.Message);}
                                WriteLog("Đã lưu "+job.Path);
                            } else {
                                job.Status="Lỗi";job.Error=failure;
                                errors.Add(failure);
                                WriteLog("Lỗi tải "+Path.GetFileName(job.Path)+": "+failure);
                            }
                            StudioClone.SaveFilmQueue(path,jobs);
                            update(job,job.Status);
                        }
                    });
                    result=new {ok=errors.Count==0,items=batch.Select(j=>new {url=j.Url,path=j.Path,status=j.Status,error=j.Error}).ToArray(),remaining=retry?0:jobs.Count(eligible),
                        message=errors.Count>0?"":batch.Count==1?"Đã lưu "+batch[0].Path:"Đã tải "+batch.Count+" video.",
                        warning=String.Join("\n",warnings),error=String.Join("\n",errors)};
                    break;
                }
                case "queue-retry":
                case "queue-remove-job": {
                    string path=Path.Combine(StateFolder(),"film-queue.json"),url=Value(request,"url"),
                        output=Value(request,"path");
                    var jobs=LoadJobs(path);
                    var job=jobs.FirstOrDefault(j=>j.Url==url&&j.Path==output);
                    if(job==null)throw new ArgumentException("Không tìm thấy tác vụ tải.");
                    if(action=="queue-retry") {
                        if(job.Status!="Lỗi"&&job.Status!="Đã dừng")
                            throw new InvalidOperationException("Tác vụ chưa thể thử lại.");
                        job.Status="Đang chờ";job.Error="";
                    } else {
                        if(job.Status=="Đang tải")throw new InvalidOperationException("Hãy dừng tải trước khi bỏ tác vụ.");
                        jobs.Remove(job);
                    }
                    StudioClone.SaveFilmQueue(path,jobs);
                    result=new {ok=true,count=jobs.Count};
                    break;
                }
                case "queue-remove-group": {
                    string path=Path.Combine(StateFolder(),"film-queue.json"),group=Value(request,"groupKey");
                    var jobs=LoadJobs(path);
                    var matches=jobs.Where(j=>JobGroupKey(j)==group).ToList();
                    if(matches.Count==0)throw new ArgumentException("Không tìm thấy bộ phim trong hàng đợi.");
                    foreach(var job in matches)jobs.Remove(job);
                    StudioClone.SaveFilmQueue(path,jobs);
                    result=new {ok=true,count=jobs.Count};
                    break;
                }
                case "queue-clear": {
                    string folder=StateFolder();
                    var jobs=LoadJobs(Path.Combine(folder,"film-queue.json"),lease!=null);
                    if(jobs.Any(j=>j.Status=="Đang tải"))throw new InvalidOperationException("Hãy dừng tải trước khi xóa hàng đợi.");
                    StudioClone.SaveFilmQueue(Path.Combine(folder,"film-queue.json"),new List<StudioClone.VideoTransfer>());
                    StudioClone.SaveHongguoSeriesQueue(Path.Combine(folder,"hongguo-series-queue.json"),
                        new List<StudioClone.HongguoSeriesRequest>());
                    result=new {ok=true,count=0};
                    break;
                }
                case "manju-link": {
                    string url=Value(request,"url");
                    if(PlatformVideo.SourceOf(url)!="Manju")
                        throw new ArgumentException("Nhập link chia sẻ HTTPS của Mạn kịch.");
                    string folder=Path.Combine(VideoOutput(),"Mạn kịch");
                    Directory.CreateDirectory(folder);
                    string file=Path.Combine(folder,"Video "+DateTime.Now.ToString("yyyyMMdd-HHmmss")+"-"+Guid.NewGuid().ToString("N").Substring(0,8)+".mp4");
                    string quality=Value(request,"quality");
                    if(!DownloadPreferences.QualityIds.Contains(quality))quality=Quality;
                    Action<string> report=line=>{
                        try {File.AppendAllText(responsePath+".progress",Json.Serialize(new {url=url,progress=line})+Environment.NewLine);}
                        catch(IOException){}
                    };
                    try {
                        report("start");
                        if(PlatformVideo.CanHandle(url))PlatformVideo.Download(url,file,quality,false,0,report);
                        else VideoDownloadPage.Download(url,file);
                        try {File.AppendAllText(Path.Combine(StateFolder(),"video-history.txt"),file+Environment.NewLine);}
                        catch(IOException e){WriteLog("Không ghi được lịch sử: "+e.Message);}
                        WriteLog("Đã lưu "+file);
                        result=new {ok=true,path=file};
                    } catch(Exception ex) {
                        WriteLog("Mạn kịch · "+ex.Message);
                        throw;
                    }
                    break;
                }
                case "manju-summary": {
                    int done=Number(request,"done",0),failed=Number(request,"failed",0);
                    string message="Đã tải "+done+" video vào Kho video · "+failed+" lỗi.";
                    WriteLog(message);
                    result=new {ok=true,message=message};
                    break;
                }
                case "link-page": {
                    result=PlatformVideo.ScanLinks(Value(request,"query"),ScanLimit,TranslateTitles);
                    WriteLog("Tải qua link · Đã quét danh sách video.");
                    break;
                }
                case "links-plan": {
                    var links=StudioClone.FilmLinks(Value(request,"text"));
                    if(links.Count>ScanLimit)throw new ArgumentException("Vượt giới hạn quét đã đặt.");
                    string directPath=Path.Combine(StateFolder(),"direct-links.json");
                    var history=LoadJobs(directPath);
                    var completed=new HashSet<string>(history.Concat(LoadJobs(Path.Combine(StateFolder(),"film-queue.json")))
                        .Where(j=>j.Status=="Hoàn tất"&&File.Exists(j.Path)).Select(j=>j.Url));
                    string root=VideoOutput();
                    var planned=new List<StudioClone.VideoTransfer>();
                    bool enqueue=Value(request,"enqueue")=="True";
                    foreach(string link in links){
                        if(completed.Contains(link))continue;
                        string name=PlatformVideo.SourceOf(link)??"Video";
                        string title=links.Count==1?Value(request,"title").Trim():"";
                        if(title.Length==0)title=name;
                        foreach(char c in Path.GetInvalidFileNameChars())title=title.Replace(c,'_');
                        if(title.Length>76)title=title.Substring(0,76);
                        string id=new Uri(link).Segments.Last().TrimEnd('/');
                        if(!System.Text.RegularExpressions.Regex.IsMatch(id,@"^[\w-]{6,40}$"))
                            id=Guid.NewGuid().ToString("N").Substring(0,12);
                        string file=Path.Combine(root,name,title+" ["+id+"].mp4");
                        if(File.Exists(file)||planned.Any(j=>j.Path.Equals(file,StringComparison.OrdinalIgnoreCase)))
                            file=Path.Combine(root,name,title+" ["+Guid.NewGuid().ToString("N").Substring(0,12)+"].mp4");
                        int seconds;
                        if(links.Count!=1||!Int32.TryParse(Value(request,"duration"),out seconds))seconds=0;
                        planned.Add(new StudioClone.VideoTransfer{Url=link,Path=file,Quality=Quality,RequireFull=name=="Hongguo",ExpectedSeconds=Math.Max(0,seconds)});
                    }
                    if(planned.Count==0){result=new {ok=true,added=0};break;}
                    if(enqueue){
                        var path=Path.Combine(StateFolder(),"film-queue.json");
                        var jobs=LoadJobs(path);
                        int count=StudioClone.RestoreHongguoSeriesQueue(Path.Combine(StateFolder(),"hongguo-series-queue.json")).Count;
                        if(count+jobs.Concat(planned).Where(j=>j.Status!="Hoàn tất").Select(JobGroupKey).Distinct().Count()>5)
                            throw new InvalidOperationException("Hàng đợi đã đủ 5 vị trí.");
                        if(planned.Any(p=>jobs.Any(j=>j.Url==p.Url)))throw new IOException("Video đã có trong hàng đợi.");
                        jobs.AddRange(planned);
                        StudioClone.SaveFilmQueue(path,jobs);
                    }else{
                        history.RemoveAll(j=>j.Status!="Hoàn tất"||!File.Exists(j.Path));
                        history.AddRange(planned);
                        StudioClone.SaveFilmQueue(directPath,history);
                    }
                    var platforms=planned.Select(j=>PlatformVideo.SourceOf(j.Url)??"Video").Distinct().ToArray();
                    result=new {ok=true,added=planned.Count,quality=Quality,parallel=Parallelism,platforms,
                        folder=planned.Count==1?Path.GetDirectoryName(planned[0].Path):root,
                        items=planned.Select(j=>new {url=j.Url,path=j.Path}).ToArray()};
                    break;
                }
                case "links-validate": {
                    string value=Value(request,"text");
                    if(value.Length>2097152)throw new ArgumentException("Danh sách liên kết quá dài.");
                    var scanned=StudioClone.FilmLinks(value);
                    int limit=ScanLimit;
                    result=new {ok=true,quality=Quality,folder=Path.Combine(VideoOutput(),"Mạn kịch"),links=scanned.Take(limit).ToArray(),omitted=Math.Max(0,scanned.Count-limit)};
                    break;
                }
                case "links-add": {
                    string input=Value(request,"text");
                    if(input.Length>2097152)throw new ArgumentException("Danh sách liên kết quá dài.");
                    var links=StudioClone.FilmLinks(input);
                    if(links.Count>ScanLimit)throw new ArgumentException("Vượt giới hạn quét. Hãy chọn lại danh sách video.");
                    string output=Value(request,"output");
                    bool single=links.Count==1;
                    if(single && output=="" && System.Text.RegularExpressions.Regex.IsMatch(links.First(),@"^https://www\.bilibili\.com/video/BV[a-zA-Z0-9]{10}(\?p=\d+)?\z")){
                        var uri=new Uri(links.First());
                        string title=Value(request,"title").Trim();
                        foreach(char c in Path.GetInvalidFileNameChars())title=title.Replace(c,'_');
                        if(title.Length>75)title=title.Substring(0,75).TrimEnd();
                        string folder=Path.Combine(VideoOutput(),"BiliBili");
                        Directory.CreateDirectory(folder);
                        string suffix=uri.Segments.Last()+"-p"+(uri.Query.Length>0?uri.Query.Substring(3):"1");
                        output=Path.Combine(folder,title+" ["+suffix+"].mp4");
                    }
                    if(single && output=="" && System.Text.RegularExpressions.Regex.IsMatch(links.First(),@"^https://www\.douyin\.com/video/\d{10,22}\z")){
                        string title=Value(request,"title").Split('#','!','！','。')[0].Trim();
                        foreach(char c in Path.GetInvalidFileNameChars())title=title.Replace(c,'_');
                        if(title.Length>75)title=title.Substring(0,75).TrimEnd();
                        if(title.Length==0)title="Douyin";
                        string folder=Path.Combine(VideoOutput(),"Douyin");
                        Directory.CreateDirectory(folder);
                        output=Path.Combine(folder,title+" ["+new Uri(links.First()).Segments.Last()+"].mp4");
                    }
                    if(single && output=="" && System.Text.RegularExpressions.Regex.IsMatch(links.First(),@"^https://www\.rednote\.com/discovery/item/[0-9a-f]{24}\z")){
                        string title=Value(request,"title").Trim();
                        foreach(char c in Path.GetInvalidFileNameChars())title=title.Replace(c,'_');
                        if(title.Length>75)title=title.Substring(0,75).TrimEnd();
                        string folder=Path.Combine(VideoOutput(),"Xiaohongshu");
                        Directory.CreateDirectory(folder);
                        output=Path.Combine(folder,title+" ["+new Uri(links.First()).Segments.Last()+"].mp4");
                    }
                    if(single && (!Path.IsPathRooted(output)||Path.GetExtension(output).Length==0))
                        throw new ArgumentException("Hãy chọn tệp đầu ra.");
                    if(!single && (!Path.IsPathRooted(output)||!Directory.Exists(output)))
                        throw new ArgumentException("Hãy chọn thư mục lưu.");
                    string path=Path.Combine(StateFolder(),"film-queue.json");
                    var jobs=LoadJobs(path);
                    var queuedSeries=StudioClone.RestoreHongguoSeriesQueue(Path.Combine(StateFolder(),"hongguo-series-queue.json"));
                    var occupied=new HashSet<string>(jobs.Where(j=>j.Status!="Hoàn tất").Select(JobGroupKey));
                    foreach(var link in links)occupied.Add(PlatformVideo.SourceOf(link)=="Phim truyền hình"?"Phim truyền hình:"+new Uri(link).AbsolutePath.Split('/')[2]:PlatformVideo.SourceOf(link)=="Anime"?"Anime:"+new Uri(link).AbsolutePath.Split('/')[2]:PlatformVideo.SourceOf(link)=="DramaBox"?DramaGroup(link):PlatformVideo.SourceOf(link)=="iQIYI"?IqGroup(link):PlatformVideo.SourceOf(link)=="WeTV"?"WeTV:"+new Uri(link).AbsolutePath.Split('/')[3]:PlatformVideo.SourceOf(link)=="MangoTV"?
                        "MangoTV:"+new Uri(link).AbsolutePath.Split('/')[2]:"Video:"+link);
                    if(occupied.Count+queuedSeries.Count>5)
                        throw new InvalidOperationException("Hàng đợi đã đủ 5 vị trí.");
                    int added=0;
                    foreach(var link in links) {
                        string file=single?output:Path.Combine(output,"Video - "+(added+1).ToString("D3")+".mp4");
                        if(File.Exists(file)||jobs.Any(j=>j.Path.Equals(file,StringComparison.OrdinalIgnoreCase)))
                            throw new IOException("Tệp đầu ra đã tồn tại hoặc trùng hàng đợi: "+file);
                        jobs.Add(new StudioClone.VideoTransfer{Url=link,Path=file,Quality=Quality,
                            ExpectedSeconds=single&&PlatformVideo.SourceOf(link)=="BiliBili"?Number(request,"duration",0):0,
                            RequireFull=PlatformVideo.SourceOf(link)=="Hongguo"});
                        added++;
                    }
                    StudioClone.SaveFilmQueue(path,jobs);
                    result=new {ok=true,added=added,quality=Quality,parallel=Parallelism,
                        folder=single?Path.GetDirectoryName(output):output,
                        items=jobs.Skip(jobs.Count-added).Select(j=>new {url=j.Url,path=j.Path}).ToArray()};
                    break;
                }
                case "log": {
                    string path=Path.Combine(StateFolder(),"video-download-log.txt");
                    if(!File.Exists(path)){result=new {ok=true,lines=new string[0]};break;}
                    if(new FileInfo(path).Length>10485760)throw new IOException("Nhật ký quá lớn.");
                    result=new {ok=true,lines=File.ReadAllLines(path).Reverse().Take(1000).Reverse().ToArray()};
                    break;
                }
                case "download-settings": {
                    result=new {ok=true,quality=Quality,parallel=Parallelism,scanLimit=ScanLimit,translateTitles=TranslateTitles,
                        qualities=DownloadPreferences.QualityIds.Zip(DownloadPreferences.QualityLabels,
                            (id,label)=>new {id=id,label=label}).ToArray()};
                    break;
                }
                case "download-settings-save": {
                    string quality=Value(request,"quality");
                    int parallel=Number(request,"parallel",0),limit=Number(request,"scanLimit",0);
                    bool translate;
                    if(!DownloadPreferences.QualityIds.Contains(quality)||parallel<1||parallel>10||
                        limit<1||limit>500||!bool.TryParse(Value(request,"translateTitles"),out translate))
                        throw new ArgumentException("Cấu hình tải không hợp lệ.");
                    SaveSetting(DownloadPreferences.QualityKey,quality);
                    SaveSetting("video-parallel",parallel.ToString());
                    SaveSetting("video-scan-limit",limit.ToString());
                    SaveSetting("video-translate-titles",translate?"1":"0");
                    result=new {ok=true};
                    break;
                }
                default: throw new ArgumentException("Tác vụ Qt không hợp lệ.");
            }
        } catch(Exception error) {
            if(action.EndsWith("-page"))WriteLog("Không lấy được danh sách video.");
            result=new {ok=false,error=error.Message};
        }
        string target=Path.GetFullPath(responsePath);
        Directory.CreateDirectory(Path.GetDirectoryName(target));
        string temporary=target+"."+Guid.NewGuid().ToString("N")+".tmp";
        File.WriteAllText(temporary,Json.Serialize(result),System.Text.Encoding.UTF8);
        if(File.Exists(target))File.Replace(temporary,target,null);else File.Move(temporary,target);
    }
    static HongguoCatalogPage FindHongguo(int category,string topic,int page,string query) {
        if(query.Length==0) {
            var normal=HongguoCatalog.DisplayPage(category,topic,page);
            if(TranslateTitles)VideoTitleTranslator.Translate(normal.Series);
            return normal;
        }
        var result=new HongguoCatalogPage();
        var id=System.Text.RegularExpressions.Regex.Match(query,@"(?:^|series_id=|/player/)(\d{8,24})(?:$|[/?&#\s])");
        if(id.Success) {
            var item=new HongguoSeries{Address="https://hongguoduanju.com/detail?series_id="+id.Groups[1].Value,Title=id.Groups[1].Value};
            var rows=HongguoCatalog.ReadEpisodes(item);
            if(rows.Count>0)result.Series.Add(item);
            if(TranslateTitles)VideoTitleTranslator.Translate(result.Series);
            return result;
        }
        result=HongguoCatalog.Search(query,page,StateFolder());
        if(TranslateTitles)VideoTitleTranslator.Translate(result.Series);
        return result;
    }
    static string SeriesId(string address) {
        var match=System.Text.RegularExpressions.Regex.Match(address??"",@"series_id=(\d{8,24})");
        return match.Success?match.Groups[1].Value:"";
    }
    static string VideoOutput() {
        return String.IsNullOrEmpty(Environment.GetEnvironmentVariable("SD_STUDIO_QT_VIDEO_TEST_STATE"))
            ? DownloadPreferences.VideoFolder : Path.Combine(StateFolder(),"Output");
    }
    static List<StudioClone.VideoTransfer> PlanSelection(StudioClone.HongguoSeriesRequest entry,
            List<StudioClone.VideoTransfer> jobs,string folder) {
        List<HongguoEpisode> episodes;
        if(entry.Source=="MangoTV"||entry.Source=="WeTV"||entry.Source=="iQIYI"||entry.Source=="DramaBox"||entry.Source=="Anime"||entry.Source=="Phim truyền hình")episodes=(entry.Source!="MangoTV"?ExpandedCatalog.For(entry.Source).Episodes(entry.SeriesId,entry.Address,entry.Title):MangoCatalog.Episodes(entry.SeriesId,entry.Address))
            .Select(e=>new HongguoEpisode{DurationSeconds=e.durationSeconds,Number=e.number,Address=e.address,RequireFull=true}).ToList();
        else if(entry.Source=="Huolong")episodes=HuolongCatalog.EpisodeLinks(entry.SeriesId)
            .Select((url,index)=>new HongguoEpisode{Number=index+1,Address=url,RequireFull=true}).ToList();
        else episodes=HongguoCatalog.ReadEpisodes(new HongguoSeries{Address=entry.Address,Title=entry.Title});
        var chosen=entry.Numbers==null||entry.Numbers.Length==0?episodes:
            episodes.Where(e=>entry.Numbers.Contains(e.Number)).ToList();
        foreach(var episode in chosen)episode.RequireFull=true;
        if(entry.Numbers!=null && entry.Numbers.Except(chosen.Select(e=>e.Number)).Any())
            throw new InvalidOperationException("Danh sách tập đã thay đổi. Vui lòng chọn lại.");
        string group=(entry.Source??"Hongguo")+":"+entry.SeriesId;
        var existing=new HashSet<string>(jobs.Where(j=>JobGroupKey(j)==group).Select(j=>j.Url));
        return StudioClone.PlanEpisodes(chosen.Where(e=>!existing.Contains(e.Address)),entry.Title,folder,
            Quality,jobs,group);
    }
    static string JobGroupTitle(StudioClone.VideoTransfer job) {
        string name=Path.GetFileNameWithoutExtension(job.Path??"");
        var match=System.Text.RegularExpressions.Regex.Match(name,@"^(.*?) - (?:Tập \d+(?: - Xem trước)?|S\d+E\d+ \[\d+\])$");
        return match.Success?match.Groups[1].Value:name;
    }
    static string DramaGroup(string url){return "DramaBox:"+new Uri(url).AbsolutePath.Split('/')[3].Split('_')[0];}
    static string IqGroup(string url){
        var uri=new Uri(url);
        return "iQIYI:"+(uri.Query.StartsWith("?r_series=")?uri.Query.Substring(10):uri.AbsolutePath.Split('/').Last().Split('-').Last());
    }
    static string JobGroupKey(StudioClone.VideoTransfer job) {
        if(!String.IsNullOrWhiteSpace(job.GroupKey))return job.GroupKey;
        var platform=PlatformVideo.SourceOf(job.Url);
        if(platform=="Hongguo")return platform+":"+new Uri(job.Url).AbsolutePath.Split('/')[2];
        if(platform=="Anime"||platform=="Phim truyền hình")return platform+":"+new Uri(job.Url).AbsolutePath.Split('/')[2];
        if(platform=="DramaBox")return DramaGroup(job.Url);
        if(platform=="iQIYI")return IqGroup(job.Url);
        if(platform=="WeTV")return platform+":"+new Uri(job.Url).AbsolutePath.Split('/')[3];
        if(platform=="MangoTV")return platform+":"+new Uri(job.Url).AbsolutePath.Split('/')[2];
        if(platform=="Huolong")return platform+":"+new Uri(job.Url).AbsolutePath.Split('/')[3];
        string title=JobGroupTitle(job);
        if(title!=Path.GetFileNameWithoutExtension(job.Path??""))
            return (PlatformVideo.SourceOf(job.Url)??"Video")+":"+title;
        return "Video:"+(job.Url??"");
    }
    static string StateFolder() {
        string isolated=Environment.GetEnvironmentVariable("SD_STUDIO_QT_VIDEO_TEST_STATE");
        if(!String.IsNullOrWhiteSpace(isolated)&&Path.IsPathRooted(isolated))return Path.GetFullPath(isolated);
        return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"Rinachi Studio-clone");
    }
    static void WriteLog(string message) {
        try {
            string path=Path.Combine(StateFolder(),"video-download-log.txt");
            Directory.CreateDirectory(Path.GetDirectoryName(path));
            File.AppendAllText(path,DateTime.Now.ToString("HH:mm:ss")+" · "+message+Environment.NewLine);
        } catch(IOException) {} catch(UnauthorizedAccessException) {}
    }
    static int[] SelectedNumbers(Dictionary<string,object> request) {
        object raw;
        if(!request.TryGetValue("numbers",out raw)||raw==null)return new int[0];
        var entries=raw as System.Collections.IEnumerable;
        if(entries==null || raw is string)throw new ArgumentException("Danh sách tập không hợp lệ.");
        return entries.Cast<object>().Select(e=>Convert.ToInt32(e)).Distinct().OrderBy(e=>e).ToArray();
    }
}
