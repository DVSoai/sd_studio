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
    bool ready,disposed;
    internal event Action<string> Command;
    internal event Action Ready;
    internal QtVideoSession() {
        Surface.AccessibleName="SD Studio Qt";
        Surface.Disposed+=delegate{Dispose();};
    }

    async Task ReadOutput(StreamReader reader){
        string line;
        while((line=await reader.ReadLineAsync())!=null){
            if(line.StartsWith("ui ") && !disposed && !Surface.IsDisposed) {
                string command=line.Substring(3);
                Surface.BeginInvoke((Action)(()=>{if(!disposed && Command!=null)Command(command);}));
            }
        }
    }

    StreamWriter desktop;
    internal void Serve(){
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
        return false;
    }

    public void Dispose(){
        if(disposed)return;
        disposed=true;
        Send("shutdown");
    }
}
