using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Web.Script.Serialization;

// Legacy media workers only need read access to the Qt model manifest.
internal sealed class ResourcePackage {
    public string id {get;set;}
    public string pkgFolder {get;set;}
    public string pkgName {get;set;}
    public string[] required {get;set;}
    internal string Folder {get{return pkgFolder;}}
    internal string Name {get{return pkgName;}}
    static readonly Dictionary<string,ResourcePackage> catalog = new JavaScriptSerializer()
        .Deserialize<ResourcePackage[]>(File.ReadAllText(Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"qt_video","resource_catalog.json")))
        .ToDictionary(p=>p.id);
    internal static readonly ResourcePackage M2m100=catalog["0-1"],VieNeu=catalog["0-2"],
        MangaRuntime=catalog["1-0"],MangaDetector=catalog["1-1"],MangaOcr=catalog["1-2"],MangaLama=catalog["1-3"],
        Chatterbox=catalog["3-0"],Piper=catalog["3-1"],Kokoro=catalog["3-2"],RapidOcr=catalog["4-0"];

    internal bool Ready(string directory) {
        return required.All(file=>{
            try{using(var stream=File.OpenRead(Path.Combine(directory,file)))return stream.ReadByte()!=-1;}
            catch(IOException){return false;}catch(UnauthorizedAccessException){return false;}
        });
    }

    internal static ResourcePackage VoiceModel(string engine) {
        switch(engine) {
            case "vieneu":return VieNeu;
            case "chatterbox":return Chatterbox;
            case "piper":return Piper;
            case "kokoro":return Kokoro;
            default:return null;
        }
    }
}
