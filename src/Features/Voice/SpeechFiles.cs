using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;

internal static class SpeechProcess {
    internal static string Quote(string value) {
        return "\""+Regex.Replace(value,@"(\\*)""|(\\+)$",match=>match.Groups[1].Success?
            match.Groups[1].Value+match.Groups[1].Value+"\\\"":match.Value+match.Value)+"\"";
    }
    internal static string Execute(string application,IEnumerable<string> arguments,CancellationToken token,
        Action<ProcessStartInfo> configure=null,string input=null,IProgress<string> progress=null,Action<string> outputLine=null) {
        token.ThrowIfCancellationRequested();
        var info=new ProcessStartInfo(application,string.Join(" ",arguments.Select(Quote))){
            UseShellExecute=false,CreateNoWindow=true,RedirectStandardError=true,RedirectStandardOutput=true,
            RedirectStandardInput=true,StandardErrorEncoding=Encoding.UTF8,StandardOutputEncoding=Encoding.UTF8
        };
        if(configure!=null)configure(info);
        using(var process=Process.Start(info))
        using(token.Register(()=>{try{if(!process.HasExited)process.Kill();}catch(InvalidOperationException){}catch(System.ComponentModel.Win32Exception){}})) {
            Task<string> output;
            if(progress==null&&outputLine==null)output=process.StandardOutput.ReadToEndAsync();
            else {
                process.OutputDataReceived+=delegate(object sender,DataReceivedEventArgs e){
                    if(outputLine!=null&&e.Data!=null)outputLine(e.Data);
                    if(progress!=null&&e.Data!=null&&e.Data.StartsWith("CapCut · "))progress.Report(e.Data);
                };
                process.BeginOutputReadLine();
                output=Task.FromResult("");
            }
            Task<string> error=process.StandardError.ReadToEndAsync();
            try {
                if(input!=null) {
                    byte[] bytes=Encoding.UTF8.GetBytes(input);
                    process.StandardInput.BaseStream.Write(bytes,0,bytes.Length);
                }
                process.StandardInput.Close();
            }
            catch(IOException){token.ThrowIfCancellationRequested();if(input!=null)throw;}
            process.WaitForExit();Task.WaitAll(output,error);
            token.ThrowIfCancellationRequested();
            if(process.ExitCode!=0)throw new IOException(error.Result.Trim().Length>0?error.Result.Trim():"Không chạy được "+Path.GetFileName(application)+".");
            return output.Result;
        }
    }

    internal static string ProjectRoot {get{return Path.GetFullPath(Path.Combine(AppDomain.CurrentDomain.BaseDirectory,@"..\.."));}}
    internal static string StudioPython {
        get {
            var path=Path.Combine(ProjectRoot,@".venv\Scripts\python.exe");
            return File.Exists(path)?path:"python.exe";
        }
    }
    internal static string StageDirectory(string parent) {
        var folder=Path.Combine(parent,".rinachi-speech-"+Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(folder);return folder;
    }
}
