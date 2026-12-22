using System;
using System.Collections.Generic;
using System.Drawing;
using System.Linq;
using System.Text.RegularExpressions;
using System.Windows.Forms;

partial class StudioClone {
    readonly Dictionary<string,Tuple<DateTime,List<string>>> huolongEpisodes=new Dictionary<string,Tuple<DateTime,List<string>>>();
    void ShowHuolongEpisodes(CatalogEntry series,Action<List<HongguoEpisode>,string> enqueue,
        Action<List<HongguoEpisode>> defer=null) {
        if(enqueue==null&&defer==null)throw new InvalidOperationException("Hàng đợi Huolong chưa sẵn sàng.");
        var id=Regex.Match(series.Uri??"",@"(?:\?|&)cid=([A-Za-z0-9]{15})(?:&|$)");
        if(!id.Success)throw new ArgumentException("Mã bộ Huolong không hợp lệ.");
        string cid=id.Groups[1].Value;
        Tuple<DateTime,List<string>> cached;
        if(!huolongEpisodes.TryGetValue(cid,out cached)||cached.Item1<=DateTime.UtcNow){
            var fresh=RunSourceScan("Huolong",()=>HuolongCatalog.EpisodeLinks(cid));
            if(huolongEpisodes.Count>=24)huolongEpisodes.Remove(huolongEpisodes.OrderBy(pair=>pair.Value.Item1).First().Key);
            huolongEpisodes[cid]=cached=Tuple.Create(DateTime.UtcNow.AddMinutes(5),fresh);
        }
        var links=cached.Item2;
        using(var dialog=StudioDialog("Chọn tập Huolong · "+series.Title,800,560)){
            var panel=new TableLayoutPanel{Dock=DockStyle.Fill,ColumnCount=1,RowCount=3,Padding=new Padding(14)};
            panel.RowStyles.Add(new RowStyle(SizeType.Absolute,32));
            panel.RowStyles.Add(new RowStyle(SizeType.Percent,100));
            panel.RowStyles.Add(new RowStyle(SizeType.Absolute,46));
            panel.Controls.Add(Caption(series.Title+" · "+links.Count+" tập",12,true),0,0);
            var list=new ListView{Dock=DockStyle.Fill,View=View.Details,CheckBoxes=true,FullRowSelect=true,
                BackColor=Canvas,ForeColor=Ink,MultiSelect=false,AccessibleName="Các tập Huolong"};
            list.Columns.Add("Tập",110);list.Columns.Add("Nguồn video",600);
            for(int index=0;index<links.Count;index++){
                var row=new ListViewItem(new[]{"Tập "+(index+1).ToString("D3"),links[index]}){Tag=index};
                list.Items.Add(row);
            }
            list.Resize+=delegate{list.Columns[1].Width=Math.Max(250,list.ClientSize.Width-130);};
            panel.Controls.Add(list,0,1);
            var actions=new FlowLayoutPanel{Dock=DockStyle.Fill,WrapContents=false};
            var all=DialogButton("Chọn tất cả",103);var none=DialogButton("Bỏ chọn",85);
            var cancel=DialogButton("Hủy",72);var download=DialogButton("Tải tập đã chọn",145);
            cancel.DialogResult=DialogResult.Cancel;dialog.CancelButton=cancel;
            all.Click+=delegate{foreach(ListViewItem row in list.Items)row.Checked=true;};
            none.Click+=delegate{foreach(ListViewItem row in list.Items)row.Checked=false;};
            download.Click+=delegate{
                if(list.CheckedItems.Count==0){MessageBox.Show(dialog,"Chọn ít nhất một tập.");return;}
                if(list.CheckedItems.Count>500){MessageBox.Show(dialog,"Mỗi lượt chọn tối đa 500 tập.");return;}
                dialog.DialogResult=DialogResult.OK;
            };
            actions.Controls.AddRange(new Control[]{all,none,cancel,download});
            panel.Controls.Add(actions,0,2);dialog.Controls.Add(panel);
            if(dialog.ShowDialog(this)!=DialogResult.OK)return;
            var chosen=list.CheckedItems.Cast<ListViewItem>().Select(row=>{
                int index=(int)row.Tag;
                return new HongguoEpisode{Number=index+1,Address=links[index]};
            }).ToList();
            if(defer!=null)defer(chosen);else enqueue(chosen,series.Title);
        }
    }
}
