using System.Text;
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Speech.Synthesis;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows.Forms;

partial class StudioClone {
    const int ReviewSettingsPage=3;

    static Color SettingsSurface=Color.FromArgb(23,28,36);
    static Color SettingsField=Color.FromArgb(35,43,56);
    static Color SettingsBorder=Color.FromArgb(55,67,87);
    static Color SettingsSelection=Color.FromArgb(39,53,76);

    static TableLayoutPanel SettingsStack() {
        return new TableLayoutPanel{Dock=DockStyle.Top,AutoSize=true,AutoSizeMode=AutoSizeMode.GrowAndShrink,
            ColumnCount=1,Margin=Padding.Empty,Padding=Padding.Empty,BackColor=SettingsSurface};
    }

    static void SettingsAdd(TableLayoutPanel host,Control item) {
        int row=host.RowCount++;
        host.RowStyles.Add(new RowStyle(SizeType.AutoSize));
        item.Dock=DockStyle.Top;
        host.Controls.Add(item,0,row);
    }

    static Label SettingsText(string text,float size=9,bool bold=false,bool muted=false) {
        return new Label{Text=text,AutoSize=true,Font=new Font("Segoe UI",size,bold?FontStyle.Bold:FontStyle.Regular),
            ForeColor=muted?Muted:Ink,Margin=new Padding(0,3,0,7),UseMnemonic=false};
    }

    static WorkspaceButton SettingsButton(string text,int width=125,bool primary=false) {
        var button=(WorkspaceButton)Style(new WorkspaceButton{Text=text},primary);
        button.AutoSize=false;button.Size=new Size(width,38);button.FlatAppearance.BorderColor=SettingsBorder;
        button.FlatAppearance.BorderSize=0;button.CleanOutline=true;
        if(!primary)button.BackColor=SettingsField;
        return button;
    }

    static FlowLayoutPanel SettingsLine() {
        return new FlowLayoutPanel{AutoSize=true,AutoSizeMode=AutoSizeMode.GrowAndShrink,WrapContents=false,
            Margin=new Padding(0,1,0,2),Padding=Padding.Empty,BackColor=SettingsSurface};
    }

    static ComboBox SettingsCombo(string label,params string[] choices) {
            var box=new SettingsDropDown{AccessibleName=label,DropDownStyle=ComboBoxStyle.DropDownList,
            FlatStyle=FlatStyle.Flat,BackColor=SettingsField,ForeColor=Ink,DrawMode=DrawMode.OwnerDrawFixed,ItemHeight=27};
        box.Items.AddRange(choices);
        if(choices.Length>0)box.SelectedIndex=0;
        box.DrawItem+=(sender,e)=>{
            if(e.Index<0)return;
            bool selected=(e.State&DrawItemState.Selected)!=0 && (e.State&DrawItemState.ComboBoxEdit)==0;
            using(var fill=new SolidBrush(selected?SettingsSelection:SettingsField))e.Graphics.FillRectangle(fill,e.Bounds);
            var text=new Rectangle(e.Bounds.X+7,e.Bounds.Y,Math.Max(1,e.Bounds.Width-11),e.Bounds.Height);
            TextRenderer.DrawText(e.Graphics,Convert.ToString(box.Items[e.Index]),box.Font,text,
                box.Enabled?Ink:Muted,
                TextFormatFlags.Left|TextFormatFlags.VerticalCenter|TextFormatFlags.EndEllipsis|TextFormatFlags.NoPrefix);
        };
        return box;
    }

    static void SettingsRow(TableLayoutPanel host,string label,Control input,int labelWidth=118) {
        var textbox=input as TextBox;
        if(textbox!=null)input=new SettingsEditSurface(textbox);
        var row=new TableLayoutPanel{AutoSize=true,AutoSizeMode=AutoSizeMode.GrowAndShrink,ColumnCount=2,RowCount=1,
            Margin=new Padding(0,1,0,8),BackColor=host.BackColor};
        row.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute,labelWidth));
        row.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,100));
        var caption=SettingsText(label);caption.Anchor=AnchorStyles.Left;caption.Margin=new Padding(0,0,8,0);
        input.Dock=DockStyle.Fill;input.Margin=new Padding(0,0,1,0);
        row.Controls.Add(caption,0,0);row.Controls.Add(input,1,0);SettingsAdd(host,row);
    }

    static TableLayoutPanel SettingsGroup(TableLayoutPanel host,string name) {
        var group=new WorkspaceCard{AutoSize=true,AutoSizeMode=AutoSizeMode.GrowAndShrink,ColumnCount=1,
            BackColor=Color.FromArgb(27,33,43),Padding=new Padding(17,11,17,9),Margin=new Padding(0,6,0,8)};
        var heading=SettingsText(name,9,false,false);heading.ForeColor=Color.FromArgb(191,207,233);
        SettingsAdd(group,heading);SettingsAdd(host,group);return group;
    }

    static TextBox SettingsInput(string label,string value,bool multiline) {
        return new SettingsTextBox{Text=value,AccessibleName=label,BackColor=SettingsField,ForeColor=Ink,
            BorderStyle=BorderStyle.None,Multiline=multiline,Height=multiline?96:31,ScrollBars=ScrollBars.None};
    }

    const int AssistantSettingsPage=7;
    void ShowSettingsStudio(int initialPage=0) {
        workspace.Publish(new{openSettings=initialPage});
    }

    static Uri CapCutServiceUri(string address) {
        Uri uri;
        if(!Uri.TryCreate(address,UriKind.Absolute,out uri)||(uri.Scheme!="https"&&uri.Scheme!="http")||
            uri.UserInfo.Length>0||uri.Query.Length>0||uri.Fragment.Length>0)
            throw new ArgumentException("Nhập URL gốc HTTP hoặc HTTPS của dịch vụ CapCut.");
        return uri;
    }

    static void SettingsSelect(WorkspaceButton button,bool active) {
        button.BackColor=active?SettingsSelection:SettingsField;
        button.FlatAppearance.BorderColor=active?Color.FromArgb(99,131,182):SettingsBorder;
        button.Invalidate();
    }

    KeyValuePair<string,string>[] FetchCapCutVoices(Uri url,bool ttsCatalog=false) {
        var voices=FetchCapCutVoiceRecords(url,ttsCatalog);
        if(!ttsCatalog)return voices.Select(item=>VoiceChoice(item["id"],item["name"])).ToArray();
        return voices.Select(item=>VoiceChoice(item["id"],item["name"]+" · "+item["language"]))
            .OrderBy(item=>CapCutVoiceOrder(item.Value)).ThenBy(item=>item.Value,StringComparer.OrdinalIgnoreCase)
            .GroupBy(item=>item.Key,StringComparer.Ordinal).Select(group=>group.First()).ToArray();
    }

    bool ConfirmTtsEdgeUse(Form owner) {
        const string key="tts-edge-accepted-2026-05-20";
        if(ReadPreference(key)=="1")return true;
        using(var dialog=StudioDialog("Điều khoản Edge TTS",540,345)) {
            var group=SettingsStack();group.Padding=new Padding(16);dialog.Controls.Add(group);
            SettingsAdd(group,SettingsText("Trước khi dùng Edge TTS",15,true));
            var details=SettingsText("Edge TTS cần internet. Văn bản bạn nhập sẽ được gửi tới dịch vụ Microsoft Edge TTS để tạo âm thanh. Chỉ gửi nội dung bạn có quyền sử dụng; không dùng dịch vụ để vi phạm bản quyền, quấy rối, đe dọa hoặc thực hiện hành vi trái pháp luật. Dịch vụ có thể thay đổi hoặc gián đoạn.",9,false,true);
            details.MaximumSize=new Size(480,0);SettingsAdd(group,details);
            var note=TtsLinkedNotice("Liên kết dưới đây là điều khoản của trang edge-tts.com. SD Studio kết nối trực tiếp tới Microsoft Edge TTS bằng thư viện edge-tts; đây không phải trang điều khoản chính thức của Microsoft. Đọc điều khoản Edge TTS.",
                new[]{"Đọc điều khoản Edge TTS."},new[]{"https://edge-tts.com/vi/terms/"});
            note.MaximumSize=new Size(480,0);SettingsAdd(group,note);
            var check=new SettingsCheck{Text="Tôi đã đọc và đồng ý với điều khoản Edge TTS.",Height=33,ForeColor=Ink};
            SettingsAdd(group,check);
            var actions=SettingsLine();
            actions.FlowDirection=FlowDirection.RightToLeft;
            var accept=SettingsButton("Đồng ý và tiếp tục",159,true);accept.DialogResult=DialogResult.OK;accept.Enabled=false;
            var cancel=SettingsButton("Hủy",70);cancel.DialogResult=DialogResult.Cancel;
            check.CheckedChanged+=delegate{accept.Enabled=check.Checked;};
            actions.Controls.AddRange(new Control[]{accept,cancel});SettingsAdd(group,actions);
            dialog.CancelButton=cancel;
            if(dialog.ShowDialog(owner)!=DialogResult.OK||!check.Checked)return false;
        }
        LibraryPage.SaveFolder(Preference(key),"1");
        return true;
    }

    static KeyValuePair<string,string>[] VieNeuDubbingVoices(string locale) {
        var defaults=new[]{VoiceChoice("","Giọng mặc định của VieNeu")};
        if(locale!="vi")return defaults.Concat(new[]{VoiceChoice("__vieneu_preset__:Adam","Adam")}).ToArray();
        var path=Path.Combine(SpeechProcess.ProjectRoot,"editor","vieneu_voice_catalog.json");
        if(!File.Exists(path))return defaults;
        var metadata=new JavaScriptSerializer().Deserialize<VieNeuVoiceMetadata>(File.ReadAllText(path));
        return defaults.Concat(metadata.styles.Select(item=>VoiceChoice("__vieneu_style__:"+item.id,item.label)))
            .Concat(metadata.presets.Select(item=>VoiceChoice("__vieneu_preset__:"+item[0],item[0]+" · "+item[1]))).ToArray();
    }
    sealed class SettingsValue {internal Func<string> Read;}
    static void ValidateSettings(string key,string value,HashSet<string> folders,Dictionary<string,SettingsValue> values) {
        if((key=="voiceover-capcut-private"||key=="voiceover-capcut-url")&&values["voiceover-capcut-private"].Read()=="1")
            CapCutServiceUri(values["voiceover-capcut-url"].Read());
        if((key=="tts-capcut-private"||key=="tts-capcut-url")&&values["tts-capcut-private"].Read()=="1")
            CapCutServiceUri(values["tts-capcut-url"].Read());
        if(value.Length==0) {
            if(key=="review-capcut-url" && values["review-voice-engine"].Read()=="capcut")throw new ArgumentException("Nhập URL dịch vụ CapCut TTS.");
            return;
        }
        if(folders.Contains(key) && !Directory.Exists(value))throw new IOException("Thư mục chưa tồn tại: "+value);
        if((key==DownloadPreferences.ExportKey ||
            (key==DownloadPreferences.VideoKey&&value!=DownloadPreferences.VideoDefault) ||
            (key==DownloadPreferences.MangaKey&&value!=DownloadPreferences.MangaDefault))&&!Directory.Exists(value))
            throw new IOException("Thư mục chưa tồn tại: "+value);
        if(AssistantSource.Options.Any(source=>source.EditableEndpoint&&source.EndpointKey==key))AssistantSource.ValidateUrl(value);
        if(key=="review-capcut-url" || (key=="review-voice-engine" && value=="capcut"))
            CapCutServiceUri(values["review-capcut-url"].Read());
        int speed;
        if((key=="voice-rate" || key=="voiceover-rate") && (!int.TryParse(value,out speed)||speed < -10||speed > 10))
            throw new ArgumentException("Tốc độ giọng đọc phải từ -10 đến 10.");
    }

    sealed class VieNeuVoiceMetadata {
        public sealed class StyleOption {
            public string id {get;set;}
            public string label {get;set;}
        }
        public StyleOption[] styles {get;set;}
        public string[][] presets {get;set;}
    }

    Dictionary<string,string>[] FetchCapCutVoiceRecords(Uri url,bool ttsCatalog) {
        string helper=Path.Combine(ProjectFolder,"editor","review_providers.py");
        string python=Path.Combine(ProjectFolder,".venv","Scripts","python.exe");
        if(!File.Exists(python))python="python.exe";
        var start=new ProcessStartInfo(python,"-B -X utf8 \""+helper+"\" \""+url.AbsoluteUri+"\""+(ttsCatalog?" --tts-catalog":"")){
            UseShellExecute=false,CreateNoWindow=true,RedirectStandardInput=true,RedirectStandardOutput=true,RedirectStandardError=true,
            StandardErrorEncoding=Encoding.UTF8,StandardOutputEncoding=Encoding.UTF8};
        using(var process=Process.Start(start)) {
            process.StandardInput.Close();
            var error=process.StandardError.ReadToEndAsync();string output=process.StandardOutput.ReadToEnd();process.WaitForExit();
            if(process.ExitCode!=0)throw new IOException(error.GetAwaiter().GetResult().Trim());
            return new JavaScriptSerializer().Deserialize<Dictionary<string,string>[]>(output);
        }
    }
}
