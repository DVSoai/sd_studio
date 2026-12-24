using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Media;
using System.Speech.Synthesis;
using System.Text;
using System.Threading.Tasks;

partial class StudioClone {
    readonly SpeechQueue ttsQueue=new SpeechQueue();
    static KeyValuePair<string,string> VoiceChoice(string id,string label){return new KeyValuePair<string,string>(id,label);}

    const string EdgeAccepted="tts-edge-accepted-2026-05-20";
    readonly Dictionary<string,KeyValuePair<string,string>[]> speechCatalog=new Dictionary<string,KeyValuePair<string,string>[]>();
    string speechEndpoint,profileEngine,profileLanguage;
    TtsVoiceProfile[] speechProfiles;
    bool speechLoaded;
    void SpeechEvent(object data){if(!IsDisposed)workspace.Publish(new{speech=data});}
    static string[][] SpeechPairs(IEnumerable<KeyValuePair<string,string>> list){
        return list.Select(x=>new[]{x.Key,x.Value}).ToArray();
    }
    void ReloadVoiceDefaults(){
        if(!speechLoaded)return;
        string engine=ReadPreference("tts-engine"),model=ReadPreference("tts-local-model");
        if(!TtsModelIds.Contains(model))model=engine=="windows"?"windows":"vieneu";
        var id=ReadPreference("tts-clone-profile");
        var legacy=ReadPreference("tts-reference");
        profileEngine=ReadPreference("tts-clone-model");
        if(profileEngine!="chatterbox"&&profileEngine!="vieneu")
            profileEngine=id.Length==0&&legacy.Length>0&&model=="chatterbox"?"chatterbox":"vieneu";
        profileLanguage=ReadPreference("tts-clone-language");
        if(!TtsCloneLanguages(profileEngine).Contains(profileLanguage))profileLanguage=profileEngine=="chatterbox"?"en":"vi";
        var profiles=ReadTtsVoiceProfiles().Concat(SharedVoiceProfiles(profileEngine,profileLanguage))
            .Where(p=>p.Model==profileEngine&&p.Language==profileLanguage).ToList();
        if(id.Length==0&&legacy.Length>0)profiles.Add(new TtsVoiceProfile{Id="",Name="Giọng mẫu đã lưu",Audio=legacy});
        if(ReadPreference("tts-use-reference")=="1"){
            model="profile";
            if(!profiles.Any(x=>x.Id==id))profiles.Insert(0,new TtsVoiceProfile{Id=id,Name="Chọn lại hồ sơ giọng clone"});
        }
        speechProfiles=profiles.ToArray();
        string[] windows=new string[0];
        try{
            using(var synth=new SpeechSynthesizer())windows=synth.GetInstalledVoices().Where(x=>x.Enabled).Select(x=>x.VoiceInfo.Name).ToArray();
        }catch(PlatformNotSupportedException){}
        var selected=new Dictionary<string,string>();
        speechEndpoint=TtsCapCutUrl();
        string capcut=speechEndpoint.Length==0?"capcut-web":"capcut";
        bool edgeLoaded=false;
        speechCatalog.Clear();
        foreach(string source in TtsModelIds.Concat(new[]{"edge",capcut,"google"})){
            var voices=TtsSavedOnlineCatalog(source,speechEndpoint);
            if(source=="edge")edgeLoaded=voices.Length>0;
            if(TtsModelIds.Contains(source))voices=TtsLocalChoices(source,windows);
            else if(voices.Length==0)voices=TtsChoices(source,windows);
            speechCatalog[source]=voices;
            var saved=ReadPreference(source=="windows"?"voice-name":"tts-voice-"+source);
            if(source=="vieneu"&&saved.Length==0)saved="__vieneu_preset__:Adam bựa";
            if(voices.Length>0)selected[source]=voices[TtsVoiceIndex(source,voices,TtsLocalVoiceIndexId(source,saved))].Key;
        }
        speechCatalog["profile"]=speechProfiles.Select(x=>VoiceChoice(x.Id,x.Name)).ToArray();
        selected["profile"]=id;
        string folder=ReadPreference("tts-output-folder");
        if(folder.Length==0)folder=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments),"SD Studio","Voiceovers");
        SpeechEvent(new{catalog=speechCatalog.ToDictionary(x=>x.Key,x=>SpeechPairs(x.Value)),selected,engine,model,
            models=TtsModelIds.Zip(TtsModelLabels,(a,b)=>new[]{a,b}).Concat(new[]{new[]{"profile","Giọng clone"}}).ToArray(),
            languages=TtsChatterboxIds.Zip(TtsChatterboxLabels,(a,b)=>new[]{a,b}).ToArray(),
            language=ReadPreference("tts-chatter-language"),capcut,edgeLoaded,
            accepted=ReadPreference(EdgeAccepted)=="1",speed=TtsSpeed(),folder,
            filename=ReadPreference("tts-output-filename"),format=ReadPreference("tts-output-format")});
        PublishQueue(ttsQueue);
    }

    sealed class SpeechRequest {
        public string action,source,voice,language,text,path,folder,filename,format;
        public int[] tuning;
        public string id;
        public bool normalize,srt;
    }

    async void SpeechCommand(string payload){
        try{
            var request=new System.Web.Script.Serialization.JavaScriptSerializer().Deserialize<SpeechRequest>(
                Encoding.UTF8.GetString(Convert.FromBase64String(payload)));
            string source=request.source;
            switch(request.action){
                case "init":speechLoaded=true;ReloadVoiceDefaults();return;
                case "accept":LibraryPage.SaveFolder(Preference(EdgeAccepted),"1");return;
                case "stop":ttsQueue.Stop();return;
                case "run":await ttsQueue.Execute();return;
                case "clear":ttsQueue.Remove(null);return;
                case "remove":if(request.id!=null)ttsQueue.Remove(request.id);return;
                case "one":
                    var pending=ttsQueue.Entries.FirstOrDefault(x=>x.Id==request.id&&x.State!="Hoàn tất");
                    if(pending!=null)await ttsQueue.Execute(pending);
                    return;
                case "import":case "plain":
                    bool srt=request.action=="import";
                    if(srt&&(Path.GetExtension(request.path).ToLowerInvariant()!=".srt"||new FileInfo(request.path).Length>450000))
                        throw new IOException("Chọn tệp SRT tối đa 450.000 byte.");
                    string body=srt?File.ReadAllText(request.path):request.text;
                    if(body.Length>120000)throw new IOException("Nội dung vượt quá 120.000 ký tự.");
                    var cues=SpeechCue.ParseForVoice(body);
                    if(cues.Length==0)throw new FormatException("Không tìm thấy lời đọc trong phụ đề.");
                    SpeechEvent(new{srt,text=srt?body:string.Join("\n",cues.Select(x=>x.Text)),
                        message=srt?"Đã nhập "+cues.Length+" đoạn SRT.":"Đã chuyển sang văn bản thường."});
                    return;
            }
            if(!speechCatalog.ContainsKey(source))throw new ArgumentException("Chọn lại nguồn giọng.");
            if(request.action=="select"){
                if(source!="profile"&&!TtsModelIds.Contains(source)&&speechCatalog[source].Any(x=>x.Key==request.voice))
                    LibraryPage.SaveFolder(Preference("tts-voice-"+source),request.voice);
                return;
            }
            if(source=="edge"&&ReadPreference(EdgeAccepted)!="1")throw new InvalidOperationException("Chưa đồng ý điều khoản Edge TTS.");
            if(request.action=="refresh"){
                var endpoint=speechEndpoint;
                var voices=source=="capcut-web"?CapCutReferenceVoices:await Task.Run(()=>source=="edge"?
                    FetchEdgeTtsVoices():FetchCapCutVoices(CapCutServiceUri(endpoint),true));
                if(endpoint!=TtsCapCutUrl()||voices.Length==0)throw new IOException("Danh sách giọng chưa sẵn sàng.");
                if(source!="capcut-web"){
                    LibraryPage.SaveFolder(Preference("tts-catalog-"+source),SerializeTtsCatalog(voices));
                    if(source=="capcut")LibraryPage.SaveFolder(Preference("tts-capcut-catalog-url"),endpoint.TrimEnd('/'));
                }
                speechCatalog[source]=voices;
                SpeechEvent(new{source,voices=SpeechPairs(voices),finished=false,message="Đã nạp "+voices.Length+" giọng đọc."});
                return;
            }
            if(ttsQueue.Busy)throw new InvalidOperationException("Một tác vụ giọng đọc đang chạy.");
            if(request.action=="add"&&ttsQueue.Full)throw new InvalidOperationException("Hàng đợi đã đủ 5 mục.");
            if(!speechCatalog[source].Any(x=>x.Key==request.voice))throw new ArgumentException("Chọn lại giọng đọc.");
            if(source=="capcut"&&speechEndpoint!=TtsCapCutUrl())throw new InvalidOperationException("Hãy tải lại danh sách giọng CapCut.");
            bool preview=request.action=="preview";
            if(!preview&&request.action!="export"&&request.action!="add")return;
            bool clone=source=="profile";
            string profileFile=null;
            if(clone){
                profileFile=speechProfiles.First(p=>p.Id==request.voice).Audio;
                source=profileEngine;
                if(!File.Exists(profileFile))throw new IOException("Chọn lại hồ sơ giọng trong Thiết lập chung → Giọng đọc.");
            }
            bool local=TtsModelIds.Contains(source);
            if(local&&!TtsModelPresent(source)){
                SpeechEvent(new{finished=false,missing=true,message="Chưa cài đủ tài nguyên "+source+"."});
                return;
            }
            var t=request.tuning;
            var job=new VoiceJob{
                Engine=source=="capcut-web"?"capcut":source,
                Voice=source=="chatterbox"?(clone?profileLanguage:request.language):clone?"":request.voice,
                Service=local?TtsModelDirectory(source):speechEndpoint,
                Text=preview?"Xin chào, đây là câu nghe thử giọng đọc của SD Studio.":request.text,
                ReferenceAudio=clone?profileFile:"",RandomVoice=!clone&&request.voice=="__chatterbox_random__",
                Tuning=new VoiceTuning{Speed=t[0],Gain=t[1],Pitch=t[2],Bass=t[3],Treble=t[4],Echo=t[5],Compression=t[6],Normalize=request.normalize},
                Progress=new Progress<string>(note=>SpeechEvent(new{message=note}))
            };
            if(string.IsNullOrWhiteSpace(job.Text)||job.Text.Length>120000)throw new ArgumentException("Nội dung phải có từ 1 đến 120.000 ký tự.");
            if(!preview&&request.srt)job.Cues=SpeechCue.ParseForVoice(job.Text);
            job.Path=preview?Path.Combine(Path.GetTempPath(),"sd-preview-"+Guid.NewGuid().ToString("N")+".wav"):SpeechOutput(request);
            var item=new SpeechQueue.Item{Output=job.Path,Name=Path.GetFileName(job.Path),Work=token=>{
                try{
                    VoiceWorkbench.Export(job,token);
                    if(preview)using(var player=new SoundPlayer(job.Path))
                        using(token.Register(player.Stop)){token.ThrowIfCancellationRequested();player.PlaySync();token.ThrowIfCancellationRequested();}
                    return job.Path;
                }finally{if(preview)try{File.Delete(job.Path);}catch(IOException){}}
            }};
            if(request.action=="add"){
                string voiceLabel=speechCatalog[request.source].First(x=>x.Key==request.voice).Value;
                string excerpt=job.Text.Trim().Replace('\r',' ').Replace('\n',' ');
                if(excerpt.Length>160)excerpt=excerpt.Substring(0,160)+"…";
                item.Description=voiceLabel+" · "+job.Text.Length+" ký tự · "+(local?"clone":source)+"\n"+job.Path+"\n"+excerpt;
                job.Progress=new Progress<string>(line=>ttsQueue.Progress(item,line));
                ttsQueue.Add(item);
                SpeechEvent(new{finished=true,queued=true,message="Đã thêm vào hàng đợi."});
                return;
            }
            await ttsQueue.Execute(item);
            bool ok=item.State=="Hoàn tất";
            SpeechEvent(new{finished=ok,message=ok?(preview?"Đã phát câu mẫu.":"Đã lưu tệp "+job.Path):item.Details??item.State});
        }catch(Exception error){SpeechEvent(new{finished=false,message=error.Message});}
    }

    string SpeechOutput(SpeechRequest request){
        string name=request.filename;
        if(string.IsNullOrWhiteSpace(name)||name.IndexOfAny(Path.GetInvalidFileNameChars())>=0)
            throw new ArgumentException("Tên tệp không hợp lệ.");
        if(string.IsNullOrWhiteSpace(request.folder))throw new ArgumentException("Chọn thư mục lưu.");
        string folder=Path.GetFullPath(request.folder);
        Directory.CreateDirectory(folder);
        string stem=Path.GetFileNameWithoutExtension(name);
        if(string.IsNullOrWhiteSpace(stem))throw new ArgumentException("Tên tệp không hợp lệ.");
        string extension=request.format=="MP3"?".mp3":".wav";
        for(int i=1;i<=40;i++){
            string path=Path.Combine(folder,stem+(i==1?"":" ("+i+")")+extension);
            if(File.Exists(path)||ttsQueue.Entries.Any(x=>string.Equals(x.Output,path,StringComparison.OrdinalIgnoreCase)))continue;
            LibraryPage.SaveFolder(Preference("tts-output-folder"),folder);
            LibraryPage.SaveFolder(Preference("tts-output-filename"),stem);
            LibraryPage.SaveFolder(Preference("tts-output-format"),request.format);
            return path;
        }
        throw new IOException("Chọn tên tệp khác.");
    }
}
