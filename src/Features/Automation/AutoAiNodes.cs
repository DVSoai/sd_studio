using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Threading;
using System.Web.Script.Serialization;

internal sealed class AutoAiOptions {
    public string Source {get;set;}
    public string Target {get;set;}
    static string Or(string value,string fallback){return string.IsNullOrWhiteSpace(value)?fallback:value.Trim();}
    internal static string ModelDirectory() {
        string explicitPath=Environment.GetEnvironmentVariable("RINACHI_M2M100_DIR");
        if(!string.IsNullOrWhiteSpace(explicitPath))return HasModel(explicitPath)?Path.GetFullPath(explicitPath):null;
        string models=StudioClone.ReadPreference("models-directory");
        string cache=Environment.GetEnvironmentVariable("HF_HUB_CACHE");
        if(string.IsNullOrWhiteSpace(cache)) {
            string home=Environment.GetEnvironmentVariable("HF_HOME");
            cache=Path.Combine(string.IsNullOrWhiteSpace(home)?Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile),".cache","huggingface"):home,"hub");
        }
        var paths=new List<string>();
        foreach(string root in new[]{models,StudioClone.ModelsDirectory}.Where(path=>!string.IsNullOrWhiteSpace(path)).Distinct()) {
            paths.Add(root);paths.Add(Path.Combine(root,"m2m100_418M"));paths.Add(Path.Combine(root,"m2m100"));
        }
        string snapshots=Path.Combine(cache,"models--facebook--m2m100_418M","snapshots");
        if(Directory.Exists(snapshots))paths.AddRange(Directory.EnumerateDirectories(snapshots).OrderByDescending(Directory.GetLastWriteTimeUtc));
        string found=paths.FirstOrDefault(HasModel);
        return found==null?null:Path.GetFullPath(found);
    }
    static bool HasModel(string path) {
        if(ResourcePackage.M2m100.Ready(path))return true;
        return File.Exists(Path.Combine(path,"config.json"))&&File.Exists(Path.Combine(path,"sentencepiece.bpe.model"))&&
            File.Exists(Path.Combine(path,"vocab.json"))&&new[]{"pytorch_model.bin","model.safetensors","pytorch_model.bin.index.json","model.safetensors.index.json"}
            .Any(name=>File.Exists(Path.Combine(path,name)));
    }
    internal string[] Translate(string[] rows,CancellationToken cancel) {
        if(Source==Target)return rows;
        string directory=ModelDirectory();
        if(directory==null)throw new InvalidOperationException("Không tìm thấy bộ M2M100 đã cài.");
        string python=Or(Environment.GetEnvironmentVariable("RINACHI_M2M100_PYTHON"),SpeechProcess.StudioPython);
        var json=new JavaScriptSerializer{MaxJsonLength=int.MaxValue};
        var translated=json.Deserialize<string[]>(SpeechProcess.Execute(python,
            new[]{"-B","-X","utf8",Path.Combine(SpeechProcess.ProjectRoot,"editor","local_translation.py")},cancel,null,
            json.Serialize(new{texts=rows,directory=directory,source=Source,target=Target})));
        if(translated==null||translated.Length!=rows.Length)throw new IOException("Số đoạn dịch không khớp đầu vào.");
        return translated;
    }
}
