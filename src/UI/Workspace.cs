using System;
using System.Drawing;
using System.Windows.Forms;
using System.IO;

partial class StudioClone {
    static readonly Color Canvas=Color.FromArgb(22,26,34), PanelColor=Color.FromArgb(29,35,45),
        Toolbar=Color.FromArgb(37,46,61), Ink=Color.FromArgb(225,232,248), Muted=Color.FromArgb(153,170,199),
        Accent=Color.FromArgb(159,179,225);
    string selectedPage="Edit Video";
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
    void BuildWorkspace(){
        BackColor=Canvas;ForeColor=Ink;
        string icon=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"app-icon.ico");
        if(File.Exists(icon)) Icon=new Icon(icon);
        workspace=new QtVideoSession();
        Controls.Add(workspace.Surface);
        // Retain the existing command handlers for the tools outside the Qt workspace.
        var title=new FlowLayoutPanel();
        var tools=new FlowLayoutPanel();
        var system=new FlowLayoutPanel();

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
        workspace.Ready+=delegate{PublishView();};
    }

    // This message loop owns legacy dialogs and services only. The top-level
    // window, navigation and the native editor viewport belong to PySide6.
    [System.Runtime.InteropServices.DllImport("user32.dll")]
    static extern IntPtr GetAncestor(IntPtr child, uint flags);
    [System.Runtime.InteropServices.DllImport("shell32.dll", CharSet=System.Runtime.InteropServices.CharSet.Unicode, ExactSpelling=true)]
    static extern int SetCurrentProcessExplicitAppUserModelID(string value);
    sealed class QtOwner : IWin32Window {
        internal QtOwner(IntPtr handle){Handle=handle;}
        public IntPtr Handle {get;private set;}
    }
    IWin32Window desktopOwner;
    IWin32Window DesktopOwner {get{return desktopOwner??this;}}
    internal void RunService(IntPtr target){
        SetCurrentProcessExplicitAppUserModelID("SDStudio.Desktop.Services");
        var root=GetAncestor(target,2);
        if(root!=IntPtr.Zero)desktopOwner=new QtOwner(root);
        ShowInTaskbar=false;
        WindowState=FormWindowState.Normal;
        var handle=Handle;
        var dispatch=workspace.Surface.Handle;
        using(var context=new ApplicationContext()){
            FormClosed+=delegate{context.ExitThread();};
            BeginInvoke((Action)workspace.Serve);
            Application.Run(context);
        }
    }
    void PublishView(){
        workspace.Publish(new{page=selectedPage,mangaRoot=DownloadPreferences.MangaFolder,editor=false,maximized=WindowState==FormWindowState.Maximized,
            assistant=AssistantSource.Enabled});
    }
    [System.Runtime.InteropServices.DllImport("user32.dll",EntryPoint="PostMessageW")]
    static extern bool PostWorkspaceMessage(IntPtr hwnd,int msg,IntPtr w,IntPtr l);
    void WorkspaceCommand(string command) {
        if(command=="close" && Form.ActiveForm!=null && Form.ActiveForm.Modal){
            Form.ActiveForm.Activate();
            workspace.Publish(new{closeCancelled=true});
            return;
        }
        if(command=="disconnected"){Application.ExitThread();return;}
        if(command.StartsWith("nav ")){
            selectedPage=command.Substring(4);
            return;
        }
        if(command.StartsWith("assistant-task ")){
            var args=command.Split(' ');
            int serial;
            if(args.Length==3 && args[2]!="stop" && int.TryParse(args[1],out serial))
                workspace.Publish(new{assistantResult=new{serial,label="AI MCP",message="Thao tác không khả dụng."}});
            return;
        }
        if(command=="settings-get" || command.StartsWith("settings-applied ")){
            QtPreferencesCommand(command);return;
        }
        try{
            Action action;
            if(commands.TryGetValue(command,out action)){action();PublishView();return;}
            switch(command){
                case "drag":if(WindowState==FormWindowState.Normal)PostWorkspaceMessage(Handle,0x112,(IntPtr)0xF012,IntPtr.Zero);return;
                case "close":
                    Close();
                    if(!IsDisposed)workspace.Publish(new{closeCancelled=true});
                    return;
                case "minimize": WindowState=FormWindowState.Minimized;return;
                case "maximize":
                    if(WindowState==FormWindowState.Maximized)WindowState=FormWindowState.Normal;
                    else {MaximizedBounds=MaxArea(Screen.FromControl(this));WindowState=FormWindowState.Maximized;}
                    return;
            }
        }catch(Exception e){MessageBox.Show(this,e.Message,"SD Studio");}
    }
}
