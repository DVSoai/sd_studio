using System;
using System.IO;
using System.Linq;
using System.Text;
using System.Threading.Tasks;

partial class StudioClone {
    int projectRevision;
    async void ReadProjects(){
        int version=++projectRevision;
        try {
            var projects=await Task.Run(()=>{
                var rows=new System.Collections.Generic.List<object>();
                if(Directory.Exists(ProjectsFolder))
                    foreach(string path in Directory.EnumerateFiles(ProjectsFolder,"*"+VideoProject.Extension).OrderByDescending(File.GetLastWriteTimeUtc)) {
                        try {
                            var data=VideoProject.Load(path);
                            rows.Add(new{path,name=data.Name,source=data.Source,date=File.GetLastWriteTime(path).ToString("dd/MM/yyyy · HH:mm")});
                        }catch(IOException){}catch(FormatException){}catch(UnauthorizedAccessException){}
                    }
                return rows;
            });
            if(!IsDisposed && version==projectRevision)workspace.Publish(new{projects});
        }catch(Exception e){if(!IsDisposed)workspace.Publish(new{error=e.Message});}
    }
    void HandleProjectCommand(string command){
        if(videoEditor!=null){ShowVideoPage();return;}
        string path=Encoding.UTF8.GetString(Convert.FromBase64String(command.Substring(command.IndexOf(' ')+1)));
        if(!Path.IsPathRooted(path)||!File.Exists(path))throw new IOException("Không tìm thấy tệp dự án hoặc video.");
        if(command.StartsWith("new ")){
            if(!new[]{".mp4",".mkv",".mov",".avi",".webm",".rnv"}.Contains(Path.GetExtension(path).ToLowerInvariant()))
                throw new FormatException("Định dạng video không hỗ trợ.");
            Directory.CreateDirectory(ProjectsFolder);
            var project=new VideoProject{Name=Path.GetFileNameWithoutExtension(path),Source=path};
            path=Path.Combine(ProjectsFolder,Guid.NewGuid().ToString("N")+VideoProject.Extension);
            project.Save(path);
            ReadProjects();
        }else{
            if(!path.EndsWith(VideoProject.Extension,StringComparison.OrdinalIgnoreCase))throw new FormatException("Tệp dự án không hợp lệ.");
            VideoProject.Load(path);
        }
        OpenVideoProject(path,null);
    }
}
