using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Speech.Synthesis;
using System.Threading;
using System.Web.Script.Serialization;

internal sealed class VoiceTuning {
    internal int Speed=100, Gain=100, Pitch, Bass, Treble, Echo, Compression;
    internal bool Normalize;
    internal VoiceTuning Copy(){return (VoiceTuning)MemberwiseClone();}
    static string Number(double value){return value.ToString("0.######",CultureInfo.InvariantCulture);}
    internal string Effects() {
        var filters=new List<string>();
        if(Bass!=0)filters.Add("equalizer=f=120:t=q:w=1:g="+Bass);
        if(Treble!=0)filters.Add("equalizer=f=5000:t=q:w=1:g="+Treble);
        if(Echo>0)filters.Add("aecho=0.8:0.88:65:"+Number(Echo*.004));
        if(Compression>0)filters.Add("acompressor=threshold=-20dB:ratio="+Number(1+Compression*.05)+":attack=15:release=220");
        if(Normalize)filters.Add("loudnorm=I=-16:TP=-1.5:LRA=11");
        else if(Bass>0||Treble>0||Echo>0)filters.Add("alimiter=limit=0.96");
        return string.Join(",",filters);
    }

}

internal static class VoiceWorkbench {
    const string Layout="aresample=44100,aformat=sample_fmts=fltp:channel_layouts=stereo";
    const int Channels=2, SampleRate=44100;
    static long Frames(long milliseconds) {
        return (long)Math.Round(milliseconds*(double)SampleRate/1000);
    }
    internal static void Export(VoiceJob job,CancellationToken token) {
        if(!string.IsNullOrWhiteSpace(job.ReferenceAudio)&&!File.Exists(job.ReferenceAudio))
            throw new FileNotFoundException("Chọn một tệp giọng mẫu có trên máy.");
        if(job.Cues!=null && (job.Cues.Length==0 || job.Cues.Max(cue=>cue.End)>7200000))
            throw new ArgumentException("SRT cần có ít nhất 1 đoạn và kết thúc trong 2 giờ. Có thể chia tệp SRT dài thành nhiều phần.");
        string folder=SpeechProcess.StageDirectory(Path.GetDirectoryName(job.Path));
        try {
            string result=Path.Combine(folder,"result"+Path.GetExtension(job.Path));
            var inputs=new List<string>{"-nostdin","-v","error","-n"};
            if(job.Cues==null) {
                string take=Synthesize(job,job.Text,folder,0,token);
                inputs.AddRange(new[]{"-i",take});
            } else {
                string timeline=Path.Combine(folder,"timeline.f32");
                using(var mix=new FileStream(timeline,FileMode.CreateNew,FileAccess.ReadWrite,FileShare.None)) {
                    mix.SetLength(Frames(job.Cues.Max(cue=>cue.End))*Channels*sizeof(float));
                    for(int i=0;i<job.Cues.Length;i++) {
                        var cue=job.Cues[i];
                        if(job.Progress!=null)job.Progress.Report("Đang tạo giọng từ SRT · câu "+(i+1)+"/"+job.Cues.Length);
                        string take=CreateCue(job,cue,folder,i,token);
                        MixCue(mix,take,cue,Layout,folder,token);
                        File.Delete(take);
                    }
                }
                inputs.AddRange(new[]{"-f","f32le","-ar","44100","-ac","2","-i",timeline,
                    "-af","alimiter=limit=0.98:level=0:latency=1"});
            }
            bool mp3=Path.GetExtension(job.Path).Equals(".mp3",StringComparison.OrdinalIgnoreCase);
            if(job.Cues==null)inputs.AddRange(new[]{"-ar","24000","-ac","1"});
            inputs.AddRange(new[]{"-c:a",mp3?"libmp3lame":"pcm_s16le"});
            if(mp3&&job.Cues!=null)inputs.AddRange(new[]{"-b:a","192k"});
            inputs.Add(result);
            SpeechProcess.Execute("ffmpeg.exe",inputs,token);
            if(job.Cues!=null||job.Engine=="capcut")
                SpeechProcess.Execute("ffmpeg.exe",new[]{"-nostdin","-v","error","-xerror","-i",result,"-map","0:a:0","-f","null","-"},token);
            token.ThrowIfCancellationRequested();
            if(job.ReplaceConfirmed&&File.Exists(job.Path))File.Replace(result,job.Path,null);
            else File.Move(result,job.Path);
        } finally {try{Directory.Delete(folder,true);}catch(IOException){}catch(UnauthorizedAccessException){}}
    }

    static string CreateCue(VoiceJob job,SpeechCue cue,string folder,int index,CancellationToken token) {
        for(int attempt=0;;attempt++) {
            try { return Synthesize(job,cue.Text,folder,index,token); }
            catch(IOException e) {
                // An empty online response is transient. Keep the mixed timeline
                // and retry this cue only, without changing voice or provider.
                if(job.Engine!="edge" || attempt>=2 ||
                    !e.Message.Contains("Edge TTS không trả về âm thanh"))throw;
                int delay=10<<attempt;
                if(job.Progress!=null)job.Progress.Report("Edge TTS chưa trả âm thanh · thử lại câu "+(index+1)+" sau "+delay+" giây.");
                if(token.WaitHandle.WaitOne(delay*1000))token.ThrowIfCancellationRequested();
            }
        }
    }

    // Mix one cue at a time so long subtitle files do not require one open
    // FFmpeg input per line. Use the actual length after tuning (including echo).
    internal static void MixCue(FileStream mix,string take,SpeechCue cue,string filter,string folder,CancellationToken token) {
        long offset=Frames(cue.Start);
        long capacity=Math.Min(Frames(cue.End-cue.Start),mix.Length/(Channels*sizeof(float))-offset);
        if(capacity<=0)throw new IOException("Khoảng thời gian SRT không hợp lệ.");
        string length=SpeechProcess.Execute("ffprobe.exe",new[]{"-v","error","-show_entries","format=duration",
            "-of","default=noprint_wrappers=1:nokey=1",take},token);
        double actual;
        if(!double.TryParse(length.Trim(),NumberStyles.Float,CultureInfo.InvariantCulture,out actual) ||
           !(actual>0) || double.IsInfinity(actual))throw new IOException("Không đo được thời lượng câu SRT.");
        double slot=(cue.End-cue.Start)/1000.0;
        double speed=Math.Max(1,actual/slot);
        var effects=new List<string>{filter};
        while(speed>2){effects.Add("atempo=2");speed/=2;}
        // Even a 1x pass changes the attack slightly. Use the same path for all slots.
        effects.Add("atempo="+speed.ToString("F9",CultureInfo.InvariantCulture));
        effects.Add("apad=whole_len="+capacity);
        effects.Add("atrim=end_sample="+capacity);
        effects.Add("asetpts=PTS-STARTPTS");
        string pcm=Path.Combine(folder,"cue.s16");
        SpeechProcess.Execute("ffmpeg.exe",new[]{"-nostdin","-v","error","-xerror","-y","-ss","0","-t",
            Math.Max(slot,actual).ToString("F9",CultureInfo.InvariantCulture),"-i",take,"-map","0:a:0","-vn",
            "-ar","44100","-ac","2","-af",string.Join(",",effects),"-f","s16le",pcm},token);
        using(var voice=File.OpenRead(pcm)) {
            if(voice.Length!=capacity*Channels*sizeof(short))throw new IOException("Khoảng thời gian SRT quá ngắn để tạo giọng.");
            mix.Position=offset*Channels*sizeof(float);
            long left=capacity*Channels*sizeof(float);
            var buffer=new byte[65536];
            var added=new short[buffer.Length/sizeof(float)];
            var current=new float[added.Length];
            while(left>0) {
                token.ThrowIfCancellationRequested();
                int size=(int)Math.Min(left,buffer.Length);
                ReadBlock(voice,buffer,size/2);
                Buffer.BlockCopy(buffer,0,added,0,size/2);
                ReadBlock(mix,buffer,size);
                Buffer.BlockCopy(buffer,0,current,0,size);
                for(int j=0;j<size/sizeof(float);j++)current[j]+=added[j]/32768f;
                Buffer.BlockCopy(current,0,buffer,0,size);
                mix.Position-=size;
                mix.Write(buffer,0,size);
                left-=size;
            }
        }
    }

    static void ReadBlock(Stream input,byte[] buffer,int size) {
        int offset=0;
        while(offset<size){
            int n=input.Read(buffer,offset,size-offset);
            if(n==0)throw new EndOfStreamException();
            offset+=n;
        }
    }

    static string Synthesize(VoiceJob job,string text,string folder,int index,CancellationToken token) {
        token.ThrowIfCancellationRequested();
        if(job.Engine=="capcut-web") {
            if(job.Cues!=null||!File.Exists(job.ImportedAudio))
                throw new InvalidOperationException("CapCut Web cần một tệp âm thanh cho nội dung văn bản thường.");
            return job.ImportedAudio;
        }
        if(string.IsNullOrWhiteSpace(text))throw new ArgumentException("Đoạn cần đọc đang trống.");
        bool mp3=job.Engine=="edge"||job.Engine=="google";
        string raw=Path.Combine(folder,"take"+index+(mp3?".mp3":".wav"));
        if(job.Engine=="windows") {
            using(var synth=new SpeechSynthesizer()) {
                synth.SelectVoice(job.Voice);synth.SetOutputToWaveFile(raw);
                using(var ended=new ManualResetEventSlim()) {
                    Exception synthesisError=null;
                    synth.SpeakCompleted+=delegate(object sender,SpeakCompletedEventArgs e){synthesisError=e.Error;ended.Set();};
                    synth.SpeakAsync(text);
                    using(token.Register(synth.SpeakAsyncCancelAll))ended.Wait();
                    token.ThrowIfCancellationRequested();
                    if(synthesisError!=null)throw new IOException("Giọng Windows không tạo được âm thanh.",synthesisError);
                }
                synth.SetOutputToNull();
            }
        } else if(job.Engine=="piper") {
            string path=Path.Combine(StudioClone.ModelsDirectory,"piper-vi","vi_VN-vais1000-medium.onnx");
            if(!File.Exists(path)||!File.Exists(path+".json"))throw new FileNotFoundException("Thiếu giọng Piper VAIS1000 trong Tài nguyên.");
            SpeechProcess.Execute("piper.exe",new[]{"--model",path,"--output_file",raw},token,input:text+Environment.NewLine);
        } else {
            string data=new JavaScriptSerializer().Serialize(new{engine=job.Engine,voice=job.Voice,text=text,target=raw,
                rate=job.Tuning==null?100:job.Tuning.Speed,volume=job.Tuning==null?100:job.Tuning.Gain,
                service=job.Service,reference=job.ReferenceAudio,randomVoice=job.RandomVoice});
            string runtime=Path.Combine(SpeechProcess.ProjectRoot,"AI","voice-runtime","Scripts","python.exe");
            SpeechProcess.Execute(job.Engine=="vieneu"&&File.Exists(runtime)?runtime:SpeechProcess.StudioPython,new[]{"-X","utf8",Path.Combine(SpeechProcess.ProjectRoot,"editor","studio_tts.py")},token,input:data,progress:job.Engine=="capcut"?job.Progress:null);
        }
        if(!File.Exists(raw) || new FileInfo(raw).Length<45)throw new IOException("Nguồn giọng không tạo ra âm thanh.");
        return Tune(raw,job.Engine,job.Tuning??new VoiceTuning(),folder,token);
    }

    // Separate native-rate processing from the final stereo timeline. Each
    // stage can change duration, so fit the resulting WAV to its slot last.
    internal static string Tune(string source,string engine,VoiceTuning t,string folder,CancellationToken token) {
        bool edge=engine=="edge", mono=engine=="google"||engine=="capcut";
        string ext=edge?".mp3":".wav";
        var culture=CultureInfo.InvariantCulture;
        Action<string,string,bool> apply=(stage,filters,encodeMp3)=>{
            string output=Path.Combine(folder,stage+(encodeMp3?ext:".wav"));
            var cmd=new List<string>{"-nostdin","-v","error","-y","-i",source,"-map","0:a:0","-vn"};
            if(filters.Length>0)cmd.AddRange(new[]{"-af",filters});
            if(mono)cmd.AddRange(new[]{"-ar","24000","-ac","1"});
            cmd.AddRange(new[]{"-c:a",encodeMp3?"libmp3lame":"pcm_s16le"});
            if(encodeMp3&&stage=="effects")cmd.AddRange(new[]{"-q:a","2"});
            cmd.Add(output);
            SpeechProcess.Execute("ffmpeg.exe",cmd,token);
            source=output;
        };
        // Edge applies speed and gain during synthesis.
        if(!edge){
            var pre=new List<string>();
            if(t.Speed!=100)pre.Add("atempo="+(t.Speed/100.0).ToString(culture));
            if(t.Gain!=100)pre.Add("volume="+(t.Gain/100.0).ToString(culture));
            if(pre.Count>0||engine=="google")apply("adjusted",string.Join(",",pre),false);
        }
        if(t.Pitch!=0){
            string rate=edge?"44100":SpeechProcess.Execute("ffprobe.exe",new[]{"-v","error","-select_streams","a:0",
                "-show_entries","stream=sample_rate","-of","csv=p=0",source},token).Trim();
            double factor=Math.Pow(2,t.Pitch/12.0);
            apply("pitch","asetrate="+rate+"*"+factor.ToString("F8",culture)+",aresample="+rate+
                ",atempo="+(1/factor).ToString("F8",culture),edge);
        }
        string effects=t.Effects();
        if(effects.Length>0)apply("effects",effects,edge);
        if(edge)apply("decoded","",false);
        return source;
    }
}
