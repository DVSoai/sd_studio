using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.IO;
using System.Linq;
using System.Windows.Forms;

partial class StudioClone {
    void ShowVoiceExportDialog(string voiceLabel,int characters,
        Func<string,Action<string>,SpeechQueue.Item> make,Label pageStatus) {
        using(var dialog=StudioDialog("Xuất tệp giọng đọc",590,572)) {
            dialog.FormBorderStyle=FormBorderStyle.FixedDialog;
            dialog.MaximizeBox=false;
            var root=new TableLayoutPanel{Dock=DockStyle.Fill,BackColor=Canvas,
                Padding=new Padding(18,15,18,14),ColumnCount=1,RowCount=3};
            root.RowStyles.Add(new RowStyle(SizeType.Absolute,143));
            root.RowStyles.Add(new RowStyle(SizeType.Percent,100));
            root.RowStyles.Add(new RowStyle(SizeType.Absolute,52));

            var hero=new Panel{Dock=DockStyle.Fill,BackColor=Toolbar,Padding=new Padding(15),Margin=new Padding(0,0,0,12)};
            hero.SizeChanged+=delegate{VoiceExportRound(hero,StudioShapes.CardRadius);};
            hero.Paint+=(sender,args)=>{
                using(var gradient=new LinearGradientBrush(hero.ClientRectangle,Color.FromArgb(53,40,82),Color.FromArgb(24,63,68),0f))
                    args.Graphics.FillRectangle(gradient,hero.ClientRectangle);
                int right=hero.Width-88;
                using(var pen=new Pen(Color.FromArgb(145,202,221),2))
                    args.Graphics.DrawEllipse(pen,right,17,57,57);
                using(var bars=new SolidBrush(Color.FromArgb(196,177,241)))
                    for(int bar=0;bar<7;bar++){
                        int height=10+(bar*7)%22;
                        args.Graphics.FillRectangle(bars,right+11+bar*6,46-height/2,3,height);
                    }
            };
            var title=SettingsText("Sẵn sàng xuất âm thanh",17,true);
            title.AutoSize=false;title.Bounds=new Rectangle(18,22,425,34);title.BackColor=Color.Transparent;
            var summary=SettingsText(voiceLabel+"  ·  "+characters+" ký tự",9,false,true);
            summary.AutoSize=false;summary.AutoEllipsis=false;summary.Bounds=new Rectangle(19,59,425,59);summary.BackColor=Color.Transparent;
            hero.Controls.Add(title);hero.Controls.Add(summary);root.Controls.Add(hero,0,0);

            var panel=new TableLayoutPanel{Dock=DockStyle.Fill,BackColor=PanelColor,
                Padding=new Padding(15,12,15,10),Margin=Padding.Empty,ColumnCount=1,RowCount=8};
            panel.SizeChanged+=delegate{VoiceExportRound(panel,StudioShapes.CardRadius);};
            panel.RowStyles.Add(new RowStyle(SizeType.Absolute,30));
            panel.RowStyles.Add(new RowStyle(SizeType.Absolute,40));
            panel.RowStyles.Add(new RowStyle(SizeType.Absolute,30));
            panel.RowStyles.Add(new RowStyle(SizeType.Absolute,40));
            panel.RowStyles.Add(new RowStyle(SizeType.Absolute,42));
            panel.RowStyles.Add(new RowStyle(SizeType.Absolute,43));
            panel.RowStyles.Add(new RowStyle(SizeType.Absolute,27));
            panel.RowStyles.Add(new RowStyle(SizeType.Absolute,26));
            panel.Controls.Add(SettingsText("Thư mục lưu",9,true),0,0);
            var folderRow=new TableLayoutPanel{Dock=DockStyle.Fill,ColumnCount=2,RowCount=1,Margin=Padding.Empty};
            folderRow.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,100));
            folderRow.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute,117));
            string savedFolder=ReadPreference("tts-output-folder");
            if(savedFolder.Length==0)savedFolder=DefaultVoiceOutput;
            if(savedFolder.Length==0)savedFolder=Path.Combine(
                Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments),"SD Studio","Voiceovers");
            var folder=VoiceExportInput(savedFolder);folder.Dock=DockStyle.Fill;
            var browse=SettingsButton("Chọn thư mục",110);browse.LineIcon="folder";
            folderRow.Controls.Add(folder,0,0);folderRow.Controls.Add(browse,1,0);
            panel.Controls.Add(folderRow,0,1);
            browse.Click+=delegate {
                using(var picker=new FolderBrowserDialog{Description="Chọn thư mục lưu",SelectedPath=Directory.Exists(folder.Value)?folder.Value:""})
                    if(picker.ShowDialog(dialog)==DialogResult.OK)folder.Value=picker.SelectedPath;
            };
            panel.Controls.Add(SettingsText("Tên tệp và định dạng",9,true),0,2);
            var nameRow=new TableLayoutPanel{Dock=DockStyle.Fill,ColumnCount=2,RowCount=1,Margin=Padding.Empty};
            nameRow.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,100));
            nameRow.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute,112));
            string savedName=ReadPreference("tts-output-filename");
            var filename=VoiceExportInput(savedName.Length==0?"rinachi_voice":savedName);filename.Dock=DockStyle.Fill;
            var format=SettingsCombo("Định dạng âm thanh","WAV","MP3");format.Dock=DockStyle.Fill;
            format.SelectedIndex=ReadPreference("tts-output-format")=="MP3"?1:0;
            nameRow.Controls.Add(filename,0,0);nameRow.Controls.Add(format,1,0);panel.Controls.Add(nameRow,0,3);
            var hint=SettingsText("Thư mục chưa tồn tại sẽ được tự tạo khi xuất. Tệp được lưu theo định dạng đã chọn.",9,false,true);
            hint.Dock=DockStyle.Fill;panel.Controls.Add(hint,0,4);
            var message=SettingsText("",9,false,true);message.Dock=DockStyle.Fill;
            message.AutoEllipsis=false;panel.Controls.Add(message,0,5);
            var progress=new VoiceExportProgress{Dock=DockStyle.Fill,Value=0,Margin=new Padding(0,3,0,2)};
            panel.Controls.Add(progress,0,6);
            var elapsed=SettingsText("Thời gian xử lý sẽ hiển thị tại đây.",9,false,true);
            elapsed.Dock=DockStyle.Fill;panel.Controls.Add(elapsed,0,7);
            root.Controls.Add(panel,0,1);

            var buttons=new FlowLayoutPanel{Dock=DockStyle.Fill,FlowDirection=FlowDirection.RightToLeft,
                WrapContents=false,BackColor=Canvas,Margin=new Padding(0,8,0,0)};
            var create=SettingsButton("Tạo tệp",105,true);create.LineIcon="wave";
            var queue=SettingsButton("Thêm hàng đợi",130);queue.LineIcon="add";
            var cancel=SettingsButton("Hủy",75);
            buttons.Controls.Add(create);buttons.Controls.Add(queue);buttons.Controls.Add(cancel);
            root.Controls.Add(buttons,0,2);dialog.Controls.Add(root);
            dialog.CancelButton=cancel;
            bool working=false,finished=false;
            DateTime started=DateTime.MinValue;
            var timer=new Timer{Interval=1000};
            timer.Tick+=delegate {
                if(working)elapsed.Text="Đã xử lý "+(int)(DateTime.UtcNow-started).TotalSeconds+" giây · "+message.Text;
            };
            Action<string> report=note=>{
                if(dialog.IsDisposed)return;
                message.Text=note;
                if(note.Contains("Đang tải")||note.Contains("Đang cài"))progress.Value=Math.Max(progress.Value,5);
                else if(note.Contains("Đang nạp")||note.Contains("Đang kết nối"))progress.Value=Math.Max(progress.Value,12);
                else if(note.Contains("Đang tạo")||note.Contains("Đang clone"))progress.Value=Math.Max(progress.Value,22);
                else progress.Value=Math.Max(progress.Value,35);
            };
            Func<SpeechQueue.Item> prepare=()=>{
                string name=filename.Value.Trim();if(name.Length==0)name="rinachi_voice";
                if(name!=Path.GetFileName(name)||name.IndexOfAny(Path.GetInvalidFileNameChars())>=0)
                    throw new ArgumentException("Tên tệp chứa ký tự không hợp lệ.");
                string outputFolder=folder.Value.Trim();
                if(outputFolder.Length==0)outputFolder=Path.Combine(
                    Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments),"SD Studio","Voiceovers");
                Directory.CreateDirectory(outputFolder);
                if(!Directory.Exists(outputFolder))throw new IOException("Đường dẫn lưu không phải là thư mục: "+outputFolder);
                string extension=format.SelectedIndex==1?".mp3":".wav";
                string stem=Path.GetFileNameWithoutExtension(name);
                if(stem.Length==0)stem="rinachi_voice";
                string path=Path.Combine(outputFolder,stem+extension);
                for(int index=2;File.Exists(path)&&index<=40;index++)path=Path.Combine(outputFolder,stem+"_"+index+extension);
                if(File.Exists(path))throw new IOException("Không còn tên tệp trống trong thư mục lưu.");
                var item=make(path,report);
                LibraryPage.SaveFolder(Preference("tts-output-folder"),outputFolder);
                LibraryPage.SaveFolder(Preference("tts-output-filename"),name);
                LibraryPage.SaveFolder(Preference("tts-output-format"),format.SelectedIndex==1?"MP3":"WAV");
                return item;
            };
            Action<bool> submit=async queued=>{
                if(working||finished)return;
                if(queued&&ttsQueue.Full){message.Text="Hàng đợi đã đủ 5 mục.";return;}
                try {
                    var item=prepare();
                    if(queued){ttsQueue.Add(item);dialog.Close();ttsQueue.Open(this,"TTS");return;}
                    working=true;started=DateTime.UtcNow;progress.Value=0;
                    message.Text="Đang chuẩn bị giọng đọc…";timer.Start();
                    create.Enabled=queue.Enabled=folder.Enabled=filename.Enabled=format.Enabled=browse.Enabled=false;
                    cancel.Text="Dừng tạo";
                    await ttsQueue.Execute(item);
                    if(dialog.IsDisposed)return;
                    working=false;timer.Stop();cancel.Text="Đóng";
                    elapsed.Text="Hoàn tất sau "+(int)(DateTime.UtcNow-started).TotalSeconds+" giây.";
                    if(item.State=="Hoàn tất"){
                        finished=true;progress.Value=100;message.Text="Đã tạo tệp: "+item.Details;
                        pageStatus.Text="Đã lưu tệp: "+item.Details;
                    } else {
                        message.Text=item.Details??item.State;pageStatus.Text=message.Text;
                        elapsed.Text="Kiểm tra thông báo lỗi rồi thử tạo lại.";
                        create.Enabled=queue.Enabled=folder.Enabled=filename.Enabled=format.Enabled=browse.Enabled=true;
                    }
                } catch(Exception error){message.Text=error.Message;pageStatus.Text=error.Message;}
            };
            create.Click+=delegate{submit(false);};
            queue.Click+=delegate{submit(true);};
            cancel.Click+=delegate{if(working)ttsQueue.Stop();dialog.Close();};
            try{dialog.ShowDialog(this);}finally{timer.Stop();timer.Dispose();}
        }
    }

    static SettingsEditSurface VoiceExportInput(string value){
        var field=new TextBox{Text=value,BackColor=SettingsField,ForeColor=Ink,
            BorderStyle=BorderStyle.None,Font=new Font("Segoe UI",10),
            AccessibleName="Tệp xuất giọng đọc"};
        return new SettingsEditSurface(field){Margin=new Padding(0,2,6,3)};
    }
    static void VoiceExportRound(Control control,int radius){
        if(control.Width<radius*2||control.Height<radius*2)return;
        using(var shape=StudioShapes.Round(control.ClientRectangle,radius)){
            var old=control.Region;control.Region=new Region(shape);
            if(old!=null)old.Dispose();
        }
    }
}

internal sealed class VoiceExportProgress:Control {
    int value;
    internal int Value {
        get {return value;}
        set {this.value=Math.Max(0,Math.Min(100,value));Invalidate();}
    }
    internal VoiceExportProgress(){DoubleBuffered=true;Height=22;BackColor=Color.FromArgb(39,48,64);ForeColor=Color.White;}
    protected override void OnPaint(PaintEventArgs args){
        base.OnPaint(args);
        var bounds=ClientRectangle;
        using(var background=new SolidBrush(Color.FromArgb(39,48,64)))args.Graphics.FillRectangle(background,bounds);
        int filled=(int)Math.Round(bounds.Width*value/100.0);
        if(filled>0)using(var fill=new LinearGradientBrush(bounds,Color.FromArgb(126,106,209),Color.FromArgb(111,187,201),0f))
            args.Graphics.FillRectangle(fill,0,0,filled,bounds.Height);
        TextRenderer.DrawText(args.Graphics,value+"%",new Font("Segoe UI",8,FontStyle.Bold),bounds,Color.White,
            TextFormatFlags.HorizontalCenter|TextFormatFlags.VerticalCenter|TextFormatFlags.SingleLine);
    }
}
