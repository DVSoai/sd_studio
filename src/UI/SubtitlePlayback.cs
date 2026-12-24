using System.Globalization;
using System;
using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Threading.Tasks;

internal sealed class SpeechPlayback : IDisposable {
    [DllImport("winmm.dll",CharSet=CharSet.Unicode)]
    static extern int mciSendString(string command,StringBuilder buffer,int size,IntPtr callback);
    readonly string alias="rinachi"+Guid.NewGuid().ToString("N");
    readonly Stopwatch silent=new Stopwatch();
    CancellationTokenSource opening;
    string previewFolder;
    int mutedPosition;
    bool open;
    internal bool Muted{get;private set;}
    internal bool Playing{get;set;}
    internal int Duration{get;private set;}
    internal int Position {get{return !open?0:Muted?(int)Math.Min(Duration,mutedPosition+silent.ElapsedMilliseconds):Value("status "+alias+" position");}}
    static string Run(string command) {
        var output=new StringBuilder(128);
        if(mciSendString(command,output,output.Capacity,IntPtr.Zero)!=0)
            throw new IOException("Không phát được tệp bằng bộ nghe Windows. Bạn vẫn có thể nhận dạng tệp.");
        return output.ToString();
    }
    static int Value(string command) {int value;return int.TryParse(Run(command),NumberStyles.Integer,CultureInfo.InvariantCulture,out value)?value:0;}
    internal async Task OpenAsync(string path) {
        if(!File.Exists(path))throw new IOException("Hãy chọn tệp âm thanh hoặc video.");
        if(Path.GetExtension(path).Equals(".wav",StringComparison.OrdinalIgnoreCase)) {
            try{OpenWave(path);return;}catch(IOException){Close();}
        }
        using(var job=new CancellationTokenSource()) {
            opening=job;
            string folder=SpeechProcess.StageDirectory(Path.GetTempPath());
            string audio=Path.Combine(folder,"preview.wav");
            try {
                await Task.Run(()=>{
                    string duration=SpeechProcess.Execute("ffprobe.exe",new[]{"-v","error","-show_entries","format=duration",
                        "-of","default=nw=1:nk=1",path},job.Token);
                    double seconds;var drive=new DriveInfo(Path.GetPathRoot(folder));
                    if(double.TryParse(duration.Trim(),NumberStyles.Float,CultureInfo.InvariantCulture,out seconds) &&
                        drive.AvailableFreeSpace<seconds*32000+2097152)
                        throw new IOException("Thiếu dung lượng để tạo âm thanh nghe thử.");
                    SpeechProcess.Execute("ffmpeg.exe",new[]{"-nostdin","-v","error","-n","-i",path,"-map","0:a:0",
                        "-ar","16000","-ac","1","-c:a","pcm_s16le",audio},job.Token);
                });
                job.Token.ThrowIfCancellationRequested();OpenWave(audio);previewFolder=folder;
            } finally {
                if(opening==job)opening=null;
                if(previewFolder!=folder)CleanFolder(folder);
            }
        }
    }
    void OpenWave(string path) {
        Run("open \""+path+"\" type waveaudio alias "+alias);open=true;
        try{Run("set "+alias+" time format milliseconds");Duration=Value("status "+alias+" length");}
        catch{Close();throw;}
    }
    internal void Toggle() {
        if(Playing) {
            if(Muted){mutedPosition=Position;silent.Reset();}else Run("pause "+alias);
            Playing=false;return;
        }
        int position=Position;
        if(position>=Duration-25)position=0;
        if(Muted){mutedPosition=position;silent.Restart();}
        else Run("play "+alias+" from "+position);
        Playing=true;
    }
    internal void Seek(int position) {
        if(!open)return;
        if(Muted){mutedPosition=position;silent.Reset();if(Playing && position<Duration)silent.Start();else Playing=false;return;}
        Run("seek "+alias+" to "+position);
        if(Playing && position<Duration)Run("play "+alias+" from "+position);
        else Playing=false;
    }
    internal void Mute(bool muted) {
        if(muted==Muted)return;
        if(open) {
            int position=Position;
            if(muted) {
                if(Playing)Run("pause "+alias);
                mutedPosition=position;silent.Reset();if(Playing)silent.Start();
            } else {
                silent.Reset();
                Run("seek "+alias+" to "+Math.Max(0,Math.Min(position,Duration-1)));
                if(Playing && position<Duration)Run("play "+alias+" from "+position);
            }
        }
        Muted=muted;
    }
    internal void Close() {
        if(opening!=null)opening.Cancel();
        if(open)mciSendString("close "+alias,null,0,IntPtr.Zero);
        open=Playing=false;Duration=0;
        mutedPosition=0;silent.Reset();
        if(previewFolder!=null){CleanFolder(previewFolder);previewFolder=null;}
    }
    static void CleanFolder(string folder){try{Directory.Delete(folder,true);}catch(IOException){}catch(UnauthorizedAccessException){}}
    public void Dispose(){Close();}
}
