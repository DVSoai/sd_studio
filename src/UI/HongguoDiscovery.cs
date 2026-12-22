using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using System.Windows.Forms;

partial class StudioClone {
    Panel BuildHongguoDiscovery(Action<List<HongguoEpisode>,string> enqueue,Action<HongguoSeries> toggleSeries,
        Func<HongguoSeries,bool> isSeriesQueued,Action<HongguoSeries,List<HongguoEpisode>> deferEpisodes,
        Action<string> import,Action showLog,Action<Action> bindFind,Action<Action> bindFollow) {
        var host=new Panel{Dock=DockStyle.Fill,BackColor=Canvas};
        var layout=new TableLayoutPanel{Dock=DockStyle.Fill,ColumnCount=1,RowCount=3,Padding=new Padding(0,1,0,0)};
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute,54));
        layout.RowStyles.Add(new RowStyle(SizeType.Percent,100));
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute,40));
        var filters=Card();
        filters.RowCount=1;filters.ColumnCount=2;filters.Padding=new Padding(8,2,8,2);
        filters.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,100));
        filters.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute,182));
        var types=new FlowLayoutPanel{Dock=DockStyle.Fill,WrapContents=false,AutoScroll=false,Margin=Padding.Empty};
        var typeLabel=Caption("Thể loại",9,false);typeLabel.Margin=new Padding(3,9,9,0);
        types.Controls.Add(typeLabel);
        var typeButtons=new[]{new FilmButton("Mạn kịch",110,"Mạn kịch"),new FilmButton("Phim người thật",153,"Phim người thật"),new FilmButton("Phim AI",100,"Phim AI")};
        types.Controls.AddRange(typeButtons);
        filters.Controls.Add(types,0,0);
        var topics=new SettingsDropDown{Dock=DockStyle.Fill,DropDownStyle=ComboBoxStyle.DropDownList,AccessibleName="Chủ đề phim",
            BackColor=Toolbar,ForeColor=Ink,Margin=new Padding(0,7,0,0),MaxDropDownItems=12,
            DrawMode=DrawMode.OwnerDrawFixed,FlatStyle=FlatStyle.Flat,ItemHeight=24};
        topics.DrawItem+=(sender,e)=>{
            bool highlight=(e.State&DrawItemState.Selected)!=0;
            using(var background=new SolidBrush(highlight?Color.FromArgb(58,74,103):Toolbar))
                e.Graphics.FillRectangle(background,e.Bounds);
            if(e.Index>=0)TextRenderer.DrawText(e.Graphics,topics.Items[e.Index].ToString(),topics.Font,e.Bounds,Ink,
                 TextFormatFlags.VerticalCenter|TextFormatFlags.EndEllipsis);
        };
        var topicButton=new FilmTopicButton{Width=175,Height=32,Anchor=AnchorStyles.Right|AnchorStyles.Top,
            Margin=new Padding(0,7,0,0),AccessibleName="Chủ đề phim"};
        filters.Controls.Add(topicButton,1,0);
        Form openTopicPopup=null;
        topicButton.Click+=delegate{
            if(openTopicPopup!=null&&!openTopicPopup.IsDisposed){openTopicPopup.Close();return;}
            var popup=new Form{FormBorderStyle=FormBorderStyle.None,ShowInTaskbar=false,KeyPreview=true,
                StartPosition=FormStartPosition.Manual,Size=new Size(300,379),BackColor=PanelColor,ForeColor=Ink};
            openTopicPopup=popup;
            popup.Deactivate+=(s,e)=>popup.Close();
            popup.FormClosed+=(s,e)=>{if(openTopicPopup==popup)openTopicPopup=null;popup.Dispose();};
            {
                Point origin=topicButton.PointToScreen(new Point(topicButton.Width-popup.Width,topicButton.Height+3));
                var screen=Screen.FromControl(topicButton).WorkingArea;
                popup.Location=new Point(Math.Max(screen.Left,Math.Min(origin.X,screen.Right-popup.Width)),
                    Math.Max(screen.Top,Math.Min(origin.Y,screen.Bottom-popup.Height)));
                using(var outline=StudioShapes.Round(new Rectangle(0,0,popup.Width,popup.Height),10))popup.Region=new Region(outline);
                var holder=new TableLayoutPanel{Dock=DockStyle.Fill,Padding=new Padding(12,9,12,11),RowCount=3,ColumnCount=1};
                holder.RowStyles.Add(new RowStyle(SizeType.Absolute,30));
                holder.RowStyles.Add(new RowStyle(SizeType.Absolute,44));
                holder.RowStyles.Add(new RowStyle(SizeType.Percent,100));
                var header=new Panel{Dock=DockStyle.Fill,BackColor=PanelColor};
                var heading=Caption("Chủ đề phim",10,true);heading.Dock=DockStyle.Left;heading.Width=160;
                var total=Caption(topics.Items.Count+" chủ đề",9,false);total.Dock=DockStyle.Right;
                total.Width=95;total.TextAlign=ContentAlignment.MiddleRight;
                header.Controls.Add(heading);header.Controls.Add(total);
                var searchFrame=new Panel{Dock=DockStyle.Fill,Margin=new Padding(0,2,0,7),BackColor=PanelColor};
                var filter=new TextBox{BorderStyle=BorderStyle.None,BackColor=Color.FromArgb(28,34,46),ForeColor=Ink,
                    Font=new Font("Segoe UI",9f)};
                filter.Location=new Point(11,9);
                searchFrame.Resize+=delegate{filter.Width=Math.Max(50,searchFrame.Width-22);};
                searchFrame.Paint+=(s,e)=>{
                    e.Graphics.SmoothingMode=System.Drawing.Drawing2D.SmoothingMode.AntiAlias;
                    using(var round=StudioShapes.Round(new Rectangle(0,0,searchFrame.Width-1,searchFrame.Height-1),8))
                    using(var fill=new SolidBrush(Color.FromArgb(28,34,46)))
                    using(var edge=new Pen(Color.FromArgb(89,111,148))){e.Graphics.FillPath(fill,round);e.Graphics.DrawPath(edge,round);}
                };
                searchFrame.Controls.Add(filter);
                filter.HandleCreated+=delegate{SendMessage(filter.Handle,0x1501,new IntPtr(1),"Tìm chủ đề…");};
                var list=new FilmTopicList{Dock=DockStyle.Fill,BackColor=PanelColor,ForeColor=Ink,BorderStyle=BorderStyle.None,
                    DrawMode=DrawMode.OwnerDrawFixed,ItemHeight=32,IntegralHeight=false};
                var listFrame=new Panel{Dock=DockStyle.Fill,BackColor=PanelColor};
                var listTrack=new FilmListTrack{Dock=DockStyle.Right,Target=list};
                listFrame.Controls.Add(list);listFrame.Controls.Add(listTrack);listTrack.BringToFront();
                list.MouseWheel+=(s,e)=>listTrack.Invalidate();
                list.DrawItem+=(s,e)=>{
                    if(e.Index<0)return;
                    bool selected=(e.State&DrawItemState.Selected)!=0;
                    e.Graphics.SmoothingMode=System.Drawing.Drawing2D.SmoothingMode.AntiAlias;
                    var row=new Rectangle(e.Bounds.X+2,e.Bounds.Y+1,e.Bounds.Width-5,e.Bounds.Height-2);
                    if(selected)using(var shape=StudioShapes.Round(row,6))
                        using(var fill=new SolidBrush(Color.FromArgb(48,63,91)))e.Graphics.FillPath(fill,shape);
                    else using(var pen=new Pen(Color.FromArgb(42,53,71)))e.Graphics.DrawLine(pen,row.Left+2,row.Bottom,row.Right-2,row.Bottom);
                    if(selected)TextRenderer.DrawText(e.Graphics,"✓",list.Font,new Rectangle(row.X+7,row.Y,20,row.Height),
                        Color.FromArgb(160,181,225),TextFormatFlags.VerticalCenter);
                    TextRenderer.DrawText(e.Graphics,list.Items[e.Index].ToString(),list.Font,
                        new Rectangle(e.Bounds.X+(selected?36:12),e.Bounds.Y,e.Bounds.Width-(selected?43:20),e.Bounds.Height),Ink,
                        TextFormatFlags.VerticalCenter|TextFormatFlags.EndEllipsis);
                };
                Action refresh=()=>{
                    list.Items.Clear();foreach(HongguoTopic item in topics.Items)
                        if(item.Label.IndexOf(filter.Text.Trim(),StringComparison.CurrentCultureIgnoreCase)>=0)list.Items.Add(item);
                    if(filter.Text.Length==0&&topics.SelectedItem!=null)list.SelectedItem=topics.SelectedItem;
                };
                filter.TextChanged+=delegate{refresh();};
                list.Click+=delegate{
                    var selected=list.SelectedItem as HongguoTopic;if(selected==null)return;
                    popup.Close();topics.SelectedItem=selected;topicButton.Text=selected.Label;
                    topicButton.Invalidate();
                };
                popup.KeyDown+=(s,e)=>{if(e.KeyCode==Keys.Escape)popup.Close();};
                holder.Controls.Add(header,0,0);holder.Controls.Add(searchFrame,0,1);holder.Controls.Add(listFrame,0,2);
                popup.Controls.Add(holder);refresh();popup.Show(this);filter.Focus();
            }
        };
        host.Disposed+=delegate{if(openTopicPopup!=null&&!openTopicPopup.IsDisposed)openTopicPopup.Close();};
        var gallery=new Panel{Dock=DockStyle.Fill,AutoScroll=false,BackColor=Canvas};
        var galleryFrame=new Panel{Dock=DockStyle.Fill,BackColor=Canvas};
        galleryFrame.Controls.Add(gallery);
        Action arrange=delegate{
            if(gallery.ClientSize.Width<100||gallery.ClientSize.Height<100)return;
            var metrics=CatalogCardLayout.Fit(gallery.ClientSize,gallery.Font.Height);
            gallery.SuspendLayout();
            for(int index=0;index<gallery.Controls.Count;index++){
                Control card=gallery.Controls[index];
                var image=card.Controls.OfType<FilmCover>().FirstOrDefault();
                if(image==null)continue;
                int w=metrics.PosterWidth,h=metrics.PosterHeight;
                var cell=CatalogCardLayout.Cell(metrics,index);
                card.Bounds=new Rectangle(cell.X+6,cell.Y+3,w,metrics.CellHeight-5);
                image.Size=new Size(w,h);
                card.Controls.OfType<Label>().First().Bounds=new Rectangle(0,h+5,w,metrics.CellHeight-h-10);
                var download=card.Controls.OfType<FilmButton>().FirstOrDefault(button=>button.Name=="card-download");
                var queue=card.Controls.OfType<FilmButton>().FirstOrDefault(button=>button.Name=="card-queue");
                var heart=card.Controls.OfType<FilmButton>().FirstOrDefault(button=>button.Name=="card-favorite");
                bool expanded=download!=null&&download.PosterExpanded;
                if(download!=null)download.Bounds=new Rectangle(8,Math.Max(12,h/2-(expanded?45:32)),w-16,expanded?44:32);
                if(queue!=null)queue.Bounds=new Rectangle(8,Math.Max(48,h/2+(expanded?7:5)),w-16,expanded?43:32);
                if(heart!=null)heart.Bounds=new Rectangle(w-37,7,30,30);
            }
            gallery.ResumeLayout(false);
        };
        gallery.SizeChanged+=delegate{arrange();};
        var footer=new TableLayoutPanel{Dock=DockStyle.Fill,ColumnCount=3,RowCount=1,Margin=Padding.Empty,Padding=new Padding(0,3,0,5),BackColor=Canvas};
        footer.RowStyles.Add(new RowStyle(SizeType.Percent,100));
        footer.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,50));footer.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute,370));footer.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,50));
        var status=Caption("",9,false);status.Dock=DockStyle.Fill;status.AutoEllipsis=true;
        var pager=new TableLayoutPanel{Dock=DockStyle.Fill,ColumnCount=3,RowCount=1,Margin=Padding.Empty,Padding=Padding.Empty};
        pager.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute,116));
        pager.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,100));
        pager.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute,116));
        pager.RowStyles.Add(new RowStyle(SizeType.Percent,100));
        var prev=new FilmButton("‹  Trang trước",109,"",true);var next=new FilmButton("Trang sau  ›",102,"");
        prev.Anchor=next.Anchor=AnchorStyles.None;
        prev.Margin=next.Margin=Padding.Empty;
        prev.Height=next.Height=34;
        var count=new FilmPageLabel{Text="Trang 1",Margin=new Padding(4,0,4,0),Font=new Font("Segoe UI",9f)};
        count.Anchor=AnchorStyles.Left|AnchorStyles.Right;
        pager.Controls.AddRange(new Control[]{prev,count,next});
        footer.Controls.Add(status);footer.Controls.Add(pager);
        layout.Controls.Add(filters,0,0);layout.Controls.Add(galleryFrame,0,1);layout.Controls.Add(footer,0,2);host.Controls.Add(layout);

        int kind=0,page=1,generation=0;
        string topic="",query="";
        bool showFavorites=false;
        HongguoSeries selectedSeries=null;
        string favoritePath=Path.Combine(DownloadStateFolder,"hongguo-favorites.json");
        List<HongguoFavorite> favorites;
        try{favorites=RestoreHongguoFavorites(favoritePath);}
        catch(Exception ex){favorites=new List<HongguoFavorite>();status.Text="Không đọc được Yêu thích: "+ex.Message;}
        Action saveFavorites=()=>{
            try{SaveHongguoFavorites(favoritePath,favorites);}
            catch(Exception ex){status.Text="Không lưu được Yêu thích: "+ex.Message;}
        };
        bool rebuildingTopics=false,loaded=false,loading=false;
        HongguoCatalogPage data=null;
        var all=new HongguoTopic{Slug="",Label="Tất cả chủ đề"};
        topics.Items.Add(all);topics.SelectedIndex=0;
        Action<Control> clear=container=>{while(container.Controls.Count>0)container.Controls[0].Dispose();};
        Action redraw=null;
        redraw=delegate {
            gallery.Visible=false;
            gallery.SuspendLayout();
            try {
            var source=showFavorites?favorites.Select(item=>new HongguoSeries{Title=item.Title,Cover=item.Cover,
                Address=item.Address,Episodes=item.Episodes}):(data==null?Enumerable.Empty<HongguoSeries>():data.Series);
            var results=source
                .Where(item=>query.Length==0 || item.Title.IndexOf(query,StringComparison.CurrentCultureIgnoreCase)>=0).ToList();
            clear(gallery);
            gallery.AutoScrollPosition=Point.Empty;
            count.Text=showFavorites?"Yêu thích · "+results.Count+" phim":"Trang "+page+" · "+results.Count+" phim";
            prev.Enabled=!showFavorites&&page>1&&!loading;
            next.Enabled=!showFavorites&&data!=null&&data.HasNext&&!loading;
            if(results.Count==0 && (data!=null||showFavorites)){
                gallery.Controls.Add(Caption(showFavorites?"Chưa có phim yêu thích.":"Không có phim phù hợp.",11,false));return;
            }
            int token=generation;
            foreach(var series in results) {
                var card=new Panel{Width=132,Height=235,Margin=new Padding(5,2,5,2),BackColor=Canvas,Cursor=Cursors.Hand,Tag=series};
                var image=new FilmCover{Count=series.Episodes,Size=new Size(132,192),BackColor=Toolbar,SizeMode=PictureBoxSizeMode.Zoom,Cursor=Cursors.Hand,
                    AccessibleName=series.Title};
                var label=Caption(series.Title,9,true);
                label.AutoSize=false;label.AutoEllipsis=true;label.Bounds=new Rectangle(0,197,132,37);label.Cursor=Cursors.Hand;
                var queuedBadge=new FilmButton("",27,"badge"){
                    Bounds=new Rectangle(8,7,27,27),Visible=isSeriesQueued(series),
                    AccessibleName="Đã thêm hàng đợi"};
                var favoriteCard=new FilmButton("",30,"favorite"){
                    Name="card-favorite",
                    AccessibleName="Thêm hoặc bỏ yêu thích " + series.Title,
                    ForeColor=favorites.Any(item=>item.Address==series.Address)?Color.FromArgb(255,145,181):Ink,
                    BackColor=favorites.Any(item=>item.Address==series.Address)?Color.FromArgb(86,48,71):Toolbar
                };
                using(var circle=new System.Drawing.Drawing2D.GraphicsPath()){
                    circle.AddEllipse(0,0,30,30);favoriteCard.Region=new Region(circle);
                }
                favoriteCard.Click+=delegate{
                    var existing=favorites.FirstOrDefault(item=>item.Address==series.Address);
                    if(existing!=null)favorites.Remove(existing);
                    else favorites.Add(new HongguoFavorite{SeriesId=series.Address.Split('=')[1],Title=series.Title,
                        Cover=series.Cover,Address=series.Address,Episodes=series.Episodes});
                    saveFavorites();
                    favoriteCard.ForeColor=existing==null?Color.FromArgb(255,145,181):Ink;
                    favoriteCard.BackColor=existing==null?Color.FromArgb(86,48,71):Toolbar;
                    favoriteCard.Invalidate();
                    status.Text=existing==null?"Đã thêm vào Yêu thích: "+series.Title:"Đã bỏ khỏi Yêu thích: "+series.Title;
                    if(showFavorites)redraw();
                };
                bool quickNext=false;
                EventHandler open=delegate {
                    bool quick=quickNext;quickNext=false;
                    if(loading)return;
                    loading=true;
                    status.Text="Đang nạp video…";
                    try {
                        List<HongguoEpisode> episodes;
                        try{episodes=ScanHongguoEpisodes(series);}
                        catch(IOException){episodes=new List<HongguoEpisode>();}
                        if(!host.IsDisposed && token==generation && host.Visible)
                            if(episodes.Count>0)PickHongguo(series,episodes,enqueue,deferEpisodes,quick);
                            else ShowFilmPicker(series.Title,episodes,enqueue,series,import);
                        if(token==generation)status.Text=episodes.Count>0?episodes.Count+" tập có thể tải":"Chưa lấy được danh sách tập. Có thể dán liên kết từ trình duyệt.";
                    }catch(Exception error){if(token==generation)status.Text=error.Message;}
                    finally{if(token==generation)loading=false;}
                };
                Action updateCardButtons=null;
                Action toggleCard=delegate{
                    selectedSeries=series;toggleSeries(series);queuedBadge.Visible=isSeriesQueued(series);
                    if(updateCardButtons!=null)updateCardButtons();
                };
                card.Click+=delegate{toggleCard();};
                label.Click+=delegate{toggleCard();};
                image.Click+=delegate{toggleCard();};
                card.DoubleClick+=open;label.DoubleClick+=open;image.DoubleClick+=open;
                var downloadCard=new FilmButton("Tải",112,"download"){
                    Name="card-download",Visible=false,AccessibleName="Tải phim " + series.Title,
                    PosterAction=true,PosterPrimary=true,PosterQueued=isSeriesQueued(series)};
                var queueCard=new FilmButton(isSeriesQueued(series)?"Bỏ hàng đợi":"Thêm hàng đợi",112,"plus")
                    {Name="card-queue",Visible=false,AccessibleName="Thêm hoặc bỏ phim khỏi hàng đợi " + series.Title,
                    PosterAction=true,PosterQueued=isSeriesQueued(series)};
                updateCardButtons=delegate{
                    bool queued=isSeriesQueued(series);
                    downloadCard.PosterQueued=queued;queueCard.PosterQueued=queued;
                    queueCard.Text=queued?"Bỏ hàng đợi":"Thêm hàng đợi";
                    downloadCard.Invalidate();queueCard.Invalidate();arrange();
                };
                Action showActions=()=>{image.Dimmed=true;image.Invalidate();downloadCard.PosterExpanded=true;queueCard.PosterExpanded=true;updateCardButtons();downloadCard.Visible=true;queueCard.Visible=true;downloadCard.BringToFront();queueCard.BringToFront();};
                Action hideActions=()=>{
                    if(!card.ClientRectangle.Contains(card.PointToClient(Cursor.Position))){downloadCard.Visible=false;queueCard.Visible=false;downloadCard.PosterExpanded=false;queueCard.PosterExpanded=false;image.Dimmed=false;image.Invalidate();arrange();}
                };
                card.MouseEnter+=delegate{showActions();};image.MouseEnter+=delegate{showActions();};
                card.MouseLeave+=delegate{hideActions();};image.MouseLeave+=delegate{hideActions();};
                downloadCard.Click+=delegate{quickNext=true;open(downloadCard,EventArgs.Empty);};
                queueCard.Click+=delegate{toggleCard();queueCard.Text=isSeriesQueued(series)?"Bỏ hàng đợi":"Thêm hàng đợi";};
                var menu=new ContextMenuStrip{BackColor=Toolbar,ForeColor=Ink};
                menu.Items.Add("Chọn tập",null,(sender,args)=>open(card,EventArgs.Empty));
                menu.Items.Add("Thêm hoặc bỏ hàng đợi",null,(sender,args)=>queueCard.PerformClick());
                menu.Items.Add("Nhật ký",null,(sender,args)=>showLog());
                menu.Items.Add("Yêu thích",null,(sender,args)=>favoriteCard.PerformClick());
                menu.Items.Add("Mở Hongguo",null,(sender,args)=>{
                    try{Process.Start(new ProcessStartInfo(series.Address){UseShellExecute=true});}
                    catch(Exception error){status.Text=error.Message;}
                });
                card.ContextMenuStrip=menu;image.ContextMenuStrip=menu;label.ContextMenuStrip=menu;
                card.Controls.Add(image);card.Controls.Add(downloadCard);card.Controls.Add(queueCard);
                card.Controls.Add(favoriteCard);card.Controls.Add(queuedBadge);card.Controls.Add(label);
                favoriteCard.BringToFront();queuedBadge.BringToFront();
                gallery.Controls.Add(card);
                Uri cover;
                if(Uri.TryCreate(series.Cover,UriKind.Absolute,out cover))
                    FillCatalogCover(image,cover,()=>!host.IsDisposed&&token==generation,true);
            }
            arrange();
            } finally {
                gallery.ResumeLayout(true);
                gallery.Visible=true;
                arrange();
                gallery.Invalidate(true);
            }
        };
        bool checkingFavorites=false;
        Action checkFavorites=async delegate {
            if(checkingFavorites||loading)return;
            if(favorites.Count==0){status.Text="Chưa có phim đang theo dõi.";return;}
            checkingFavorites=true;
            status.Text="Đang kiểm tra tập mới…";
            var snapshot=favorites.Select(item=>new HongguoFavorite{SeriesId=item.SeriesId,Title=item.Title,
                Cover=item.Cover,Address=item.Address,Episodes=item.Episodes}).ToList();
            try{
                var result=await Task.Run(()=>{
                    var counts=new Dictionary<string,int>();var errors=new List<string>();
                    foreach(var item in snapshot){
                        try{
                            var series=new HongguoSeries{Address=item.Address,Title=item.Title,Cover=item.Cover,Episodes=item.Episodes};
                            counts[item.Address]=HongguoCatalog.ReadEpisodes(series).Count;
                        }catch(Exception error){errors.Add(item.Title+": "+error.Message);}
                    }
                    return Tuple.Create(counts,errors);
                });
                if(host.IsDisposed)return;
                var updates=new List<string>();
                foreach(var item in favorites){
                    int foundCount;
                    if(!result.Item1.TryGetValue(item.Address,out foundCount))continue;
                    if(foundCount>item.Episodes)updates.Add(item.Title+": +"+(foundCount-item.Episodes)+" tập");
                    item.Episodes=Math.Max(item.Episodes,foundCount);
                }
                saveFavorites();
                if(showFavorites)redraw();
                status.Text=updates.Count+result.Item2.Count==0?"Các bộ đang theo dõi chưa có tập mới.":
                    String.Join("; ",updates.Concat(result.Item2));
            }catch(Exception error){if(!host.IsDisposed)status.Text=error.Message;}
            finally{checkingFavorites=false;}
        };
        var followTimer=new System.Windows.Forms.Timer{Interval=900000};
        followTimer.Tick+=delegate{if(host.Visible&&!host.IsDisposed&&favorites.Count>0&&!loading&&!checkingFavorites)checkFavorites();};
        followTimer.Start();
        host.Disposed+=delegate{followTimer.Stop();followTimer.Dispose();};
        Action load=null;
        load=delegate {
            int token=++generation,requestedPage=page,requestedKind=kind;
            string selected=topic;
            loading=true;data=null;
            for(int i=0;i<typeButtons.Length;i++)typeButtons[i].BackColor=i==kind?Color.FromArgb(55,70,101):Toolbar;
            status.Text="Đang đọc danh mục Hongguo…";
            redraw();
            try {
                var result=RunSourceScan("nguồn",()=>HongguoCatalog.DisplayPage(requestedKind,selected,requestedPage));
                if(host.IsDisposed||token!=generation)return;
                data=result;
                rebuildingTopics=true;
                try{
                    topics.BeginUpdate();
                    topics.Items.Clear();
                    topics.Items.AddRange(result.Topics.ToArray());
                    topics.SelectedIndex=Math.Max(0,result.Topics.FindIndex(item=>item.Slug==selected));
                    var activeTopic=result.Topics.FirstOrDefault(item=>item.Slug==selected);
                    topicButton.Text=activeTopic==null?"Tất cả chủ đề":activeTopic.Label;
                    topicButton.Invalidate();
                }finally{topics.EndUpdate();rebuildingTopics=false;}
                status.Text="";
                var translationResult=result;
                Task.Run(()=>VideoTitleTranslator.Translate(translationResult.Series)).ContinueWith(task=>{
                    if(host.IsDisposed||token!=generation)return;
                    try{host.BeginInvoke((Action)(()=>{
                        if(host.IsDisposed||token!=generation||data!=translationResult)return;
                        if(query.Length>0){redraw();return;}
                        foreach(Control card in gallery.Controls){
                            var row=card.Tag as HongguoSeries;
                            if(row==null)continue;
                            var label=card.Controls.OfType<Label>().FirstOrDefault();
                            var cover=card.Controls.OfType<FilmCover>().FirstOrDefault();
                            if(label!=null)label.Text=row.Title;
                            if(cover!=null)cover.AccessibleName=row.Title;
                            foreach(var button in card.Controls.OfType<FilmButton>())
                                if(button.Name=="card-download")button.AccessibleName="Tải phim "+row.Title;
                                else if(button.Name=="card-favorite")button.AccessibleName="Thêm hoặc bỏ yêu thích "+row.Title;
                        }
                    }));}catch(InvalidOperationException){}
                });
            } catch(Exception error){
                if(host.IsDisposed||token!=generation)return;
                status.Text=error.Message;
                var retry=DialogButton("Thử lại",95);
                retry.Click+=delegate{load();};gallery.Controls.Add(retry);
            } finally{
                if(!host.IsDisposed&&token==generation){
                    loading=false;
                    if(data!=null)redraw();
                }
            }
        };
        Action openFavorites=delegate{
            using(var dialog=StudioDialog("Theo dõi phim",1040,650)){
                dialog.MinimumSize=new Size(740,450);
                var panel=new TableLayoutPanel{Dock=DockStyle.Fill,ColumnCount=1,RowCount=5,Padding=new Padding(20,15,20,13)};
                panel.RowStyles.Add(new RowStyle(SizeType.Absolute,42));
                panel.RowStyles.Add(new RowStyle(SizeType.Absolute,44));
                panel.RowStyles.Add(new RowStyle(SizeType.Percent,100));
                panel.RowStyles.Add(new RowStyle(SizeType.Absolute,48));
                panel.RowStyles.Add(new RowStyle(SizeType.Absolute,29));
                var header=new Panel{Dock=DockStyle.Fill};
                var headerTitle=Caption("Theo dõi phim",18,true);headerTitle.Dock=DockStyle.Left;headerTitle.Width=260;
                var headerCount=Caption(favorites.Count+" phim",9,false);headerCount.Dock=DockStyle.Right;headerCount.Width=100;
                header.Controls.Add(headerTitle);header.Controls.Add(headerCount);panel.Controls.Add(header,0,0);
                var followFilters=new TableLayoutPanel{Dock=DockStyle.Fill,ColumnCount=3,RowCount=1};
                followFilters.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,100));
                followFilters.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute,128));
                followFilters.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute,108));
                var searchFavorite=new TextBox{Dock=DockStyle.Fill,BackColor=Toolbar,ForeColor=Ink,BorderStyle=BorderStyle.FixedSingle,
                    AccessibleName="Tìm phim đang theo dõi",Margin=new Padding(0,3,7,4)};
                searchFavorite.HandleCreated+=delegate{SendMessage(searchFavorite.Handle,0x1501,new IntPtr(1),"Tìm tên phim…");};
                var sourceFilter=new SettingsDropDown{Dock=DockStyle.Fill,DropDownStyle=ComboBoxStyle.DropDownList,BackColor=Toolbar,ForeColor=Ink};
                sourceFilter.Items.AddRange(new object[]{"Tất cả nguồn","Hongguo"});sourceFilter.SelectedIndex=0;
                var sortFilter=new SettingsDropDown{Dock=DockStyle.Fill,DropDownStyle=ComboBoxStyle.DropDownList,BackColor=Toolbar,ForeColor=Ink};
                sortFilter.Items.AddRange(new object[]{"Mới nhất","Tên A–Z"});sortFilter.SelectedIndex=0;
                followFilters.Controls.Add(searchFavorite,0,0);followFilters.Controls.Add(sourceFilter,1,0);followFilters.Controls.Add(sortFilter,2,0);
                panel.Controls.Add(followFilters,0,1);
                var listing=new ListBox{Dock=DockStyle.Fill,BackColor=Canvas,ForeColor=Ink,BorderStyle=BorderStyle.None,
                    DrawMode=DrawMode.OwnerDrawFixed,ItemHeight=55,IntegralHeight=false};
                listing.DrawItem+=(s,e)=>{
                    if(e.Index<0)return;var item=listing.Items[e.Index] as HongguoFavorite;if(item==null)return;
                    using(var fill=new SolidBrush((e.State&DrawItemState.Selected)!=0?Color.FromArgb(46,61,87):PanelColor))
                        e.Graphics.FillRectangle(fill,new Rectangle(e.Bounds.X+3,e.Bounds.Y+2,e.Bounds.Width-7,e.Bounds.Height-4));
                    TextRenderer.DrawText(e.Graphics,item.Title,listing.Font,new Rectangle(e.Bounds.X+15,e.Bounds.Y+7,e.Bounds.Width-30,20),Ink,
                        TextFormatFlags.EndEllipsis);
                    TextRenderer.DrawText(e.Graphics,"Hongguo · "+item.Episodes+" tập",listing.Font,new Rectangle(e.Bounds.X+15,e.Bounds.Y+29,e.Bounds.Width-30,18),Muted,
                        TextFormatFlags.EndEllipsis);
                };
                Action refresh=delegate{
                    listing.Items.Clear();
                    var rows=favorites.Where(item=>item.Title.IndexOf(searchFavorite.Text.Trim(),StringComparison.CurrentCultureIgnoreCase)>=0);
                    if(sortFilter.SelectedIndex==1)rows=rows.OrderBy(item=>item.Title,StringComparer.CurrentCultureIgnoreCase);
                    foreach(var item in rows)listing.Items.Add(item);
                    headerCount.Text=favorites.Count+" phim";
                };
                searchFavorite.TextChanged+=delegate{refresh();};sortFilter.SelectedIndexChanged+=delegate{refresh();};
                refresh();panel.Controls.Add(listing,0,2);
                var actions=new FlowLayoutPanel{Dock=DockStyle.Fill,WrapContents=false};
                var add=DialogButton("Theo dõi bộ đang chọn",158);
                var remove=DialogButton("Bỏ theo dõi",105);
                var check=DialogButton("Kiểm tra tập mới",128);
                var view=DialogButton("Xem danh sách",109);
                add.Click+=delegate{
                    if(selectedSeries==null)return;
                    if(!favorites.Any(item=>item.Address==selectedSeries.Address)){
                        favorites.Add(new HongguoFavorite{SeriesId=selectedSeries.Address.Split('=')[1],Title=selectedSeries.Title,
                            Cover=selectedSeries.Cover,Address=selectedSeries.Address,Episodes=selectedSeries.Episodes});
                        saveFavorites();refresh();
                    }
                };
                remove.Click+=delegate{
                    var item=listing.SelectedItem as HongguoFavorite;if(item==null)return;
                    favorites.Remove(item);saveFavorites();refresh();
                    if(showFavorites)redraw();
                };
                check.Click+=delegate{dialog.DialogResult=DialogResult.Yes;};
                view.Click+=delegate{dialog.DialogResult=DialogResult.OK;};
                actions.Controls.AddRange(new Control[]{add,remove,check,view});
                panel.Controls.Add(actions,0,3);
                panel.Controls.Add(Caption("Tự kiểm tra mỗi 15 phút khi ứng dụng đang mở và không có tác vụ khác.",9,false),0,4);
                dialog.Controls.Add(panel);
                var result=dialog.ShowDialog(this);
                if(result==DialogResult.Yes)checkFavorites();
                if(result==DialogResult.OK){showFavorites=true;redraw();}
            }
        };
        bindFollow(openFavorites);
        for(int i=0;i<typeButtons.Length;i++){
            int index=i;
            typeButtons[i].Click+=delegate{
                if(index==kind && data!=null && topic.Length==0 && page==1)return;
                kind=index;topic="";page=1;query="";showFavorites=false;
                rebuildingTopics=true;topics.Items.Clear();topics.Items.Add(all);topics.SelectedIndex=0;rebuildingTopics=false;
                load();
            };
        }
        topics.SelectedIndexChanged+=delegate{
            var choice=topics.SelectedItem as HongguoTopic;
            if(rebuildingTopics||choice==null||choice.Slug==topic)return;
            page=1;query="";topic=choice.Slug;showFavorites=false;load();
        };
        prev.Click+=delegate{if(!loading&&page>1){page--;load();}};
        next.Click+=delegate{if(!loading&&data!=null&&data.HasNext){page++;load();}};
        Action startIfVisible=delegate{if(!host.IsDisposed&&host.Visible&&!loaded){loaded=true;load();}};
        var firstLoadDelay=new System.Windows.Forms.Timer{Interval=120};
        firstLoadDelay.Tick+=delegate{firstLoadDelay.Stop();startIfVisible();};
        host.Disposed+=delegate{firstLoadDelay.Stop();firstLoadDelay.Dispose();};
        host.HandleCreated+=delegate{host.BeginInvoke((Action)(()=>{if(host.Visible&&!loaded)firstLoadDelay.Start();}));};
        host.VisibleChanged+=delegate{
            if(host.Visible&&host.IsHandleCreated&&!loaded)firstLoadDelay.Start();
            else if(!host.Visible)firstLoadDelay.Stop();
        };
        bindFind(delegate{
            using(var dialog=StudioDialog("Tìm phim · Hongguo",690,215)){
                dialog.MinimumSize=new Size(620,200);
                var body=new TableLayoutPanel{Dock=DockStyle.Fill,Padding=new Padding(18,14,18,14),RowCount=3,ColumnCount=1};
                body.RowStyles.Add(new RowStyle(SizeType.Absolute,42));
                body.RowStyles.Add(new RowStyle(SizeType.Absolute,47));
                body.RowStyles.Add(new RowStyle(SizeType.Percent,100));
                var heading=Caption("Tìm phim Hongguo",18,true);
                var line=new TableLayoutPanel{Dock=DockStyle.Fill,ColumnCount=3,RowCount=1};
                line.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,100));
                line.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute,185));
                line.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute,110));
                var input=new TextBox{Dock=DockStyle.Fill,Text=query,AccessibleName="Tên phim Hongguo",BackColor=Toolbar,ForeColor=Ink,
                    BorderStyle=BorderStyle.FixedSingle,Margin=new Padding(0,4,6,5)};
                input.HandleCreated+=delegate{SendMessage(input.Handle,0x1501,new IntPtr(1),"Nhập tên phim, mã bộ hoặc dán link chia sẻ…");};
                var translate=DialogButton("Dịch sang tiếng Trung",178);
                var apply=DialogButton("Tìm phim",99);apply.DialogResult=DialogResult.OK;
                translate.Click+=async delegate{
                    if(String.IsNullOrWhiteSpace(input.Text))return;
                    translate.Enabled=false;
                    try{var chinese=await Task.Run(()=>VideoTitleTranslator.TranslateSearch(input.Text));if(!dialog.IsDisposed)input.Text=chinese;}
                    catch(Exception ex){if(!dialog.IsDisposed)MessageBox.Show(dialog,ex.Message,"Dịch tên phim");}
                    finally{if(!dialog.IsDisposed)translate.Enabled=true;}
                };
                line.Controls.Add(input,0,0);line.Controls.Add(translate,1,0);line.Controls.Add(apply,2,0);
                var searchFooter=new FlowLayoutPanel{Dock=DockStyle.Fill,FlowDirection=FlowDirection.RightToLeft};
                var close=DialogButton("Đóng",76);close.DialogResult=DialogResult.Cancel;searchFooter.Controls.Add(close);
                body.Controls.Add(heading,0,0);body.Controls.Add(line,0,1);body.Controls.Add(searchFooter,0,2);
                dialog.Controls.Add(body);dialog.AcceptButton=apply;dialog.CancelButton=close;
                if(dialog.ShowDialog(this)==DialogResult.OK){query=input.Text.Trim();redraw();}
            }
        });
        return host;
    }

    void ShowHongguoEpisodes(HongguoSeries series,List<HongguoEpisode> episodes,Action<List<HongguoEpisode>,string> enqueue,Action<string> import) {
        if(episodes.Count>0)PickHongguo(series,episodes,enqueue);
        else ShowFilmPicker(series.Title,episodes,enqueue,series,import);
    }
    void ShowFilmPicker(string title,List<HongguoEpisode> episodes,Action<List<HongguoEpisode>,string> enqueue,HongguoSeries series,Action<string> import) {
        string importedPath=null;
        bool paste=false;
        List<HongguoEpisode> copied=null;
        var chosen=new List<HongguoEpisode>();
        using(var dialog=StudioDialog("Chọn video từ kênh / bộ",900,560)){
            dialog.MinimumSize=new Size(720,380);
            var layout=new TableLayoutPanel{Dock=DockStyle.Fill,RowCount=3,ColumnCount=1,Padding=new Padding(14)};
            layout.RowStyles.Add(new RowStyle(SizeType.AutoSize));layout.RowStyles.Add(new RowStyle(SizeType.Percent,100));layout.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            var summary=Caption("",11,true);summary.MaximumSize=new Size(665,0);
            var list=new ListView{Dock=DockStyle.Fill,BackColor=Canvas,ForeColor=Ink,View=View.Details,CheckBoxes=true,FullRowSelect=true,MultiSelect=false,HeaderStyle=ColumnHeaderStyle.Nonclickable,AccessibleName="Các tập có liên kết công khai"};
            list.Columns.Add("Video",300);list.Columns.Add("Kênh",145);list.Columns.Add("Đường dẫn",340);
            list.Resize+=delegate{list.Columns[2].Width=Math.Max(170,list.ClientSize.Width-475);};
            foreach(var episode in episodes){
                string channel=PlatformVideo.SourceOf(episode.Address)??new Uri(episode.Address).Host;
                var row=new ListViewItem(new[]{title+" - Tập "+episode.Number,channel,episode.Address}){Tag=episode,Checked=true};
                list.Items.Add(row);
            }
            var actions=new FlowLayoutPanel{Dock=DockStyle.Fill,AutoSize=true};
            var all=DialogButton("Chọn tất cả",103);var none=DialogButton("Bỏ chọn",86);
            var download=DialogButton("Thêm vào hàng đợi",165);
            var close=DialogButton("Hủy",68);close.DialogResult=DialogResult.Cancel;
            Action update=delegate{
                int count=list.CheckedItems.Count;
                summary.Text=episodes.Count==0?"Trang chưa trả liên kết tập. Mở Hongguo, sao chép vùng các tập rồi bấm Dán danh sách tập.":"Đã chọn "+count+" / "+episodes.Count+" video"+(series==null?"":" · Bản xem trước Hongguo");
                download.Enabled=count>0;all.Enabled=count<episodes.Count;none.Enabled=count>0;
            };
            bool changing=false;
            Action<bool> mark=value=>{changing=true;list.BeginUpdate();try{foreach(ListViewItem row in list.Items)row.Checked=value;}finally{list.EndUpdate();changing=false;update();}};
            list.ItemChecked+=delegate{if(!changing)update();};
            all.Click+=delegate{mark(true);};none.Click+=delegate{mark(false);};
            actions.Controls.AddRange(new Control[]{all,none});
            if(series!=null){
                var visit=DialogButton("Mở Hongguo",115);var links=DialogButton("Dán link",85);
                visit.Click+=delegate{
                    var episode=list.SelectedItems.Count==0?null:list.SelectedItems[0].Tag as HongguoEpisode;
                    try{Process.Start(new ProcessStartInfo(episode==null?series.Address:episode.Address){UseShellExecute=true});}
                    catch(Exception error){MessageBox.Show(dialog,error.Message);}
                };
                links.Click+=delegate{paste=true;dialog.DialogResult=DialogResult.OK;};
                actions.Controls.AddRange(new Control[]{visit,links});
                if(episodes.Count==0){
                    actions.Controls.Remove(all);actions.Controls.Remove(none);
                    var fromBrowser=DialogButton("Dán danh sách tập",165);
                    summary.Text="Mở Hongguo, chọn vùng các tập rồi sao chép và bấm Dán danh sách tập.";
                    fromBrowser.Click+=delegate{
                        try{
                            var html=Clipboard.GetText(TextDataFormat.Html);
                            copied=HongguoCatalog.ParseEpisodes(html.Replace("https://hongguoduanju.com/player/","/player/"));
                            if(copied.Count==0){
                                var raw=Clipboard.GetText();
                                var addresses=System.Text.RegularExpressions.Regex.Matches(html+" "+raw,@"https://hongguoduanju\.com/player/[0-9]{8,24}(?:/(?:[0-9]{1,24}|v1_[a-zA-Z0-9_-]{1,100}))?\b")
                                    .Cast<System.Text.RegularExpressions.Match>().Select(m=>m.Value).Distinct().Take(500);
                                copied=addresses.Select((u,i)=>new HongguoEpisode{Number=i+1,Address=u}).ToList();
                            }
                            if(copied.Count==0){MessageBox.Show(dialog,"Chưa tìm thấy liên kết /player/ của Hongguo. Hãy sao chép các liên kết tập hoặc dùng Dán link.");return;}
                            dialog.DialogResult=DialogResult.OK;
                        }catch(Exception ex){MessageBox.Show(dialog,ex.Message);}
                    };
                    actions.Controls.Add(fromBrowser);
                }
            }
            var importVideo=DialogButton("Nhập MP4",105);
            importVideo.Click+=delegate{
                using(var picker=new OpenFileDialog{Title="Chọn MP4 đã tải",Filter="Video MP4|*.mp4",
                    CheckFileExists=true,CheckPathExists=true}) {
                    string folder=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                        "Rinachi Studio-clone","Output","Hongguo");
                    if(Directory.Exists(folder))picker.InitialDirectory=folder;
                    if(picker.ShowDialog(dialog)!=DialogResult.OK)return;
                    importedPath=picker.FileName;
                    dialog.DialogResult=DialogResult.OK;
                }
            };
            if(import!=null)actions.Controls.Add(importVideo);
            download.Click+=delegate{
                foreach(ListViewItem row in list.CheckedItems)chosen.Add((HongguoEpisode)row.Tag);
                if(chosen.Count>0)dialog.DialogResult=DialogResult.OK;
            };
            actions.Controls.AddRange(new Control[]{close,download});
            layout.Controls.Add(summary);layout.Controls.Add(list);layout.Controls.Add(actions);dialog.Controls.Add(layout);dialog.CancelButton=close;
            dialog.Shown+=delegate{update();};update();
            if(dialog.ShowDialog(this)!=DialogResult.OK)return;
        }
        if(paste)SelectFilmLinks((rows,name)=>ShowFilmPicker(name,rows,enqueue,null,null),title);
        else if(importedPath!=null)import(importedPath);
        else if(copied!=null && copied.Count>0)ShowHongguoEpisodes(series,copied,enqueue,import);
        else if(chosen.Count>0)enqueue(chosen,title);
    }
}

