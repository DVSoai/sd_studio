using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;

internal sealed class SubtitleCue {
    internal TimeSpan Start;
    internal TimeSpan End;
    internal string Text;
}

internal static class SubtitlePage {
    static readonly Regex Stamp = new Regex(@"^(\d{2,}):([0-5]\d):([0-5]\d),(\d{3})$");
    static TimeSpan ParseTime(string value) {
        var match=Stamp.Match(value.Trim());
        int hours;
        if(!match.Success || !int.TryParse(match.Groups[1].Value,out hours) || hours>9999)
            throw new FormatException("Dùng mốc thời gian dạng 00:00:00,000.");
        return TimeSpan.FromHours(hours)+TimeSpan.FromMinutes(int.Parse(match.Groups[2].Value))
            +TimeSpan.FromSeconds(int.Parse(match.Groups[3].Value))+TimeSpan.FromMilliseconds(int.Parse(match.Groups[4].Value));
    }
    static string Format(TimeSpan time) {
        return string.Format(CultureInfo.InvariantCulture,"{0:00}:{1:00}:{2:00},{3:000}",
            (long)time.TotalHours,time.Minutes,time.Seconds,time.Milliseconds);
    }
    internal static List<SubtitleCue> Read(string text) {
        var cues=new List<SubtitleCue>();
        if (string.IsNullOrWhiteSpace(text)) return cues;
        foreach(string block in Regex.Split(text.Trim().Replace("\r\n","\n").Replace('\r','\n'),@"\n[ \t]*\n")) {
            string[] lines=block.Split('\n');
            int index;
            if(lines.Length<3 || !int.TryParse(lines[0].Trim(),out index) || index<1)
                throw new FormatException("Mỗi đoạn cần có số thứ tự, thời gian và lời thoại.");
            string[] timing=lines[1].Split(new[]{"-->"},StringSplitOptions.None);
            if(timing.Length!=2)throw new FormatException("Thiếu mốc thời gian ở đoạn "+index);
            cues.Add(CreateCue(ParseTime(timing[0]),ParseTime(timing[1]),string.Join("\n",lines.Skip(2))));
        }
        return cues;
    }
    static SubtitleCue CreateCue(TimeSpan begin,TimeSpan end,string text) {
        if(begin<TimeSpan.Zero || end<=begin)throw new FormatException("Mốc kết thúc phải sau mốc bắt đầu.");
        if(string.IsNullOrWhiteSpace(text))throw new FormatException("Đoạn phụ đề cần có lời thoại.");
        return new SubtitleCue{Start=begin,End=end,Text=text.Trim()};
    }
    internal static void Check(string text) {
        if(Read(text).Count==0)throw new FormatException("Tệp phụ đề rỗng.");
    }
    internal static string Write(IEnumerable<SubtitleCue> cues) {
        return string.Join("\r\n\r\n",cues.OrderBy(c=>c.Start).Select((cue,index)=>(index+1)+"\r\n"
            +Format(cue.Start)+" --> "+Format(cue.End)+"\r\n"+cue.Text.Replace("\r\n","\n").Replace("\n","\r\n")))+"\r\n";
    }
    internal static void Capture(string video,TimeSpan time,string path) {
        var process=new ProcessStartInfo("ffmpeg.exe","-nostdin -loglevel error -n -ss "+
            time.TotalSeconds.ToString("0.000",CultureInfo.InvariantCulture)+" -i \""+video+
            "\" -frames:v 1 -vf scale=960:-2 -update 1 \""+path+"\"") {
            UseShellExecute=false, CreateNoWindow=true, RedirectStandardError=true
        };
        using(var active=Process.Start(process)) {
            string error=active.StandardError.ReadToEnd();active.WaitForExit();
            if(active.ExitCode!=0 || !File.Exists(path))
                throw new IOException(string.IsNullOrWhiteSpace(error)?"Không có khung hình ở mốc này.":error.Trim());
        }
    }
}
