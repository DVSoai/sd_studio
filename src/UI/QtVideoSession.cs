using System;
using System.ComponentModel;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text;
using System.Threading.Tasks;
using System.Windows.Forms;
using System.Drawing;

internal sealed class QtVideoSession : IDisposable {
    internal readonly Panel Surface=new Panel{Dock=DockStyle.Fill,BackColor=Color.FromArgb(22,26,34),
        AccessibleName="Tải video Qt"};
    readonly Label loading=new Label{Dock=DockStyle.Fill,Visible=false,
        TextAlign=ContentAlignment.MiddleCenter,ForeColor=Color.FromArgb(153,170,199)};
    Process process;
    bool ready,active,started,disposed;
    string lastView;

    readonly bool workspace;
    internal event Action<string> Command;
    internal event Action Ready;
    internal QtVideoSession(bool workspace=false) {
        this.workspace=workspace;
        if(workspace)Surface.AccessibleName="SD Studio Qt";
        Surface.Controls.Add(loading);
        Surface.SizeChanged+=delegate{UpdateView();};
        Surface.Disposed+=delegate{Dispose();};
    }

    internal async void Start() {
        if(started||disposed)return;
        started=true;
        try{await Run();}
        catch(Exception error){
            if(!Surface.IsDisposed)Surface.BeginInvoke((Action)(()=>{
                loading.Visible=true;loading.BringToFront();
                loading.Text="Không mở được Tải video Qt: "+error.Message;
                started=false;
            }));
        }
    }

    async Task Run() {
        string app=AppDomain.CurrentDomain.BaseDirectory;
        string root=Path.GetFullPath(Path.Combine(app,"..",".."));
        string packaged=Path.Combine(app,"SDVideoQt","SDVideoQt.exe");
        string script=Path.Combine(app,"qt_video","video_page.py");
        if(!File.Exists(packaged)&&!File.Exists(script))script=Path.Combine(root,"qt_video","video_page.py");
        if(!File.Exists(packaged)&&!File.Exists(script))throw new FileNotFoundException("Không tìm thấy giao diện Qt.",script);
        string python=Path.Combine(Path.GetDirectoryName(Path.GetDirectoryName(script)),".venv","Scripts","python.exe");
        if(!File.Exists(python))python="python.exe";
        var settings=new ProcessStartInfo(File.Exists(packaged)?packaged:python,
            (File.Exists(packaged)?"":Quote(script)+" ")+Quote(Application.ExecutablePath)+
            (workspace?" --workspace ":" --embed ")+Surface.Handle.ToInt64()){
            UseShellExecute=false,CreateNoWindow=true,RedirectStandardInput=true,
            RedirectStandardOutput=true,RedirectStandardError=true,
            StandardOutputEncoding=Encoding.UTF8,StandardErrorEncoding=Encoding.UTF8
        };
        settings.EnvironmentVariables["PYTHONIOENCODING"]="utf-8";
        try{process=Process.Start(settings);}
        catch(Win32Exception error){throw new InvalidOperationException("Cần Python và PySide6 để mở Tải video Qt.",error);}
        if(process==null)throw new InvalidOperationException("Không khởi chạy được Tải video Qt.");
        var running=process;
        var output=ReadOutput(running.StandardOutput);
        var errors=running.StandardError.ReadToEndAsync();
        await Task.WhenAll(output,errors,Task.Run(()=>running.WaitForExit()));
        process=null;ready=false;lastView=null;
        started=false;
        if(!disposed&&!Surface.IsDisposed)Surface.BeginInvoke((Action)(()=>{
            loading.Visible=true;loading.BringToFront();
            loading.Text=workspace?"Không thể mở giao diện Qt. Vui lòng khởi động lại SD Studio.":"Tải video Qt đã đóng.";
        }));
        if(!disposed&&running.ExitCode!=0){
            string error=await errors;
            var lines=error.Split(new[]{'\r','\n'},StringSplitOptions.RemoveEmptyEntries);
            throw new InvalidOperationException(lines.LastOrDefault()??"Tải video Qt đã thoát do lỗi.");
        }
    }

    async Task ReadOutput(StreamReader reader){
        string line;
        while((line=await reader.ReadLineAsync())!=null){
            if(line.StartsWith("ui ") && !disposed && !Surface.IsDisposed) {
                string command=line.Substring(3);
                Surface.BeginInvoke((Action)(()=>{if(!disposed && Command!=null)Command(command);}));
            }
            if(line=="ready"&&!disposed&&!Surface.IsDisposed){
                Surface.BeginInvoke((Action)(()=>{
                    ready=true;loading.Visible=false;UpdateView();if(Ready!=null)Ready();
                }));
            }
        }
    }

    StreamWriter desktop;
    internal void Serve(){
        started=true;
        desktop=new StreamWriter(Console.OpenStandardOutput(),new UTF8Encoding(false)){AutoFlush=true};
        var input=new StreamReader(Console.OpenStandardInput(),Encoding.UTF8);
        ready=true;
        if(Ready!=null)Ready();
        Task.Run(async delegate {
            try {await ReadOutput(input);}
            finally {
                if(!disposed && !Surface.IsDisposed)
                    Surface.BeginInvoke((Action)(()=>{if(!disposed && Command!=null)Command("disconnected");}));
            }
        });
    }

    internal void SetActive(bool value){active=value;UpdateView();}

    void UpdateView(){
        if(!ready||disposed||Surface.IsDisposed)return;
        var size=Surface.ClientSize;
        string view=string.Format(System.Globalization.CultureInfo.InvariantCulture,
            "view {0} {1} {2}",size.Width,size.Height,active?1:0);
        if(view!=lastView&&Send(view))lastView=view;
    }

    internal void Publish(object data){
        if(!ready || disposed)return;
        string json=new System.Web.Script.Serialization.JavaScriptSerializer().Serialize(data);
        Send("state "+Convert.ToBase64String(Encoding.UTF8.GetBytes(json)));
    }
    bool Send(string command){
        if(desktop!=null){
            try{desktop.WriteLine(command);return true;}
            catch(IOException){return false;}
        }
        if(process==null||process.HasExited)return false;
        try{process.StandardInput.WriteLine(command);process.StandardInput.Flush();return true;}
        catch(IOException){return false;}
        catch(ObjectDisposedException){return false;}
    }

    public void Dispose(){
        if(disposed)return;
        disposed=true;
        Send("shutdown");
    }
    static string Quote(string path){return "\""+path+"\"";}
}
