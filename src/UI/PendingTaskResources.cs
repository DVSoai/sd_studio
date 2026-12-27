using System;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text;

partial class StudioClone {
    bool EnsureTaskResources(string task,params ResourcePackage[] needed) {
        var root=ModelsDirectory;
        var missing=needed.Where(p=>p!=null && !p.Ready(Path.Combine(root,p.Folder))).Distinct().ToArray();
        if(missing.Length==0)return true;
        var desktop=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"SD Studio.exe");
        string args="--task-resources "+string.Join(",",missing.Select(p=>p.id))+" "+
            Convert.ToBase64String(Encoding.UTF8.GetBytes(task));
        using(var process=Process.Start(new ProcessStartInfo(desktop,args){UseShellExecute=false})){
            process.WaitForExit();
            return process.ExitCode==0 && missing.All(p=>p.Ready(Path.Combine(root,p.Folder)));
        }
    }
}
