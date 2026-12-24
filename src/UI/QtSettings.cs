using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using System.Web.Script.Serialization;

partial class StudioClone {
    static readonly string[] QtPreferences = (@"ai-gemini-web-profiles ai-chatgpt-web-profiles ai-online-order ai-local-order models-directory
        voiceover-translation voiceover-context-first voiceover-online-source voiceover-local-source
        voiceover-google-fallback voiceover-local-language voiceover-local-voice voiceover-online-language
        voiceover-online-records-edge voiceover-online-records-capcut voiceover-capcut-catalog-url
        voiceover-online-voice-capcut voiceover-online-voice-edge voiceover-online-voice-google
        voiceover-target-language voiceover-context voiceover-glossary voiceover-translate-lyrics
        voiceover-api-batch-size voiceover-cast voiceover-cast-presets
        voiceover-speed voiceover-gap-ms voiceover-web-browsers voiceover-web-tabs voiceover-web-batch-size
        voiceover-engine voiceover-local-engine voiceover-reference-enabled voiceover-reference voiceover-online-engine
        comic-ai-mode comic-online-source comic-local-source comic-reading-order comic-detection-size comic-inpainting-size comic-font-size comic-context-notes
        review-online-engine review-online-language review-online-records-edge review-online-records-capcut review-capcut-catalog-url
        review-online-voice-capcut review-online-voice-edge review-online-voice-google review-local-language review-local-voice
        review-capcut-url review-capcut-private review-voice-id review-context-profiles review-style review-tone review-genre
        review-ai-mode review-ai-source review-context review-rate review-gap-ms review-pause-ms review-density review-voice-engine review-local-engine
        review-reference review-reference-enabled tts-use-reference tts-clone-model tts-clone-language tts-clone-profile
        tts-engine tts-local-model tts-online-provider tts-speed tts-capcut-private tts-capcut-url voiceover-capcut-private voiceover-capcut-url
        voice-name tts-voice-capcut tts-voice-capcut-web tts-voice-edge tts-voice-google
        tts-catalog-edge tts-catalog-capcut tts-capcut-catalog-url tts-chatter-language
        tts-voice-vieneu tts-voice-chatterbox tts-voice-piper tts-voice-kokoro
        stt-language stt-model stt-line-width subtitle-ai-mode
        download-quality catalog-cache-mb video-download manga-download video-export-folder
        assistant-enabled assistant-auto assistant-source").Split((char[])null,StringSplitOptions.RemoveEmptyEntries);

    internal static bool ValidProbe(string reply) {
        if(string.IsNullOrWhiteSpace(reply))return false;
        int a=reply.IndexOf('{'),b=reply.LastIndexOf('}');
        if(a<0||b<=a)return false;
        try {
            var data=new JavaScriptSerializer().DeserializeObject(reply.Substring(a,b-a+1)) as Dictionary<string,object>;
            object value,id,text;
            if(data==null||!data.TryGetValue("translations",out value))return false;
            var items=value as object[];
            if(items==null||items.Length!=1)return false;
            var row=items[0] as Dictionary<string,object>;
            return row!=null&&row.TryGetValue("id",out id)&&id is int&&(int)id==0 &&
                row.TryGetValue("text",out text)&&!string.IsNullOrWhiteSpace(text as string);
        } catch(ArgumentException){return false;}catch(InvalidOperationException){return false;}
    }
    async void ProbeAi(string data) {
        string serial="";
        try{
            var d=new JavaScriptSerializer().Deserialize<Dictionary<string,string>>(Encoding.UTF8.GetString(Convert.FromBase64String(data)));
            serial=d["serial"];
            var s=AssistantSource.Find(d["id"]);
            if(s==null||s.Web)throw new ArgumentException("Nguồn API không hợp lệ.");
            string address=s.EditableEndpoint?d["url"]:s.Endpoint;
            AssistantSource.ValidateUrl(address);
            string key=d["key"];
            if(key.Length==0 && (address.TrimEnd('/')==s.BaseUrl.TrimEnd('/') || address==s.BaseUrl.TrimEnd('/')+"/chat/completions"))key=s.Key;
            if(s.RequiresKey&&key.Length==0)throw new ArgumentException("Cần nhập khóa API cho nguồn này.");
            if(key.Length==0 && s.EditableEndpoint && address!=s.BaseUrl && s.Key.Length>0)
                throw new ArgumentException("Địa chỉ đã thay đổi. Nhập khóa mới để tránh gửi khóa cũ tới máy chủ khác.");
            bool list=d["mode"]=="models";
            if(!list&&!s.AcceptsChatModel(d["model"]))throw new ArgumentException("Chọn model hỗ trợ hội thoại.");
            var models=await System.Threading.Tasks.Task.Run(()=>{
                var token=System.Threading.CancellationToken.None;
                if(list)return AssistantSource.ListModels(s.Protocol,address,key,token).Where(s.AcceptsChatModel).ToArray();
                string reply=AssistantSource.Request(s.Protocol,address,d["model"],key,
                    "{\"cues\":[{\"id\":0,\"text\":\"Hello\"}]}",token,
                    "Translate cues into Vietnamese. Return only JSON {\"translations\":[{\"id\":0,\"text\":\"translated text\"}]}. Preserve each id.");
                if(!ValidProbe(reply))throw new ArgumentException("Model chưa trả được kết quả dịch hợp lệ. Chọn model khác hoặc thử lại.");
                return new string[0];
            });
            if(!IsDisposed)workspace.Publish(new{probe=serial,models});
        } catch(Exception e){
            if(!IsDisposed)workspace.Publish(new{probe=serial,failed=e is ArgumentException?e.Message:"Kết nối thất bại. Kiểm tra máy chủ, khóa API và model."});
        }
    }

    readonly Dictionary<string,int> sessionChecks=new Dictionary<string,int>();
    async void InspectWeb(AssistantSource source,int slot,bool login){
        string provider=source.Id,key=provider+slot;
        int serial;
        sessionChecks.TryGetValue(key,out serial);
        sessionChecks[key]=++serial;
        string sessionState="unknown";
        try{
            sessionState=await System.Threading.Tasks.Task.Run(()=>AiWebSession.Inspect(source,slot,login));
        } catch(Exception){sessionState="unknown";}
        if(!IsDisposed&&sessionChecks[key]==serial)workspace.Publish(new{provider,slot,sessionState});
    }

    void QtPreferencesCommand(string command) {
        try {
            if(command=="settings-web chatgpt-web guest open") {
                AiWebSession.OpenGuest();
                return;
            }
            if(command.StartsWith("settings-web ")) {
                var args=command.Split(' ');
                var web=AssistantSource.Find(args[1]);
                if(web!=null && web.Web)InspectWeb(web,int.Parse(args[2]),args.Length==3||args[3]=="login");
                return;
            }
            var keys=new HashSet<string>(QtPreferences);
            foreach(var s in AssistantSource.Options.Where(x=>!x.Web)){
                keys.Add(s.ModelKey);keys.Add(s.SecretKey);
                if(s.EditableEndpoint)keys.Add(s.EndpointKey);
            }
            if(command.StartsWith("settings-save ")) {
                var changes=new JavaScriptSerializer().Deserialize<Dictionary<string,string>>(
                    Encoding.UTF8.GetString(Convert.FromBase64String(command.Substring(14))));
                if(changes.Keys.Any(k=>!keys.Contains(k)))throw new ArgumentException("Thiết lập không hợp lệ.");
                int cacheLimit;
                if(changes.ContainsKey(DownloadPreferences.CacheKey) &&
                    (!int.TryParse(changes[DownloadPreferences.CacheKey],out cacheLimit)||cacheLimit<1||cacheLimit>DownloadPreferences.CacheMaximum))
                    throw new ArgumentException("Bộ nhớ đệm phải từ 1 đến 4096 MB.");
                if(changes.ContainsKey(DownloadPreferences.QualityKey) &&
                    !DownloadPreferences.QualityIds.Contains(changes[DownloadPreferences.QualityKey]))
                    throw new ArgumentException("Chất lượng video không hợp lệ.");
                if(changes.ContainsKey("stt-model") && !HasWhisperFiles(SpeechDetectionPage.ModelDirectory(changes["stt-model"])))
                    throw new ArgumentException("Model Whisper chưa được cài đầy đủ. Mở Tài nguyên để cài.");
                foreach(var item in changes.Where(x=>x.Key.StartsWith("ai-") && x.Key.EndsWith("-profiles") && x.Value.Length>0)){
                    var cfg=new JavaScriptSerializer().Deserialize<AiWebSession.WebConfig>(item.Value);
                    if(cfg==null||cfg.accounts==null||cfg.lanes==null||cfg.accounts.Any(n=>n<1||n>99)||cfg.lanes.Any(n=>n<1||n>4))
                        throw new ArgumentException("Kiểm tra lại hồ sơ Web.");
                }
                var old=keys.ToDictionary(k=>k,k=>ReadPreference(k));
                var values=keys.ToDictionary(k=>k,k=>new SettingsValue{Read=()=>changes.ContainsKey(k)?changes[k]:old[k]});
                foreach(var pair in changes)
                    ValidateSettings(pair.Key,pair.Value,new HashSet<string>{"models-directory"},values);
                string selected;
                if(changes.TryGetValue("assistant-source",out selected) && selected.Length>0){
                    var source=AssistantSource.Find(selected);
                    if(source==null||source.Web||!source.AcceptsChatModel(values[source.ModelKey].Read())||
                       (source.RequiresKey && source.Key.Length==0 && String.IsNullOrWhiteSpace(values[source.SecretKey].Read())))
                        throw new ArgumentException("Chọn nguồn API hỗ trợ hội thoại trong Cấu hình AI.");
                }
                var written=new List<string>();
                try {
                    foreach(var p in changes){
                        LibraryPage.SaveFolder(Preference(p.Key),p.Key.StartsWith("assistant-key-")?AssistantSource.EncodeKey(p.Value):p.Value);
                        written.Add(p.Key);
                    }
                } catch {
                    foreach(var k in written)LibraryPage.SaveFolder(Preference(k),old[k]);
                    throw;
                }
                if(changes.Keys.Any(k=>k.StartsWith("tts-")||k=="voice-name"))ReloadVoiceDefaults();
                if(changes.Keys.Any(k=>k.StartsWith("stt-")))ReloadRecognitionDefaults();
                if(changes.ContainsKey(DownloadPreferences.CacheKey))CatalogDiskCache.Prune();
                RefreshAssistant();
                workspace.Publish(new{settingsSaved=true,settingsManga=DownloadPreferences.MangaFolder,settingsAssistant=AssistantSource.Enabled});
                return;
            }
            var preferences=keys.Where(k=>!k.StartsWith("assistant-key-")).ToDictionary(k=>k,k=>ReadPreference(k));
            preferences[DownloadPreferences.QualityKey]=DownloadPreferences.Quality;
            preferences[DownloadPreferences.CacheKey]=DownloadPreferences.CacheMegabytes.ToString();
            preferences[DownloadPreferences.VideoKey]=DownloadPreferences.VideoFolder;
            preferences[DownloadPreferences.MangaKey]=DownloadPreferences.MangaFolder;
            preferences["ai-online-order"]=ActiveOnlineAiOrder().Length==0?"off":string.Join(",",ActiveOnlineAiOrder());
            preferences["ai-local-order"]=string.Join(",",ActiveLocalAiOrder());
            if(preferences["tts-speed"].Length==0)preferences["tts-speed"]=TtsSpeed().ToString();
            if(preferences["tts-capcut-private"].Length==0 && TtsCapCutUrl().Length>0){
                preferences["tts-capcut-private"]="1";
                preferences["tts-capcut-url"]=TtsCapCutUrl();
            }
            var ttsChoices=TtsModelIds.Where(k=>k!="windows").ToDictionary(k=>k,
                k=>TtsLocalChoices(k,new string[0]).Select(v=>new[]{v.Key,v.Value}).ToArray());
            workspace.Publish(new{settings=preferences,whisperRoot=ModelsDirectory,ttsChoices,ttsProfiles=ReadTtsVoiceProfiles(),providers=AssistantSource.Options.Select(s=>new{
                id=s.Id,name=s.Name,local=s.Local,web=s.Web,editable=s.EditableEndpoint,endpoint=s.Local?s.Endpoint.TrimEnd('/')+"/chat/completions":s.Endpoint,
                model=s.ModelKey,secret=s.SecretKey,hasKey=!s.Web && s.Key.Length>0,required=s.RequiresKey,ready=s.ChatReady
            }).ToArray(),videoFolder=DownloadPreferences.VideoDefault,mangaFolder=DownloadPreferences.MangaDefault});
        } catch(Exception e){workspace.Publish(new{settingsError=e.Message});}
    }
}
