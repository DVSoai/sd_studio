using System;
using System.Reflection;
using System.Threading;
using System.IO;
class WebLive{
 static void Main(string[] args){
 if(!File.Exists(Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"SDGeminiQt","SDGeminiQt.exe")))throw new Exception("Compile test in bin/Release for Gemini Qt.");
 var asm=Assembly.Load(File.ReadAllBytes(@"bin\Release\SD Studio.exe"));
 var flags=BindingFlags.NonPublic|BindingFlags.Static;
 var w=asm.GetType("AiWebSession");
 var browser=w.GetMethod("FindBrowser",flags).Invoke(null,null);
 string root=Path.Combine(Path.GetTempPath(),"sd-web-check-"+Guid.NewGuid());
 foreach(var id in new[]{"gemini-web","chatgpt-web"}){
 if(args.Length>0&&args[0]!=id)continue;
 try{
 var url=id=="gemini-web"?"https://gemini.google.com/app":"https://chatgpt.com/";
 var routing=asm.GetType("AiTranslationRouting");
 bool sample=args.Length>1&&args[1]=="sample";
 var prompt=sample?(string)routing.GetMethod("Prompt",flags).Invoke(null,new object[]{new[]{"Good morning.","The blue train arrives at 9.","Thank you for your help."},"vi","Tiếng Việt",false,"",false}):"Reply with exactly SD_OK";
 var res=(string[])w.GetMethod("Rotate",flags).Invoke(null,new object[]{browser,new string[0],Path.Combine(root,id),new Uri(url),id,new[]{prompt},1,1,CancellationToken.None});
 if(sample){
 Console.WriteLine("Sample: "+res[0].Substring(0,Math.Min(350,res[0].Length)));
 var lines=(string[])routing.GetMethod("ReadTranslations",flags).Invoke(null,new object[]{res[0]});
 if(lines.Length!=3||Array.Exists(lines,string.IsNullOrWhiteSpace))throw new Exception("Incomplete");
 Console.WriteLine(id+" "+string.Join(" | ",lines));
 }else Console.WriteLine(id+" exact="+(res[0].Trim()=="SD_OK")+" chars="+res[0].Length+" sample="+res[0].Substring(0,Math.Min(100,res[0].Length)));
 }catch(Exception ex){Console.WriteLine(id+" "+ex.GetBaseException().Message);}
 }
 }
}