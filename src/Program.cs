using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using System.Drawing;
using System.Windows.Forms;
using System.Threading.Tasks;

internal static class Program {
    [STAThread] static int Main(string[] args) {
        System.Net.ServicePointManager.SecurityProtocol = System.Net.SecurityProtocolType.Tls12;
        bool graphical = args.Length == 0 || (args.Length == 2 && args[0] == "--open-project");
        if (graphical) {
            Application.SetUnhandledExceptionMode(UnhandledExceptionMode.CatchException);
            Application.ThreadException += (sender, eventArgs) => ShowError(eventArgs.Exception);
        }
        try {
            return Run(args);
        } catch (Exception error) {
            if (graphical) ShowError(error);
            else Console.Error.WriteLine(error.Message);
            return 1;
        }
    }

    static void ShowError(Exception error) {
        string info = "";
        try {
            string folder = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                "Rinachi Studio-clone", "Logs");
            Directory.CreateDirectory(folder);
            string path = Path.Combine(folder, "errors.log");
            File.AppendAllText(path, DateTimeOffset.Now.ToString("o") + Environment.NewLine + error + Environment.NewLine);
            info = Environment.NewLine + Environment.NewLine + "Nhật ký: " + path;
        } catch (IOException) { }
        catch (UnauthorizedAccessException) { }
        MessageBox.Show(error.Message + info, "SD Studio · Lỗi",
            MessageBoxButtons.OK, MessageBoxIcon.Error);
    }

    static int Run(string[] args) {
        if(args.Length==3 && args[0]=="--comic-translate") {
            Console.SetError(new StreamWriter(Console.OpenStandardError(),new System.Text.UTF8Encoding(false)){AutoFlush=true});
            ComicSettings.TranslateFile(args[1],args[2]);
            return 0;
        }
        if(args.Length==1 && args[0]=="--qt-video-embed-test") {
            Application.EnableVisualStyles();
            using(var session=new QtVideoSession())
            using(var form=new Form{Text="SD Studio · Kiểm thử vùng Tải video Qt",
                StartPosition=FormStartPosition.CenterScreen,Width=1390,Height=800,
                MinimumSize=new Size(1060,690)}) {
                form.Controls.Add(session.Surface);
                form.Shown+=(sender,e)=>{session.SetActive(true);session.Start();};
                Application.Run(form);
            }
            return 0;
        }
        if(args.Length==3 && args[0]=="--qt-video-query") {
            QtVideoBridge.Run(args[1],args[2]);
            return 0;
        }
        // Old editor launchers can still point to the service. Qt owns speech commands.
        if(args.Length>0 && new[]{"--test-subtitle-editor","--subtitle-translate","--tts-export-check","--stt-srt","--timeline-voices","--timeline-speak"}.Contains(args[0])) {
            var exe=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"SD Studio.exe");
            var reply=SpeechProcess.Execute(exe,args,System.Threading.CancellationToken.None);
            var encoded=System.Text.Encoding.UTF8.GetBytes(reply);
            using(var pipe=Console.OpenStandardOutput())pipe.Write(encoded,0,encoded.Length);
            return 0;
        }
        if(args.Length==4 && args[0]=="--manga-ocr") {
            File.WriteAllText(args[3],ComicTranslationPage.ReadMangaPage(Path.GetFullPath(args[1]),Path.GetFullPath(args[2])));
            return 0;
        }
        if(args.Length==8 && args[0]=="--manga-page") {
            var result=ComicTranslationPage.ProcessMangaPage(Path.GetFullPath(args[1]),Path.GetFullPath(args[2]),
                args[3],args[4],args[5]=="-"?null:Path.GetFullPath(args[5]),args[6]=="-"?null:Path.GetFullPath(args[6]));
            File.WriteAllText(args[7],new System.Web.Script.Serialization.JavaScriptSerializer().Serialize(result));
            return 0;
        }
        if(args.Length==2 && args[0]=="--test") return SmokeTests.Run(args[1]);
        if(args.Length==3 && args[0]=="--download") {
            VideoDownloadPage.Download(args[1], args[2]);
            return 0;
        }
        if(args.Length==2 && args[0]=="--test-library") return LibraryPage.Test(args[1]);
        if(args.Length>=4 && args[0]=="--manga") {
            MangaDownloadPage.DownloadChapter(args[1], args[2], args.Skip(3).ToArray());
            return 0;
        }
        if(args.Length==2 && args[0]=="--test-update"){
            try {return UpdateCheck.IsNewer(UpdateCheck.Read(args[1]))?0:2;}
            catch {return 3;}
        }
        if(args.Length==4 && args[0]=="--test-comic"){
            File.WriteAllText(args[2],ComicTranslationPage.ReadText(args[1]));
            ComicTranslationPage.Export(args[1],args[3],"Xin chào thế giới truyện tranh");
            return 0;
        }
        if(args.Length==2 && args[0]=="--test-media-studio"){
            return StudioClone.StudioItems(args[1],0,"mau",true).Length==1 &&
                StudioClone.StudioItems(args[1],2,"",false).Length==1 ? 0 : 2;
        }
        if(args.Length==5 && args[0]=="--test-catalog-video"){
            var entries=VideoCatalogBackend.Search(args[1],args[2],1);
            var selected=entries.FirstOrDefault(item=>item.Uri.IndexOf(args[3],StringComparison.OrdinalIgnoreCase)>=0);
            if(selected==null)return 2;
            string extension=Path.GetExtension(new Uri(selected.Uri).AbsolutePath);
            VideoDownloadPage.Download(selected.Uri,Path.Combine(args[4],"Video"+extension));
            File.WriteAllText(Path.Combine(args[4],"Nguon.txt"),selected.Title+Environment.NewLine+selected.Uri);
            return 0;
        }
        if(args.Length==4 && args[0]=="--test-manga-catalog-search"){
            var titles=MangaSource.Search(args[1],"",args[2],1);
            File.WriteAllLines(args[3],titles.Select(item=>item.Title+"\t"+item.Detail+"\t"+item.Uri));
            return titles.Count>0?0:2;
        }
        if(args.Length==6 && args[0]=="--test-catalog-manga"){
            var titles=MangaSource.Search(args[1],args[2],args[3],1);
            var title=titles.FirstOrDefault(item=>item.Title.IndexOf(args[3],StringComparison.OrdinalIgnoreCase)>=0);
            if(title==null)return 2;
            var chapter=MangaSource.Chapters(args[1],title).FirstOrDefault(item=>args[4]=="first" ||
                (item.Uri??"").IndexOf(args[4],StringComparison.OrdinalIgnoreCase)>=0);
            if(chapter==null)return 3;
            var pages=MangaSource.Pages(args[1],chapter);
            if(pages.Length==0)return 4;
            MangaDownloadPage.DownloadChapter(args[5],"Chuong-thu",pages,args[1]+Environment.NewLine+chapter.Detail+Environment.NewLine+chapter.Uri);
            File.WriteAllText(Path.Combine(args[5],"Nguon-trang.txt"),string.Join(Environment.NewLine,pages));
            return 0;
        }
        if(args.Length==5 && args[0]=="--test-hongguo-catalog"){
            var page=HongguoCatalog.Read(Int32.Parse(args[1]),args[2],Int32.Parse(args[3]));
            string[] topics=page.Topics.Select(item=>"Chủ đề\t"+item.Slug+"\t"+item.Label).ToArray();
            string[] series=page.Series.Select(item=>"Phim\t"+item.Title+"\t"+item.Episodes+"\t"+item.Address+"\t"+string.Join(" · ",item.Tags)).ToArray();
            var sample=page.Series.FirstOrDefault();
            string[] episodes=sample==null?new string[0]:HongguoCatalog.ReadEpisodes(sample)
                .Select(item=>"Tập\t"+item.Number+"\t"+item.Address).ToArray();
            File.WriteAllLines(args[4],topics.Concat(series).Concat(episodes));
            return sample==null?2:0;
        }
        if(args.Length==4 && args[0]=="--test-platform"){
            var found=PlatformVideo.Lookup(args[1],args[2],1);
            var entry=found.FirstOrDefault();
            if(entry==null)return 2;
            PlatformVideo.Download(entry.Uri,Path.Combine(args[3],"Video.mp4"));
            File.WriteAllText(Path.Combine(args[3],"Nguon.txt"),entry.Title+Environment.NewLine+entry.Uri);
            return 0;
        }
        if(args.Length==4 && args[0]=="--test-platform-search"){
            var found=PlatformVideo.Lookup(args[1],args[2],1);
            File.WriteAllLines(args[3],found.Select(item=>item.Title+"\t"+item.Uri));
            return found.Count>0?0:2;
        }
        Application.EnableVisualStyles();
        if(args.Length!=2 || args[0]!="--desktop-service")return 2;
        using(var service = new StudioClone()) {
            service.RunService(new IntPtr(long.Parse(args[1])));
        }
        return 0;
    }
}
















