using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Web.Script.Serialization;

internal sealed class AssistantSource {
    internal readonly string Id, Name, KeyVariable, Endpoint, Protocol;
    AssistantSource(string id,string name,string key,string endpoint,string protocol) {
        Id=id;Name=name;KeyVariable=key;Endpoint=endpoint;Protocol=protocol;
    }
    internal static readonly AssistantSource[] Options={
        new AssistantSource("gemini-web","Gemini Web","","https://gemini.google.com/app","web"),
        new AssistantSource("chatgpt-web","ChatGPT Web","","https://chatgpt.com/","web"),
        new AssistantSource("gemini","Gemini API","GEMINI_API_KEY","https://generativelanguage.googleapis.com/v1beta/models/","gemini"),
        new AssistantSource("deepseek","DeepSeek API","DEEPSEEK_API_KEY","https://api.deepseek.com/v1","openai"),
        new AssistantSource("openai","OpenAI","OPENAI_API_KEY","https://api.openai.com/v1","openai"),
        new AssistantSource("claude","Anthropic · Claude","ANTHROPIC_API_KEY","https://api.anthropic.com/v1/messages","claude"),
        new AssistantSource("groq","Groq","GROQ_API_KEY","https://api.groq.com/openai/v1","openai"),
        new AssistantSource("mistral","Mistral AI","MISTRAL_API_KEY","https://api.mistral.ai/v1","openai"),
        new AssistantSource("openrouter","OpenRouter","OPENROUTER_API_KEY","https://openrouter.ai/api/v1","openai"),
        new AssistantSource("compatible","API tương thích OpenAI","RINACHI_AI_API_KEY","","openai"),
        new AssistantSource("lmstudio","LM Studio","LM_STUDIO_API_KEY","http://127.0.0.1:1234/v1","openai"),
        new AssistantSource("ollama","Ollama","OLLAMA_API_KEY","http://127.0.0.1:11434/v1","openai")
    };
    internal static AssistantSource Find(string id) {return Options.FirstOrDefault(source=>source.Id==id);}
    internal static AssistantSource Gemini {get{return Options.Single(source=>source.Id=="gemini");}}
    internal bool Web {get{return Protocol=="web";}}
    internal bool Local {get{return Id=="lmstudio" || Id=="ollama";}}
    internal bool EditableEndpoint {get{return Local || Id=="compatible";}}
    internal bool RequiresKey {get{return !Web && !Local && Id!="compatible";}}
    internal string ModelKey {get{return Id=="gemini"?"review-model":"assistant-model-"+Id;}}
    internal string EndpointKey {get{return "assistant-"+Id+"-url";}}
    internal string SecretKey {get{return "assistant-key-"+Id;}}
    internal string Model {get{return StudioClone.ReadPreference(ModelKey);}}
    internal string BaseUrl {get{
        string address=EditableEndpoint?StudioClone.ReadPreference(EndpointKey):"";
        return address.Length==0?Endpoint:address;
    }}
    internal string Key {get{
        string saved=DecodeKey(StudioClone.ReadPreference(SecretKey));
        return saved.Length>0?saved:KeyVariable.Length==0?"":Environment.GetEnvironmentVariable(KeyVariable)??"";
    }}
    internal bool Ready {get{return Web || (Model.Length>0 && BaseUrl.Length>0 &&
        (!RequiresKey || !string.IsNullOrWhiteSpace(Key)));}}
    internal static bool Enabled {get{return StudioClone.ReadPreference("assistant-enabled")=="1";}}
    internal static string DecodeKey(string encoded) {
        if(encoded.Length==0)return "";
        try{return Encoding.UTF8.GetString(ProtectedData.Unprotect(Convert.FromBase64String(encoded),null,DataProtectionScope.CurrentUser));}
        catch(CryptographicException){return "";}catch(FormatException){return "";}
    }

    internal static Uri ValidateUrl(string address) {
        Uri uri;
        if(!Uri.TryCreate(address,UriKind.Absolute,out uri) || (!uri.IsLoopback && uri.Scheme!="https") ||
            (uri.Scheme!="http" && uri.Scheme!="https") || uri.UserInfo.Length>0 || uri.Query.Length>0 || uri.Fragment.Length>0)
            throw new ArgumentException("Nhập URL HTTPS hoặc HTTP trên máy này, không kèm tài khoản, truy vấn hoặc đoạn neo.");
        return uri;
    }
    internal string Reply(string prompt,CancellationToken cancellation) {
        if(!Ready)throw new InvalidOperationException("Thiết lập model và khóa API của "+Name+" trong Cấu hình AI.");
        var exe=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"SD Studio.exe");
        var request=new JavaScriptSerializer().Serialize(new{provider=Id,prompt});
        return SpeechProcess.Execute(exe,new[]{"--ai-inference"},cancellation,input:request);
    }
}
