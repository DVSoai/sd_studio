using System;
using System.Drawing;
using System.Linq;
using System.Windows.Forms;

partial class StudioClone {
    void ShowVideoDownloadResult(int completed,int failed,int warnings,Action openLibrary) {
        var dialog=StudioDialog("Kết quả tải video",480,325);
        {
            dialog.FormBorderStyle=FormBorderStyle.FixedDialog;
            dialog.MaximizeBox=false;
            var body=new TableLayoutPanel{Dock=DockStyle.Fill,Padding=new Padding(18),ColumnCount=1,RowCount=3};
            body.RowStyles.Add(new RowStyle(SizeType.Absolute,94));
            body.RowStyles.Add(new RowStyle(SizeType.Absolute,100));
            body.RowStyles.Add(new RowStyle(SizeType.Percent,100));
            var heading=new Panel{Dock=DockStyle.Fill,BackColor=Toolbar,Padding=new Padding(15)};
            var title=Caption(failed==0?"Đã tải xong video":completed==0?"Tải video chưa thành công":"Lượt tải còn mục chưa xong",17,true);
            var detail=Caption("Tải "+(completed+failed)+" video",9,false);
            title.AutoSize=false;title.Bounds=new Rectangle(18,13,380,40);
            detail.AutoSize=false;detail.Bounds=new Rectangle(18,53,380,24);
            heading.Controls.Add(title);heading.Controls.Add(detail);body.Controls.Add(heading,0,0);
            var counts=new TableLayoutPanel{Dock=DockStyle.Fill,ColumnCount=3,RowCount=1};
            for(int i=0;i<3;i++)counts.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,100f/3f));
            string[] names={"Video đã tải","Video lỗi","Lưu ý chất lượng"};
            int[] values={completed,failed,warnings};
            for(int i=0;i<3;i++){
                var cell=new Panel{Dock=DockStyle.Fill,Margin=new Padding(4),BackColor=Toolbar};
                var number=Caption(values[i].ToString(),18,true);number.ForeColor=i==0?Color.FromArgb(120,211,190):i==1?Color.FromArgb(246,132,144):Ink;
                number.AutoSize=false;number.Bounds=new Rectangle(10,9,115,35);
                var name=Caption(names[i],9,false);name.AutoSize=false;name.Bounds=new Rectangle(10,52,115,25);
                cell.Controls.Add(number);cell.Controls.Add(name);counts.Controls.Add(cell,i,0);
            }
            body.Controls.Add(counts,0,1);
            var actions=new FlowLayoutPanel{Dock=DockStyle.Fill,FlowDirection=FlowDirection.RightToLeft};
            var library=DialogButton("Xem kho video",135);var close=DialogButton("Tải tiếp",100);
            library.Click+=delegate{dialog.Close();openLibrary();};
            close.Click+=delegate{dialog.Close();};
            actions.Controls.Add(library);actions.Controls.Add(close);body.Controls.Add(actions,0,2);
            dialog.Controls.Add(body);
            dialog.FormClosed+=delegate{dialog.Dispose();};
            dialog.Show(this);
        }
    }
}
