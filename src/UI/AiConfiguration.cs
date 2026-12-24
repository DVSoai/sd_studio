using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;

partial class StudioClone {
    const string OnlineOrderKey="ai-online-order";
    const string LocalOrderKey="ai-local-order";
    static readonly string[] DefaultOnlineAi={"gemini-web","chatgpt-web","google"};
    static readonly string[] DefaultLocalAi={"m2m100"};
    internal static string[] ActiveOnlineAiOrder() {
        if(ReadPreference(OnlineOrderKey)=="off")return new string[0];
        return NormalizeAiSources(ReadPreference(OnlineOrderKey),
            AssistantSource.Options.Where(source=>!source.Local).Select(source=>source.Id).Concat(new[]{AiTranslationRouting.GoogleId}),
            DefaultOnlineAi);
    }

    internal static string[] ActiveLocalAiOrder() {
        return NormalizeAiSources(ReadPreference(LocalOrderKey),new[]{"m2m100","lmstudio","ollama"},DefaultLocalAi);
    }

    internal static string[] NormalizeAiSources(string csv,IEnumerable<string> known,string[] defaults) {
        var order=csv.Split(',').Where(known.Contains).Distinct().ToArray();
        return order.Length>0?order:defaults;
    }

}
