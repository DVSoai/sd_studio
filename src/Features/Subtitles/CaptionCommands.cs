using System;
using System.IO;
using System.Linq;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using System.Web.Script.Serialization;

partial class StudioClone {
    CancellationTokenSource captionWork;
    sealed class CaptionRequest {
        public string action, media, language, path, output, engine, voice;
        public int speed;
    }

    void CaptionEvent(object value) {
        if(!IsDisposed)workspace.Publish(new{caption=value});
    }

    async void CaptionCommand(string data) {
        try {
            var req=new JavaScriptSerializer().Deserialize<CaptionRequest>(Encoding.UTF8.GetString(Convert.FromBase64String(data)));
            if(req.action=="stop"){if(captionWork!=null)captionWork.Cancel();return;}
            if(req.action=="init"){
                CaptionEvent(new{language=ReadPreference("stt-language"),
                    languages=SpeechDetectionPage.LanguageCodes.Zip(SpeechDetectionPage.LanguageNames,(k,v)=>new[]{k,v}).ToArray()});
                return;
            }
            var endpoint=TtsCapCutUrl();
            var cap=endpoint.Length==0?"capcut-web":"capcut";
            if(req.action=="voices"||req.action=="refresh"){
                var list=TtsSavedOnlineCatalog(cap,endpoint);
                if(req.action=="refresh"){
                    list=cap=="capcut-web"?CapCutReferenceVoices:await Task.Run(()=>FetchCapCutVoices(CapCutServiceUri(endpoint),true));
                    if(cap=="capcut" && endpoint==TtsCapCutUrl() && list.Length>0){
                        LibraryPage.SaveFolder(Preference("tts-catalog-capcut"),SerializeTtsCatalog(list));
                        LibraryPage.SaveFolder(Preference("tts-capcut-catalog-url"),endpoint.TrimEnd('/'));
                    }
                }
                if(list.Length==0)list=TtsChoices(cap,new string[0]);
                CaptionEvent(new{capcut=SpeechPairs(list),google=SpeechPairs(TtsChoices("google",new string[0])),
                    clone=ReadPreference("tts-use-reference")=="1"});
                return;
            }
            if(captionWork!=null)throw new InvalidOperationException("Đang xử lý phụ đề.");
            using(var work=new CancellationTokenSource()){
                captionWork=work;
                try{
                    if(req.action=="recognize"){
                        var model=SpeechDetectionPage.PreferredModel;
                        await Task.Run(()=>SpeechDetectionPage.Subtitle(req.media,req.output,req.language,model,work.Token,wrap:false,precise:true));
                    }else if(req.action=="voice"){
                        var job=CaptionVoice(req,endpoint,cap);
                        job.Progress=new Progress<string>(msg=>CaptionEvent(new{message=msg}));
                        await Task.Run(()=>VoiceWorkbench.Export(job,work.Token));
                    }else throw new ArgumentException("Tác vụ phụ đề không hợp lệ.");
                    work.Token.ThrowIfCancellationRequested();
                }finally{captionWork=null;}
            }
            CaptionEvent(new{done=true});
        }catch(OperationCanceledException){CaptionEvent(new{error="Đã dừng tác vụ."});}
        catch(Exception ex){CaptionEvent(new{error=ex.Message});}
    }

    VoiceJob CaptionVoice(CaptionRequest req,string endpoint,string cap) {
        string engine=req.engine, voice=req.voice, reference="";
        if(engine=="configured"){
            engine=ReadPreference("tts-engine");
            if(engine=="local"||engine=="windows"){
                engine=ReadPreference("tts-local-model");
                if(!TtsModelIds.Contains(engine))engine=ReadPreference("tts-engine")=="windows"?"windows":"vieneu";
                if(ReadPreference("tts-use-reference")=="1"){
                    engine=ReadPreference("tts-clone-model")=="chatterbox"?"chatterbox":"vieneu";
                    var language=ReadPreference("tts-clone-language");
                    if(!TtsCloneLanguages(engine).Contains(language))language=engine=="vieneu"?"vi":"en";
                    var id=ReadPreference("tts-clone-profile");
                    var profile=ReadTtsVoiceProfiles().Concat(SharedVoiceProfiles(engine,language))
                        .FirstOrDefault(p=>p.Id==id&&p.Model==engine&&p.Language==language);
                    reference=profile!=null?profile.Audio:id==""?ReadPreference("tts-reference"):"";
                    if(!File.Exists(reference))throw new IOException("Chọn lại hồ sơ giọng clone trong Thiết lập chung.");
                    voice=engine=="chatterbox"?language:"";
                }
            }else if(engine!="google"&&engine!="edge")engine=cap;
            if(reference==""){
                voice=ReadPreference(engine=="windows"?"voice-name":"tts-voice-"+engine);
                if(engine=="windows"&&voice==""){
                    using(var synth=new System.Speech.Synthesis.SpeechSynthesizer())voice=synth.Voice.Name;
                }
                if(engine=="chatterbox")voice=ReadPreference("tts-chatter-language");
                if(engine=="vieneu"&&voice=="")voice="__vieneu_preset__:Adam bựa";
                if(voice==""&&engine!="windows"){
                    var list=TtsModelIds.Contains(engine)?TtsLocalChoices(engine,new string[0]):TtsChoices(engine,new string[0]);
                    if(list.Length>0)voice=list[0].Key;
                }
            }
        }else if(engine!="google"&&engine!="capcut")throw new ArgumentException("Nguồn giọng không hợp lệ.");
        if(engine=="edge"&&ReadPreference(EdgeAccepted)!="1")throw new IOException("Hãy xác nhận điều khoản Edge ở TTS.");
        if(TtsModelIds.Contains(engine)&&!TtsModelPresent(engine))throw new IOException("Thiếu tài nguyên "+engine);
        if(req.speed<50||req.speed>200)throw new ArgumentException("Tốc độ cần từ 50 đến 200%.");
        var cues=SpeechCue.ParseForVoice(File.ReadAllText(req.path)).Where(c=>c.Text.Any(char.IsLetterOrDigit)).ToArray();
        if(cues.Length==0)throw new ArgumentException("Phụ đề chưa có lời để tạo giọng đọc.");
        return new VoiceJob{Engine=engine=="capcut-web"?"capcut":engine,Voice=voice,ReferenceAudio=reference,
            RandomVoice=voice=="__chatterbox_random__",Service=TtsModelIds.Contains(engine)?TtsModelDirectory(engine):endpoint,
            Tuning=new VoiceTuning{Speed=req.speed},Cues=cues,Path=req.output};
    }
}
