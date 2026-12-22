using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Net;
using System.Text;
using System.Text.RegularExpressions;
using System.Web.Script.Serialization;

internal sealed class HuolongSeries {
    internal string Id,Title,Cover,Address;
    internal int Episodes;
}
internal sealed class HuolongPage {
    internal readonly List<HuolongSeries> Series=new List<HuolongSeries>();
    internal bool HasNext;
}
internal static class HuolongCatalog {
    const string CatalogUrl="https://pbaccess.video.qq.com/trpc.multi_vector_layout.mvl_controller.MVLPageHTTPService/getMVLPage?vversion_platform=2&video_appid=3000010";
    const string CoverUrl="https://pbaccess.video.qq.com/trpc.universal_backend_service.union_extra_data.UnionExtraData/FillUnionInfo?video_appid=3000010&vversion_platform=2&vversion_name=8.2.95";
    const string SearchUrl="https://pbaccess.video.qq.com/trpc.videosearch.mobile_search.MultiTerminalSearch/MbSearch?vversion_platform=2";
    static readonly JavaScriptSerializer Json=new JavaScriptSerializer{MaxJsonLength=4194304};
    static readonly Regex IdPattern=new Regex("^[A-Za-z0-9]{15}$",RegexOptions.CultureInvariant);
    static readonly Regex VideoPattern=new Regex("^[A-Za-z0-9]{11}$",RegexOptions.CultureInvariant);
    static Dictionary<string,object> Map(object value){return value as Dictionary<string,object> ?? new Dictionary<string,object>();}
    static IEnumerable<object> Items(object value){return value as IEnumerable<object> ?? Enumerable.Empty<object>();}
    static object Get(Dictionary<string,object> row,string key){object value;return row.TryGetValue(key,out value)?value:null;}
    static string String(object value){return value==null?"":Convert.ToString(value);}
    static bool Flag(object value){return value is bool && (bool)value;}
    static int Count(Dictionary<string,object> row){
        foreach(string key in new[]{"episode_all","episode_count","episode_cnt"}){
            int count;if(Int32.TryParse(String(Get(row,key)),out count)&&count>0)return count;
        }
        object label=Get(row,"latest_mark_label");
        if(label is string && Regex.IsMatch((string)label,@"^\s*[\[{]")){
            try{label=Json.DeserializeObject((string)label);}
            catch(ArgumentException){label=null;}
            catch(InvalidOperationException){label=null;}
        }
        return LabelCount(label,0);
    }
    static int LabelCount(object value,int depth){
        if(value==null||depth>8)return 0;
        if(value is string){
            string text=(string)value;
            if(Regex.IsMatch(text,"预告|預告|花絮|片花"))return 0;
            var match=Regex.Match(text,@"(?<!\d)([1-9]\d{0,4})\s*(?:集|话|話)");
            return match.Success?int.Parse(match.Groups[1].Value):0;
        }
        var map=value as Dictionary<string,object>;
        var children=map==null?Items(value):map.Where(pair=>pair.Key=="text"||!(pair.Value is string)).Select(pair=>pair.Value);
        foreach(var child in children.Take(100)){
            int count=LabelCount(child,depth+1);
            if(count>0)return count;
        }
        return 0;
    }
    static Dictionary<string,object> Post(string url,Dictionary<string,object> body){
        byte[] payload=Encoding.UTF8.GetBytes(Json.Serialize(body));
        var request=(HttpWebRequest)WebRequest.Create(url);
        request.Method="POST";request.ContentType="application/json";request.Accept="application/json";
        request.UserAgent="Mozilla/5.0";request.Referer="https://v.qq.com/";
        request.Headers["Origin"]="https://v.qq.com";
        request.Timeout=request.ReadWriteTimeout=20000;request.AllowAutoRedirect=false;
        request.ContentLength=payload.Length;
        using(var stream=request.GetRequestStream())stream.Write(payload,0,payload.Length);
        using(var response=(HttpWebResponse)request.GetResponse())
        using(var stream=response.GetResponseStream())
        using(var memory=new MemoryStream()){
            byte[] buffer=new byte[16384];int size;
            while((size=stream.Read(buffer,0,buffer.Length))>0){
                if(memory.Length+size>4194304)throw new IOException("Danh mục Huolong vượt giới hạn 4 MiB.");
                memory.Write(buffer,0,size);
            }
            var root=Map(Json.DeserializeObject(Encoding.UTF8.GetString(memory.ToArray())));
            if(String(Get(root,"ret"))!="0")throw new IOException("Tencent chưa trả danh mục Huolong hợp lệ.");
            var data=Map(Get(root,"data"));return data.Count>0?data:root;
        }
    }
    internal static HuolongPage Browse(int page,string genre=""){
        if(page<1||page>10)throw new ArgumentOutOfRangeException("page");
        if(!new[]{"","1","2","3","4","5"}.Contains(genre))throw new ArgumentException("Thể loại Huolong không hợp lệ.");
        var result=new HuolongPage();var seen=new HashSet<string>(StringComparer.Ordinal);
        Dictionary<string,object> context=null;bool more=true;
        int target=page*16,attempt=0;
        while(more&&seen.Count<target&&attempt++<20){
            var parameters=new Dictionary<string,object>{{"page_id","channel_list"},{"page_type","operation"},
                {"channel_id","120178"},{"filter_params",genre.Length==0?"":"itype="+genre}};
            var body=new Dictionary<string,object>{{"page_params",parameters}};
            if(context!=null)body["page_context"]=context;
            var data=Post(CatalogUrl,body);
            var modules=Map(Get(data,"modules"));var normal=Map(Get(modules,"normal"));
            var cards=Items(Get(normal,"cards")).ToList();
            if(cards.Count==0)break;
            foreach(var card in cards){
                var children=Map(Get(Map(card),"children_list"));var posters=Map(Get(children,"poster_card"));
                foreach(var posterValue in Items(Get(posters,"cards"))){
                    var poster=Map(posterValue);var values=Map(Get(poster,"params"));
                    string id=String(Get(values,"cid"));if(!IdPattern.IsMatch(id)||!seen.Add(id))continue;
                    string title=String(Get(values,"title"));if(title.Length==0)title=String(Get(poster,"title"));
                    if(title.Length==0)continue;
                    string cover=String(Get(values,"new_pic_vt"));if(cover.Length==0)cover=String(Get(values,"new_pic_hz"));
                    string first=String(Get(values,"first_vid"));if(!VideoPattern.IsMatch(first))first="";
                    result.Series.Add(new HuolongSeries{Id=id,Title=title,Cover=cover,Episodes=Count(values),
                        Address="https://m.manju.v.qq.com/z/kairos/share/index.html?cid="+id+"&vid="+first});
                }
            }
            var next=Map(Get(data,"page_context"));
            more=Flag(Get(data,"has_next_page"))&&next.Count>0&&
                (context==null||Json.Serialize(context)!=Json.Serialize(next));
            context=next;
        }
        result.HasNext=page<10&&(result.Series.Count>target||more);
        result.Series.RemoveRange(0,Math.Min((page-1)*16,result.Series.Count));
        if(result.Series.Count>16)result.Series.RemoveRange(16,result.Series.Count-16);
        var missing=result.Series.Where(s=>s.Episodes==0).ToArray();
        if(missing.Length>0){
            try{
                var info=Post(CoverUrl,new Dictionary<string,object>{{"cids",missing.Select(s=>s.Id).ToArray()},{"appid","10001"}});
                var covers=Map(Get(info,"cover_infos"));
                foreach(var series in missing)
                    series.Episodes=VideoIds(Map(Get(covers,series.Id))).Length;
            }catch(WebException){}catch(IOException){}
        }
        return result;
    }
    static string[] VideoIds(Dictionary<string,object> row){
        return Items(Get(row,"video_ids")).Select(String).Where(vid=>VideoPattern.IsMatch(vid)).Distinct().ToArray();
    }
    internal static List<string> EpisodeLinks(string id){
        if(!IdPattern.IsMatch(id))throw new ArgumentException("Mã bộ Huolong không hợp lệ.");
        var data=Post(CoverUrl,new Dictionary<string,object>{{"cids",new[]{id}},{"appid","10001"}});
        var coverInfo=Map(Get(Map(Get(data,"cover_infos")),id));
        var links=new List<string>();
        foreach(var vid in VideoIds(coverInfo))links.Add("https://v.qq.com/x/cover/"+id+"/"+vid+".html");
        if(links.Count==0)throw new IOException("Tencent chưa trả danh sách tập Huolong cho bộ này.");
        return links;
    }
    static void CollectIds(object value,List<string> ids,ref int visited){
        if(value==null||visited++>3000||ids.Count>=30)return;
        var row=value as Dictionary<string,object>;
        if(row!=null){
            var doc=Map(Get(row,"doc"));string cid=String(Get(doc,"id"));
            if(String(Get(doc,"dataType"))=="2"&&IdPattern.IsMatch(cid)&&!ids.Contains(cid))ids.Add(cid);
            foreach(string key in new[]{"areaBoxList","itemList","nestedDocs","nestedBoxes","richDocs"})
                foreach(var child in Items(Get(row,key)))CollectIds(child,ids,ref visited);
        }
    }
    static string TitleKey(string text){
        return new string(text.Where(char.IsLetterOrDigit).Select(char.ToLowerInvariant).ToArray());
    }
    static List<string> SearchIds(int page,string query){
        var ids=new List<string>();
        var body=new Dictionary<string,object>{{"query",query},{"pagenum",page-1},{"pagesize",30},
            {"pageIndex",0},{"queryFrom",page==1?0:3},{"filterValue",""},{"version","26022601"},
            {"clientType",2},{"uuid",Guid.NewGuid().ToString("N")},{"retry",0},{"featureList",new[]{
                "DEFAULT_FEFEATURE","PC_SHORT_VIDEOS_WATERFALL","PC_WANT_EPISODE_V2","PC_WANT_EPISODE","RECOMMEND_AI_QUERY"}}};
        var data=Post(SearchUrl,body);int visited=0;
        CollectIds(data,ids,ref visited);
        if(Get(data,"areaBoxList")==null&&Get(data,"normalList")==null)
            throw new IOException("Tencent chưa trả được danh sách tìm kiếm Huolong.");
        return ids;
    }
    static void AddCovers(HuolongPage result,List<string> ids,string term){
        if(ids.Count==0)return;
        var details=Post(CoverUrl,new Dictionary<string,object>{{"cids",ids.ToArray()},{"appid","10001"}});
        var covers=Map(Get(details,"cover_infos"));
        foreach(string id in ids){
            var row=Map(Get(covers,id));string title=String(Get(row,"title"));if(title.Length==0)continue;
            if(term!=null){
                // MbSearch includes recommendations, commentary and other Tencent channels.
                if(!TitleKey(title).Contains(term))continue;
                var categories=Items(Get(row,"category_map")).Select(String);
                if(!categories.Contains("11882"))continue;
                // Approximation for numbered compilation/volume editions in mixed results.
                if(Regex.IsMatch(title,@"\d+.+(?:合集|[（(][上中下][）)])$"))continue;
            }
            string cover=String(Get(row,"new_pic_vt"));if(cover.Length==0)cover=String(Get(row,"big_horizontal_pic_url"));
            var vids=VideoIds(row);
            if(vids.Length==0)continue;
            result.Series.Add(new HuolongSeries{Id=id,Title=title,Cover=cover,Episodes=vids.Length,
                Address="https://m.manju.v.qq.com/z/kairos/share/index.html?cid="+id+"&vid="+vids[0]});
        }
    }

    internal static HuolongPage Search(int page,string query){
        if(page<1||page>10)throw new ArgumentOutOfRangeException("page");
        query=(query??"").Trim();
        var result=new HuolongPage();
        var direct=Regex.Match(query,@"(?:^|cid=|/cover/)([a-zA-Z0-9]{15})(?:$|[/?&#\s])");
        if(direct.Success){
            AddCovers(result,new List<string>{direct.Groups[1].Value},null);
            return result;
        }
        string term=TitleKey(query);
        if(term.Length==0)return result;
        var seen=new HashSet<string>();
        for(int i=1;i<=10&&result.Series.Count<=page*16;i++){
            var ids=SearchIds(i,query).Where(seen.Add).ToList();
            if(ids.Count==0)break;
            int before=result.Series.Count;
            AddCovers(result,ids,term);
            if(ids.Count<30||before==result.Series.Count)break;
        }
        // A full channel title may be missing from the search response.
        if(result.Series.Count==0){
            try {
                result.Series.AddRange(Browse(1).Series.Where(row=>TitleKey(row.Title)==term));
            }catch(WebException){}catch(IOException){}
        }
        result.HasNext=page<10&&result.Series.Count>page*16;
        result.Series.RemoveRange(0,Math.Min((page-1)*16,result.Series.Count));
        if(result.Series.Count>16)result.Series.RemoveRange(16,result.Series.Count-16);
        return result;
    }
}
