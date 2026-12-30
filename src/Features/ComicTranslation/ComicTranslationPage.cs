using System;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Imaging;
using System.IO;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using System.Web.Script.Serialization;

internal static class ComicTranslationPage {
    internal static string ReadText(string image) {
        string root=Path.GetFullPath(Path.Combine(AppDomain.CurrentDomain.BaseDirectory,@"..\.."));
        string script=Path.Combine(root,"AI","comic_ocr.ps1");
        string temp=Path.Combine(Path.GetTempPath(),"rinachi-ocr-"+Guid.NewGuid().ToString("N")+".txt");
        try {
            var info=new ProcessStartInfo("powershell.exe","-NoProfile -NonInteractive -File \""+script+
                "\" -InputFile \""+image+"\" -OutputFile \""+temp+"\"") {
                UseShellExecute=false,CreateNoWindow=true,RedirectStandardError=true
            };
            using(var p=Process.Start(info)) {
                string error=p.StandardError.ReadToEnd();
                p.WaitForExit();
                if(p.ExitCode!=0 || !File.Exists(temp))throw new IOException(error.Trim());
            }
            return File.ReadAllText(temp);
        } finally {File.Delete(temp);}
    }

    internal static string ReadMangaPage(string image,string modelRoot) {
        var settings=new ComicSettings();
        string runtime=Path.Combine(modelRoot,ResourcePackage.MangaRuntime.Folder);
        string detector=Path.Combine(modelRoot,ResourcePackage.MangaDetector.Folder);
        string ocr=Path.Combine(modelRoot,ResourcePackage.MangaOcr.Folder);
        if(!ResourcePackage.MangaRuntime.Ready(runtime)||!ResourcePackage.MangaDetector.Ready(detector)||!ResourcePackage.MangaOcr.Ready(ocr))
            throw new IOException("Thiếu Manga CPU, model phát hiện chữ hoặc OCR 48px. Kiểm tra Tài nguyên.");
        return SpeechProcess.Execute(Path.Combine(runtime,"python","python.exe"),
            new[]{"-I","-B","-X","utf8",Path.Combine(SpeechProcess.ProjectRoot,"editor","manga_ocr_worker.py"),image,runtime,detector,ocr,
                settings.DetectionSize.ToString(System.Globalization.CultureInfo.InvariantCulture),settings.ReadingOrder},
            System.Threading.CancellationToken.None,info=>info.WorkingDirectory=runtime).TrimEnd();
    }

    internal sealed class MangaPageResult {
        public string[] original {get;set;}
        public string[] translated {get;set;}
        public string language {get;set;}
        public int[][] regions {get;set;}
        public int maskPixels {get;set;}
    }

    internal static MangaPageResult ProcessMangaPage(string image,string modelRoot,string source,string target,
        string clean,string output,ComicSettings settings=null,Action<string> log=null) {
        settings=settings??new ComicSettings();
        if(!File.Exists(image))throw new FileNotFoundException("Chưa chọn ảnh Manga.",image);
        if(output!=null && (!SpeechDetectionPage.LanguageCodes.Contains(source) ||
            !SpeechDetectionPage.LanguageCodes.Skip(1).Contains(target)))
            throw new ArgumentException("Ngôn ngữ dịch không hợp lệ.");
        var destinations=new[]{clean,output}.Where(path=>path!=null).Select(Path.GetFullPath).ToArray();
        if(destinations.Length==0||destinations.Distinct(StringComparer.OrdinalIgnoreCase).Count()!=destinations.Length||
            destinations.Any(path=>File.Exists(path)||!Path.GetExtension(path).Equals(".png",StringComparison.OrdinalIgnoreCase)))
            throw new IOException("Chọn tên tệp PNG mới cho từng kết quả.");
        var packages=new[]{ResourcePackage.MangaRuntime,ResourcePackage.MangaDetector,ResourcePackage.MangaOcr,ResourcePackage.MangaLama};
        var missing=packages.FirstOrDefault(package=>!package.Ready(Path.Combine(modelRoot,package.Folder)));
        if(missing!=null)throw new IOException("Thiếu "+missing.Name+". Kiểm tra Tài nguyên.");
        string runtime=Path.Combine(modelRoot,ResourcePackage.MangaRuntime.Folder);
        string staging=SpeechProcess.StageDirectory(Path.GetDirectoryName(destinations[0]));
        string stagedClean=Path.Combine(staging,"clean.png");
        string stagedOutput=output==null?null:Path.Combine(staging,"translation.png");
        var serializer=new JavaScriptSerializer{MaxJsonLength=int.MaxValue};
        Func<object,string> run=request=>SpeechProcess.Execute(Path.Combine(runtime,"python","python.exe"),
            new[]{"-I","-B","-X","utf8",Path.Combine(SpeechProcess.ProjectRoot,"editor","manga_page_worker.py")},
            CancellationToken.None,info=>info.WorkingDirectory=staging,input:serializer.Serialize(request));
        try {
            var result=serializer.Deserialize<MangaPageResult>(run(new{
                phase="prepare",
                image=Path.GetFullPath(image),runtime,detector=Path.Combine(modelRoot,ResourcePackage.MangaDetector.Folder),
                ocr=Path.Combine(modelRoot,ResourcePackage.MangaOcr.Folder),lama=Path.Combine(modelRoot,ResourcePackage.MangaLama.Folder),
                source,clean=stagedClean,detectLanguage=output!=null,
                readingOrder=settings.ReadingOrder,detectionSize=settings.DetectionSize,inpaintingSize=settings.InpaintingSize}));
            if(result==null||result.original==null||result.regions==null||result.regions.Length!=result.original.Length)
                throw new IOException("Bộ chạy không trả đủ kết quả trang Manga.");
            if(output!=null) {
                string m2m=Path.Combine(modelRoot,ResourcePackage.M2m100.Folder);
                result.translated=settings.Translate(result.original,result.language,target,()=>{
                    if(!ResourcePackage.M2m100.Ready(m2m))return null;
                    return new AiTranslationRoute{id="m2m100",Name="M2M100",source=result.language,runtime=runtime,directory=m2m};
                },log);
                run(new{phase="render",runtime,clean=stagedClean,output=stagedOutput,target,
                    result.regions,result.translated,fontSize=settings.FontSize});
            }
            var published=new System.Collections.Generic.List<string>();
            try {
                foreach(var pair in new[]{new{Stage=stagedClean,Destination=clean},new{Stage=stagedOutput,Destination=output}}) {
                    if(pair.Destination==null)continue;
                    using(var imageFile=Image.FromFile(pair.Stage)){if(imageFile.Width==0)throw new IOException("Ảnh kết quả không hợp lệ.");}
                    File.Move(pair.Stage,pair.Destination);published.Add(pair.Destination);
                }
            } catch {
                foreach(string path in published)File.Delete(path);
                throw;
            }
            return result;
        } finally {Directory.Delete(staging,true);}
    }

    internal static void Export(string source,string copy,string translation) {
        using(var image=Image.FromFile(source))
        using(var font=new Font("Segoe UI",Math.Max(18,image.Width/42f),GraphicsUnit.Pixel))
        using(var sample=new Bitmap(1,1))
        using(var sizing=Graphics.FromImage(sample)) {
            int padding=Math.Max(10,image.Width/30);
            int captionWidth=Math.Max(1,image.Width-2*padding);
            int captionHeight=(int)Math.Ceiling(sizing.MeasureString(translation,font,captionWidth).Height)+2*padding;
            using(var canvas=new Bitmap(image.Width,checked(image.Height+captionHeight)))
            using(var draw=Graphics.FromImage(canvas)) {
                draw.Clear(Color.White);
                draw.DrawImageUnscaled(image,0,0);
                draw.DrawString(translation,font,Brushes.Black,
                    new RectangleF(padding,image.Height+padding,captionWidth,captionHeight-2*padding));
                using(var file=new FileStream(copy,FileMode.CreateNew))canvas.Save(file,ImageFormat.Png);
            }
        }
    }
}
