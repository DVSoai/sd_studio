using System.Linq;
using System;
using System.Reflection;
using System.Threading;
using System.IO;
class WebRecovery{
 static void Main(string[] args){
 var asm=Assembly.Load(File.ReadAllBytes(@"bin\Release\SD Studio.exe"));
 var flags=BindingFlags.NonPublic|BindingFlags.Static;
 var w=asm.GetType("AiWebSession");
 var browser=w.GetMethod("FindBrowser",flags).Invoke(null,null);
 string root=Path.Combine(Path.GetTempPath(),"sd-web-check-"+Guid.NewGuid());
 if(args.Length>1){
 foreach(var provider in new[]{"gemini-web","chatgpt-web"}){
 var guestPath=Path.Combine(root,provider);
 foreach(var test in new[]{new[]{"done","expired","full","complete"},new[]{"repeat"},new[]{"challenge"},new[]{"offline"},new[]{"quota"}}){
 try{
 var answers=(string[])w.GetMethod("Rotate",flags).Invoke(null,new object[]{browser,new string[0],guestPath,new Uri(args[0]+provider),provider,test,1,1,CancellationToken.None});
 if(test.Length==1||!answers.SequenceEqual(test))throw new Exception("Incorrect response: "+provider);
 }catch(TargetInvocationException e){
 var err=e.GetBaseException();
 if(test.Length!=1||!(err is IOException))throw;
 if(provider=="chatgpt-web"&&test[0]=="challenge"&&!err.Message.Contains("Mở phiên khách"))throw;
 Console.WriteLine(provider+" "+test[0]+" "+err.GetType().Name);
 }
 }
 }
 try {
 w.GetMethod("Rotate",flags).Invoke(null,new object[]{browser,new string[0],Path.Combine(root,"draft"),new Uri(args[0]+"draft"),"chatgpt-web",new[]{"mine"},1,1,CancellationToken.None});
 throw new Exception("Existing draft was submitted");
 }catch(TargetInvocationException e){if(!e.GetBaseException().Message.Contains("bản nháp"))throw;}
 return;
 }
 }
}
