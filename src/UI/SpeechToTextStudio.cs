using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using System.Web.Script.Serialization;

partial class StudioClone {
    readonly SpeechQueue sttQueue=new SpeechQueue();
    bool recognitionLoaded;
    void RecognitionEvent(object data){
        if(!IsDisposed)workspace.Publish(new{recognition=data});
    }

    static Dictionary<string,bool> RecognitionModels(){
        return SpeechDetectionPage.ModelVariants.ToDictionary(x=>x,x=>HasWhisperFiles(SpeechDetectionPage.ModelDirectory(x)));
    }
    static string[][] Providers(bool local){
        var result=new List<string[]>();
        if(local)result.Add(new[]{"m2m100","M2M100"});
        else result.Add(new[]{AiTranslationRouting.GoogleId,AiTranslationRouting.GoogleName});
        result.AddRange(AssistantSource.Options.Where(x=>x.Local==local).Select(x=>new[]{x.Id,x.Name}));
        result.Add(new[]{AiTranslationRouting.SharedId,AiTranslationRouting.SharedName});
        return result.ToArray();
    }
    void ReloadRecognitionDefaults(){
        if(!recognitionLoaded)return;
        string folder=ReadPreference("stt-output");
        if(!Directory.Exists(folder))folder=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
            "SD Studio","SpeechToText","Output");
        RecognitionEvent(new{models=RecognitionModels(),model=SpeechDetectionPage.PreferredModel,
            languages=SpeechDetectionPage.LanguageCodes.Zip(SpeechDetectionPage.LanguageNames,(k,v)=>new[]{k,v}).ToArray(),
            language=ReadPreference("stt-language"),mode=SubtitleProcessing.Mode,online=Providers(false),local=Providers(true),folder});
        PublishQueue(sttQueue);
    }

    sealed class RecognitionRequest {
        public string action,id,source,output,extension,model,language,target,mode,provider;
    }

    string ReserveTranscript(string output,string suffix){
        if(string.IsNullOrWhiteSpace(output)||!Path.IsPathRooted(output)||string.IsNullOrWhiteSpace(Path.GetFileNameWithoutExtension(output)))
            throw new ArgumentException("Chọn nơi lưu và tên tệp.");
        var path=Path.ChangeExtension(Path.GetFullPath(output),suffix);
        string folder=Path.GetDirectoryName(path);
        Directory.CreateDirectory(folder);
        var used=new HashSet<string>(sttQueue.Entries.Select(x=>x.Output),StringComparer.OrdinalIgnoreCase);
        for(int i=1;i<=10000;i++){
            string name=i==1?path:Path.Combine(folder,Path.GetFileNameWithoutExtension(path)+" ("+i+")."+suffix);
            if(!used.Contains(name)&&!File.Exists(name)&&!Directory.Exists(name))return name;
        }
        throw new IOException("Hãy chọn tên tệp khác.");
    }

    async void RecognitionCommand(string payload){
        try{
            var request=new JavaScriptSerializer().Deserialize<RecognitionRequest>(Encoding.UTF8.GetString(Convert.FromBase64String(payload)));
            switch(request.action){
                case "init":recognitionLoaded=true;ReloadRecognitionDefaults();return;
                case "models":RecognitionEvent(new{models=RecognitionModels()});return;
                case "stop":sttQueue.Stop();return;
                case "clear":sttQueue.Remove(null);return;
                case "remove":if(request.id!=null)sttQueue.Remove(request.id);return;
                case "one":
                    var pending=sttQueue.Entries.FirstOrDefault(x=>x.Id==request.id&&x.State!="Hoàn tất");
                    if(pending!=null)await sttQueue.Execute(pending);
                    return;
                case "run":await sttQueue.Execute();return;
            }
            if(sttQueue.Busy)throw new InvalidOperationException("Đang nhận dạng.");
            if(!File.Exists(request.source))throw new IOException("Không tìm thấy tệp nguồn.");
            if(request.action=="vad"){
                string path=ReserveTranscript(request.output,"tsv");
                var vad=new SpeechQueue.Item{Name=Path.GetFileName(path),Output=path,Work=token=>{
                    SpeechDetectionPage.Run(request.source,path,false,token);
                    return path;
                }};
                RecognitionEvent(new{message="Đang tìm khoảng có giọng nói…"});
                await sttQueue.Execute(vad);
                if(vad.State=="Hoàn tất")RecognitionEvent(new{text=File.ReadAllText(path),message="Đã lưu "+path});
                else RecognitionEvent(new{error=vad.Details});
                return;
            }
            bool queued=request.action=="add";
            if(!queued&&request.action!="direct")return;
            if(queued&&sttQueue.Full)throw new InvalidOperationException("Hàng đợi đã đủ 5 mục.");
            if(!SpeechDetectionPage.LanguageCodes.Contains(request.language)||!SpeechDetectionPage.LanguageCodes.Contains(request.target))
                throw new ArgumentException("Chọn lại ngôn ngữ.");
            if(!HasWhisperFiles(SpeechDetectionPage.ModelDirectory(request.model))){
                RecognitionEvent(new{missing=true,error="Chưa cài Whisper "+request.model+"."});
                return;
            }
            var translate=request.target.Length>0&&request.language!=request.target;
            string provider="Giữ nguyên";
            AiTranslationRoute[] routes=null;
            if(translate){
                var option=Providers(request.mode=="local").FirstOrDefault(x=>x[0]==request.provider);
                if(option==null)throw new ArgumentException("Chọn lại nguồn dịch.");
                provider=option[1];
                routes=SubtitleProcessing.Routes(request.mode,request.language,request.target,request.provider);
                if(routes.Length==0){
                    RecognitionEvent(new{missing=request.language.Length>0&&SubtitleProcessing.CanOfferM2m(request.mode,request.provider),
                        error=SubtitleProcessing.MissingSource(request.mode,request.language)});
                    return;
                }
            }
            var job=new SpeechRecognition{Source=request.source,Model=request.model,Language=request.language,
                LanguageTo=request.target,LanguageToName=SpeechDetectionPage.LanguageNames[Array.IndexOf(SpeechDetectionPage.LanguageCodes,request.target)],
                Width=SpeechRecognition.LineWidth,TranslationRoutes=routes,Target=ReserveTranscript(request.output,request.extension=="txt"?"txt":"srt")};
            var item=new SpeechQueue.Item{Name=Path.GetFileName(job.Source),Output=job.Target,
                Description=(job.Model+" · "+(job.Language.Length==0?"auto":job.Language)+(translate?" → "+job.LanguageTo:"")+" · "+provider+"\n"+job.Target)};
            var context=SynchronizationContext.Current;
            Action<Action> post=work=>context.Post(_=>{if(!IsDisposed&&item.State=="Đang xử lý")work();},null);
            job.TranslationStatus=msg=>post(()=>{sttQueue.Progress(item,msg);RecognitionEvent(new{message=msg});});
            job.Partial=line=>post(()=>RecognitionEvent(new{partial=line}));
            item.Work=token=>{
                post(()=>RecognitionEvent(new{prepare=true,message="Đang nhận dạng "+item.Name+"…"}));
                string text;
                try { text=job.Run(token); }
                catch(Exception ex){
                    if(queued)context.Post(_=>RecognitionEvent(new{message=ex is OperationCanceledException?"Đã dừng nhận dạng.":ex.Message}),null);
                    throw;
                }
                var summary="Đã lưu "+job.Segments+" đoạn · "+job.Detected+
                    (job.Probability<0?"":" · độ tin cậy "+job.Probability.ToString("0%"))+" · "+job.Target;
                context.Post(_=>RecognitionEvent(new{saved=true,queuedResult=queued,text,message=summary}),null);
                return job.Target;
            };
            if(queued){
                sttQueue.Add(item);
                RecognitionEvent(new{queued=true,message="Đã thêm "+item.Name+" vào hàng đợi."});
            }else{
                RecognitionEvent(new{started=true,message="Đang nhận dạng…"});
                await sttQueue.Execute(item);
                if(item.State=="Hoàn tất")RecognitionEvent(new{finished=true});
                else RecognitionEvent(new{finished=true,message=item.Details??item.State});
            }
        }catch(Exception error){RecognitionEvent(new{error=error.Message,finished=true});}
    }
}
