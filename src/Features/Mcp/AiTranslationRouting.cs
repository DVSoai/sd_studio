﻿using System;
using System.IO;
using System.Linq;
using System.Threading;
using System.Web.Script.Serialization;

// Compatibility boundary for the remaining speech and comic service callers.
internal sealed class AiTranslationRoute {
    public string id, Name, context, source, directory, runtime, python;
    public bool detectSpeaker, revise;
}

internal static class AiTranslationRouting {
    internal const string SharedId="shared-ai", SharedName="Theo thứ tự nguồn Cấu hình AI";
    internal const string GoogleId="google", GoogleName="Google Dịch";
    internal static bool GoogleConfigured {get{return !string.IsNullOrWhiteSpace(Environment.GetEnvironmentVariable("GOOGLE_TRANSLATE_API_KEY"));}}

    internal static AiTranslationRoute[] ConfiguredRoutes() {
        return StudioClone.ActiveOnlineAiOrder().Select(Route).Where(route=>route!=null).ToArray();
    }

    internal static string[] PreferredOrder(bool local,string preferred) {
        string[] order=local?StudioClone.ActiveLocalAiOrder():StudioClone.ActiveOnlineAiOrder();
        bool known=local?preferred=="m2m100"||AssistantSource.Options.Any(source=>source.Local&&source.Id==preferred):
            preferred==GoogleId||AssistantSource.Options.Any(source=>!source.Local&&source.Id==preferred);
        return known?new[]{preferred}.Concat(order).Distinct().ToArray():order;
    }

    internal static AiTranslationRoute Route(string id) {return Route(id,false);}

    internal static AiTranslationRoute Route(string id,bool detectSpeaker,string translationContext=null,bool revise=false) {
        if(id==GoogleId)return new AiTranslationRoute{id=id,Name=GoogleName};
        var source=AssistantSource.Find(id);
        if(source==null||!source.Ready)return null;
        return new AiTranslationRoute{id=id,Name=source.Name,detectSpeaker=detectSpeaker,context=translationContext,revise=revise};
    }

    internal static AiTranslationRoute Local(string source) {
        var python=Environment.GetEnvironmentVariable("RINACHI_M2M100_PYTHON");
        return new AiTranslationRoute{id="m2m100",Name="M2M100",source=source,directory=AutoAiOptions.ModelDirectory(),
            python=string.IsNullOrWhiteSpace(python)?SpeechProcess.StudioPython:python.Trim()};
    }

    sealed class Result {
        public string[] lines {get;set;}
        public string[] messages {get;set;}
    }

    internal static string[] Run(string[] rows,AiTranslationRoute[] routes,string target,string name,
        CancellationToken cancel,Action<string> log,int webSize,int apiSize,string glossary=null,string source=null) {
        cancel.ThrowIfCancellationRequested();
        var json=new JavaScriptSerializer{MaxJsonLength=int.MaxValue};
        var input=json.Serialize(new{rows,routes,target,name,webSize,apiSize,glossary,source});
        var exe=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"SD Studio.exe");
        var result=json.Deserialize<Result>(SpeechProcess.Execute(exe,new[]{"--translate-batch"},cancel,input:input));
        cancel.ThrowIfCancellationRequested();
        if(result==null||result.lines==null||result.lines.Length!=rows.Length)throw new IOException("Số đoạn dịch không khớp.");
        if(log!=null)foreach(var message in result.messages)log(message);
        return result.lines;
    }

}
