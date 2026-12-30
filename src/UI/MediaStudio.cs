using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;

partial class StudioClone {
    static readonly string[][] LibraryTypes={
        new[]{".mp4",".mkv",".mov",".avi",".webm",".ts",".flv",".m4v",".3gp",".m2ts",".mpeg",".mpg",".rnv"},
        new[]{".wav",".mp3",".m4a",".flac",".ogg",".aac",".opus",".wma"},
        new[]{".png",".jpg",".jpeg",".bmp",".webp",".gif"},new[]{".srt",".ass",".vtt"}
    };
    static readonly Regex Incomplete=new Regex(@"(?i)\.(?:part|partial|temp|f\d+)\.");
    static IEnumerable<FileInfo> WalkShelf(string root,int kind,CancellationToken token){
        if(!Directory.Exists(root))yield break;
        var stack=new Stack<DirectoryInfo>();stack.Push(new DirectoryInfo(root));
        while(stack.Count>0){
            token.ThrowIfCancellationRequested();
            var dir=stack.Pop();FileInfo[] files;
            try{
                if((dir.Attributes&FileAttributes.ReparsePoint)!=0||dir.Name.StartsWith(".rinachi-download-"))continue;
                files=dir.GetFiles();
                foreach(var child in dir.GetDirectories())if(!child.Name.StartsWith("."))stack.Push(child);
            }catch(IOException){continue;}catch(UnauthorizedAccessException){continue;}
            foreach(var file in files){
                token.ThrowIfCancellationRequested();
                if((file.Attributes&FileAttributes.ReparsePoint)==0&&!file.Name.StartsWith(".")&&!Incomplete.IsMatch(file.Name)
                    &&LibraryTypes[kind].Contains(file.Extension,StringComparer.OrdinalIgnoreCase))yield return file;
            }
        }
    }
    internal static FileInfo[] StudioItems(string path,int kind,string query,bool newest){
        var rows=WalkShelf(path,kind,CancellationToken.None).Where(f=>f.Name.IndexOf(query,StringComparison.CurrentCultureIgnoreCase)>=0);
        return (newest?rows.OrderByDescending(f=>f.LastWriteTimeUtc):rows.OrderBy(f=>f.Name,StringComparer.CurrentCultureIgnoreCase)).ToArray();
    }
}
