using System;
using System.Diagnostics;
using System.IO;
using System.Globalization;
using System.Threading.Tasks;

internal static class MediaPage {
    internal static void ConvertVideo(string input,string output,decimal start=0,decimal? end=null) {
        if(start < 0 || (end.HasValue && end.Value <= start))
            throw new ArgumentException("Mốc kết thúc phải sau mốc bắt đầu.");
        string range = start > 0 ? " -ss " + start.ToString(CultureInfo.InvariantCulture) : "";
        if(end.HasValue) range += " -t " + (end.Value-start).ToString(CultureInfo.InvariantCulture);
        if(!File.Exists(input))throw new FileNotFoundException("Không tìm thấy video.",input);
        if(File.Exists(output))throw new IOException("Hãy chọn tên tệp mới.");
        string tmp=Path.Combine(Path.GetDirectoryName(Path.GetFullPath(output)),Guid.NewGuid()+".mp4");
        try {
            var info=new ProcessStartInfo("ffmpeg.exe","-nostdin -hide_banner -loglevel error -n -i \""+input+"\""+range+" -map 0:v:0 -map 0:a? -c:v libx264 -pix_fmt yuv420p -c:a aac \""+tmp+"\""){
                UseShellExecute=false,CreateNoWindow=true,RedirectStandardError=true};
            using(var process=Process.Start(info)) {
                string error=process.StandardError.ReadToEnd();process.WaitForExit();
                if(process.ExitCode!=0)throw new IOException(error);
            }
            File.Move(tmp,output);
        } finally {if(File.Exists(tmp))File.Delete(tmp);}
    }
}
