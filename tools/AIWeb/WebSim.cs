using System;
using System.Reflection;
using System.Threading;
using System.IO;
class WebSim{
 static void Main(string[] args){
 var asm=Assembly.Load(File.ReadAllBytes(@"bin\Release\SD Studio.exe"));
 var flags=BindingFlags.NonPublic|BindingFlags.Static;
 var w=asm.GetType("AiWebSession");
 var browser=w.GetMethod("FindBrowser",flags).Invoke(null,null);
 string root=Path.Combine(Path.GetTempPath(),"sd-web-check-"+Guid.NewGuid());
 string id="chatgpt-web";
 var folders=new[]{root+"-out",root+"-a",root+"-b"};
 var guest=root+"-guest";
 var uri=new Uri(args[0]);
 foreach(var group in new[]{new[]{"one","two","three"},new[]{"four"}}){
 var res=(string[])w.GetMethod("Rotate",flags).Invoke(null,new object[]{browser,folders,guest,uri,id,group,1,1,CancellationToken.None});
 Console.WriteLine(string.Join(",",res));
 if(string.Join(",",res)!=string.Join(",",group))throw new Exception("order");
 }
 }
}