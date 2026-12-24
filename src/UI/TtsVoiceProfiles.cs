using System;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Web.Script.Serialization;
using System.Windows.Forms;

partial class StudioClone {
    internal sealed class TtsVoiceProfile {
        public string Id {get;set;}
        public string Name {get;set;}
        public string Model {get;set;}
        public string Language {get;set;}
        public string Audio {get;set;}
    }

    static List<TtsVoiceProfile> ReadTtsVoiceProfiles() {
        try {
            return (new JavaScriptSerializer().Deserialize<List<TtsVoiceProfile>>(ReadPreference("tts-voice-profiles"))??
                new List<TtsVoiceProfile>()).Where(item=>item!=null&&item.Id!=null&&!string.IsNullOrWhiteSpace(item.Name)
                && (item.Model=="vieneu"||item.Model=="chatterbox")&&item.Audio!=null).ToList();
        } catch(ArgumentException){return new List<TtsVoiceProfile>();}
        catch(InvalidOperationException){return new List<TtsVoiceProfile>();}
    }

    static IEnumerable<TtsVoiceProfile> SharedVoiceProfiles(string model,string language) {
        string root=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"SD Studio","TTS","create voice");
        if(!Directory.Exists(root))yield break;
        foreach(string dir in Directory.GetDirectories(root)) {
            string audio=Path.Combine(dir,"reference.wav");
            if(!File.Exists(audio))continue;
            string name;
            try {
                var meta=new JavaScriptSerializer().Deserialize<Dictionary<string,object>>(File.ReadAllText(Path.Combine(dir,"profile.json")));
                if(meta==null||!meta.ContainsKey("name"))continue;
                name=Convert.ToString(meta["name"]);
            } catch(IOException){continue;} catch(UnauthorizedAccessException){continue;}
              catch(ArgumentException){continue;} catch(InvalidOperationException){continue;}
            yield return new TtsVoiceProfile{Id=audio,Audio=audio,Name=name,Model=model,Language=language};
        }
    }

    static string[] TtsCloneLanguages(string model) {
        return model=="vieneu"?new[]{"vi","en"}:TtsChatterboxIds;
    }

}
