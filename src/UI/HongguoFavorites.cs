using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
using System.Web.Script.Serialization;

partial class StudioClone {
    internal sealed class HongguoFavorite {
        public long Followed;
        public string SeriesId, Title, Cover, Address;
        public int Episodes;
    }
    internal static List<HongguoFavorite> RestoreHongguoFavorites(string path) {
        if(!File.Exists(path))return new List<HongguoFavorite>();
        if(new FileInfo(path).Length>1048576)throw new IOException("Danh sách yêu thích quá lớn.");
        var items=new JavaScriptSerializer().Deserialize<List<HongguoFavorite>>(File.ReadAllText(path));
        if(items==null || items.Count>500)throw new InvalidDataException("Danh sách yêu thích không hợp lệ.");
        var seen=new HashSet<string>(StringComparer.Ordinal);
        foreach(var item in items){
            if(item==null || !Regex.IsMatch(item.SeriesId??"",@"^\d{8,24}$") || !seen.Add(item.SeriesId) ||
                item.Address!="https://hongguoduanju.com/detail?series_id="+item.SeriesId ||
                String.IsNullOrWhiteSpace(item.Title) || item.Episodes<0 || item.Episodes>10000)
                throw new InvalidDataException("Mục phim yêu thích không hợp lệ.");
        }
        return items;
    }
    internal static void SaveHongguoFavorites(string path,List<HongguoFavorite> items) {
        Directory.CreateDirectory(Path.GetDirectoryName(path));
        var temp=path+"."+Guid.NewGuid().ToString("N")+".tmp";
        try {
            var text=new JavaScriptSerializer().Serialize(items);
            if(System.Text.Encoding.UTF8.GetByteCount(text)>1048576)throw new IOException("Danh sách yêu thích quá lớn.");
            File.WriteAllText(temp,text);
            if(File.Exists(path))File.Replace(temp,path,null);else File.Move(temp,path);
        }finally{if(File.Exists(temp))File.Delete(temp);}
    }
}
