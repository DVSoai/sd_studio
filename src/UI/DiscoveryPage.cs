using System;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Net;
using System.Threading.Tasks;
using System.Windows.Forms;

partial class StudioClone {
    Panel BuildDiscovery(bool manga,Action<string,string> enqueueVideo,Action<Func<string,bool>,Action> bindVideo=null,
        Action<List<HongguoEpisode>,string> enqueueEpisodes=null,Action<CatalogEntry> toggleHuolongQueue=null,
        Func<CatalogEntry,bool> huolongQueued=null,Action<Action> bindHuolongFavorites=null) {
        var host=new Panel{Dock=DockStyle.Fill,BackColor=Canvas};
        var layout=new TableLayoutPanel{Dock=DockStyle.Fill,ColumnCount=1,RowCount=5,Padding=new Padding(5)};
        layout.RowStyles.Add(new RowStyle(SizeType.AutoSize));layout.RowStyles.Add(new RowStyle(SizeType.AutoSize));
        layout.RowStyles.Add(new RowStyle(SizeType.Percent,100));
        layout.RowStyles.Add(new RowStyle(SizeType.AutoSize));layout.RowStyles.Add(new RowStyle(SizeType.AutoSize));
        var filters=new FlowLayoutPanel{AutoSize=true,Dock=DockStyle.Fill,WrapContents=true};
        var source=new ComboBox{Width=160,DropDownStyle=ComboBoxStyle.DropDownList,BackColor=Toolbar,ForeColor=Ink,AccessibleName="Nguồn danh mục"};
        source.Items.AddRange(manga?MangaSource.Names:new object[]{"Hongguo","Huolong","Douyin","BiliBili","Xiaohongshu","Internet Archive","Wikimedia Commons"});
        source.SelectedIndex=manga?0:3;
        var location=new TextBox{Width=235,AccessibleName="URL danh mục JSON",Visible=false};
        var phrase=new TextBox{Width=260,AccessibleName=manga?"Tìm tên truyện":"Tìm video",BackColor=Toolbar,ForeColor=Ink};
        var search=DialogButton("Tìm kiếm",92);
        if(bindVideo!=null){
            source.Visible=false;
            phrase.AutoSize=false;
            phrase.Height=33;
            phrase.Margin=new Padding(6,4,5,4);
            phrase.HandleCreated+=delegate{SendMessage(phrase.Handle,0x1501,new IntPtr(1),"Tìm video hoặc dán liên kết…");};
        }
        filters.Controls.AddRange(new Control[]{source,location,phrase,search});layout.Controls.Add(filters);
        var huolongGenres=new FlowLayoutPanel{AutoSize=true,Dock=DockStyle.Fill,WrapContents=false,Visible=false,
            BackColor=Canvas,Padding=new Padding(4,3,0,2)};
        var huolongLabel=Caption("Thể loại",9,false);
        huolongLabel.Margin=new Padding(3,9,11,0);
        huolongGenres.Controls.Add(huolongLabel);
        var huolongGenreButtons=new Dictionary<string,FilmButton>();
        foreach(var item in new[]{new[]{"","Tất cả"},new[]{"1","Huyền huyễn"},new[]{"2","Đô thị"},
            new[]{"3","Cổ trang"},new[]{"4","Tình cảm"},new[]{"5","Huyền nghi"}}){
            var button=new FilmButton(item[1],item[0]==""?86:113,"HuoGenre:"+item[0]);
            huolongGenreButtons.Add(item[0],button);huolongGenres.Controls.Add(button);
        }
        layout.Controls.Add(huolongGenres);

        var rows=new FlowLayoutPanel{Dock=DockStyle.Fill,AutoScroll=true,BackColor=Canvas,Padding=new Padding(4),WrapContents=true};
        var cardHost=new Panel{Dock=DockStyle.Fill,BackColor=Canvas};
        var huolongRows=new Panel{Dock=DockStyle.Fill,BackColor=Canvas,Visible=false};
        cardHost.Controls.Add(rows);cardHost.Controls.Add(huolongRows);
        layout.Controls.Add(cardHost);
        var footer=new FlowLayoutPanel{AutoSize=true,Anchor=AnchorStyles.None,WrapContents=false,
            Margin=new Padding(0,3,0,3)};
        var back=new FilmButton("Trang trước",113,"previous",true);
        var next=new FilmButton("Trang sau",106,"next");
        back.Height=next.Height=34;
        back.Margin=next.Margin=new Padding(2,0,2,0);
        var parent=DialogButton("Về danh mục",105);parent.Visible=false;
        var counter=new FilmPageLabel{Text="Trang 1",Size=new Size(128,34),
            Font=new Font("Segoe UI",9f),Margin=new Padding(2,0,2,0)};
        footer.Controls.AddRange(new Control[]{back,counter,next,parent});layout.Controls.Add(footer);
        var status=Caption("Chọn nguồn và nhập từ khóa.",9,false);layout.Controls.Add(status);host.Controls.Add(layout);
        string currentSource=null,currentQuery="",currentLocation="",huolongGenre="";
        int page=1;
        bool huolongMore=false;
        var pages=new Dictionary<Tuple<string,string,int>,Tuple<DateTime,HuolongPage>>();
        int lastHuolongPage=1;
        string lastHuolongQuery="";
        string huolongFavoritePath=Path.Combine(DownloadStateFolder,"huolong-favorites.json");
        List<HuolongFavorite> huolongFavorites;
        try{huolongFavorites=RestoreHuolongFavorites(huolongFavoritePath);}
        catch(Exception ex){huolongFavorites=new List<HuolongFavorite>();status.Text="Không đọc được Yêu thích HuoLong: "+ex.Message;}
        Action<CatalogEntry> toggleFavorite=item=>{
            string id=System.Text.RegularExpressions.Regex.Match(item.Uri??"",@"(?:\?|&)cid=([A-Za-z0-9]{15})(?:&|$)").Groups[1].Value;
            if(id.Length==0)return;
            var found=huolongFavorites.FirstOrDefault(f=>f.Id==id);
            if(found!=null)huolongFavorites.Remove(found);
            else{int count;Int32.TryParse((item.Detail??"").Split(' ')[0],out count);
                huolongFavorites.Add(new HuolongFavorite{Id=id,Title=item.Title,Cover=item.Cover,Address=item.Uri,Episodes=count});}
            try{SaveHuolongFavorites(huolongFavoritePath,huolongFavorites);}
            catch(Exception ex){status.Text="Không lưu được Yêu thích: "+ex.Message;}
        };
        CatalogEntry mangaTitle=null;
        bool busy=false;
        int generation=0;
        Action<bool> lockControls=blocked=>{
            busy=blocked;source.Enabled=phrase.Enabled=search.Enabled=location.Enabled=!blocked;
            back.Enabled=!blocked && page>1;next.Enabled=!blocked;
            parent.Enabled=!blocked;
        };
        Action<List<CatalogEntry>,Action<CatalogEntry>> render=(entries,choose)=>{
            int renderId=++generation;
            while(rows.Controls.Count>0)rows.Controls[0].Dispose();
            while(huolongRows.Controls.Count>0)huolongRows.Controls[0].Dispose();
            foreach(var item in entries){
                if(!manga&&currentSource=="Huolong"){
                    int episodeCount=0;
                    Int32.TryParse((item.Detail??"").Split(' ')[0],out episodeCount);
                    var card=new Panel{Width=200,Height=331,Margin=new Padding(4,2,4,5),BackColor=Canvas,Cursor=Cursors.Hand};
                    var coverWidget=new FilmCover{Count=episodeCount,Bounds=new Rectangle(0,0,200,290),
                        BackColor=Toolbar,Cursor=Cursors.Hand,AccessibleName=item.Title};
                    var filmLabel=Caption(item.Title,9,true);filmLabel.AutoSize=false;filmLabel.AutoEllipsis=true;
                    filmLabel.Bounds=new Rectangle(0,295,200,35);filmLabel.Cursor=Cursors.Hand;
                    var download=new FilmButton("Tải",160,"download"){
                        Bounds=new Rectangle(20,123,160,40),Visible=false,PosterAction=true,PosterPrimary=true,
                        AccessibleName="Chọn tập để tải " + item.Title};
                    var queue=new FilmButton(huolongQueued!=null&&huolongQueued(item)?"Bỏ hàng đợi":"Thêm hàng đợi",160,"plus"){
                        Bounds=new Rectangle(20,169,160,39),Visible=false,PosterAction=true,
                        AccessibleName="Thêm hoặc bỏ hàng đợi " + item.Title};
                    var heart=new FilmButton("",31,"favorite"){
                        Bounds=new Rectangle(coverWidget.Width-38,7,31,31),AccessibleName="Thêm hoặc bỏ yêu thích " + item.Title};
                    heart.BackColor=huolongFavorites.Any(f=>item.Uri!=null&&item.Uri.Contains("cid="+f.Id))?
                        Color.FromArgb(100,45,68):Toolbar;
                    heart.Click+=delegate{toggleFavorite(item);heart.BackColor=huolongFavorites.Any(f=>item.Uri!=null&&item.Uri.Contains("cid="+f.Id))?
                        Color.FromArgb(100,45,68):Toolbar;heart.Invalidate();};
                    EventHandler open=(sender,e)=>choose(item);
                    coverWidget.Click+=open;filmLabel.Click+=open;download.Click+=open;
                    queue.Click+=delegate{if(toggleHuolongQueue==null)return;toggleHuolongQueue(item);
                        queue.Text=huolongQueued!=null&&huolongQueued(item)?"Bỏ hàng đợi":"Thêm hàng đợi";queue.Invalidate();};
                    Action show=()=>{coverWidget.Dimmed=true;coverWidget.Invalidate();download.PosterExpanded=true;queue.PosterExpanded=true;
                        download.Visible=queue.Visible=true;download.BringToFront();queue.BringToFront();heart.BringToFront();};
                    Action hide=()=>{if(!card.ClientRectangle.Contains(card.PointToClient(Cursor.Position))){download.Visible=queue.Visible=false;
                        download.PosterExpanded=queue.PosterExpanded=false;coverWidget.Dimmed=false;coverWidget.Invalidate();}};
                    card.MouseEnter+=delegate{show();};coverWidget.MouseEnter+=delegate{show();};
                    card.MouseLeave+=delegate{hide();};coverWidget.MouseLeave+=delegate{hide();};download.MouseLeave+=delegate{hide();};queue.MouseLeave+=delegate{hide();};
                    card.Controls.Add(coverWidget);card.Controls.Add(filmLabel);card.Controls.Add(download);card.Controls.Add(queue);card.Controls.Add(heart);
                    heart.BringToFront();huolongRows.Controls.Add(card);
                    Uri poster;
                    if(Uri.TryCreate(item.Cover,UriKind.Absolute,out poster)&&poster.Scheme=="https")
                        FillCatalogCover(coverWidget,poster,()=>generation==renderId);
                    continue;
                }
                var tile=Card();tile.Dock=DockStyle.None;tile.Width=manga?157:137;tile.Height=manga?233:225;tile.RowCount=3;tile.Padding=new Padding(7);
                tile.RowStyles.Add(new RowStyle(SizeType.Percent,100));tile.RowStyles.Add(new RowStyle(SizeType.Absolute,40));
                tile.RowStyles.Add(new RowStyle(SizeType.Absolute,25));
                var cover=new PictureBox{Dock=DockStyle.Fill,SizeMode=PictureBoxSizeMode.Zoom,BackColor=Toolbar,Cursor=Cursors.Hand};
                var title=new Label{Text=item.Title,Dock=DockStyle.Fill,ForeColor=Ink,AutoEllipsis=true,Cursor=Cursors.Hand};
                var desc=new Label{Text=item.Detail,Dock=DockStyle.Fill,ForeColor=Muted,AutoEllipsis=true,Font=new Font("Segoe UI",8)};
                cover.Click+=delegate{choose(item);};title.Click+=delegate{choose(item);};
                tile.Controls.Add(cover);tile.Controls.Add(title);tile.Controls.Add(desc);rows.Controls.Add(tile);
                Uri image;
                if(Uri.TryCreate(item.Cover,UriKind.Absolute,out image)&&image.Scheme=="https")
                    FillCatalogCover(cover,image,()=>generation==renderId);
            }
        };
        Action arrangeHuolong=delegate{
            if(currentSource!="Huolong"||huolongRows.ClientSize.Width<200||huolongRows.ClientSize.Height<100)return;
            var metrics=CatalogCardLayout.Fit(huolongRows.ClientSize,huolongRows.Font.Height);
            int width=metrics.PosterWidth,height=metrics.PosterHeight;
            huolongRows.SuspendLayout();
            for(int index=0;index<huolongRows.Controls.Count;index++){
                Control card=huolongRows.Controls[index];
                var cover=card.Controls.OfType<FilmCover>().FirstOrDefault();
                if(cover==null)continue;
                card.Margin=Padding.Empty;
                card.Bounds=CatalogCardLayout.Cell(metrics,index);
                cover.Bounds=new Rectangle(6,3,width,height);
                var title=card.Controls.OfType<Label>().FirstOrDefault();
                if(title!=null)title.Bounds=new Rectangle(6,height+8,width,metrics.CellHeight-height-10);
                var actions=card.Controls.OfType<FilmButton>().Where(b=>b.PosterAction).ToArray();
                if(actions.Length>0)actions[0].Bounds=new Rectangle(20,Math.Max(12,height/2-42),width-28,42);
                if(actions.Length>1)actions[1].Bounds=new Rectangle(20,Math.Max(55,height/2+7),width-28,41);
                var heart=card.Controls.OfType<FilmButton>().FirstOrDefault(b=>b.AccessibleName.StartsWith("Thêm hoặc bỏ yêu thích"));
                if(heart!=null)heart.Bounds=new Rectangle(width-32,10,31,31);
            }
            huolongRows.ResumeLayout(false);
        };
        huolongRows.SizeChanged+=delegate{arrangeHuolong();};
        Func<string,string> browserHome=selected=>manga?MangaSource.BrowserHome(selected):null;
        Action<string> openBrowser=address=>{
            try{System.Diagnostics.Process.Start(new System.Diagnostics.ProcessStartInfo(address){UseShellExecute=true});}
            catch(Exception error){status.Text=error.Message;}
        };
        Action load=null;
        var stopChapter=DialogButton("Dừng tải",110);stopChapter.Visible=false;footer.Controls.Add(stopChapter);
        System.Threading.CancellationTokenSource chapterJob=null;
        stopChapter.Click+=delegate{if(chapterJob!=null){chapterJob.Cancel();stopChapter.Enabled=false;status.Text="Dừng sau trang hiện tại…";}};
        Action<CatalogEntry> downloadChapter=async chapter=>{
            if(busy)return;
            string root=DownloadPreferences.MangaFolder;
            string raw=(mangaTitle==null?"":mangaTitle.Title+" - ")+chapter.Title;
            string name=CatalogFilename(raw,"Chương");
            lockControls(true);status.Text="Đang lấy trang và tải chương…";
            var job=chapterJob=new System.Threading.CancellationTokenSource();stopChapter.Visible=stopChapter.Enabled=true;
            IProgress<string> report=new Progress<string>(message=>{if(chapterJob==job&&!job.IsCancellationRequested)status.Text=message;});
            try{
                string saved=await Task.Run(()=>MangaDownloadPage.DownloadChapter(root,name,MangaSource.Pages(currentSource,chapter),
                    currentSource+Environment.NewLine+chapter.Detail+Environment.NewLine+chapter.Uri,job.Token,(done,total)=>report.Report(name+" · "+done+" / "+total+" trang"),chapterUri:currentSource=="MangaDex"?chapter.Uri:null));
                LibraryPage.SaveFolder(LibraryPage.Config(true),root);
                status.Text="Đã lưu "+LibraryPage.Pages(saved).Length+" trang vào "+saved;
             }catch(OperationCanceledException){status.Text="Đã dừng. Mở Kho manga để tải tiếp.";}
            catch(Exception error){status.Text=error.Message;}
            finally{chapterJob=null;job.Dispose();stopChapter.Visible=false;lockControls(false);}
        };
        Action<CatalogEntry> openTitle=async title=>{
            if(busy)return;
            lockControls(true);status.Text="Đang xem danh sách chương…";
            try{
                var chapters=await Task.Run(()=>MangaSource.Chapters(currentSource,title));
                mangaTitle=title;parent.Visible=true;back.Visible=next.Visible=false;
                counter.Text=title.Title;
                if(currentSource==MangaCreatorsCatalog.Source){
                    render(chapters,item=>openBrowser(item.Uri));
                    status.Text="Chọn chương để đọc trên trang nhà phát hành.";
                }else{
                    render(chapters,downloadChapter);
                    status.Text=chapters.Count+" chương · chọn để tải";
                }
            }catch(Exception error){status.Text=error.Message;}
            finally{lockControls(false);}
        };
        load=async delegate{
            if(busy)return;
            lockControls(true);status.Text="Đang đọc danh mục…";
            int requested=page;
            try{
                List<CatalogEntry> result;
                if(!manga&&currentSource=="Huolong"){
                    var key=Tuple.Create(huolongGenre,currentQuery,requested);
                    Tuple<DateTime,HuolongPage> cached;
                    if(!pages.TryGetValue(key,out cached)||cached.Item1<=DateTime.UtcNow){
                        var fetched=RunSourceScan("nguồn",()=>currentQuery.Length>0?
                            HuolongCatalog.Search(requested,currentQuery):HuolongCatalog.Browse(requested,huolongGenre));
                        if(pages.Count>=40)pages.Remove(pages.OrderBy(pair=>pair.Value.Item1).First().Key);
                        pages[key]=cached=Tuple.Create(DateTime.UtcNow.AddMinutes(5),fetched);
                    }
                    lastHuolongPage=requested;lastHuolongQuery=currentQuery;
                    huolongMore=cached.Item2.HasNext;
                    result=cached.Item2.Series.Select(item=>new CatalogEntry{Title=item.Title,Cover=item.Cover,
                        Uri=item.Address,Detail=item.Episodes+" tập"}).ToList();
                }else{
                Func<List<CatalogEntry>> read=()=>{
                    Func<List<CatalogEntry>> fetch=()=>{
                        return manga?MangaSource.Search(currentSource,currentLocation,currentQuery,requested)
                            :PlatformVideo.Sources.Contains(currentSource)?PlatformVideo.Lookup(currentSource,currentQuery,requested)
                            :VideoCatalogBackend.Search(currentSource,currentQuery,requested);
                    };
                    string cacheKey=string.Join("\n",manga?"manga":"video",currentSource,currentLocation,currentQuery,huolongGenre);
                    return requested==1?CatalogDiskCache.FirstPage(cacheKey,fetch):fetch();
                };
                result=manga?await Task.Run(read):RunSourceScan("nguồn",read);
                }
                counter.Text="Trang "+page+" · "+result.Count+" mục";
                Action<CatalogEntry> action=manga?openTitle:currentSource=="Huolong"
                    ?new Action<CatalogEntry>(item=>{
                        try{ShowHuolongEpisodes(item,enqueueEpisodes);}catch(Exception error){status.Text=error.Message;}
                    })
                    :new Action<CatalogEntry>(item=>enqueueVideo(item.Uri,CatalogFilename(item.Title,"video")));
                render(result,action);
                if(currentSource=="Huolong")arrangeHuolong();
                status.Text=result.Count==0?"Không tìm thấy mục nào.":"Chọn "+(manga?"truyện để xem chương.":"video để chọn nơi tải.");
                lockControls(false);next.Enabled=currentSource=="Huolong"?huolongMore:
                    result.Count>=(currentSource=="Internet Archive"?8:currentSource=="Wikimedia Commons"?16:currentSource=="BiliBili"?12:currentSource==MangaSource.JsonName?18:24);
            }catch(Exception error){status.Text=error.Message;lockControls(false);next.Enabled=false;}
        };
        Action start=delegate {
            if(busy)return;
            string selected=(string)source.SelectedItem;
            string home=browserHome(selected);
            if(home!=null){openBrowser(home);return;}
            if(string.IsNullOrWhiteSpace(phrase.Text)&&selected!=MangaCreatorsCatalog.Source&&selected!="Huolong"){status.Text="Nhập từ khóa hoặc liên kết.";return;}
            currentSource=selected;currentQuery=phrase.Text.Trim();currentLocation=location.Text.Trim();
            page=1;mangaTitle=null;parent.Visible=false;back.Visible=next.Visible=true;load();
        };
        search.Click+=delegate{start();};
        phrase.KeyDown+=(sender,e)=>{if(e.KeyCode==Keys.Enter){e.SuppressKeyPress=true;start();}};
        Action syncSource=delegate{
            if(busy)return;
            ++generation;
            while(rows.Controls.Count>0)rows.Controls[0].Dispose();
            while(huolongRows.Controls.Count>0)huolongRows.Controls[0].Dispose();
            currentSource=null;page=1;
            parent.Visible=false;back.Visible=next.Visible=true;
            back.Enabled=next.Enabled=false;counter.Text="Trang 1";
            string selected=(string)source.SelectedItem;
            rows.Visible=selected!="Huolong";
            huolongRows.Visible=selected=="Huolong";
            if(selected=="Huolong")huolongRows.BringToFront();else rows.BringToFront();
            location.Visible=manga && selected==MangaSource.JsonName;
            huolongGenres.Visible=!manga && selected=="Huolong";
            string home=browserHome(selected);
            if(home!=null){
                ++generation;
                while(rows.Controls.Count>0)rows.Controls[0].Dispose();
                while(huolongRows.Controls.Count>0)huolongRows.Controls[0].Dispose();
                phrase.Visible=false;
                back.Enabled=next.Enabled=false;
                parent.Visible=false;
                counter.Text="";
                search.Text="Mở nguồn";
                status.Text=selected+": chưa có đường tải được xác minh trong bản clone.";
                return;
            }
            phrase.Visible=true;
            if(selected=="Huolong"){
                phrase.Visible=search.Visible=false;search.Text="Tìm phim";
                currentSource="Huolong";phrase.Text=currentQuery=lastHuolongQuery;currentLocation="";page=lastHuolongPage;load();return;
            }
            search.Visible=true;
            search.Text=selected=="Douyin" || selected=="Xiaohongshu" || selected=="Hongguo"?"Đọc liên kết":"Tìm kiếm";
            status.Text=selected=="Douyin" || selected=="Xiaohongshu" || selected=="Hongguo"?"Dán URL video công khai của nguồn đã chọn.":"Chọn nguồn và nhập từ khóa.";
        };
        source.SelectedIndexChanged+=delegate{syncSource();};
        foreach(var entry in huolongGenreButtons){
            string selectedGenre=entry.Key;
            entry.Value.Click+=delegate{
                if(currentSource!="Huolong"||busy||(selectedGenre==huolongGenre&&currentQuery.Length==0&&huolongRows.Controls.Count>0))return;
                huolongGenre=selectedGenre;currentQuery="";phrase.Clear();page=1;
                foreach(var button in huolongGenreButtons)button.Value.BackColor=button.Key==selectedGenre?
                    Color.FromArgb(48,59,78):Toolbar;
                load();
            };
        }
        if(bindVideo!=null){
            bindVideo(selected=>{
                if(busy)return false;
                if(selected=="Huolong"&&currentSource==selected&&huolongRows.Controls.Count>0)return true;
                phrase.Clear();
                if(!Equals(source.SelectedItem,selected))source.SelectedItem=selected;else syncSource();
                return true;
            },()=>{if(currentSource=="Huolong"){phrase.Visible=search.Visible=true;}phrase.Focus();});
            syncSource();
        }
        if(bindHuolongFavorites!=null)bindHuolongFavorites(()=>{
            using(var dialog=StudioDialog("Theo dõi phim · HuoLong",650,500)){
                var frame=new TableLayoutPanel{Dock=DockStyle.Fill,Padding=new Padding(16),RowCount=3,ColumnCount=1};
                frame.RowStyles.Add(new RowStyle(SizeType.Absolute,43));
                frame.RowStyles.Add(new RowStyle(SizeType.Percent,100));
                frame.RowStyles.Add(new RowStyle(SizeType.Absolute,48));
                frame.Controls.Add(Caption("Theo dõi phim · HuoLong",17,true),0,0);
                var list=new ListBox{Dock=DockStyle.Fill,BackColor=Toolbar,ForeColor=Ink,BorderStyle=BorderStyle.None,
                    Font=new Font("Segoe UI",10f),ItemHeight=30};
                Action refreshFavorites=()=>{list.Items.Clear();foreach(var favorite in huolongFavorites)list.Items.Add(favorite.Title);};
                refreshFavorites();
                frame.Controls.Add(list,0,1);
                var actions=new FlowLayoutPanel{Dock=DockStyle.Fill,FlowDirection=FlowDirection.RightToLeft};
                var close=DialogButton("Đóng",80);var remove=DialogButton("Bỏ theo dõi",120);var episodes=DialogButton("Chọn tập",100);
                close.Click+=delegate{dialog.Close();};
                remove.Click+=delegate{if(list.SelectedIndex<0)return;huolongFavorites.RemoveAt(list.SelectedIndex);
                    SaveHuolongFavorites(huolongFavoritePath,huolongFavorites);refreshFavorites();};
                episodes.Click+=delegate{if(list.SelectedIndex<0)return;var favorite=huolongFavorites[list.SelectedIndex];
                    var item=new CatalogEntry{Title=favorite.Title,Cover=favorite.Cover,Uri=favorite.Address,Detail=favorite.Episodes+" tập"};
                    ShowHuolongEpisodes(item,enqueueEpisodes);};
                actions.Controls.AddRange(new Control[]{close,remove,episodes});frame.Controls.Add(actions,0,2);
                dialog.Controls.Add(frame);dialog.ShowDialog(this);
            }
        });
        back.Click+=delegate{if(!busy&&page>1){page--;load();}};
        next.Click+=delegate{if(!busy&&currentSource!=null){page++;load();}};
        parent.Click+=delegate{if(busy)return;mangaTitle=null;parent.Visible=false;back.Visible=next.Visible=true;load();};
        back.Enabled=next.Enabled=false;
        return host;
    }

    static string CatalogFilename(string title,string fallback) {
        string result=new string((title??"").Select(ch=>Path.GetInvalidFileNameChars().Contains(ch)?'_':ch).Take(100).ToArray()).Trim().TrimEnd('.');
        return result.Length==0?fallback:result;
    }

    static async void FillCatalogCover(PictureBox cover,Uri uri,Func<bool> showing,bool keepRatio=false) {
        try{
            var bitmap=await Task.Run(()=>{
                byte[] cached=CatalogDiskCache.Read("poster",uri.AbsoluteUri);
                if(cached!=null){
                    try{return CatalogCoverBitmap(cached,keepRatio);}
                    catch(ArgumentException){}
                }
                var request=(HttpWebRequest)WebRequest.Create(uri);
                request.Timeout=request.ReadWriteTimeout=5000;
                request.AllowAutoRedirect=false;
                using(var response=(HttpWebResponse)request.GetResponse())
                using(var input=response.GetResponseStream())
                using(var data=new MemoryStream()){
                    var buffer=new byte[4096];
                    int read;
                    while((read=input.Read(buffer,0,buffer.Length))>0){
                        if(data.Length+read>CatalogDiskCache.EntryLimit)return null;
                        data.Write(buffer,0,read);
                    }
                    byte[] bytes=data.ToArray();
                    var result=CatalogCoverBitmap(bytes,keepRatio);
                    CatalogDiskCache.Write("poster",uri.AbsoluteUri,bytes);
                    return result;
                }
            });
            if(bitmap==null)return;
            if(cover.IsDisposed||!showing()){bitmap.Dispose();return;}
            cover.Image=bitmap;cover.Disposed+=delegate{bitmap.Dispose();};
            // Poster actions paint the portion of the cover underneath them.
            // Refresh those controls after the asynchronous image load completes.
            if(cover.Parent!=null)foreach(Control sibling in cover.Parent.Controls)
                if(sibling is FilmButton)sibling.Invalidate();
        }catch(Exception){}
    }

    static Bitmap CatalogCoverBitmap(byte[] bytes,bool keepRatio) {
        using(var data=new MemoryStream(bytes,false))
        using(var image=Image.FromStream(data)){
            if(!keepRatio)return new Bitmap(image,128,156);
            double scale=Math.Min(1,Math.Min(240.0/image.Width,320.0/image.Height));
            return new Bitmap(image,Math.Max(1,(int)(image.Width*scale)),Math.Max(1,(int)(image.Height*scale)));
        }
    }
}





