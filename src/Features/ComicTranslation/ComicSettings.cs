using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;

internal sealed class ComicSettings {
    internal const int DefaultDetection=1536, DefaultInpainting=1024, MaxContext=4000;
    internal readonly bool Local;
    internal readonly string Provider, ReadingOrder, Context;
    internal readonly int DetectionSize, InpaintingSize, FontSize;

    internal ComicSettings() {
        Local=StudioClone.ReadPreference("comic-ai-mode")=="local";
        Provider=StudioClone.ReadPreference(Local?"comic-local-source":"comic-online-source");
        ReadingOrder=StudioClone.ReadPreference("comic-reading-order")=="ltr"?"ltr":"rtl";
        DetectionSize=Size("comic-detection-size",512,2560,DefaultDetection);
        InpaintingSize=Size("comic-inpainting-size",512,2048,DefaultInpainting);
        FontSize=Size("comic-font-size",0,100,0);
        string notes=StudioClone.ReadPreference("comic-context-notes");
        Context=notes.Length<=MaxContext?notes:notes.Substring(0,MaxContext);
    }

    static int Size(string key,int min,int max,int defaultValue) {
        int value;
        return int.TryParse(StudioClone.ReadPreference(key),NumberStyles.Integer,CultureInfo.InvariantCulture,out value)?
            Math.Max(min,Math.Min(max,value)):defaultValue;
    }

    internal string[] Order {
        get {
            var order=AiTranslationRouting.PreferredOrder(Local,Provider);
            if(!string.IsNullOrEmpty(Provider)&&Provider!=AiTranslationRouting.SharedId&&!order.Contains(Provider))
                throw new InvalidOperationException("Nguồn dịch truyện không thuộc chế độ đang chọn.");
            return Local?order.Take(1).ToArray():order;
        }
    }

    sealed class PageRequest {
        public string Mode {get;set;}
        public string Source {get;set;}
        public string Target {get;set;}
        public string[] Lines {get;set;}
    }

    internal static void TranslateFile(string input,string output) {
        var json=new System.Web.Script.Serialization.JavaScriptSerializer();
        var request=json.Deserialize<PageRequest>(System.IO.File.ReadAllText(input));
        var settings=new ComicSettings();
        if(request.Mode!=(settings.Local?"local":"online"))
            throw new InvalidOperationException("Chế độ dịch đã thay đổi. Vui lòng bắt đầu lại.");
        string source=request.Source=="zh-CN"?"zh":request.Source;
        string target=request.Target=="zh-CN"?"zh":request.Target;
        if(source=="auto" && settings.Local && settings.Order.Contains("m2m100")) {
            string text=string.Join(" ",request.Lines);
            source=Regex.IsMatch(text,@"[ぁ-ヿ]")?"ja":Regex.IsMatch(text,@"[가-힣]")?"ko":
                Regex.IsMatch(text,@"[一-鿿]")?"zh":Regex.IsMatch(text,@"[ăâđêôơưạ-ỹ]",RegexOptions.IgnoreCase)?"vi":"en";
        }
        var result=settings.Translate(request.Lines,source,target,()=>{
            if(AutoAiOptions.ModelDirectory()==null)
                throw new InvalidOperationException("Chưa cài M2M100. Mở Tài nguyên hoặc chọn nguồn cục bộ khác.");
            return AiTranslationRouting.Local(source);
        });
        System.IO.File.WriteAllText(output,json.Serialize(result));
    }
    internal bool NeedsM2m {
        get {
            var order=Order;
            return Local&&order.Contains("m2m100")&&!order.Where(id=>id!="m2m100").Any(id=>AiTranslationRouting.Route(id)!=null);
        }
    }

    internal string[] Translate(string[] source,string language,string target,Func<AiTranslationRoute> localModel,Action<string> log=null) {
        if(source.Length==0)return source;
        var routes=language==target?new AiTranslationRoute[0]:Order.Select(id=>id=="m2m100"?localModel():AiTranslationRouting.Route(id,false,Context))
            .Where(route=>route!=null).ToArray();
        return AiTranslationRouting.Run(source,routes,target,target,CancellationToken.None,log,0,12,Context??"",language);
    }
}
