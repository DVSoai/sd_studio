using System;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Media;
using System.Speech.Synthesis;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;

partial class StudioClone {
    readonly SpeechQueue ttsQueue=new SpeechQueue();
    static readonly string[] VoiceEngines={"edge","capcut","google","windows"};
    static readonly string[] VoiceEngineLabels={"Edge TTS","CapCut TTS","Google TTS","Giọng cục bộ"};
    Action readVoiceDefaults;
    void ReloadVoiceDefaults(){if(readVoiceDefaults!=null)readVoiceDefaults();}

    Control VoicePage() {
        var layout=SpeechLayout(60);layout.RowStyles[0].Height=55;
        SpeechHeading(layout,"Tạo giọng đọc","Soạn nội dung, chọn giọng và xuất âm thanh.",4,Color.FromArgb(117,75,39),ttsQueue,()=>ttsQueue.Open(this,"TTS"),-6);
        layout.RowCount=3;layout.RowStyles.Add(new RowStyle(SizeType.Absolute,62));
        var content=Card();content.Padding=new Padding(13,9,13,12);content.RowCount=5;
        for(int i=0;i<3;i++)content.RowStyles.Add(new RowStyle(SizeType.AutoSize));
        content.RowStyles.Add(new RowStyle(SizeType.Percent,100));content.RowStyles.Add(new RowStyle(SizeType.Absolute,25));
        var contentTitle=SettingsText("Nội dung",12,true);contentTitle.Margin=new Padding(0,3,0,0);
        var contentDetail=SettingsText("Mỗi mục trong hàng đợi giữ một bản nội dung riêng.",9,false,true);contentDetail.Margin=new Padding(0,3,0,0);
        content.Controls.Add(contentTitle,0,0);
        content.Controls.Add(contentDetail,0,1);
        var import=SettingsButton("Nhập SRT",111);import.LineIcon="list";
        var plain=SettingsButton("Văn bản thường",148);
        content.Controls.Add(SpeechActions(content.BackColor,import,plain),0,2);
        var editor=new SpeechEditor{AccessibleName="Nội dung tạo giọng đọc",MaxLength=120000};
        editor.BackColor=Canvas;
        var input=new SettingsEditSurface(editor){Dock=DockStyle.Fill,MinimumSize=new Size(0,44)};
        var placeholder=SettingsText("Nhập văn bản cần chuyển thành giọng nói…",9,false,true);
        placeholder.Location=new Point(13,10);placeholder.BackColor=Canvas;
        placeholder.Click+=delegate{editor.Focus();};
        input.Controls.Add(placeholder);placeholder.BringToFront();
        content.Controls.Add(input,0,3);
        var count=SettingsText("0 ký tự",8,false,true);count.Anchor=AnchorStyles.Right;
        content.Controls.Add(count,0,4);layout.Controls.Add(content,0,1);
        bool srt=false;
        editor.TextChanged+=delegate{count.Text=editor.TextLength+" ký tự"+(srt?" · SRT":"");placeholder.Visible=editor.TextLength==0;};
        editor.Enter+=delegate{placeholder.Visible=false;};
        editor.Leave+=delegate{count.Text=editor.TextLength+" ký tự"+(srt?" · SRT":"");placeholder.Visible=editor.TextLength==0;};

        var panel=Card();panel.Padding=new Padding(10,5,11,12);var scroll=new Panel{AutoScroll=true,Dock=DockStyle.Fill};
        StudioShapes.ThemeNativeDark(scroll);
        var settings=SettingsStack();settings.BackColor=panel.BackColor;scroll.Controls.Add(settings);panel.Controls.Add(scroll);
        scroll.ClientSizeChanged+=delegate {
            int width=Math.Max(1,scroll.ClientSize.Width-SystemInformation.VerticalScrollBarWidth);
            settings.MaximumSize=new Size(width,0);
        };
        var settingsTitle=SettingsText("Thiết lập giọng",12,true);settingsTitle.Margin=new Padding(0,3,0,0);SettingsAdd(settings,settingsTitle);
        SettingsAdd(settings,SettingsText("Áp dụng cho các tác vụ mới được thêm.",9,false,true));
        var engineTitle=SettingsText("Engine",9,true);engineTitle.Margin=new Padding(0,3,0,0);SettingsAdd(settings,engineTitle);
        var engines=new TableLayoutPanel{ColumnCount=4,RowCount=1,Height=38,Margin=Padding.Empty,BackColor=panel.BackColor};
        for(int i=0;i<4;i++)engines.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,25));
        var tabs=VoiceEngineLabels.Select(label=>SettingsButton(label,100)).ToArray();
        for(int i=0;i<tabs.Length;i++){
            tabs[i].Size=new Size(72,36);tabs[i].MinimumSize=Size.Empty;tabs[i].Padding=Padding.Empty;
            tabs[i].Dock=DockStyle.Fill;tabs[i].Margin=new Padding(1);engines.Controls.Add(tabs[i],i,0);
        }
        SettingsAdd(settings,engines);
        var hint=SettingsText("",9,false,true);
        var edgeNotice=TtsLinkedNotice(
            "Edge TTS cần internet; văn bản được gửi tới Microsoft để tạo giọng. Đọc điều khoản dịch vụ Edge TTS.",
            new[]{"Đọc điều khoản dịch vụ Edge TTS."},
            new[]{"https://edge-tts.com/vi/terms/"});
        var vieneuNotice=TtsLinkedNotice(
            "Giọng dựng sẵn tiếng Việt / Anh · ONNX CPU · chạy cục bộ. VieNeu-TTS v3 Turbo do Phạm Nguyễn Ngọc Bảo phát triển, giấy phép Apache-2.0. Model & ghi công · Mã nguồn.",
            new[]{"Model & ghi công","Mã nguồn"},
            new[]{"https://huggingface.co/pnnbao-ump/VieNeu-TTS-v3-Turbo","https://github.com/pnnbao97/VieNeu-TTS"});
        settings.SizeChanged+=delegate{
            int width=Math.Max(140,settings.Width-3);
            hint.MaximumSize=edgeNotice.MaximumSize=vieneuNotice.MaximumSize=new Size(width,0);
        };
        SettingsAdd(settings,hint);
        SettingsAdd(settings,edgeNotice);
        SettingsAdd(settings,vieneuNotice);
        var voiceTitle=SettingsText("Giọng đọc",9,true);voiceTitle.Margin=new Padding(0,3,0,0);SettingsAdd(settings,voiceTitle);
        var voices=SettingsCombo("Giọng đọc");
        var refreshVoices=SettingsButton("Tải giọng",91);
        var voiceRow=new TableLayoutPanel{ColumnCount=2,RowCount=1,Height=40,Margin=Padding.Empty};
        voiceRow.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,100));voiceRow.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute,96));
        voices.Dock=DockStyle.Fill;voiceRow.Controls.Add(voices,0,0);voiceRow.Controls.Add(refreshVoices,1,0);
        SettingsAdd(settings,voiceRow);
        var capCutImport=SettingsButton("Nhập audio CapCut…",175);capCutImport.LineIcon="folder";
        var capCutClear=SettingsButton("Bỏ tệp",76);
        var capCutActions=SpeechActions(panel.BackColor,capCutImport,capCutClear);
        SettingsAdd(settings,capCutActions);
        var capCutFile=SettingsText("",9,false,true);
        capCutFile.AutoEllipsis=true;capCutFile.AutoSize=false;capCutFile.Height=23;
        SettingsAdd(settings,capCutFile);
        var localLabel=SettingsText("Model cục bộ · ngôn ngữ",9,true);
        var local=SettingsCombo("Model cục bộ",TtsModelLabels.Take(4).ToArray());
        SettingsAdd(settings,localLabel);SettingsAdd(settings,local);
        var chatterLanguage=SettingsCombo("Ngôn ngữ Chatterbox",TtsChatterboxLabels);
        var chatterRow=SettingsStack();SettingsRow(chatterRow,"Ngôn ngữ Chatterbox",chatterLanguage,154);SettingsAdd(settings,chatterRow);
        SettingsAdd(settings,SettingsText("Tài nguyên giọng",9,true));
        var resources=SettingsButton("Quản lý model",143);resources.LineIcon="folder";
        resources.Click+=delegate{ShowResourceDownloads(this);};SettingsAdd(settings,resources);
        var tuning=new VoiceTuning();var tuningButton=SettingsButton("Tinh chỉnh âm thanh",183);tuningButton.LineIcon="wave";
        tuningButton.Click+=delegate{tuning=EditVoiceTuning(tuning)??tuning;};
        SettingsAdd(settings,tuningButton);
        layout.Controls.Add(panel,1,1);

        var footer=Card();footer.Padding=new Padding(11,6,8,6);footer.ColumnCount=2;
        footer.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,100));footer.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute,265));
        var status=SettingsText("",9,false,true);status.AutoSize=false;status.AutoEllipsis=true;status.Dock=DockStyle.Fill;
        status.TextAlign=ContentAlignment.MiddleLeft;footer.Controls.Add(status,0,0);
        var listen=SettingsButton("Nghe thử câu mẫu",150);listen.LineIcon="wave";
        var create=SettingsButton("Tạo tệp",100,true);create.LineIcon="wave";
        var exportActions=SpeechActions(footer.BackColor,listen,create);exportActions.WrapContents=false;
        footer.Controls.Add(exportActions,1,0);layout.Controls.Add(footer,0,2);layout.SetColumnSpan(footer,2);

        int engine=3;bool fetching=false,previewing=false,edgeDenied=false;
        TtsVoiceProfile activeProfile=null;
        bool cloneEnabled=false;
        string cloneModel="",cloneLanguage="",cloneAudio="";
        var catalogs=new Dictionary<string,KeyValuePair<string,string>[]>();
        var selectedVoices=new Dictionary<string,string>();
        string catalogService=null;
        string importedCapCutAudio=null;
        CancellationTokenSource previewCancel=null;
        layout.Disposed+=delegate{if(previewCancel!=null)previewCancel.Cancel();};
        KeyValuePair<string,string>[] choices=new KeyValuePair<string,string>[0];
        string[] windows;
        using(var synth=new SpeechSynthesizer())windows=synth.GetInstalledVoices().Where(item=>item.Enabled).Select(item=>item.VoiceInfo.Name).ToArray();
        Func<string> provider=()=>engine==3?(cloneEnabled?cloneModel:TtsModelIds[Math.Max(0,local.SelectedIndex)]):
            engine==1&&TtsCapCutUrl().Length==0?"capcut-web":VoiceEngines[engine];
        Func<bool> supported=()=>engine!=3 || TtsModelPresent(provider());
        Action enable=delegate {
            string source=provider();
            bool ready=(supported()||ResourcePackage.VoiceModel(source)!=null) && voices.SelectedIndex>=0 &&
                !(engine==0&&edgeDenied) &&
                (source!="capcut"||catalogService==TtsCapCutUrl());
            bool imported=source=="capcut-web"&&File.Exists(importedCapCutAudio);
            listen.Text=previewing?"Dừng nghe thử":imported?"Nghe audio đã nhập":"Nghe thử câu mẫu";
            create.Text="Tạo tệp";
            capCutActions.Visible=false;
            footer.ColumnStyles[1].Width=265;
            capCutClear.Visible=capCutFile.Visible=imported;
            capCutFile.Text=imported?Path.GetFileName(importedCapCutAudio):"";
            foreach(var tab in tabs)tab.Enabled=!fetching&&!previewing;
            voices.Enabled=!fetching&&!previewing;
            refreshVoices.Enabled=!fetching&&!previewing;
            listen.Enabled=previewing||(ready&&!fetching&&!ttsQueue.Busy);
            create.Enabled=ready&&!fetching&&!previewing&&!ttsQueue.Busy;
        };
        Action repaint=delegate {
            for(int i=0;i<tabs.Length;i++)SettingsSelect(tabs[i],i==engine);
            local.Visible=engine==3&&!cloneEnabled;
            localLabel.Visible=resources.Visible=engine==3;
            localLabel.Text=cloneEnabled?"Hồ sơ giọng clone · "+(activeProfile==null?"Tệp mẫu":activeProfile.Name):"Model cục bộ · ngôn ngữ";
            string source=provider();
            string savedVoice=selectedVoices.ContainsKey(source)?selectedVoices[source]:
                ReadPreference(source=="windows"?"voice-name":"tts-voice-"+source);
            if(source=="vieneu"&&string.IsNullOrWhiteSpace(savedVoice))savedVoice="__vieneu_preset__:Adam bựa";
            if(source=="capcut"&&catalogService!=TtsCapCutUrl())catalogs.Remove(source);
            chatterRow.Visible=source=="chatterbox"&&!cloneEnabled;
            refreshVoices.Visible=engine==0||engine==1||(source=="vieneu"&&!cloneEnabled);
            voiceRow.ColumnStyles[1].Width=refreshVoices.Visible?96:0;
            refreshVoices.Text=source=="vieneu"?"Đổi giọng":"Tải giọng";
            refreshVoices.Enabled=!fetching;
            choices=engine==0&&edgeDenied?new[]{VoiceChoice("","Chưa đồng ý điều khoản Edge TTS")}:
                engine==3?(cloneEnabled?new[]{VoiceChoice("",activeProfile==null?"Giọng mẫu đã lưu":activeProfile.Name)}:
                TtsLocalChoices(source,windows)):catalogs.ContainsKey(source)?catalogs[source]:TtsChoices(source,windows);
            if(engine==3&&!cloneEnabled)savedVoice=TtsLocalVoiceIndexId(source,savedVoice);
            if(engine==0) {
                hint.Text="";
            } else if(engine==1) {
                hint.Text=source=="capcut-web"?"Danh mục 21 giọng có sẵn. Nghe thử và tạo tệp kết nối trực tiếp khi URL trống; cũng có thể nhập audio riêng.":
                    "CapCut TTS kết nối qua URL đã cấu hình. Bấm Tải giọng để xác minh giọng từ dịch vụ.";
            } else if(engine==2) {
                hint.Text="Google TTS · Văn bản được gửi tới Google Dịch để tạo giọng.";
            } else if(source=="windows") {
                hint.Text="Giọng đã cài trong Windows. Văn bản được xử lý trên máy.";
            } else hint.Text=TtsModelLabels[Array.IndexOf(TtsModelIds,source)]+(supported()?" · Dùng tài nguyên có trên máy.":" · Chưa có đủ tệp model trên máy.");
            if(engine==3&&cloneEnabled&&string.IsNullOrWhiteSpace(cloneAudio))hint.Text="Chọn hồ sơ giọng trong Thiết lập chung → Giọng đọc.";
            edgeNotice.Visible=engine==0;
            vieneuNotice.Visible=engine==3&&source=="vieneu"&&!cloneEnabled;
            hint.Visible=!edgeNotice.Visible&&!vieneuNotice.Visible;
            voices.BeginUpdate();voices.Items.Clear();voices.Items.AddRange(choices.Select(item=>item.Value).ToArray());
            if(choices.Length>0)voices.SelectedIndex=TtsVoiceIndex(source,choices,savedVoice);
            voices.EndUpdate();status.Text=engine==0&&edgeDenied?"Đồng ý điều khoản để kết nối Edge TTS.":source=="capcut-web"?CapCutReferenceStatus():
                source=="capcut"&&choices.Length>0?CapCutCatalogStatus(choices):
                supported()&&choices.Length>0?"Sẵn sàng tạo giọng.":hint.Text;
            enable();
        };
        resources.Click+=delegate{repaint();};
        for(int i=0;i<tabs.Length;i++) {
            int selected=i;
            tabs[i].Click+=delegate{
                engine=selected;
                edgeDenied=engine==0&&!ConfirmTtsEdgeUse(this);
                repaint();
                if(engine==0&&!edgeDenied&&!catalogs.ContainsKey("edge"))refreshVoices.PerformClick();
            };
        }
        local.SelectedIndexChanged+=delegate{repaint();};
        voices.SelectionChangeCommitted+=delegate {
            if(voices.SelectedIndex<0)return;
            string source=provider();
            string id=choices[voices.SelectedIndex].Key;
            selectedVoices[source]=id;
            if(source=="capcut-web")importedCapCutAudio=null;
            if(source=="capcut"||source=="capcut-web"||source=="google"||source=="edge") {
                try{LibraryPage.SaveFolder(Preference("tts-voice-"+source),id);}
                catch(IOException error){status.Text=error.Message;}
                catch(UnauthorizedAccessException error){status.Text=error.Message;}
            }
            enable();
        };
        capCutImport.Click+=delegate {
            using(var file=new OpenFileDialog{Filter="Âm thanh|*.wav;*.mp3;*.m4a;*.aac;*.ogg;*.flac",CheckFileExists=true}) {
                if(file.ShowDialog(this)!=DialogResult.OK)return;
                importedCapCutAudio=file.FileName;enable();
                status.Text="Audio CapCut đã nhập · "+Path.GetFileName(importedCapCutAudio);
            }
        };
        capCutClear.Click+=delegate{importedCapCutAudio=null;enable();status.Text="CapCut Web · Chưa nhập tệp âm thanh.";};
        ttsQueue.Changed+=enable;
        readVoiceDefaults=delegate {
            selectedVoices.Clear();
            int current=Array.IndexOf(VoiceEngines,ReadPreference("tts-engine"));
            if(ReadPreference("tts-engine")=="local")current=3;
            engine=current<0?1:current;
            edgeDenied=engine==0&&ReadPreference("tts-edge-accepted-2026-05-20")!="1";
            string model=ReadPreference("tts-local-model");
            if(model.Length==0&&ReadPreference("tts-engine")=="windows")model="windows";
            cloneEnabled=ReadPreference("tts-use-reference")=="1";
            cloneModel=ReadPreference("tts-clone-model");
            string profileId=ReadPreference("tts-clone-profile");
            string legacyAudio=ReadPreference("tts-reference");
            if(cloneModel!="chatterbox"&&cloneModel!="vieneu")
                cloneModel=profileId.Length==0&&legacyAudio.Length>0&&model=="chatterbox"?"chatterbox":"vieneu";
            cloneLanguage=ReadPreference("tts-clone-language");
            if(!TtsCloneLanguages(cloneModel).Contains(cloneLanguage))cloneLanguage=cloneModel=="chatterbox"?
                "en":"vi";
            activeProfile=ReadTtsVoiceProfiles().Concat(SharedVoiceProfiles(cloneModel,cloneLanguage)).FirstOrDefault(profile=>profile.Id==profileId&&
                profile.Model==cloneModel&&profile.Language==cloneLanguage);
            cloneAudio=activeProfile==null?(profileId.Length==0?legacyAudio:""):activeProfile.Audio;
            foreach(string online in new[]{"capcut","edge"}) {
                var stored=TtsSavedOnlineCatalog(online,TtsCapCutUrl());
                if(stored.Length>0)catalogs[online]=stored;
                else catalogs.Remove(online);
                if(online=="capcut")catalogService=stored.Length>0?TtsCapCutUrl():null;
            }
            local.SelectedIndex=Math.Max(0,Array.IndexOf(TtsModelIds,model));
            chatterLanguage.SelectedIndex=Math.Max(0,Array.IndexOf(TtsChatterboxIds,ReadPreference("tts-chatter-language")));
            tuning.Speed=TtsSpeed();
            repaint();
        };
        readVoiceDefaults();
        if(engine==0)layout.HandleCreated+=delegate{
            if(!layout.IsDisposed)layout.BeginInvoke((Action)(()=>{
                if(edgeDenied){edgeDenied=!ConfirmTtsEdgeUse(this);repaint();}
                if(!edgeDenied&&!catalogs.ContainsKey("edge"))refreshVoices.PerformClick();
            }));
        };

        import.Click+=delegate {
            using(var file=new OpenFileDialog{Filter="Phụ đề SRT|*.srt"})if(file.ShowDialog(this)==DialogResult.OK) {
                try {
                    if(new FileInfo(file.FileName).Length>450000)throw new IOException("Tệp phụ đề vượt quá dung lượng nhập.");
                    string body=File.ReadAllText(file.FileName);
                    if(body.Length>editor.MaxLength)throw new IOException("Tệp phụ đề vượt quá giới hạn ký tự.");
                    var cues=SpeechCue.Parse(body);
                    if(cues.Length==0)throw new FormatException("Tệp SRT không chứa lời đọc.");
                    srt=true;editor.Text=body;status.Text="Đã nhập "+cues.Length+" đoạn SRT.";
                } catch(Exception error){status.Text=error.Message;}
            }
        };
        plain.Click+=delegate {
            if(srt) {
                try{string text=string.Join(Environment.NewLine,SpeechCue.Parse(editor.Text).Select(item=>item.Text));srt=false;editor.Text=text;}
                catch(FormatException error){status.Text=error.Message;return;}
                status.Text="Đã chuyển nội dung sang văn bản thường.";
            }
            editor.Focus();
        };
        refreshVoices.Click+=async delegate {
            try {
                string source=provider();
                if(source=="vieneu"){voices.Focus();voices.DroppedDown=true;return;}
                if(source=="capcut-web"){
                    if(choices.Length>0)selectedVoices[source]=choices[0].Key;
                    repaint();status.Text="Đã nạp "+choices.Length+" giọng đọc.";return;
                }
                if(source=="edge"&&!ConfirmTtsEdgeUse(this)){edgeDenied=true;repaint();return;}
                if(source=="edge")edgeDenied=false;
                string service=source=="capcut"?TtsCapCutUrl():null;
                Uri url=service==null?null:CapCutServiceUri(service);
                fetching=true;enable();status.Text="Đang tải danh sách giọng…";
                var catalog=await Task.Run(()=>source=="edge"?FetchEdgeTtsVoices():FetchCapCutVoices(url,true));
                if(IsDisposed||(service!=null&&TtsCapCutUrl()!=service))return;
                if(service!=null)catalogService=service;
                catalogs[source]=catalog;
                if(provider()==source){repaint();if(source=="edge")status.Text="Đã nạp "+catalog.Length+" giọng.";}
            } catch(Exception error){if(!IsDisposed)status.Text=error.Message;}
            finally{fetching=false;if(!IsDisposed&&!layout.IsDisposed)enable();}
        };

        Func<string,VoiceJob> snapshot=path=>{
            string source=provider();
            if(source=="capcut"&&catalogService!=TtsCapCutUrl())throw new InvalidOperationException("Dịch vụ đã đổi. Hãy tải lại danh sách giọng.");
            var choice=choices[voices.SelectedIndex];
            bool useClone=engine==3&&cloneEnabled;
            if(useClone&&!File.Exists(cloneAudio))throw new IOException("Hãy chọn hồ sơ có tệp giọng mẫu còn tồn tại trong Thiết lập chung → Giọng đọc.");
            return new VoiceJob{Path=path,Voice=source=="chatterbox"?(useClone?cloneLanguage:
                TtsChatterboxIds[chatterLanguage.SelectedIndex]):
                choice.Key,
                Progress=new Progress<string>(note=>{if(!status.IsDisposed)status.Text=note;}),
                Text=editor.Text,Engine=source=="capcut-web"&&!File.Exists(importedCapCutAudio)?"capcut":source,Tuning=tuning.Copy(),Service=engine==3?TtsModelDirectory(source):TtsCapCutUrl(),
                ReferenceAudio=useClone?cloneAudio:"",RandomVoice=!useClone&&choice.Key=="__chatterbox_random__"};
        };
        Func<string,Action<string>,SpeechQueue.Item> pick=(path,progress)=> {
            try {
                bool useImported=provider()=="capcut-web"&&File.Exists(importedCapCutAudio);
                if(!useImported&&string.IsNullOrWhiteSpace(editor.Text))throw new ArgumentException("Nhập nội dung cần đọc trước khi tạo tệp.");
                var cues=srt&&!useImported?SpeechCue.Parse(editor.Text):null;
                if(cues!=null && cues.Length==0)throw new FormatException("Tệp SRT không có đoạn đọc.");
                var job=snapshot(path);job.Cues=cues;
                job.Progress=new Progress<string>(note=>{if(!status.IsDisposed)status.Text=note;if(progress!=null)progress(note);});
                if(useImported&&string.Equals(Path.GetFullPath(importedCapCutAudio),Path.GetFullPath(path),StringComparison.OrdinalIgnoreCase))
                        throw new IOException("Hãy chọn tệp đích khác tệp âm thanh đã nhập.");
                if(!supported()&&!EnsureTaskResources("Tạo tệp giọng đọc",ResourcePackage.VoiceModel(job.Engine)))
                    throw new OperationCanceledException("Đã hủy tạo giọng.");
                if(job.Engine=="capcut-web") {
                    if(cues!=null)throw new ArgumentException("Muốn đọc SRT theo mốc giờ bằng CapCut, hãy dùng URL dịch vụ riêng.");
                    job.ImportedAudio=importedCapCutAudio;
                    if(job.ImportedAudio==null)throw new ArgumentException("Chưa nhập tệp âm thanh CapCut.");
                }
                return new SpeechQueue.Item{Name=Path.GetFileName(job.Path),Work=token=>{VoiceWorkbench.Export(job,token);return job.Path;}};
            } catch(Exception error){status.Text=error.Message;throw;}
        };
        create.Click+=delegate {
            if(provider()=="edge"&&!ConfirmTtsEdgeUse(this))return;
            ShowVoiceExportDialog(voices.Text,editor.TextLength,pick,status);
        };
        listen.Click+=async delegate {
            if(previewCancel!=null){previewCancel.Cancel();return;}
            var file=Path.Combine(Path.GetTempPath(),"rinachi-preview-"+Guid.NewGuid().ToString("N")+".wav");
            try {
                if(provider()=="edge"&&!ConfirmTtsEdgeUse(this))return;
                var job=snapshot(file);
                job.Text = job.Engine == "capcut"
                    ? "Xin chào, đây là giọng nói từ ứng dụng SD Studio"
                    : "Xin chào, đây là câu nghe thử giọng đọc của SD Studio.";
                if(!supported()&&!EnsureTaskResources("Nghe thử giọng đọc",ResourcePackage.VoiceModel(job.Engine))) {
                    status.Text="Đã hủy nghe thử.";return;
                }
                if(job.Engine=="capcut-web") {
                    job.ImportedAudio=importedCapCutAudio;
                    if(job.ImportedAudio==null)return;
                }
                previewCancel=new CancellationTokenSource();previewing=true;enable();status.Text="Đang tạo câu mẫu…";
                var token=previewCancel.Token;
                await Task.Run(()=>{
                    VoiceWorkbench.Export(job,token);
                    using(var player=new SoundPlayer(file))
                    using(token.Register(player.Stop)){token.ThrowIfCancellationRequested();player.PlaySync();}
                    token.ThrowIfCancellationRequested();
                });
                if(!IsDisposed)status.Text="Đã phát câu mẫu.";
            } catch(OperationCanceledException){if(!status.IsDisposed)status.Text="Đã dừng nghe thử.";}
            catch(Exception error){if(!status.IsDisposed)status.Text=error.Message;}
            finally{if(previewCancel!=null){previewCancel.Dispose();previewCancel=null;}try{File.Delete(file);}catch(IOException){}previewing=false;if(!IsDisposed&&!layout.IsDisposed)enable();}
        };
        return layout;
    }

    static LinkLabel TtsLinkedNotice(string text,string[] labels,string[] urls) {
        var notice=new LinkLabel{Text=text,AutoSize=true,MaximumSize=new Size(620,0),
            Font=new Font("Segoe UI",9),ForeColor=Muted,LinkColor=Color.FromArgb(137,206,228),
            ActiveLinkColor=Color.FromArgb(185,227,242),VisitedLinkColor=Color.FromArgb(137,206,228),
            LinkBehavior=LinkBehavior.HoverUnderline,Margin=new Padding(0,3,0,7),UseMnemonic=false};
        for(int i=0;i<labels.Length;i++) {
            int start=text.IndexOf(labels[i],StringComparison.Ordinal);
            if(start>=0)notice.Links.Add(start,labels[i].Length,urls[i]);
        }
        notice.LinkClicked+=delegate(object sender,LinkLabelLinkClickedEventArgs args){
            try{System.Diagnostics.Process.Start(new System.Diagnostics.ProcessStartInfo((string)args.Link.LinkData){UseShellExecute=true});}
            catch(System.ComponentModel.Win32Exception error){MessageBox.Show(error.Message,"Không mở được liên kết");}
        };
        return notice;
    }

    static KeyValuePair<string,string> VoiceChoice(string id,string label){return new KeyValuePair<string,string>(id,label);}

    VoiceTuning EditVoiceTuning(VoiceTuning initial) {
        using(var dialog=StudioDialog("Tinh chỉnh âm thanh",620,412)) {
            dialog.MaximizeBox=false;dialog.MinimumSize=dialog.Size;
            var copy=initial.Copy();
            var outer=SettingsStack();outer.Padding=new Padding(18,15,18,10);
            var reset=SettingsButton("Về mặc định",114);reset.LineIcon="reset";
            var heading=new TableLayoutPanel{ColumnCount=2,RowCount=1,AutoSize=true,BackColor=outer.BackColor};
            heading.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,100));heading.ColumnStyles.Add(new ColumnStyle(SizeType.AutoSize));
            heading.Controls.Add(SettingsText("Âm thanh đầu ra",14,true),0,0);heading.Controls.Add(reset,1,0);SettingsAdd(outer,heading);
            var grid=new TableLayoutPanel{ColumnCount=2,RowCount=4,AutoSize=true,BackColor=outer.BackColor};
            grid.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,50));grid.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,50));
            var tracks=new List<StudioTuningSlider>();
            Action<string,int,int,int,Func<int,string>,Action<int>> add=(label,value,min,max,format,write)=>{
                var block=SettingsStack();block.Margin=new Padding(0,0,11,2);
                var line=new TableLayoutPanel{AutoSize=true,ColumnCount=2,RowCount=1,Margin=Padding.Empty};
                line.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,100));line.ColumnStyles.Add(new ColumnStyle(SizeType.AutoSize));
                var name=SettingsText(label);name.Margin=new Padding(2,2,0,1);line.Controls.Add(name,0,0);
                var caption=SettingsText(format(value),9,false,true);caption.Margin=name.Margin;line.Controls.Add(caption,1,0);
                var bar=new StudioTuningSlider{Minimum=min,Maximum=max,Value=value,Height=23,
                    AccessibleName=label,Margin=new Padding(0,0,0,2)};
                bar.ValueChanged+=delegate{write(bar.Value);caption.Text=format(bar.Value);};
                SettingsAdd(block,line);SettingsAdd(block,bar);grid.Controls.Add(block,tracks.Count%2,tracks.Count/2);tracks.Add(bar);
            };
            add("Tốc độ",copy.Speed,50,150,v=>v+"%",v=>copy.Speed=v);
            add("Âm lượng",copy.Gain,0,100,v=>v+"%",v=>copy.Gain=v);
            add("Cao độ giọng",copy.Pitch,-8,8,v=>v+" st",v=>copy.Pitch=v);
            add("Độ ấm · bass",copy.Bass,-12,12,v=>v+" dB",v=>copy.Bass=v);
            add("Độ sáng · treble",copy.Treble,-12,12,v=>v+" dB",v=>copy.Treble=v);
            add("Độ vang",copy.Echo,0,100,v=>v==0?"Tắt":v+"%",v=>copy.Echo=v);
            add("Nén dải âm",copy.Compression,0,100,v=>v==0?"Tắt":v+"%",v=>copy.Compression=v);
            var normalizeRow=new TableLayoutPanel{ColumnCount=2,RowCount=1,Dock=DockStyle.Fill,Margin=new Padding(0,2,2,0),Height=34};
            normalizeRow.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,100));normalizeRow.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute,48));
            var normalizeLabel=SettingsText("Chuẩn hóa âm lượng đầu ra",9);normalizeLabel.Anchor=AnchorStyles.Left;
            var normalize=new StudioTuningSwitch{Checked=copy.Normalize,AccessibleName="Chuẩn hóa âm lượng đầu ra"};
            normalize.Anchor=AnchorStyles.Right;
            normalize.CheckedChanged+=delegate{copy.Normalize=normalize.Checked;};
            normalizeRow.Controls.Add(normalizeLabel,0,0);normalizeRow.Controls.Add(normalize,1,0);grid.Controls.Add(normalizeRow,1,3);
            reset.Click+=delegate{for(int i=0;i<tracks.Count;i++)tracks[i].Value=i<2?100:0;normalize.Checked=false;};
            SettingsAdd(outer,grid);
            SettingsAdd(outer,SettingsText("Điều chỉnh có hiệu lực khi nghe thử và xuất tệp. Bộ lọc âm thanh chạy cục bộ.",9,false,true));
            var done=SettingsButton("Đóng",83,true);done.Click+=delegate{dialog.DialogResult=DialogResult.OK;};
            var footer=SpeechActions(outer.BackColor,done);footer.FlowDirection=FlowDirection.RightToLeft;
            SettingsAdd(outer,footer);dialog.Controls.Add(outer);
            dialog.AcceptButton=done;
            return dialog.ShowDialog(this)==DialogResult.OK?copy:null;
        }
    }
}
