using System;
using System.Collections.Generic;
using System.Drawing;
using System.Linq;
using System.Threading.Tasks;
using System.Windows.Forms;

partial class StudioClone {
    internal static HashSet<int> HongguoRange(string input,IEnumerable<int> available) {
        var numbers=new HashSet<int>();
        foreach(string token in input.Replace(" ","").Replace('–','-').Split(',')){
            var bounds=token.Split('-');
            int first,last;
            if(bounds.Length>2||!int.TryParse(bounds[0],out first)||!int.TryParse(bounds.Last(),out last)
                ||first<1||last<first||last>10000)return null;
            for(int n=first;n<=last;n++)numbers.Add(n);
        }
        return numbers.IsSubsetOf(available)?numbers:null;
    }

    void PickHongguo(HongguoSeries series,List<HongguoEpisode> rows,Action<List<HongguoEpisode>,string> enqueue,
        Action<HongguoSeries,List<HongguoEpisode>> deferEpisodes=null,bool quick=false){
        using(var d=StudioDialog("Chọn tập phim",860,675)){
            d.MinimumSize=new Size(820,510);
            var box=new TableLayoutPanel{Dock=DockStyle.Fill,ColumnCount=1,RowCount=5,Padding=new Padding(16)};
            foreach(int h in new[]{118,36,49,0,55})box.RowStyles.Add(new RowStyle(h==0?SizeType.Percent:SizeType.Absolute,h==0?100:h));
            var banner=new Panel{Dock=DockStyle.Fill,BackColor=Toolbar,Padding=new Padding(12)};
            var cover=new PictureBox{Dock=DockStyle.Left,Width=66,SizeMode=PictureBoxSizeMode.Zoom};
            var title=Caption(series.Title,17,true);
            title.AutoSize=false;title.Dock=DockStyle.Fill;title.TextAlign=ContentAlignment.MiddleLeft;title.Padding=new Padding(14,0,0,0);title.AutoEllipsis=true;
            banner.Controls.Add(title);banner.Controls.Add(cover);
            Uri pic;
            if(Uri.TryCreate(series.Cover,UriKind.Absolute,out pic))d.Shown+=delegate{FillCatalogCover(cover,pic,()=>!cover.IsDisposed,true);};
            var heading=Caption("",10,true);heading.AutoSize=false;heading.Dock=DockStyle.Fill;heading.TextAlign=ContentAlignment.MiddleLeft;
            var head=new Panel{Dock=DockStyle.Fill,Margin=Padding.Empty};
            var mode=new SettingsDropDown{DropDownStyle=ComboBoxStyle.DropDownList,Dock=DockStyle.Right,Width=220,AccessibleName="Chế độ tải Hongguo",BackColor=Toolbar,ForeColor=Ink,ItemHeight=24,DrawMode=DrawMode.OwnerDrawFixed};
            mode.Items.AddRange(new object[]{"Chỉ lưu khi đủ tập","Tải bản xem trước"});
            mode.DrawItem+=(sender,e)=>{e.DrawBackground();if(e.Index>=0)TextRenderer.DrawText(e.Graphics,mode.Items[e.Index].ToString(),mode.Font,e.Bounds,Ink,TextFormatFlags.VerticalCenter);};
            mode.SelectedIndex=0;head.Controls.Add(heading);head.Controls.Add(mode);
            var bar=new TableLayoutPanel{Dock=DockStyle.Fill,ColumnCount=5,RowCount=1};
            foreach(int w in new[]{104,85,0,117,45})bar.ColumnStyles.Add(new ColumnStyle(w==0?SizeType.Percent:SizeType.Absolute,w==0?100:w));
            Func<string,int,Button> btn=(name,width)=>{var b=new FilmButton(name,width,name=="Làm mới tập"?"refresh":name.Contains("Thêm vào")?"plus":"");b.AutoSize=false;b.Size=new Size(width,38);return b;};
            var all=btn("Chọn tất cả",98);var none=btn("Bỏ chọn",78);var apply=btn("Chọn khoảng",110);var help=btn("?",36);
            var field=new TextBox{Dock=DockStyle.Fill,BackColor=Toolbar,ForeColor=Ink,BorderStyle=BorderStyle.None,AccessibleName="Số tập hoặc khoảng tập",MaxLength=256};
            var pad=new Panel{Dock=DockStyle.Fill,Padding=new Padding(10,9,10,5),BackColor=Toolbar};
            var hint=Caption("Ví dụ 1–10, 15, 20–25",9,false);hint.Location=new Point(9,9);hint.Click+=delegate{field.Focus();};
            pad.Controls.Add(hint);pad.Controls.Add(field);hint.BringToFront();
            field.Enter+=delegate{hint.Hide();};field.Leave+=delegate{hint.Visible=field.TextLength==0;};
            bar.Controls.AddRange(new Control[]{all,none,pad,apply,help});
            var grid=new DataGridView{Dock=DockStyle.Fill,AllowUserToAddRows=false,AllowUserToDeleteRows=false,AllowUserToResizeRows=false,
                RowHeadersVisible=false,ReadOnly=true,MultiSelect=false,SelectionMode=DataGridViewSelectionMode.FullRowSelect,EnableHeadersVisualStyles=false,
                BackgroundColor=Canvas,BorderStyle=BorderStyle.None,CellBorderStyle=DataGridViewCellBorderStyle.None,ColumnHeadersHeight=35,ColumnHeadersBorderStyle=DataGridViewHeaderBorderStyle.None};
            grid.DefaultCellStyle.BackColor=Canvas;grid.DefaultCellStyle.ForeColor=Ink;grid.DefaultCellStyle.SelectionBackColor=Color.FromArgb(47,63,88);
            grid.AlternatingRowsDefaultCellStyle.BackColor=Toolbar;grid.ColumnHeadersDefaultCellStyle.BackColor=Toolbar;grid.ColumnHeadersDefaultCellStyle.ForeColor=Ink;
            grid.RowTemplate.Height=36;
            grid.Columns.Add(new DataGridViewTextBoxColumn{Width=30,ValueType=typeof(object)});
            grid.Columns.Add("number","Tập");grid.Columns[1].Width=74;
            grid.Columns.Add("name","Tiêu đề");grid.Columns[2].AutoSizeMode=DataGridViewAutoSizeColumnMode.Fill;
            grid.Columns.Add("duration","Thời lượng");
            foreach(DataGridViewColumn c in grid.Columns)c.SortMode=DataGridViewColumnSortMode.NotSortable;
            var footer=new Panel{Dock=DockStyle.Fill};
            var note=Caption("",9,false);note.AutoSize=false;note.Dock=DockStyle.Fill;note.TextAlign=ContentAlignment.MiddleLeft;
            var controls=new FlowLayoutPanel{Dock=DockStyle.Right,Width=494,Padding=new Padding(0,5,0,0),WrapContents=false};
            var refresh=btn("Làm mới tập",118);var more=btn("Tải thêm tập",112);var close=btn("Đóng",65);
            var add=btn(quick?"Tải đã chọn":"Thêm vào hàng đợi",173);
            more.BackColor=Color.FromArgb(32,110,126);close.DialogResult=DialogResult.Cancel;d.CancelButton=close;add.BackColor=Color.FromArgb(158,178,221);add.ForeColor=Color.Black;
            controls.Controls.AddRange(new Control[]{refresh,more,close,add});footer.Controls.Add(note);footer.Controls.Add(controls);
            box.Controls.AddRange(new Control[]{banner,head,bar,grid,footer});d.Controls.Add(box);
            grid.CellFormatting+=(s,e)=>{if(e.ColumnIndex==0&&e.Value is bool){e.Value=(bool)e.Value?"☑":"☐";e.FormattingApplied=true;}};
            Func<List<HongguoEpisode>> chosen=()=>grid.Rows.Cast<DataGridViewRow>().Where(x=>(bool)x.Cells[0].Value).Select(x=>(HongguoEpisode)x.Tag).ToList();
            Action update=delegate{
                int count=chosen().Count;
                heading.Text="Danh sách tập     ·     "+rows.Count+" liên kết / "+series.Episodes+" tập · Nguồn Hongguo";
                note.Text="Đã chọn "+count+" tập · Hiển thị "+grid.Rows.Count+"/"+rows.Count+" tập";
                add.Enabled=count>0;more.Enabled=grid.Rows.Count<rows.Count;
            };
            Action<HashSet<int>> append=selected=>{
                foreach(var ep in rows.Skip(grid.Rows.Count).Take(50)){
                    int i=grid.Rows.Add(selected==null||selected.Contains(ep.Number),"Tập "+ep.Number,
                        String.IsNullOrWhiteSpace(ep.Title)?series.Title:ep.Title,
                        ep.DurationSeconds>0?String.Format("{0:00}:{1:00}",(int)ep.DurationSeconds/60,(int)ep.DurationSeconds%60):"—");
                    grid.Rows[i].Tag=ep;
                }
                update();
            };
            Action<Func<int,bool>> mark=predicate=>{
                foreach(DataGridViewRow row in grid.Rows)row.Cells[0].Value=predicate(((HongguoEpisode)row.Tag).Number);
                update();
            };
            grid.CellClick+=(s,e)=>{if(e.RowIndex>=0){var cell=grid.Rows[e.RowIndex].Cells[0];cell.Value=!(bool)cell.Value;update();}};
            all.Click+=delegate{mark(n=>true);};none.Click+=delegate{mark(n=>false);};
            apply.Click+=delegate{
                var set=HongguoRange(field.Text,rows.Take(grid.Rows.Count).Select(x=>x.Number));
                if(set==null){note.Text="Khoảng tập chưa hợp lệ hoặc chưa được tải. Bấm Tải thêm để xem các tập tiếp theo.";return;}
                mark(set.Contains);
            };
            field.KeyDown+=(s,e)=>{if(e.KeyCode==Keys.Enter){e.SuppressKeyPress=true;apply.PerformClick();}};
            help.Click+=delegate{MessageBox.Show(d,"Nhập số tập hoặc khoảng đã hiển thị, ví dụ 1–3, 5. Các tập khác sẽ được bỏ chọn.","Hướng dẫn chọn tập");};
            more.Click+=delegate{append(null);};
            refresh.Click+=async delegate{
                var selected=new HashSet<int>(chosen().Select(e=>e.Number));int before=grid.Rows.Count;
                bar.Enabled=grid.Enabled=refresh.Enabled=more.Enabled=add.Enabled=false;note.Text="Đang làm mới…";
                try{
                    var fresh=await Task.Run(()=>HongguoCatalog.ReadEpisodes(series));
                    if(d.IsDisposed)return;
                    if(fresh.Count==0)throw new Exception("Không có tập công khai mới.");
                    rows=fresh;grid.Rows.Clear();
                    do{append(selected);}while(grid.Rows.Count<Math.Min(before,rows.Count));
                }catch(Exception ex){if(!d.IsDisposed){update();note.Text=ex.Message;}}
                finally{if(!d.IsDisposed)bar.Enabled=grid.Enabled=refresh.Enabled=true;}
            };
            mode.SelectedIndexChanged+=delegate{
                foreach(DataGridViewRow item in grid.Rows){
                    var episode=(HongguoEpisode)item.Tag;
                    item.Cells[2].Value=(String.IsNullOrWhiteSpace(episode.Title)?series.Title:episode.Title)
                        +(mode.SelectedIndex==0?"":" · Xem trước");
                }
            };
            add.Click+=delegate{if(chosen().Count>0)d.DialogResult=DialogResult.OK;};
            append(null);
            if(d.ShowDialog(this)==DialogResult.OK){
                var picked=chosen();
                foreach(var item in picked)item.RequireFull=mode.SelectedIndex==0;
                if(quick||deferEpisodes==null)enqueue(picked,series.Title);
                else deferEpisodes(series,picked);
            }
        }
    }
}

