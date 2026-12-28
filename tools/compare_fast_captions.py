"""Compare actual Fast Edit captions on their common media clock, including omissions."""
from pathlib import Path
import sys,json,csv,subprocess,re,unicodedata
from difflib import SequenceMatcher
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"editor"))
from subtitle_tracks import parse_srt
from verify_fast_export import inspect_video


def normalized(t):
    return " ".join(re.findall(r"\w+",unicodedata.normalize("NFC",t).casefold()))


def score(a,b):
    return round(SequenceMatcher(None,normalized(a).split(),normalized(b).split(),autojunk=False).ratio(),3)


def audio(path):
    raw=subprocess.check_output(["ffmpeg","-v","error","-i",str(path),"-ac","1","-ar","16000","-f","s16le","-"])
    return np.frombuffer(raw,dtype="<i2")


def level(samples,a,b):
    block=samples[a*16:b*16]
    if not len(block):return ""
    return round(10*np.log10(max(1e-10,np.mean(np.square(block,dtype=np.float64))/32768**2)),2)


def dialogue_pairs(ref, other, master, test, out):
    """Order-preserving matches by wording near the same scene, independent of overlap."""
    n,m=len(ref),len(other)
    dp=np.zeros((n+1,m+1))
    choices={}
    for i,(start,end,text) in enumerate(ref,1):
        for j,(left,right,line) in enumerate(other,1):
            dp[i,j]=max(dp[i-1,j],dp[i,j-1])
            if abs(left-start)>3000:continue
            similarity=score(text,line)
            if similarity<.55:continue
            value=dp[i-1,j-1]+similarity-.1*abs(start-left)/3000
            if value>dp[i,j]:
                dp[i,j]=value
                choices[i,j]=similarity
    pairs=[]
    i,j=n,m
    while i and j:
        if (i,j) in choices:
            a,b,t=ref[i-1]
            x,y,l=other[j-1]
            pairs.append((i,j,choices[i,j],a,x,x-a,b,y,y-b,level(master,a,b),level(test,x,y),t,l))
            i-=1
            j-=1
        elif dp[i-1,j]>=dp[i,j-1]:i-=1
        else:j-=1
    with out.open("w",encoding="utf-8-sig",newline="") as f:
        writer=csv.writer(f)
        writer.writerow(["Rinachi","SD","Trùng từ","Đầu R","Đầu SD","Δ đầu ms","Cuối R","Cuối SD","Δ cuối ms","R dBFS","SD dBFS","Lời R","Lời SD"])
        writer.writerows(reversed(pairs))
    return dict(count=len(pairs),median_similarity=float(np.median([p[2] for p in pairs])) if pairs else None,median_abs_ms=[float(np.median([abs(row[k]) for row in pairs])) for k in (5,8)] if pairs else None)


def compare(ref,other,master,test,out):
    with out.open("w",encoding="utf-8-sig",newline="") as f:
        writer=csv.writer(f)
        writer.writerow(["STT","Đầu ms","Cuối ms","Nội dung","dBFS bản phối","STT giao nhau","Đầu đối chiếu ms","Cuối đối chiếu ms","Nội dung đối chiếu","dBFS đối chiếu cùng khoảng","Chênh đầu ms","Chênh cuối ms","Trùng từ 0–1"])
        matched=identical=0
        deltas=[]
        for i,(a,b,t) in enumerate(ref,1):
            hits=[(j,x,y,s) for j,(x,y,s) in enumerate(other,1) if min(y,b)>max(x,a) and
                  (min(y,b)-max(x,a))>=0.25*min(b-a,y-x)]
            row=[i,a,b,t,level(master,a,b)]
            if hits:
                matched+=1
                x=hits[0][1]
                y=hits[-1][2]
                text=" ".join(h[3] for h in hits)
                same=score(t,text)
                identical+=int(same==1)
                row.extend([",".join(str(h[0]) for h in hits),x,y,text,level(test,a,b),x-a,y-b,same])
                if len(hits)==1:deltas.append([abs(x-a),abs(y-b)])
            else:row.extend(["","","","",level(test,a,b),"","",""])
            writer.writerow(row)
    return dict(count=len(ref),words=sum(len(t.split()) for _,_,t in ref),matched=matched,exact=identical,
                single_overlap=len(deltas),median_abs_ms=np.median(deltas,axis=0).tolist() if deltas else None,
                coverage_s=sum(b-a for a,b,_ in ref)/1000)


if __name__=="__main__":
    doc,original,sd,output=map(Path,sys.argv[1:])
    output.mkdir(parents=True,exist_ok=True)
    d=json.loads(doc.read_text("utf-8-sig"))
    cues=next(o["cues"] for o in d["objects"] if o["kind"]=="captions")
    r=[(round(c["start"]*1000),round(c["end"]*1000),c["text"]) for c in cues]
    screen=parse_srt(sd.parent/"Fast Edit.srt")
    spoken=sd.parent/"spoken.srt"
    timing=sd.parent/".review-timing.json"
    if timing.is_file():
        spans=json.loads(timing.read_text("utf8"))
        prose=re.split(r"\n\s*\n",(sd.parent/"Loi-dan.txt").read_text("utf-8-sig").strip())
        if len(spans)!=len(prose):raise ValueError("Mốc và lời dẫn lệch số phần")
        s=[(x,y,t) for (x,y,*_),t in zip(spans,prose)]
    else:
        s=parse_srt(spoken)

    video=sd.parent.parent/"film - Fast Edit.mp4"
    a,b=audio(original),audio(video)
    data=dict(rinachi=compare(r,s,a,b,output/"Rinachi.csv"),sd=compare(s,r,b,a,output/"SD.csv"))
    data["display_cues"]=len(screen)
    data["comparison_source"]="review parts" if timing.is_file() else spoken.name
    if timing.is_file():
        paired=list(zip(r,s))
        data["part_count_matched"]=len(r)==len(s)
        data["part_similarity"]=[score(t,u) for (_,_,t),(_,_,u) in paired] if len(r)==len(s) else []
        data["unmatched"]={"rinachi":max(0,len(r)-len(s)),"sd":max(0,len(s)-len(r))}
        if len(r)==len(spans)==len(prose):
            with (output/"Review-parts.csv").open("w",encoding="utf-8-sig",newline="") as f:
                writer=csv.writer(f)
                writer.writerow(["Phần","Bắt đầu Rinachi ms","Kết thúc Rinachi ms","Bắt đầu SD ms","Kết thúc SD ms",
                    "Chênh đầu ms","Chênh cuối ms","Rinachi dBFS","SD dBFS","Lời Rinachi","Lời SD"])
                for i,((x,y,ref),(left,right,*_),words) in enumerate(zip(r,spans,prose),1):
                    writer.writerow([i,x,y,left,right,left-x,right-y,level(a,x,y),level(b,left,right),ref,words])
    else:
        units=s
        data["wording_pairs"]=dialogue_pairs(r,s,a,b,output/"Dialogue.csv")
        data["unmatched"]={"rinachi":len(r)-data["wording_pairs"]["count"],"sd":len(units)-data["wording_pairs"]["count"]}
    data["videos"]=[inspect_video(p) for p in (original,video)]
    for k,units,v in zip(("rinachi","sd"),(r,s),data["videos"]):
        text=" ".join(t for _,_,t in units)
        duration=round(float(next(x for x in v["streams"] if x["codec_type"]=="video")["duration"])*1000)
        info=data[k]
        info.pop("median_abs_ms",None)
        info.update(last_ms=units[-1][1],spoken_ms=sum(b-a for a,b,_ in units),
                    planned_ms=duration,unvoiced_tail_ms=max(0,duration-units[-1][1]),
                    han=len(re.findall(r"[\u4e00-\u9fff]",text)),
                    flags=re.findall(r"\b(?:hoàng thượng|họa hứa niên|hoắc hứa niên|tổ minh|phàm thành|solanya|giá giá|i['’]m coming)\b",text,re.I))
    (output/"metrics.json").write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf8")
    print(data["rinachi"],data["sd"],[(v["LUFS"],v["true_peak"]) for v in data["videos"]])
