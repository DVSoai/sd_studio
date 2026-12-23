using System;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Text.RegularExpressions;
using System.Collections.Generic;
using System.Web.Script.Serialization;

internal static class HongguoBridge {
    public sealed class EpisodeIndex {public string title; public int total; public List<EpisodeItem> episodes;}
    public sealed class EpisodeItem {public int index; public string id; public string title; public bool locked; public double duration;}
    internal static bool Available {
        get {
            string folder=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"HongguoBridge");
            return File.Exists(Path.Combine(folder,"node.exe")) && File.Exists(Path.Combine(folder,"hongguo-bridge.cjs"));
        }
    }

    internal static void Download(string videoId,string destination,double expectedSeconds,int targetHeight,Action<string> report=null) {
        if(!Regex.IsMatch(videoId??"",@"^\d{19}$"))throw new ArgumentException("Mã tập Hongguo không hợp lệ.");
        Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(destination)));
        Run(videoId+" "+Quote(destination)+" "+expectedSeconds.ToString("0.###",CultureInfo.InvariantCulture)+" "+targetHeight.ToString(CultureInfo.InvariantCulture),report);
        if(!File.Exists(destination))throw new IOException("Bộ tải Hongguo không tạo tệp phim.");
    }

    internal static List<HongguoEpisode> ListEpisodes(string seriesId,out string title) {
        if(!Regex.IsMatch(seriesId??"",@"^\d{8,24}$"))throw new ArgumentException("Mã phim Hongguo không hợp lệ.");
        string file=Path.Combine(Path.GetTempPath(),"hongguo-episodes-"+Guid.NewGuid().ToString("N")+".json");
        try{
            Run("list "+seriesId+" "+Quote(file));
            var data=new JavaScriptSerializer().Deserialize<EpisodeIndex>(File.ReadAllText(file));
            if(data==null||data.episodes==null||data.episodes.Count==0||data.episodes.Count!=data.total)
                throw new IOException("Danh sách tập Hongguo chưa đầy đủ.");
            title=data.title??"";
            var result=new List<HongguoEpisode>();
            var seen=new HashSet<int>();
            foreach(var e in data.episodes){
                if(e.index<1||!seen.Add(e.index)||!Regex.IsMatch(e.id??"",@"^\d{19}$"))
                    throw new IOException("Danh sách tập Hongguo có mã không hợp lệ.");
                if(!e.locked)result.Add(new HongguoEpisode{Number=e.index,Title=e.title,
                    Address="https://hongguoduanju.com/player/"+seriesId+"/"+e.id,
                    DurationSeconds=double.IsNaN(e.duration)||double.IsInfinity(e.duration)?0:Math.Max(0,e.duration)});
            }
            return result;
        }finally{try{File.Delete(file);}catch{}}
    }

    static string Run(string args,Action<string> report=null) {
        string folder=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"HongguoBridge");
        string node=Path.Combine(folder,"node.exe"),script=Path.Combine(folder,"hongguo-bridge.cjs");
        if(!File.Exists(node)||!File.Exists(script))throw new IOException("Bộ tải Hongguo chưa được đóng gói cùng ứng dụng.");
        var start=new ProcessStartInfo(node) {
            Arguments=Quote(script)+" "+args,
            WorkingDirectory=folder,UseShellExecute=false,CreateNoWindow=true,RedirectStandardOutput=true,RedirectStandardError=true
        };
        using(var process=Process.Start(start)) {
            if(process==null)throw new IOException("Không khởi động được bộ tải Hongguo.");
            var stderr=process.StandardError.ReadToEndAsync();
            var stdout=System.Threading.Tasks.Task.Run(async ()=>{
                var lines=new List<string>();
                string line;
                while((line=await process.StandardOutput.ReadLineAsync())!=null){
                    if(line.StartsWith("SD_PROGRESS ")){if(report!=null)report(line.Substring(12));}
                    else lines.Add(line);
                }
                return String.Join("\n",lines);
            });
            if(!process.WaitForExit(600000)) {try{process.Kill();}catch{} throw new IOException("Tải tập Hongguo quá thời gian 10 phút.");}
            string output=stdout.GetAwaiter().GetResult().Trim();
            stderr.GetAwaiter().GetResult();
            if(process.ExitCode!=0)
                throw new IOException("Bộ tải Hongguo chưa xác minh được tập đầy đủ: "+(output.Length>240?output.Substring(0,240):output));
            return output;
        }
    }

    static string Quote(string value) {return "\""+(value??"").Replace("\"","\\\"")+"\"";}
}
