using System;
using System.IO;
using System.Linq;
using System.Text;
using System.Threading;

internal sealed class SpeechRecognition {
    internal string Source, Target, Model, Language, LanguageTo, LanguageToName;
    internal AiTranslationRoute[] TranslationRoutes;
    internal Action<string> TranslationStatus;
    internal Action<string> Partial;
    internal int Segments;
    internal string Detected;
    internal double Probability=-1;
    internal int Width=54;
    internal static int LineWidth {
        get {
            int value;
            return int.TryParse(StudioClone.ReadPreference("stt-line-width"),out value)?Math.Max(20,Math.Min(80,value)):54;
        }
    }
    internal string Run(CancellationToken token) {
        string scratch=SpeechProcess.StageDirectory(Path.GetDirectoryName(Target));
        try {
            string intermediate=Path.Combine(scratch,"result.srt");
            Detected=Language;
            Probability=-1;
            SpeechDetectionPage.Subtitle(Source,intermediate,Language,Model,token,false,line=>{
                if(line.StartsWith("language ")&&Detected.Length==0){
                    var fields=line.Split(' ');
                    double prob;
                    if(fields.Length==3&&double.TryParse(fields[2],System.Globalization.NumberStyles.Float,
                        System.Globalization.CultureInfo.InvariantCulture,out prob)){
                        Detected=fields[1];Probability=prob;
                    }
                }else if(line.StartsWith("[")&&Partial!=null)Partial(line);
            },stt:true);
            var rows=SpeechCue.Parse(File.ReadAllText(intermediate));
            Segments=rows.Length;
            if(Segments==0)throw new IOException("Không phát hiện lời thoại trong tệp.");
            var originals=rows.Select(x=>SpeechCue.Format(new[]{x},false)).ToArray();
            bool translated=TranslationRoutes!=null&&Language!=LanguageTo;
            if(translated)
                AiTranslationRouting.Translate(rows,TranslationRoutes,LanguageTo,LanguageToName,token,TranslationStatus);
            string plain=translated?string.Join("\r\n",rows.Select((x,i)=>originals[i]+"\r\n    → "+x.Text)):SpeechCue.Format(rows,false);
            bool subtitle=Path.GetExtension(Target).Equals(".srt",StringComparison.OrdinalIgnoreCase);
            if(subtitle)
                foreach(var cue in rows)cue.Text=SubtitleProcessing.Wrap(cue.Text,Width);
            string result=Path.Combine(scratch,"publish"+Path.GetExtension(Target));
            File.WriteAllText(result,subtitle?SpeechCue.Format(rows,true):plain,new UTF8Encoding(true));
            token.ThrowIfCancellationRequested();File.Move(result,Target);
            return plain;
        } finally {try{Directory.Delete(scratch,true);}catch(IOException){}catch(UnauthorizedAccessException){}}
    }
}
