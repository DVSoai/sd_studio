using System;
using System.IO;
using System.Text;
using System.Diagnostics;
using System.Threading.Tasks;
using System.Text.RegularExpressions;
internal static class PublicRender {
 internal static string Read(string url){return Render(url,false);}
 internal static string Render(string url,bool settle){
 if(!Regex.IsMatch(url,@"\Ahttps://hongguoduanju\.com/(?:detail\?series_id=|player/)\d{8,24}(?:/(?:v1_[A-Za-z0-9_-]{1,100}|\d{1,24}))?/?\z"))throw new ArgumentException();
 string exe=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles),@"Google\Chrome\Application\chrome.exe");
 if(!File.Exists(exe))exe=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFilesX86),@"Microsoft\Edge\Application\msedge.exe");
 if(!File.Exists(exe))throw new IOException("Cần Chrome hoặc Edge để hiển thị trang phim.");
 string dir=Path.Combine(Path.GetTempPath(),"HongguoPublic-"+Guid.NewGuid().ToString("N"));
 Directory.CreateDirectory(dir);
 try{
 using(var p=Process.Start(new ProcessStartInfo(exe,"--headless --no-first-run --disable-sync --disable-background-networking --user-data-dir=\""+dir+"\" "+(settle?"--virtual-time-budget=8500 ":"")+"--dump-dom --timeout=20000 \""+url+"\""){
 UseShellExecute=false,CreateNoWindow=true,RedirectStandardOutput=true,StandardOutputEncoding=Encoding.UTF8,RedirectStandardError=true})){
 p.BeginErrorReadLine();
 var read=Task.Run(()=>{var b=new char[8192];int n;var s=new StringBuilder();while((n=p.StandardOutput.Read(b,0,b.Length))>0){if(s.Length<8388608)s.Append(b,0,n);}return s.ToString();});
 if(!p.WaitForExit(30000)){p.Kill();throw new IOException("Hongguo quá thời gian tải trang.");}
 if(!read.Wait(3000))throw new IOException("Không đọc được trang Hongguo.");
 return read.Result;
 }
 }finally{for(int i=0;i<6;i++){try{Directory.Delete(dir,true);break;}catch(IOException){}catch(UnauthorizedAccessException){}System.Threading.Thread.Sleep(250);}}
 }
}
