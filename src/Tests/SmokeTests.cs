using System;
using System.IO;
using System.Linq;

internal static class SmokeTests {
    internal static int Run(string folder) {
        try {
            var wav=Path.Combine(folder,"voice.wav");
            var exe=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"SD Studio.exe");
            var text=Path.Combine(folder,"voice.txt");
            File.WriteAllText(text,"Testing the voice queue.");
            SpeechProcess.Execute(exe,new[]{"--timeline-speak",text,wav,"","0"},System.Threading.CancellationToken.None);
            if(new FileInfo(wav).Length<=44)throw new Exception("Tệp WAV rỗng");
            SpeechProcess.Execute(exe,new[]{"--test-subtitle-editor",Path.Combine(folder,"input.mp4"),folder},System.Threading.CancellationToken.None);
            MediaPage.ConvertVideo(Path.Combine(folder,"input.mp4"),Path.Combine(folder,"converted.mp4"));
            File.WriteAllText(Path.Combine(folder,"result.txt"),"PASS");return 0;
        } catch(Exception e){File.WriteAllText(Path.Combine(folder,"result.txt"),e.ToString());return 1;}
    }
}
