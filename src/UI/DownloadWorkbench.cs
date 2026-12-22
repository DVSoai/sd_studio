using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using System.Windows.Forms;

partial class StudioClone {
    Panel BuildDownloadWorkbench() {
        var outer=new Panel{Dock=DockStyle.Fill,BackColor=Canvas};
        var layout=new TableLayoutPanel{Dock=DockStyle.Fill,ColumnCount=1,RowCount=4,Padding=new Padding(4)};
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute,42));
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute,55));
        layout.RowStyles.Add(new RowStyle(SizeType.Percent,100));
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute,32));
        var heading=new TableLayoutPanel{Dock=DockStyle.Fill,ColumnCount=2,RowCount=1};
        heading.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,100));
        heading.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute,150));
        var headingTitle=Caption("Tải video",12,true);
        headingTitle.Anchor=AnchorStyles.Left;
        heading.Controls.Add(headingTitle,0,0);
        var link=new FilmButton("Tải qua link",146,"Tải qua link");
        link.Anchor=AnchorStyles.Right;heading.Controls.Add(link);layout.Controls.Add(heading);

        var bar=Card();bar.RowCount=1;bar.ColumnCount=2;bar.Padding=new Padding(5,1,5,1);
        bar.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,100));bar.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute,475));
        bar.RowStyles.Add(new RowStyle(SizeType.Absolute,44));
        bar.RowStyles.Add(new RowStyle(SizeType.Absolute,44));
        var sources=new FlowLayoutPanel{Dock=DockStyle.Fill,WrapContents=false,AutoScroll=true,Margin=Padding.Empty};
        var controls=new FlowLayoutPanel{Dock=DockStyle.Fill,FlowDirection=FlowDirection.RightToLeft,WrapContents=false,Margin=Padding.Empty};
        var logs=new FilmButton("Nhật ký",91,"Nhật ký");var queueButton=new FilmButton("Hàng đợi 0",121,"queue");
        var followButton=new FilmButton("Theo dõi phim",140,"favorite");
        var find=new FilmButton("Tìm kiếm",98,"Tìm kiếm");
        var search=new TextBox{Dock=DockStyle.Top,AccessibleName="Tìm video đã tải",BackColor=Toolbar,ForeColor=Ink,BorderStyle=BorderStyle.FixedSingle};
        search.HandleCreated+=delegate{SendMessage(search.Handle,0x1501,new IntPtr(1),"Tìm video đã tải…");};
        controls.Controls.AddRange(new Control[]{logs,find,followButton,queueButton});
        bar.Controls.Add(sources,0,0);bar.Controls.Add(controls,1,0);layout.Controls.Add(bar);
        var videoBarRow=layout.RowStyles[1];
        layout.SizeChanged+=delegate{
            bool stacked=layout.ClientSize.Width<1120;
            int targetRow=stacked?1:0;
            if(bar.GetRow(controls)==targetRow)return;
            bar.SuspendLayout();
            bar.RowCount=stacked?2:1;
            if(stacked){
                bar.SetColumnSpan(sources,2);
                bar.SetCellPosition(controls,new TableLayoutPanelCellPosition(0,1));
                bar.SetColumnSpan(controls,2);
            }else{
                bar.SetColumnSpan(controls,1);
                bar.SetColumnSpan(sources,1);
                bar.SetCellPosition(controls,new TableLayoutPanelCellPosition(1,0));
            }
            videoBarRow.Height=stacked?99:55;
            bar.ResumeLayout(true);
        };

        var catalog=new DownloadCatalogView(path=>{
            try{Process.Start(new ProcessStartInfo(path){UseShellExecute=true});}
            catch(Exception error){MessageBox.Show(this,error.Message);}
        });
        catalog.Dock=DockStyle.Fill;
        var library=new Panel{Dock=DockStyle.Fill,Padding=new Padding(9)};
        library.Controls.Add(catalog);
        library.Controls.Add(search);
        var resultsHost=new Panel{Dock=DockStyle.Fill};
        layout.Controls.Add(resultsHost);
        var status=Caption("",9,false);layout.Controls.Add(status);
        layout.RowStyles[3].Height=0;
        status.TextChanged+=delegate{layout.RowStyles[3].Height=string.IsNullOrEmpty(status.Text)?0:25;};
        outer.Controls.Add(layout);
        string history=Preference("video-history");
        Action<string> recordVideo=path=>{
            Directory.CreateDirectory(Path.GetDirectoryName(history));
            if(!File.Exists(history)||!File.ReadLines(history).Contains(path,StringComparer.OrdinalIgnoreCase))
                File.AppendAllText(history,path+Environment.NewLine);
        };
        string queuePath=Path.Combine(DownloadStateFolder,"film-queue.json");
        var jobs=new List<VideoTransfer>();
        try{jobs=RestoreFilmQueue(queuePath);}catch(Exception ex){
            queuePath=Path.Combine(DownloadStateFolder,"film-queue-recovered.json");
            status.Text="Không đọc được hàng đợi cũ. "+ex.Message;
        }
        Action persist=delegate{try{SaveFilmQueue(queuePath,jobs);}catch(Exception ex){status.Text="Không lưu được hàng đợi. "+ex.Message;}};
        string seriesQueuePath=Path.Combine(DownloadStateFolder,"hongguo-series-queue.json");
        List<HongguoSeriesRequest> seriesQueue;
        try{seriesQueue=RestoreHongguoSeriesQueue(seriesQueuePath);}
        catch(Exception ex){seriesQueue=new List<HongguoSeriesRequest>();status.Text="Không đọc được hàng đợi phim. "+ex.Message;}
        Action persistSeries=delegate{try{SaveHongguoSeriesQueue(seriesQueuePath,seriesQueue);}catch(Exception ex){status.Text="Không lưu được hàng đợi phim. "+ex.Message;}};

        Func<HongguoSeriesRequest,List<HongguoEpisode>> readSeries=entry=>{
            if(entry.Source=="Huolong")return HuolongCatalog.EpisodeLinks(entry.SeriesId)
                .Select((url,index)=>new HongguoEpisode{Number=index+1,Address=url,RequireFull=true}).ToList();
            return HongguoCatalog.ReadEpisodes(new HongguoSeries{Title=entry.Title,Cover=entry.Cover,Address=entry.Address});
        };
        var messages=new List<string>();
        var queueItems=new ListBox{Dock=DockStyle.Fill,BackColor=Canvas,ForeColor=Ink,
            BorderStyle=BorderStyle.None,DrawMode=DrawMode.OwnerDrawFixed,ItemHeight=150,IntegralHeight=false};
        queueItems.DrawItem+=(sender,e)=>{
            if(e.Index<0)return;
            bool chosen=(e.State&DrawItemState.Selected)!=0;
            var bounds=new Rectangle(e.Bounds.X+5,e.Bounds.Y+4,e.Bounds.Width-15,e.Bounds.Height-9);
            e.Graphics.SmoothingMode=System.Drawing.Drawing2D.SmoothingMode.AntiAlias;
            using(var shape=StudioShapes.Round(bounds,14))
            using(var fill=new SolidBrush(chosen?Color.FromArgb(35,47,70):PanelColor))
            using(var edge=new Pen(chosen?Color.FromArgb(99,118,180):Color.FromArgb(55,68,93))){
                e.Graphics.FillPath(fill,shape);e.Graphics.DrawPath(edge,shape);
            }
            bool series=e.Index>=jobs.Count;
            string title,source,state,detail;
            if(series){
                var item=seriesQueue[e.Index-jobs.Count];title=item.Title;source=item.Source=="Huolong"?"Huolong":"Hongguo";state="Chờ tải";
                detail=(item.Numbers==null||item.Numbers.Length==0?"Toàn bộ tập":item.Numbers.Length+" tập")+" · Chờ đọc danh sách";
            }else{
                var item=jobs[e.Index];title=Path.GetFileNameWithoutExtension(item.Path);
                source=PlatformVideo.SourceOf(item.Url)??"Video";state=item.Status;
                detail=String.IsNullOrEmpty(item.Error)?item.Quality+" · "+Path.GetFileName(item.Path):item.Error;
            }
            using(var small=new Font("Segoe UI",8.5f))
            using(var itemFont=new Font("Segoe UI",10f,FontStyle.Bold)){
                TextRenderer.DrawText(e.Graphics,source,small,new Rectangle(bounds.X+15,bounds.Y+14,140,18),Color.FromArgb(113,196,255),TextFormatFlags.EndEllipsis);
                TextRenderer.DrawText(e.Graphics,state,small,new Rectangle(bounds.Right-115,bounds.Y+14,100,18),Color.FromArgb(153,181,232),TextFormatFlags.Right|TextFormatFlags.EndEllipsis);
                int titleWidth=Math.Max(150,bounds.Width-290);
                TextRenderer.DrawText(e.Graphics,title,itemFont,new Rectangle(bounds.X+15,bounds.Y+49,bounds.Width-30,25),Ink,TextFormatFlags.EndEllipsis);
                TextRenderer.DrawText(e.Graphics,detail,small,new Rectangle(bounds.X+15,bounds.Y+90,titleWidth,18),Color.FromArgb(153,177,208),TextFormatFlags.EndEllipsis);
                string[] actions={series?"Tải":state=="Lỗi"||state=="Đã dừng"?"Thử lại":"Tải", "Chọn tập", "Bỏ"};
                int[] widths={72,88,56};int x=bounds.Right-243;
                for(int i=0;i<3;i++){
                    var buttonRect=new Rectangle(x,bounds.Y+83,widths[i],34);
                    using(var shape=StudioShapes.Round(buttonRect,14))
                    using(var shade=new SolidBrush(Color.FromArgb(37,48,68)))
                    using(var edge=new Pen(Color.FromArgb(64,80,108))){e.Graphics.FillPath(shade,shape);e.Graphics.DrawPath(edge,shape);}
                    SettingsIcons.DrawAction(e.Graphics,new Rectangle(buttonRect.X+8,buttonRect.Y+9,16,16),
                        i==0?"download":i==1?"list":"trash",Ink);
                    TextRenderer.DrawText(e.Graphics,actions[i],small,new Rectangle(buttonRect.X+25,buttonRect.Y,buttonRect.Width-29,buttonRect.Height),Ink,
                        TextFormatFlags.VerticalCenter|TextFormatFlags.SingleLine);
                    x+=widths[i]+6;
                }
            }
            using(var progress=new SolidBrush(Color.FromArgb(51,48,88)))e.Graphics.FillRectangle(progress,bounds.X+15,bounds.Bottom-24,bounds.Width-30,5);
            using(var lineFont=new Font("Segoe UI",8f)){
                TextRenderer.DrawText(e.Graphics,"Tốc độ —",lineFont,new Rectangle(bounds.X+15,bounds.Bottom-18,130,15),Color.FromArgb(142,167,198),TextFormatFlags.SingleLine);
                TextRenderer.DrawText(e.Graphics,series?"0%":state=="Hoàn tất"?"100%":"0%",lineFont,
                    new Rectangle(bounds.Right-52,bounds.Bottom-18,38,15),Color.FromArgb(142,167,198),TextFormatFlags.Right);
            }
        };
        bool running=false,stopRequested=false;
        Action openVideoLibrary=null;

        Action refresh=delegate{
            bool renamed=false;
            foreach(var entry in seriesQueue){
                string translated=VideoTitleTranslator.KnownTitle(entry.Title);
                if(!String.IsNullOrWhiteSpace(translated)&&translated!=entry.Title){entry.Title=translated;renamed=true;}
            }
            if(renamed)persistSeries();
            queueButton.Text="Hàng đợi "+(jobs.Count(item=>item.Active)+seriesQueue.Count);
            int selection=queueItems.SelectedIndex;
            queueItems.Items.Clear();
            foreach(var job in jobs)queueItems.Items.Add(job.Status+"   ·   "+Path.GetFileName(job.Path)+(string.IsNullOrEmpty(job.Error)?"":" · "+job.Error));
            foreach(var entry in seriesQueue)queueItems.Items.Add("Chờ chọn tập   ·   "+entry.Title+(entry.Numbers==null||entry.Numbers.Length==0?" · Toàn bộ":" · "+entry.Numbers.Length+" tập"));
            if(selection>=0&&selection<queueItems.Items.Count)queueItems.SelectedIndex=selection;
            string[] paths=File.Exists(history)?File.ReadAllLines(history):new string[0];
            string term=search.Text.Trim();
            catalog.ShowFiles(paths.Where(path=>File.Exists(path) && Path.GetFileName(path).IndexOf(term,StringComparison.CurrentCultureIgnoreCase)>=0)
                .Distinct(StringComparer.OrdinalIgnoreCase));
        };
        Action<string> log=message=>{
            string entry=DateTime.Now.ToString("HH:mm:ss")+"  "+message;
            messages.Add(entry);
            try{
                string file=Preference("video-download-log");
                Directory.CreateDirectory(Path.GetDirectoryName(file));
                File.AppendAllText(file,entry+Environment.NewLine);
            } catch(IOException){} catch(UnauthorizedAccessException){}
        };
        Action safeRefresh=delegate{try{refresh();}catch(Exception error){status.Text=error.Message;}};
        Action pump=async delegate{
            if(running)return;
            stopRequested=false;
            running=true;
            int runCompleted=0,runFailed=0,runWarnings=0;
            try{
                while(true){
                    if(stopRequested)break;
                    var job=jobs.FirstOrDefault(item=>item.Status=="Đang chờ");
                    if(job==null)break;
                    job.Status="Đang tải";job.Error="";persist();
                    status.Text="Đang tải "+Path.GetFileName(job.Path);
                    safeRefresh();log(status.Text);
                    try{
                        string warning=await Task.Run(()=>{
                            if(PlatformVideo.CanHandle(job.Url))PlatformVideo.Download(job.Url,job.Path,job.Quality,job.RequireFull);
                            else VideoDownloadPage.Download(job.Url,job.Path);
                            return DownloadPreferences.InspectVideo(job.Quality,job.Path);
                        });
                        job.Status="Hoàn tất";status.Text="Đã lưu "+job.Path;log(status.Text);
                        runCompleted++;
                        if(warning.Length>0){status.Text=warning;log(Path.GetFileName(job.Path)+" · "+warning);}
                        if(warning.Length>0)runWarnings++;
                        try{
                            recordVideo(job.Path);
                        }catch(Exception error){log("Tệp đã lưu. Không ghi được lịch sử: "+error.Message);}
                    }catch(Exception error){
                        job.Status="Lỗi";job.Error=error.Message;status.Text=error.Message;
                        runFailed++;
                        log("Lỗi tải "+Path.GetFileName(job.Path)+": "+error.Message);
                    }
                    persist();safeRefresh();
                }
            }finally{
                running=false;safeRefresh();
                if(runCompleted+runFailed>0&&!IsDisposed)
                    ShowVideoDownloadResult(runCompleted,runFailed,runWarnings,()=>{if(openVideoLibrary!=null)openVideoLibrary();});
            }
        };
        search.TextChanged+=delegate{safeRefresh();};
        outer.VisibleChanged+=delegate{if(outer.Visible)safeRefresh();};
        Action<string,string,bool> enqueueVideo=(address,title,requireFull)=>{

            Uri uri;
            if(!Uri.TryCreate(address,UriKind.Absolute,out uri)||(uri.Scheme!="https"&&uri.Scheme!="http")||uri.UserInfo.Length>0){
                status.Text="Nhập liên kết HTTP hoặc HTTPS đến tệp video.";return;
            }
            bool platform=PlatformVideo.CanHandle(uri.AbsoluteUri);
            string extension=Path.GetExtension(uri.AbsolutePath).ToLowerInvariant();
            if(!new[]{".mp4",".webm",".mov",".mkv",".ogv"}.Contains(extension))extension=".mp4";
            string folder=DownloadPreferences.VideoFolder;
            try{Directory.CreateDirectory(folder);}
            catch(IOException error){status.Text=error.Message;return;}
            catch(UnauthorizedAccessException error){status.Text=error.Message;return;}
            using(var save=new SaveFileDialog{InitialDirectory=folder,FileName=title+extension,
                Filter=platform?"Video MP4|*.mp4":"Video|*.mp4;*.webm;*.mov;*.mkv;*.ogv|Tất cả|*.*",DefaultExt="mp4"}){
                if(save.ShowDialog(this)!=DialogResult.OK)return;
                if(platform && !save.FileName.EndsWith(".mp4",StringComparison.OrdinalIgnoreCase)){status.Text="Chọn đuôi .mp4 cho video từ nền tảng.";return;}
                if(File.Exists(save.FileName)||jobs.Any(item=>item.Active&&string.Equals(item.Path,save.FileName,StringComparison.OrdinalIgnoreCase))){
                    status.Text="Chọn tên tệp đầu ra chưa tồn tại và không trùng hàng đợi.";return;
                }
                jobs.Add(new VideoTransfer{Url=uri.AbsoluteUri,Path=save.FileName,Quality=DownloadPreferences.Quality,RequireFull=requireFull});persist();safeRefresh();pump();
            }
        };
        Action<string,string> enqueue=(address,title)=>enqueueVideo(address,title,PlatformVideo.SourceOf(address)=="Hongguo");
        Func<string,bool> selectSource=null;
        Action focusQuery=null;
        Action<List<HongguoEpisode>,string> huolongBatch=null;
        Action showHuolongFollowed=null;
        Action<CatalogEntry> toggleHuolongQueue=item=>{
            var match=System.Text.RegularExpressions.Regex.Match(item.Uri??"",@"(?:\?|&)cid=([A-Za-z0-9]{15})(?:&|$)");
            if(!match.Success){status.Text="Mã bộ HuoLong không hợp lệ.";return;}
            string id=match.Groups[1].Value;
            var existing=seriesQueue.FirstOrDefault(entry=>entry.Source=="Huolong"&&entry.SeriesId==id);
            if(existing!=null){seriesQueue.Remove(existing);status.Text="Đã bỏ khỏi hàng đợi: "+item.Title;}
            else{
                if(jobs.Count(job=>job.Active)+seriesQueue.Count>=5){status.Text="Hàng đợi đã đủ 5 vị trí.";return;}
                seriesQueue.Add(new HongguoSeriesRequest{Source="Huolong",SeriesId=id,Title=item.Title,Cover=item.Cover,
                    Address=item.Uri,Numbers=new int[0]});status.Text="Đã thêm bộ phim vào hàng đợi: "+item.Title;
            }
            persistSeries();safeRefresh();
        };
        Func<CatalogEntry,bool> isHuolongQueued=item=>{
            var match=System.Text.RegularExpressions.Regex.Match(item.Uri??"",@"(?:\?|&)cid=([A-Za-z0-9]{15})(?:&|$)");
            return match.Success&&seriesQueue.Any(entry=>entry.Source=="Huolong"&&entry.SeriesId==match.Groups[1].Value);
        };
        var network=BuildDiscovery(false,enqueue,(select,focus)=>{selectSource=select;focusQuery=focus;},
            (rows,title)=>{if(huolongBatch!=null)huolongBatch(rows,title);},toggleHuolongQueue,isHuolongQueued,
            openFavorites=>showHuolongFollowed=openFavorites);
        Action<Control> show=view=>{resultsHost.Controls.Clear();resultsHost.Controls.Add(view);};
        openVideoLibrary=()=>{show(library);safeRefresh();};
        var tabs=new Dictionary<string,FilmButton>();
        Action<string> importHongguo=path=>{
            try{
                var header=new byte[8];
                using(var file=File.OpenRead(path)){
                    if(file.Read(header,0,8)!=8 || System.Text.Encoding.ASCII.GetString(header,4,4)!="ftyp")
                        throw new IOException("Tệp đã chọn chưa phải MP4 hợp lệ.");
                }
                recordVideo(path);
                status.Text="Đã thêm vào mục Đã tải: "+Path.GetFileName(path);
                log(status.Text);
                search.Clear();
                show(library);
                foreach(var tab in tabs)tab.Value.BackColor=tab.Key=="Mở rộng"?Color.FromArgb(48,59,78):Toolbar;
                safeRefresh();
            }catch(Exception error){status.Text=error.Message;}
        };
        Action findHongguo=null;
        Action showFollowed=null;
        followButton.Click+=delegate{
            if(headingTitle.Text.EndsWith("Huolong",StringComparison.Ordinal)&&showHuolongFollowed!=null)showHuolongFollowed();
            else if(showFollowed!=null)showFollowed();
        };
        Action<List<HongguoEpisode>,string> batch=(rows,title)=>{
            if(rows.Count==1){enqueueVideo(rows[0].Address,CatalogFilename(title,"Video")+" - Tập "+rows[0].Number+(PlatformVideo.SourceOf(rows[0].Address)=="Hongguo"&&!rows[0].RequireFull?" - Xem trước":""),rows[0].RequireFull);return;}
            using(var pick=new FolderBrowserDialog{Description="Chọn thư mục lưu các tập đã chọn",SelectedPath=DownloadPreferences.VideoFolder}){
                if(pick.ShowDialog(this)!=DialogResult.OK)return;
                try{
                    var planned=PlanEpisodes(rows,title,pick.SelectedPath,DownloadPreferences.Quality,jobs);
                    int skipped=rows.Count-planned.Count;
                    jobs.AddRange(planned);
                    if(skipped>0)MessageBox.Show(this,"Đã bỏ qua "+skipped+" tập trùng tên hoặc đang tải.","Hàng đợi");
                    if(planned.Count>0){persist();safeRefresh();pump();}
                }catch(Exception ex){MessageBox.Show(this,ex.Message);}
            }
        };
        huolongBatch=batch;
        Action<HongguoSeries> toggleSeries=series=>{
            string id=series.Address.Split('=')[1];
            var existing=seriesQueue.FirstOrDefault(entry=>entry.SeriesId==id);
            if(existing!=null){seriesQueue.Remove(existing);status.Text="Đã bỏ khỏi hàng đợi: "+series.Title;}
            else{seriesQueue.Add(new HongguoSeriesRequest{SeriesId=id,Title=series.Title,Cover=series.Cover,Address=series.Address,Numbers=new int[0]});
                status.Text="Đã thêm bộ phim vào hàng đợi: "+series.Title;}
            persistSeries();safeRefresh();
        };
        Func<HongguoSeries,bool> isSeriesQueued=series=>seriesQueue.Any(entry=>entry.SeriesId==series.Address.Split('=')[1]);
        Action<HongguoSeries,List<HongguoEpisode>> deferEpisodes=(series,chosen)=>{
            string id=series.Address.Split('=')[1];
            var entry=seriesQueue.FirstOrDefault(value=>value.SeriesId==id);
            if(entry==null){entry=new HongguoSeriesRequest{SeriesId=id,Address=series.Address};seriesQueue.Add(entry);}
            entry.Title=series.Title;entry.Cover=series.Cover;entry.Numbers=chosen.Select(ep=>ep.Number).Distinct().OrderBy(n=>n).ToArray();
            persistSeries();safeRefresh();status.Text="Đã chọn "+entry.Numbers.Length+" tập của "+series.Title+" cho hàng đợi.";
        };
        var hongguo=BuildHongguoDiscovery(batch,toggleSeries,isSeriesQueued,deferEpisodes,importHongguo,
            ()=>logs.PerformClick(),findAction=>findHongguo=findAction,followAction=>showFollowed=followAction);
        Action<string,string> activate=(name,tab)=>{
            if(name!="Đã tải" && name!="Hongguo" && !selectSource(name))return;
            headingTitle.Text="Tải video  ·  "+name;
            foreach(var entry in tabs)entry.Value.BackColor=entry.Key==tab?Color.FromArgb(48,59,78):Toolbar;
            if(name=="Đã tải"){show(library);safeRefresh();}
            else show(name=="Hongguo"?hongguo:network);
        };
        foreach(string name in new[]{"Hongguo","Huolong","MangoTV","WeTV","iQIYI","DramaBox","Anime","Phim truyền hình","Douyin","BiliBili","Xiaohongshu","Mở rộng"}){
            string captured=name;
            var button=new FilmButton("",39,name,true){AccessibleName=name};
            var tip=new ToolTip{InitialDelay=350,ReshowDelay=100};
            tip.SetToolTip(button,name);
            button.Disposed+=delegate{tip.Dispose();};
            sources.Controls.Add(button);tabs.Add(name,button);
            if(new[]{"MangoTV","WeTV","iQIYI","DramaBox","Anime","Phim truyền hình"}.Contains(name)){
                button.Enabled=false;tip.SetToolTip(button,name+" · Chưa có bộ tải độc lập trong SD Studio");
                continue;
            }
            if(name=="Mở rộng"){
                var extra=new ContextMenuStrip();
                foreach(string provider in new[]{"Internet Archive","Wikimedia Commons","Đã tải"}){
                    string capturedProvider=provider;
                    extra.Items.Add(provider,null,delegate{activate(capturedProvider,captured);});
                }
                button.Click+=delegate{extra.Show(button,new Point(0,button.Height));};
                button.Disposed+=delegate{extra.Dispose();};
            }else button.Click+=delegate{activate(captured,captured);};
        }
        find.Click+=delegate{
            if(library.Parent==resultsHost)search.Focus();
            else if(hongguo.Parent==resultsHost)findHongguo();
            else focusQuery();
        };
        activate("Hongguo","Hongguo");
        link.Click+=async delegate {
            if(!link.Enabled)return;
            link.Enabled=false;
            try{
                List<HongguoEpisode> links=null;
                SelectFilmLinks((rows,title)=>links=rows,"Video");
                if(links==null)return;
                if(links.Count==1 && System.Text.RegularExpressions.Regex.IsMatch(links[0].Address,@"^https://hongguoduanju\.com/detail\?series_id=[0-9]{8,24}$")){
                    var series=new HongguoSeries{Address=links[0].Address,Title="Hongguo "+links[0].Address.Split('=')[1]};
                    status.Text="Đang đọc các tập công khai…";
                    var episodes=await Task.Run(()=>HongguoCatalog.ReadEpisodes(series));
                    if(IsDisposed)return;
                    status.Text=episodes.Count+" liên kết tập trên web";
                    ShowHongguoEpisodes(series,episodes,batch,importHongguo);
                }else if(links.Count==1)enqueue(links[0].Address,PlatformVideo.SourceOf(links[0].Address)=="Hongguo"?"Hongguo":"video");
                else ShowFilmPicker("Video",links,batch,null,null);
            }catch(Exception ex){status.Text=ex.Message;
            }finally{link.Enabled=true;}
        };
        queueButton.Click+=delegate{
            using(var dialog=StudioDialog("Hàng đợi tải video",820,680)){
                dialog.MinimumSize=new Size(690,510);
                var frame=new TableLayoutPanel{Dock=DockStyle.Fill,Padding=new Padding(20,16,20,13),RowCount=3,ColumnCount=1};
                frame.RowStyles.Add(new RowStyle(SizeType.Absolute,77));
                frame.RowStyles.Add(new RowStyle(SizeType.Percent,100));
                frame.RowStyles.Add(new RowStyle(SizeType.Absolute,57));
                var header=new Panel{Dock=DockStyle.Fill};
                var title=Caption("Hàng đợi tải video",18,true);title.Dock=DockStyle.Top;title.Height=36;
                var subtitle=Caption("Dùng chung mọi nền tảng · Một bộ nhiều tập chỉ chiếm một vị trí",9,false);
                subtitle.Dock=DockStyle.Top;subtitle.Height=29;
                var slots=Caption((jobs.Count(j=>j.Active)+seriesQueue.Count)+" / 5 vị trí",10,true);
                slots.Dock=DockStyle.Right;slots.Width=100;slots.TextAlign=ContentAlignment.TopRight;
                header.Controls.Add(subtitle);header.Controls.Add(title);header.Controls.Add(slots);
                var actions=new Panel{Dock=DockStyle.Fill};
                var leftActions=new FlowLayoutPanel{Dock=DockStyle.Left,Width=330,WrapContents=false,Padding=new Padding(0,7,0,0)};
                var rightActions=new FlowLayoutPanel{Dock=DockStyle.Right,Width=385,WrapContents=false,
                    FlowDirection=FlowDirection.RightToLeft,Padding=new Padding(0,7,0,0)};
                actions.Controls.Add(leftActions);actions.Controls.Add(rightActions);
                var clearAll=DialogButton("Xóa hàng đợi",145);clearAll.LineIcon="trash";
                var configure=DialogButton("Cấu hình tải",145);configure.LineIcon="gear";
                var stop=DialogButton("Dừng",72);
                var startAll=DialogButton("Tải hàng đợi",155);startAll.LineIcon="download";
                startAll.BackColor=Color.FromArgb(154,175,219);startAll.ForeColor=Color.FromArgb(24,31,45);
                var retry=DialogButton("Thử lại");var remove=DialogButton("Bỏ",65);
                var startSeries=DialogButton("Tải",72);var chooseSeries=DialogButton("Chọn tập",95);
                var close=DialogButton("Ẩn",65);
                Action update=delegate {
                    int index=queueItems.SelectedIndex;
                    var item=index>=0&&index<jobs.Count?jobs[index]:null;
                    bool seriesSelected=index>=jobs.Count && index<jobs.Count+seriesQueue.Count;
                    slots.Text=(jobs.Count(j=>j.Active)+seriesQueue.Count)+" / 5 vị trí";
                    startAll.Enabled=!running&&(seriesQueue.Count>0||jobs.Any(j=>j.Status=="Đã dừng"||j.Status=="Đang chờ"));
                    stop.Enabled=running;
                    retry.Enabled=item!=null&&(item.Status=="Lỗi"||item.Status=="Đã dừng");
                    startSeries.Enabled=seriesSelected;
                    chooseSeries.Enabled=seriesSelected;
                    remove.Enabled=seriesSelected||(item!=null&&item.Status!="Đang tải");
                };
                EventHandler selection=delegate{update();};
                queueItems.SelectedIndexChanged+=selection;
                clearAll.Click+=delegate{
                    if(running){status.Text="Hãy dừng tải trước khi xóa hàng đợi.";return;}
                    if(MessageBox.Show(dialog,"Xóa tất cả mục trong hàng đợi? Các tệp đã tải vẫn được giữ lại.","Xóa hàng đợi",
                        MessageBoxButtons.YesNo,MessageBoxIcon.Question)!=DialogResult.Yes)return;
                    jobs.Clear();seriesQueue.Clear();persist();persistSeries();safeRefresh();update();
                };
                configure.Click+=delegate{dialog.Close();BeginInvoke((Action)(()=>ShowSettingsStudio(6)));};
                stop.Click+=delegate{stopRequested=true;status.Text="Đang dừng sau tập hiện tại…";update();};
                startAll.Click+=async delegate{
                    stopRequested=false;startAll.Enabled=false;
                    foreach(var job in jobs.Where(j=>j.Status=="Đã dừng"&&!File.Exists(j.Path)))job.Status="Đang chờ";
                    foreach(var entry in seriesQueue.ToArray()){
                        try{
                            var episodes=await Task.Run(()=>readSeries(entry));
                            if(dialog.IsDisposed)return;
                            var chosen=entry.Numbers==null||entry.Numbers.Length==0?episodes:episodes.Where(e=>entry.Numbers.Contains(e.Number)).ToList();
                            foreach(var episode in chosen)episode.RequireFull=true;
                            jobs.AddRange(PlanEpisodes(chosen,entry.Title,DownloadPreferences.VideoFolder,DownloadPreferences.Quality,jobs));
                            seriesQueue.Remove(entry);
                        }catch(Exception ex){status.Text="Chưa đọc được "+entry.Title+": "+ex.Message;}
                    }
                    persist();persistSeries();safeRefresh();pump();update();
                };
                EventHandler retryAction=delegate{
                    if(!retry.Enabled)return;
                    jobs[queueItems.SelectedIndex].Status="Đang chờ";persist();safeRefresh();pump();
                };
                retry.Click+=retryAction;
                EventHandler startSeriesAction=async delegate{
                    if(!startSeries.Enabled)return;
                    int index=queueItems.SelectedIndex-jobs.Count;
                    if(index<0||index>=seriesQueue.Count)return;
                    var entry=seriesQueue[index];
                    startSeries.Enabled=false;
                    status.Text="Đang đọc danh sách tập của "+entry.Title+"…";
                    try{
                        var all=await Task.Run(()=>readSeries(entry));
                        var selected=entry.Numbers==null||entry.Numbers.Length==0?all:all.Where(ep=>entry.Numbers.Contains(ep.Number)).ToList();
                        foreach(var ep in selected)ep.RequireFull=true;
                        var planned=PlanEpisodes(selected,entry.Title,DownloadPreferences.VideoFolder,DownloadPreferences.Quality,jobs);
                        if(planned.Count==0)throw new IOException("Không có tập mới để tải.");
                        jobs.AddRange(planned);seriesQueue.Remove(entry);persist();persistSeries();safeRefresh();pump();
                        status.Text="Đã đưa "+planned.Count+" tập của "+entry.Title+" vào hàng đợi tải.";
                    }catch(Exception ex){status.Text=ex.Message;MessageBox.Show(dialog,ex.Message,"Hàng đợi phim");}
                    finally{update();}
                };
                startSeries.Click+=startSeriesAction;
                EventHandler chooseSeriesAction=async delegate{
                    int index=queueItems.SelectedIndex-jobs.Count;
                    if(index<0||index>=seriesQueue.Count)return;
                    var entry=seriesQueue[index];chooseSeries.Enabled=false;
                    try{
                        if(entry.Source=="Huolong"){
                            ShowHuolongEpisodes(new CatalogEntry{Title=entry.Title,Cover=entry.Cover,Uri=entry.Address},null,selected=>{
                                entry.Numbers=selected.Select(e=>e.Number).Distinct().OrderBy(n=>n).ToArray();
                                persistSeries();safeRefresh();
                            });
                        }else{
                            var series=new HongguoSeries{Title=entry.Title,Cover=entry.Cover,Address=entry.Address};
                            var episodes=await Task.Run(()=>HongguoCatalog.ReadEpisodes(series));
                            if(dialog.IsDisposed)return;
                            series.Episodes=episodes.Count;
                            PickHongguo(series,episodes,batch,(s,selected)=>{
                                entry.Numbers=selected.Select(e=>e.Number).Distinct().OrderBy(n=>n).ToArray();
                                persistSeries();safeRefresh();
                            });
                        }
                    }catch(Exception ex){if(!dialog.IsDisposed)MessageBox.Show(dialog,ex.Message,"Chọn tập");}
                    finally{if(!dialog.IsDisposed){chooseSeries.Enabled=true;update();}}
                };
                chooseSeries.Click+=chooseSeriesAction;
                EventHandler removeAction=delegate{
                    if(!remove.Enabled)return;
                    int index=queueItems.SelectedIndex;
                    if(index>=jobs.Count){seriesQueue.RemoveAt(index-jobs.Count);persistSeries();}
                    else{jobs.RemoveAt(index);persist();}
                    safeRefresh();update();
                };
                remove.Click+=removeAction;
                MouseEventHandler cardClick=(sender,e)=>{
                    int index=queueItems.IndexFromPoint(e.Location);
                    if(index<0||index>=queueItems.Items.Count)return;
                    queueItems.SelectedIndex=index;
                    int right=queueItems.ClientSize.Width-10;
                    int x=e.X;
                    if(x>=right-243&&x<right-165){
                        if(index>=jobs.Count)startSeriesAction(sender,EventArgs.Empty);else retryAction(sender,EventArgs.Empty);
                    }else if(x>=right-165&&x<right-71){chooseSeriesAction(sender,EventArgs.Empty);}
                    else if(x>=right-71)removeAction(sender,EventArgs.Empty);
                };
                queueItems.MouseDown+=cardClick;
                close.Click+=delegate{dialog.Close();};dialog.CancelButton=close;
                leftActions.Controls.AddRange(new Control[]{clearAll,configure});
                rightActions.Controls.AddRange(new Control[]{close,startAll,stop});
                try{
                    frame.Controls.Add(header,0,0);frame.Controls.Add(queueItems,0,1);frame.Controls.Add(actions,0,2);
                    dialog.Controls.Add(frame);safeRefresh();update();
                    dialog.ShowDialog(this);
                }finally{frame.Controls.Remove(queueItems);queueItems.SelectedIndexChanged-=selection;queueItems.MouseDown-=cardClick;}
            }
        };
        logs.Click+=delegate{
            using(var dialog=StudioDialog("Nhật ký tải video",790,500)){
                var frame=new Panel{Dock=DockStyle.Fill,Padding=new Padding(14,12,14,12),BackColor=Canvas};
                var textbox=new TextBox{Dock=DockStyle.Fill,Multiline=true,ReadOnly=true,ScrollBars=ScrollBars.Vertical,
                    BorderStyle=BorderStyle.None,BackColor=Toolbar,ForeColor=Ink,Font=new Font("Segoe UI",9f)};
                string filename=Preference("video-download-log");
                try{textbox.Lines=File.Exists(filename)?File.ReadLines(filename).Reverse().Take(200).Reverse().ToArray():messages.ToArray();}
                catch(Exception error){textbox.Text=error.Message;}
                frame.Controls.Add(textbox);dialog.Controls.Add(frame);dialog.ShowDialog(this);
            }
        };
        safeRefresh();
        return outer;
    }
}






