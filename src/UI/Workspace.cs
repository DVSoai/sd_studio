using System;
using System.Drawing;
using System.Windows.Forms;
using System.IO;

partial class StudioClone {
    static readonly Color Canvas=Color.FromArgb(22,26,34), PanelColor=Color.FromArgb(29,35,45),
        Toolbar=Color.FromArgb(37,46,61), Ink=Color.FromArgb(225,232,248), Muted=Color.FromArgb(153,170,199),
        Accent=Color.FromArgb(159,179,225);
    Panel body;
    Control currentPage;
    string selectedPage="Edit Video";
    int sidebarWidth=190;
    QtVideoSession workspace;
    readonly System.Collections.Generic.Dictionary<string,Action> commands=new System.Collections.Generic.Dictionary<string,Action>();
    static Label Caption(string text,int size,bool bold) {
        return new Label{Text=text,AutoSize=true,ForeColor=bold?Ink:Muted,Font=new Font("Segoe UI",size,bold?FontStyle.Bold:FontStyle.Regular),Margin=new Padding(0,5,0,8)};
    }
    static Button Style(Button b,bool primary=false) {
        b.FlatStyle=FlatStyle.Flat; b.FlatAppearance.BorderColor=Color.FromArgb(60,73,93);
        b.BackColor=primary?Accent:Toolbar;b.ForeColor=primary?Canvas:Ink;
        b.AutoSize=true;b.Padding=new Padding(8,3,8,3);b.Cursor=Cursors.Hand;return b;
    }
    static TableLayoutPanel Card() {
        return new WorkspaceCard{Dock=DockStyle.Fill,ColumnCount=1,BackColor=PanelColor,Padding=new Padding(16),Margin=new Padding(5)};
    }
    static WorkspaceButton ToolbarAction(string label,string icon,int width,Color? tint=null) {
        var button=(WorkspaceButton)Style(new WorkspaceButton{Text=label,LineIcon=icon,TextAlign=ContentAlignment.MiddleLeft});
        button.AutoSize=false;
        var textWidth=TextRenderer.MeasureText(label,button.Font,Size.Empty,TextFormatFlags.SingleLine|TextFormatFlags.NoPrefix).Width;
        button.Size=new Size(Math.Max(width,textWidth+43),30);
        button.Margin=new Padding(3,0,3,0);
        button.Padding=new Padding(5,0,5,0);
        if(tint.HasValue) {
            button.BackColor=ControlPaint.Dark(tint.Value,0.5f);
            button.FlatAppearance.BorderColor=tint.Value;
        }
        return button;
    }
    static Panel Unwrap(TabPage page){
        var panel=new Panel{Dock=DockStyle.Fill,BackColor=PanelColor,ForeColor=Ink};
        while(page.Controls.Count>0)panel.Controls.Add(page.Controls[0]);
        foreach(Control c in panel.Controls) PaintControl(c);
        return panel;
    }
    static void PaintControl(Control c){
        if(c is Button)Style((Button)c);
        else {c.ForeColor=Ink;c.BackColor=c is TextBox?Canvas:PanelColor;}
        foreach(Control child in c.Controls)PaintControl(child);
    }
    void BuildWorkspace(){
        BackColor=Canvas;ForeColor=Ink;
        string icon=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"app-icon.ico");
        if(File.Exists(icon)) Icon=new Icon(icon);
        workspace=new QtVideoSession(true);
        Controls.Add(workspace.Surface);
        body=new Panel{BackColor=Canvas,Visible=false};
        Controls.Add(body);
        body.BringToFront();
        Disposed+=delegate{if(captionWork!=null)captionWork.Cancel();};
        commands["Phụ đề"]=()=>ShowPage(null,"Phụ đề");
        commands["STT"]=()=>ShowPage(null,"STT");
        sttQueue.Changed+=()=>PublishQueue(sttQueue);
        commands["TTS"]=()=>ShowPage(null,"TTS");
        ttsQueue.Changed+=()=>PublishQueue(ttsQueue);
        commands["Auto"]=()=>ShowPage(null,"Auto");
        commands["Edit Video"]=ShowVideoPage;
        commands["Tải video"]=()=>ShowPage(null,"Tải video");
        commands["Kho"]=()=>ShowMediaStudio(commands["Tải video"]);
        for(int i=0;i<LibraryLabels.Length;i++){
            int kind=i;
            commands["Kho "+LibraryLabels[i].ToLowerInvariant()]=()=>ShowMediaStudio(commands["Tải video"],kind);
        }
        commands["Dịch truyện"]=()=>ShowPage(null,"Dịch truyện");
        commands["Giọng clone"]=()=>ShowPage(null,"Giọng clone");
        commands["Tải manga"]=()=>ShowPage(null,"Tải manga");
        commands["Kho manga"]=()=>ShowPage(null,"Kho manga");
        // Retain the existing command handlers for the tools outside the Qt workspace.
        var title=new FlowLayoutPanel();
        var tools=new FlowLayoutPanel();
        var system=new FlowLayoutPanel();
        commands["AI MCP"]=()=>ChatCommand("open");
        Disposed+=delegate{StopChat();};
        AddSystemControls(tools,system);
        commands["Thiết lập chung"]=()=>ShowSettingsStudio();
        AddPreferences(title,tools);
        foreach(var group in new[]{title,tools,system})
            foreach(Control control in group.Controls) {
                var button=control as Button;
                if(button!=null)commands[button.Text]=button.PerformClick;
                var meter=control as SidebarUsage;
                if(meter!=null)meter.Measured+=(cpu,ram,net)=>workspace.Publish(new{cpu,ram,net});
            }
        Disposed+=delegate{title.Dispose();tools.Dispose();system.Dispose();workspace.Dispose();};
        workspace.Command+=WorkspaceCommand;
        workspace.Ready+=delegate{PublishView();ReadProjects();};
        videoProjectRefresh=ReadProjects;
        SizeChanged+=delegate{LayoutContent();PublishView();};
        Shown+=delegate{workspace.SetActive(true);workspace.Start();};
    }
    void LayoutContent() {
        int top=selectedPage=="Edit Video"?89:127;
        body.SetBounds(sidebarWidth,top,Math.Max(1,ClientSize.Width-sidebarWidth),Math.Max(1,ClientSize.Height-top));
    }
    void PublishView(){
        workspace.Publish(new{page=selectedPage,projectPath=videoEditor==null?null:videoEditor.ProjectPath,mangaRoot=DownloadPreferences.MangaFolder,editor=videoEditor!=null,maximized=WindowState==FormWindowState.Maximized,
            assistant=AssistantSource.Enabled});
    }
    [System.Runtime.InteropServices.DllImport("user32.dll",EntryPoint="PostMessageW")]
    static extern bool PostWorkspaceMessage(IntPtr hwnd,int msg,IntPtr w,IntPtr l);
    void WorkspaceCommand(string command) {
        if(command.StartsWith("caption ")){CaptionCommand(command.Substring(8));return;}
        if(command.StartsWith("recognize ")){RecognitionCommand(command.Substring(10));return;}
        if(command.StartsWith("speech ")){SpeechCommand(command.Substring(7));return;}
        if(command.StartsWith("chat ")){ChatCommand(command.Substring(5));return;}
        if(command.StartsWith("settings-probe ")){ProbeAi(command.Substring(15));return;}
        if(command.StartsWith("resources ")){ResourceCommand(command.Substring(10));return;}
        if(command=="settings-resources"||command=="settings-comic-resources"){
            ShowResourceStudio(this,false,command=="settings-comic-resources"?1:-1);
            return;
        }
        if(command=="settings-get" || command.StartsWith("settings-save ") || command.StartsWith("settings-web ")){
            QtPreferencesCommand(command);return;
        }
        try{
            if(command.StartsWith("manga-edit ")||command.StartsWith("manga-resume ")){
                var path=System.Text.Encoding.UTF8.GetString(Convert.FromBase64String(command.Substring(command.IndexOf(' ')+1)));
                var chapter=Array.Find(OfflineChapter.Scan(DownloadPreferences.MangaFolder),c=>String.Equals(c.DirectoryPath,path,StringComparison.OrdinalIgnoreCase));
                if(chapter==null)throw new IOException("Không tìm thấy chương trong thư viện.");
                if(command.StartsWith("manga-edit "))ImportChapter(chapter);
                else ResumeChapter(chapter);
                return;
            }
            Action action;
            if(commands.TryGetValue(command,out action)){action();PublishView();return;}
            switch(command){
                case "drag":if(WindowState==FormWindowState.Normal)PostWorkspaceMessage(Handle,0x112,(IntPtr)0xF012,IntPtr.Zero);return;
                case "close": Close();return;
                case "minimize": WindowState=FormWindowState.Minimized;return;
                case "maximize":
                    if(WindowState==FormWindowState.Maximized)WindowState=FormWindowState.Normal;
                    else {MaximizedBounds=MaxArea(Screen.FromControl(this));WindowState=FormWindowState.Maximized;}
                    return;
                case "fold":sidebarWidth=sidebarWidth==190?57:190;LayoutContent();return;
                case "refresh":ReadProjects();return;
            }
            if(command.StartsWith("open ")||command.StartsWith("new "))HandleProjectCommand(command);
        }catch(Exception e){MessageBox.Show(this,e.Message,"SD Studio");}
    }
    void ShowPage(Control view,string name) {
        selectedPage=name;
        bool editing=videoEditor!=null && view==videoEditor.Surface;
        if(videoEditor!=null && !editing)videoEditor.SetActive(false);
        if(currentPage!=null && currentPage!=view) {
            currentPage.Hide();
            if(videoEditor==null || currentPage!=videoEditor.Surface)body.Controls.Remove(currentPage);
        }
        currentPage=view;
        LayoutContent();
        if(view==null){body.Hide();PublishView();return;}
        body.SuspendLayout();
        try {
            body.Padding=editing?Padding.Empty:new Padding(13);
            if(view.Parent!=body)body.Controls.Add(view);
            view.Dock=DockStyle.Fill;
            body.Show();body.BringToFront();
            view.Show();view.BringToFront();
            if(editing)videoEditor.SetActive(true);
            if(ReadPreference("appearance")=="contrast")ApplyContrast(view,true);
            ApplyStudioPalette(view);
        } finally {body.ResumeLayout(true);PublishView();}
    }
    void ShowVideoPage(){
        ShowPage(videoEditor==null?null:videoEditor.Surface,"Edit Video");
    }
}
