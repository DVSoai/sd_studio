using System;
using System.Collections.Generic;

using System.IO;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;

partial class StudioClone {
    sealed class ResourceEntry {
        internal readonly string Title, Description, Source, LocalFile;
        internal readonly ResourcePackage Package;
        internal ResourceEntry(string title,string description,string source,ResourcePackage package=null,string localFile=null) {
            Title=title;Description=description;Source=source;Package=package;LocalFile=localFile;
        }
    }

    static readonly ResourcePackage SceneModel=new ResourcePackage("ReviewVision","SmolVLM 500M",
        "https://huggingface.co/ggml-org/SmolVLM-500M-Instruct-GGUF/resolve/72e986006ef53e37cdd3f6d4241c90b0f01df376/",546000000,
        new KeyValuePair<string,string>("SmolVLM-500M-Instruct-Q8_0.gguf","9d4612de6a42214499e301494a3ecc2be0abdd9de44e663bda63f1152fad1bf4"),
        new KeyValuePair<string,string>("mmproj-SmolVLM-500M-Instruct-Q8_0.gguf","d1eb8b6b23979205fdf63703ed10f788131a3f812c7b1f72e0119d5d81295150"));

    ResourceEntry[][] ResourceCatalog() {
        string manga="https://github.com/zyddnys/manga-image-translator";
        string modelRoot=ModelsDirectory;
        return new[]{
            new[]{new ResourceEntry("Whisper Small · cân bằng","Nhận dạng giọng nói cục bộ · khoảng 486 MB.","https://huggingface.co/Systran/faster-whisper-small",ResourcePackage.Small),
                  new ResourceEntry("M2M100 · dịch đa ngôn ngữ","Model CTranslate2 INT8 cho dịch văn bản cục bộ.","https://huggingface.co/auralmira/m2m100-418M-ct2-int8",ResourcePackage.M2m100),
                  new ResourceEntry("VieNeu TTS · tiếng Việt","Bộ ONNX v3 Turbo và codec MOSS Nano.","https://huggingface.co/pnnbao-ump/VieNeu-TTS-v3-Turbo",ResourcePackage.VieNeu)},
            new[]{new ResourceEntry("Bộ xử lý Manga Image Translator · CPU","Python và thư viện xử lý ảnh cài trong môi trường riêng.",manga,ResourcePackage.MangaRuntime),
                  new ResourceEntry("Phát hiện vùng chữ truyện tranh","Xác định vị trí chữ và tạo mặt nạ trong ảnh truyện.",manga+"/releases",ResourcePackage.MangaDetector),
                  new ResourceEntry("OCR 48px · chữ ngang và chữ dọc","Đọc chữ trong khung thoại và vùng văn bản đã phát hiện.",manga+"/releases",ResourcePackage.MangaOcr),
                  new ResourceEntry("LaMa · xóa chữ và phục hồi nền","LaMa MPE phục hồi nền sau khi bỏ chữ gốc.",manga+"/releases",ResourcePackage.MangaLama)},
            new[]{new ResourceEntry("Whisper Base · gọn nhẹ","Faster-Whisper · nhận dạng nhanh, dùng ít bộ nhớ · khoảng 148 MB.","https://huggingface.co/Systran/faster-whisper-base",ResourcePackage.Base),
                  new ResourceEntry("Whisper Medium · chất lượng cao","Faster-Whisper · nhận dạng lời thoại và tạo phụ đề · khoảng 1,53 GB.","https://huggingface.co/Systran/faster-whisper-medium",ResourcePackage.Medium),
                  new ResourceEntry("Silero VAD v6","Phát hiện khoảng có tiếng nói trong STT.","",null,Path.Combine(modelRoot,"silero_vad_v6.onnx"))},
            new[]{new ResourceEntry("Chatterbox · đa ngôn ngữ","Bộ trọng số đa ngôn ngữ khoảng 3,2 GB.","https://huggingface.co/ResembleAI/chatterbox",ResourcePackage.Chatterbox),
                  new ResourceEntry("Piper · tiếng Việt","Giọng VAIS1000 · tải model khoảng 63 MB, cần bộ chạy Piper để phát giọng.","https://huggingface.co/rhasspy/piper-voices/tree/main/vi/vi_VN/vais1000/medium",ResourcePackage.Piper),
                  new ResourceEntry("Kokoro v1.1 INT8 · tiếng Anh và Trung","Gói sherpa-onnx khoảng 147 MB trước khi giải nén.","https://k2-fsa.github.io/sherpa/onnx/tts/pretrained_models/kokoro.html",ResourcePackage.Kokoro)},
            new[]{new ResourceEntry("RapidOCR · nhận dạng chữ trong ảnh","Ba model ONNX nhận dạng chữ, chiều chữ và vùng chữ.","https://github.com/RapidAI/RapidOCR",ResourcePackage.RapidOcr)},
            new[]{new ResourceEntry("Python cục bộ","Python 3.12.10 độc lập, dùng để chuẩn bị và giải nén các gói tài nguyên.",
                "https://www.python.org/downloads/release/python-31210/",ResourcePackage.LocalPython)},
            new[]{new ResourceEntry("SmolVLM 500M · Đọc cảnh cục bộ","Model đọc hình cho video không lời. SmolVLM 500M · Apache-2.0 · Khoảng 520 MiB. Cần bộ chạy llama.cpp riêng.","https://huggingface.co/ggml-org/SmolVLM-500M-Instruct-GGUF",SceneModel)}};
    }

    static string ResourceFolder(ResourceEntry entry,string root) {
        if(entry.Package!=null)return Path.Combine(root,entry.Package.Folder);
        return entry.LocalFile==null?"":Path.GetDirectoryName(entry.LocalFile);
    }

    static bool ResourceReady(ResourceEntry entry,string root) {
        return entry.Package==null?entry.LocalFile!=null && File.Exists(entry.LocalFile):entry.Package.Ready(ResourceFolder(entry,root));
    }

    static string SharedMangaPath(ResourcePackage package) {
        string relative=package==ResourcePackage.MangaRuntime?"runtime":
            package==ResourcePackage.MangaDetector?@"models\detection":
            package==ResourcePackage.MangaOcr?@"models\ocr":
            package==ResourcePackage.MangaLama?@"models\inpainting":null;
        if(relative==null)return null;
        foreach(var app in new[]{"SD Studio","Rinachi Studio"}){
            var path=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),app,@"StoryTranslation\Manga",relative);
            var files=package.Files.Select(k=>k.Key);
            if(package==ResourcePackage.MangaRuntime)
                files=files.Where(f=>!f.Contains("ctranslate2")&&!f.Contains("sentencepiece"));
            if(files.All(f=>File.Exists(Path.Combine(path,f)) && new FileInfo(Path.Combine(path,f)).Length>0))return path;
        }
        return null;
    }

    static string ResourceState(ResourceEntry entry,string root,bool ready) {
        if(entry.Package==null) {
            if(entry.Source.Length==0)return ready?"Sẵn sàng":"Thiếu tệp";
            return ready?"Có tệp · chưa nối bộ chạy":"Chưa tích hợp bộ chạy";
        }
        if(ready && (entry.Package==ResourcePackage.Piper || entry.Package==ResourcePackage.MangaDetector ||
            entry.Package==ResourcePackage.MangaOcr || entry.Package==ResourcePackage.MangaLama || entry.Package==ResourcePackage.RapidOcr))
            return "Có model";
        return ready?"Đã cài":entry.Package.HasPartialFiles(ResourceFolder(entry,root))?"Thiếu tệp · có thể cài lại":"Chưa tải";
    }

    void ShowResourceStudio(IWin32Window owner=null,bool downloads=false,int expandedGroup=-1) {
        workspace.Publish(new{openResources=expandedGroup});
    }

    CancellationTokenSource resourceJob;
    async void ResourceCommand(string request) {
        if(request=="cancel"){if(resourceJob!=null)resourceJob.Cancel();return;}
        if(resourceJob!=null)return;
        var job=resourceJob=new CancellationTokenSource();
        var catalog=ResourceCatalog();
        var root=ModelsDirectory;
        string message="";
        try {
            if(request=="list"){
                var preview=catalog.SelectMany((group,g)=>group.Select((entry,i)=>new{
                    id=g+"-"+i,title=entry.Title,note=entry.Description,path=ResourceFolder(entry,root),
                    size=0,ready=false,status="Đang kiểm tra…",managed=false,maximum=0,source=entry.Source
                })).ToArray();
                workspace.Publish(new{resourceState=new{root,entries=preview,checking=true}});
            }else{
                string[] parts=request.Split(' ');
                if(parts.Length!=2 || (parts[0]!="install" && parts[0]!="remove"))throw new ArgumentException("Lệnh không hợp lệ.");
                var packages=parts[1].Split(',').Select(id=>{
                    string[] key=id.Split('-');
                    return catalog[int.Parse(key[0])][int.Parse(key[1])].Package;
                }).Distinct().ToArray();
                bool install=parts[0]=="install";
                if(install && new DriveInfo(Path.GetPathRoot(Path.GetFullPath(root))).AvailableFreeSpace<packages.Sum(p=>p.Maximum))
                    throw new IOException("Không đủ dung lượng trống để tải.");
                var progress=new Progress<string>(text=>{if(resourceJob==job && !IsDisposed)workspace.Publish(new{resourceProgress=text});});
                foreach(var package in packages){
                    job.Token.ThrowIfCancellationRequested();
                    if(install)message=await Task.Run(()=>package.Install(root,job.Token,progress));
                    else {await Task.Run(()=>package.Remove(root));message="Đã gỡ "+package.Name;}
                }
            }
        }catch(Exception e){message=job.IsCancellationRequested?"Đã dừng tải.":e.Message;}
        try {
                var entries=await Task.Run(()=>catalog.SelectMany((group,g)=>group.Select((entry,i)=>{
                    var p=entry.Package;
                    string path=ResourceFolder(entry,root);
                    bool installed=ResourceReady(entry,root);
                    string shared=installed?null:SharedMangaPath(p);
                    if(shared!=null)path=shared;
                    long size=0;
                    if(p!=null && Directory.Exists(path)){
                        try{size=Directory.EnumerateFiles(path,"*",SearchOption.AllDirectories).Sum(f=>new FileInfo(f).Length);}
                        catch(IOException){}catch(UnauthorizedAccessException){}
                    }
                    return new{id=g+"-"+i,title=entry.Title,note=entry.Description,path,size,ready=installed||shared!=null,
                        status=shared!=null?"Dùng chung · chỉ đọc":ResourceState(entry,root,installed),managed=shared==null && p!=null && p.ManagedInstall(root),maximum=p==null?0:p.Maximum,source=entry.Source};
                })).ToArray());
                if(!IsDisposed)workspace.Publish(new{resourceState=new{root,entries,message}});
            }catch(Exception e){if(!IsDisposed)workspace.Publish(new{resourceState=new{root,message=e.Message}});}
        finally {
            resourceJob=null;job.Dispose();
        }
    }
}
