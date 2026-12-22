using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Threading.Tasks;
using System.Windows.Forms;

partial class StudioClone {
    List<HongguoEpisode> ScanHongguoEpisodes(HongguoSeries series) {
        return RunSourceScan("Hongguo",()=>HongguoCatalog.ReadEpisodes(series));
    }

    T RunSourceScan<T>(string source,Func<T> operation) {
        string heading="Đang tham chiếu "+source;
        using(var scan=StudioDialog(heading,520,238)){
            scan.FormBorderStyle=FormBorderStyle.FixedDialog;
            scan.ControlBox=false;scan.MaximizeBox=false;
            scan.BackColor=Color.FromArgb(18,21,34);
            var content=new Panel{Dock=DockStyle.Fill,Padding=new Padding(18),BackColor=Color.FromArgb(27,32,48)};
            var activity=new Panel{Location=new Point(18,24),Size=new Size(72,72)};
            var title=Caption(heading,17,true);
            title.Location=new Point(106,25);title.Size=new Size(366,32);title.AutoSize=false;
            var detail=Caption("Đang lấy danh sách video…",10,false);
            detail.Location=new Point(107,59);detail.Size=new Size(365,29);detail.AutoSize=false;
            var progress=new Panel{Location=new Point(22,116),Size=new Size(457,7),BackColor=Color.FromArgb(35,42,61)};
            var elapsed=Caption("Đã chạy 00:00",9,true);elapsed.Location=new Point(23,139);elapsed.Size=new Size(160,22);elapsed.AutoSize=false;
            var hint=Caption("Tự đóng khi hoàn tất",9,false);hint.Location=new Point(330,139);hint.Size=new Size(149,22);hint.AutoSize=false;
            content.Controls.AddRange(new Control[]{activity,title,detail,progress,elapsed,hint});
            scan.Controls.Add(content);
            int phase=0;bool complete=false;
            var clock=new Stopwatch();
            var timer=new System.Windows.Forms.Timer{Interval=33};
            activity.Paint+=(sender,e)=>{
                var g=e.Graphics;g.SmoothingMode=SmoothingMode.AntiAlias;
                using(var ring=new Pen(Color.FromArgb(65,77,113),1.4f))g.DrawEllipse(ring,6,6,59,59);
                using(var arc=new Pen(Color.FromArgb(154,178,231),3f)){arc.StartCap=LineCap.Round;arc.EndCap=LineCap.Round;
                    g.DrawArc(arc,7,7,58,58,phase,105);}
                using(var search=new Pen(Color.FromArgb(180,202,234),1.8f)){
                    g.DrawEllipse(search,30,29,13,13);g.DrawLine(search,41,41,47,47);
                }
            };
            progress.Paint+=(sender,e)=>{
                using(var shade=new SolidBrush(Color.FromArgb(43,52,76)))e.Graphics.FillRectangle(shade,0,0,progress.Width,progress.Height);
                int x=(phase*3)%(progress.Width+110)-110;
                using(var sweep=new LinearGradientBrush(new Rectangle(x,0,110,7),Color.FromArgb(105,110,204),Color.FromArgb(100,219,239),0f))
                    e.Graphics.FillRectangle(sweep,x,0,110,7);
            };
            timer.Tick+=(sender,e)=>{
                phase=(phase+7)%360;activity.Invalidate();progress.Invalidate();
                int seconds=(int)clock.Elapsed.TotalSeconds;elapsed.Text=String.Format("Đã chạy {0:00}:{1:00}",seconds/60,seconds%60);
            };
            Task<T> work=null;
            scan.FormClosing+=(sender,e)=>{if(!complete)e.Cancel=true;};
            scan.Shown+=(sender,e)=>{
                clock.Start();timer.Start();
                work=Task.Run(operation);
                work.ContinueWith(task=>{
                    try{if(scan.IsHandleCreated&&!scan.IsDisposed)scan.BeginInvoke(new Action(()=>{
                        complete=true;timer.Stop();clock.Stop();scan.Close();
                    }));}catch(InvalidOperationException){}
                });
            };
            try{scan.ShowDialog(this);return work.GetAwaiter().GetResult();}
            finally{timer.Dispose();}
        }
    }
}
