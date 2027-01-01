"""Local burned-in subtitle scanner. Runs in a separate process from Qt."""
import json
import re
import sys
from pathlib import Path
from collections import Counter

SURNAMES=frozenset("汪翁宫赖欧毛龚贾颜武郝韦滕蒙樊赵钱孙李周吴郑王冯陈褚卫蒋沈韩杨朱秦尤许何吕施张孔曹严华金魏陶姜戚谢邹喻柏水窦章云苏潘葛奚范彭郎鲁韦昌马苗凤花方俞任袁柳唐罗薛伍余米贝姚孟顾尹江钟徐邱高夏蔡田胡霍万卢莫房董丁陆林邓曾肖程傅戴宋叶崔郭刘梁甘白龙萧侯卓楚段易黎乔方于温任杜穆路陆冉阮齐萧舒凌唐贺殷顾梅邵尉蓝季欧石季景苏谭卢")

def scan(video,flip_x=False,flip_y=False):
    import cv2
    import numpy as np
    from rapidocr_onnxruntime import RapidOCR
    cv2.setNumThreads(1)
    rec=RapidOCR(intra_op_num_threads=2,inter_op_num_threads=1).text_recognizer
    cap=cv2.VideoCapture(str(video))
    fps=cap.get(cv2.CAP_PROP_FPS)
    if not 1<=fps<=240:raise ValueError("FPS")
    step=max(1,round(fps/4))
    width=int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height=int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    scale=min(1,960/max(width,1))
    w,h=round(width*scale),round(height*scale)
    center=w//2
    bands=Counter()
    def crop(frame):
        if flip_x or flip_y:frame=cv2.flip(frame,-1 if flip_x and flip_y else 1 if flip_x else 0)
        if scale<1:frame=cv2.resize(frame,(w,h),interpolation=cv2.INTER_AREA)
        g=cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY)
        k=max(3,round(w/140))|1
        white=cv2.subtract(g,cv2.morphologyEx(g,cv2.MORPH_OPEN,np.ones((k,k),np.uint8)))
        mask=(white>40)&(g>128)
        strength=mask[:,w//3:2*w//3].sum(axis=1)
        strength[:int(h*.62)]=0
        valid=strength>max(3,w*.012,strength.max()*.31)
        edges=np.flatnonzero(np.diff(np.r_[False,valid,False])).reshape(-1,2)
        options=sorted(edges,key=lambda pair:-int(strength[slice(*pair)].sum()))
        if bands and bands.most_common(1)[0][1]>=4:
            options.insert(0,bands.most_common(1)[0][0])
        for top,bt in options:
            size=bt-top
            if not max(6,w*.012)<=size<=min(h*.14,w*.065):continue
            band=mask[top:bt]
            x=np.flatnonzero(band.sum(axis=0)>=max(1,size*.09))
            for run in np.split(x,np.flatnonzero(np.diff(x)>size*.62)+1):
                if len(run)<size*.65 or not run[0]<=center<=run[-1]:continue
                radius=min(center-run[0],run[-1]-center+1)
                if radius<size*.29:continue
                if abs(run[0]+run[-1]-w)>size*2.6 and radius<size:continue
                if mask[top:bt,center-radius:center+radius].mean()<.145:continue
                half=round((run[-1]-run[0]+1)/2+size*.36) if abs(run[0]+run[-1]-w)<size*1.75 else round(radius+size*.44)
                pad=max(2,round(size*.3))
                if top<pad or bt+pad>h or half>=center:continue
                return top,bt,g[top-pad:bt+pad,center-half:center+half],band[:,center-half:center+half]
    def read(group):
        samples=[group[i] for i in sorted({0,len(group)//2,len(group)-1})]
        images=[]
        for _,_,_,g,_ in samples:
            sharp=cv2.addWeighted(g,1.7,cv2.GaussianBlur(g,(0,0),max(1,g.shape[0]/15)),-.7,0)
            for img in [g,255-sharp,cv2.copyMakeBorder(g,0,0,3,3,cv2.BORDER_REPLICATE)]:
                out=cv2.resize(img,(round(img.shape[1]*48/img.shape[0]),48),interpolation=cv2.INTER_CUBIC)
                images.append(cv2.cvtColor(out,cv2.COLOR_GRAY2BGR))
        scores=Counter()
        peak=Counter()
        for raw,score in rec(images)[0]:
            text="".join(re.findall(r"[\u4e00-\u9fff]",raw))
            if not text or score<.32:continue
            scores[text]+=float(score)**3
            peak[text]=max(peak[text],float(score))
        if not scores:return
        best=max(scores,key=lambda s:scores[s]+peak[s]+.13*len(s))
        return [group[0][0],group[-1][0],int(group[0][1]),int(group[0][2]),best,round(peak[best],3),list(scores)]
    rows=[]
    group=[]
    index=0
    while cap.grab():
        index+=1
        if (index-1)%step:continue
        ok,frame=cap.retrieve()
        current=crop(frame) if ok else None
        now=round(1000*(index-1)/fps)
        if group:
            match=False
            if current:
                _,top,bt,_,old=group[0]
                y,z,_,new=current
                if abs(top-y)<=1 and abs(bt-z)<=1 and abs(old.shape[1]-new.shape[1])<=4:
                    a,b=max(y,top),min(z,bt)
                    n=min(old.shape[1],new.shape[1])//2
                    def region(mask,offset):
                        mid=mask.shape[1]//2
                        return mask[a-offset:b-offset,mid-n:mid+n]
                    x1,x2=region(old,top),region(new,y)
                    match=(x1&x2).sum()>.48*(x1|x2).sum()
            if not match or len(group)>24:
                if len(group)>=1:
                    row=read(group)
                    if row and (len(group)>=2 or row[5]>.61 or len(row[4])==1):
                        rows.append(row)
                        if row[5]>.68:bands[tuple(row[2:4])]+=1
                group=[]
        # A single surname may appear for just one frame between longer lines.
        if rows and now-rows[-1][1]<=360 and len(rows[-1][4])==1 and (not current or current[2].shape[1]<2*(current[1]-current[0])):
            top,bt=rows[-1][2:4]
            size=bt-top
            radius=round(size*.7)
            pad=round(size*.3)
            image=cv2.resize(frame,(w,h),interpolation=cv2.INTER_AREA)
            g=cv2.cvtColor(image[top-pad:bt+pad,center-radius:center+radius],cv2.COLOR_BGR2GRAY)
            if g.size and g.std()>24:current=(top,bt,g,g[pad:pad+size]>155)
        if current:group.append((now,*current))
    if group:
        row=read(group)
        if row:rows.append(row)
    cap.release()
    return rows


def resolve(rows,cues,limit,skip_lyrics=True,vad=None):
    """Require synchronized, recurrent captions before trusting any screen text."""
    from difflib import SequenceMatcher
    from functools import lru_cache
    try:
        from pypinyin import lazy_pinyin
    except ImportError:
        lazy_pinyin=list
    @lru_cache(maxsize=8192)
    def sound(s):
        return tuple(lazy_pinyin(re.sub(r"[^\u4e00-\u9fff]","",s)))
    if not rows or not cues:return cues,[],[]
    band=Counter((r[2],r[3]) for r in rows).most_common(1)[0][0]
    visible=[]
    for a,b,y,z,t,q,variants in rows:
        if abs(y-band[0])+abs(z-band[1])>4 or a>=limit or len(t)>65:continue
        if visible and a-visible[-1][1]<460:
            old=visible[-1]
            if old[2]==t or (min(len(t),len(old[2]))>=3 and (t in old[2] or old[2] in t or
                       SequenceMatcher(None,t,old[2]).ratio()>.69)):
                old[1]=min(b+160,limit)
                if q+.035*len(t)>old[3]+.035*len(old[2]):old[2:4]=t,q
                old[4].extend(variants)
                continue
        visible.append([max(0,a-100),min(b+160,limit),t,q,variants[:]])
    def nearby(a,b):
        return "".join(s for x,y,s in cues if y>a and x<b)
    anchors=sum(1 for a,b,t,q,_ in visible if q>=.74 and len(t)>=3 and
                SequenceMatcher(None,sound(t),sound(nearby(a,b))).find_longest_match().size>=3)
    if anchors<min(5,max(2,len(cues)//4)) or anchors<.035*len(visible):return cues,[],[]
    # Candidate names must recur in different lines, not just adjacent frames.
    grams={}
    for a,b,text,q,_ in visible:
        if q<.62:continue
        # At the start of a line, keep the whole two-syllable place name
        # preceding 之城 etc. Require two different lines with that prefix.
        if re.match(r"^[\u4e00-\u9fff]{2}之[城镇村国山]",text):
            grams.setdefault(text[:4],set()).add(text)
        for n in (2,3):
            for i in range(len(text)-n+1):
                word=text[i:i+n]
                grams.setdefault(word,set()).add(text)
    surnames=SURNAMES
    words=[]
    prefixes={word for word,lines in grams.items() if len(word)==4 and len(lines)>1}
    for word,contexts in sorted(grams.items(),key=lambda p:(-len(p[1]),-len(p[0]))):
        if len(contexts)<2 or any(word in name for name in words):continue
        if len(word)<4 and any(word in full and all(line.startswith(full) for line in contexts)
                               for full in prefixes):continue
        if ((word[0] in surnames and (len(word)==3 or word in contexts or word[-1] in "家氏少"))
            or word[-1] in "城镇巷村县府州山街国"):
            if len(set(word))>1 and word not in ("大家","国家","回家","人家","我们","什么","自己","时候","有人","今天","现在","怎么","小姐","少爷"):
                words.append(word)
    words=words[:24]
    families={w[0] for w in words if w[0] in surnames}
    def adjust(text,screen):
        for ch in sorted(families|{s for s in screen.split() if len(s)==1 and s in surnames}):
            if ch in screen:
                for i,old in enumerate(text):
                    if old!=ch and sound(old)==sound(ch) and re.match(r"[\u4e00-\u9fff]?(家|氏|老|少|先|施|两)",text[i+1:]):
                        text=text[:i]+ch+text[i+1:]
        for name in sorted(words,key=len,reverse=True):
            if name in text:continue
            n=len(name)
            for i in range(len(text)-n+1):
                token=text[i:i+n]
                if not re.fullmatch(r"[\u4e00-\u9fff]+",token):continue
                p=sound(token)
                target=sound(name)
                if len(p)!=n:continue
                seen=name in screen or (n==3 and name[1:] in screen)
                same=p==target
                close=n>=3 and p[0]==target[0] and all(x==y or (len(x)>=2 and len(y)>=2 and
                      (x.startswith(y) or y.startswith(x) or SequenceMatcher(None,x,y).ratio()>=.8)) for x,y in zip(p,target))
                if seen and (same or close):
                    text=text[:i]+name+text[i+n:]
                    break
        return text
    # Combine fragments of speech under a single clearly recognized subtitle.
    for x,y,line,q,_ in visible:
        if q<.73 or len(line)<3 or not any(w in line for w in words):continue
        idx=[i for i,(a,b,t) in enumerate(cues) if x-160<=(a+b)/2<y+100]
        if len(idx)>=2 and all(cues[i][1]-cues[i][0]<1250 for i in idx):
            left,right=idx[0],idx[-1]
            cues=cues[:left]+[(cues[left][0],cues[right][1],"".join(s for _,_,s in cues[left:right+1]))]+cues[right+1:]
    # Assign each visual line to the overlapping speech with the largest time intersection.
    buckets=[[] for _ in cues]
    extra=[]
    for a,b,t,q,v in visible:
        if q<.62 or len(t)<2:continue
        overlaps=[(min(b,y)-max(a,x),i) for i,(x,y,s) in enumerate(cues) if x<b and y>a]
        has_name=any(w in t for w in words)
        if overlaps and max(overlaps)[0]>=min(450,(b-a)*.35):
            buckets[max(overlaps)[1]].append((a,b,t,q,v))
        elif ((has_name and q>=.79) or (q>=.865 and len(t)>=5 and b-a>=700)) and (
                any(x<=b+2200 and y>=a-2200 for x,y,s in cues) or has_name):
            if overlaps:
                for _,i in overlaps:
                    x,y,_=cues[i]
                    if x<=a:a=max(a,y)
                    else:b=min(b,x)
            if b-a>=240 and t not in nearby(a-650,b+650):extra.append((a,b,t))
    result=[]
    changes=[]
    skip=set()
    # Silence on the screen alone is not a reason to drop dialogue.
    # Require several independent windows of very low speech probability.
    def unsupported(a,b):
        if not vad or not skip_lyrics or anchors<10:return False
        if any(a<y+160 and b>x-160 and q>=.55 for x,y,t,q,_ in visible):return False
        block=vad[a//32:(b+31)//32]
        if not block:return False
        if b-a>=2200 and max(block)<.18 and sum(block)/len(block)<.025:return True
        lo,hi=max(0,a//32-160),(b+31)//32+160
        context=vad[lo:hi]
        return len(context)>240 and max(context)<.55 and sum(context)/len(context)<.075 and max(block)<.47
    # Quiet, isolated commands are common in action scenes. Only remove an
    # uncaptioned passage if weak evidence persists over a sequence of lines.
    suppressed=set()
    cluster=[]
    def flush():
        if len(cluster)>=4 and cues[cluster[-1]][1]-cues[cluster[0]][0]>=7000:
            suppressed.update(cluster)
        cluster.clear()
    for i,(a,b,_) in enumerate(cues):
        if cluster and a-cues[cluster[-1]][1]>6000:flush()
        if unsupported(a,b):cluster.append(i)
        else:flush()
    flush()
    for i,(a,b,raw) in enumerate(cues):
        if i in skip:continue
        if i in suppressed:
            changes.append([a,raw,""])
            continue
        local=[r for r in visible if r[0]<b+220 and r[1]>a-220]
        evidence=" ".join(r[2] for r in local if r[3]>=.65)
        text=adjust(raw,evidence)
        candidates=buckets[i]
        if candidates:
            best=max(candidates,key=lambda r:(any(w in r[2] for w in words),r[3]+.018*len(r[2])))
            x,y,line,q,v=best
            # OCR can group consecutive subtitles. Require an independent nearby
            # reading and a matching spoken suffix before selecting a variant.
            if len(candidates)==1 and q>=.75 and len(raw)>=4 and not any(w in raw for w in words):
                alternatives={s for s in v if len(s)==len(raw) and s[-2:]==raw[-2:]
                              and any(s.startswith(w) for w in words)
                              and any(t==s and conf>=.75 and left!=x and left<=b+450 and right>=a-450
                                      for left,right,t,conf,_ in visible)}
                if len(alternatives)==1:
                    line=next(iter(alternatives))
            # Favour a confirmed surname over an inconsistent leading OCR character.
            for surname in sorted(families):
                if line and any(s.startswith(surname) for s in v) and sound(raw[:1])==sound(surname):
                    line=surname+line[1:]
                    break
            for w in words:
                if len(w)==3 and w in text and w[1:] in line and w not in line:
                    k=line.index(w[1:])
                    if k>0:line=line[:k-1]+w+line[k+2:]
            # One screen line can straddle two Whisper cues. When the first
            # already contains just the name, only repair the spoken remainder.
            # A second occurrence in the speech or on screen must survive.
            if (len(candidates)==1 and result and i>0 and not buckets[i-1]
                    and 0<=a-result[-1][1]<=450 and result[-1][1]>=x-220):
                prefix=result[-1][2]
                if prefix in words and line.startswith(prefix) and len(line)>len(prefix):
                    suffix=line[len(prefix):]
                    if (prefix not in text and sound(text)[:len(prefix)]!=sound(prefix)
                            and SequenceMatcher(None,sound(text),sound(suffix)).ratio()>=.55):
                        line=suffix
            name=any(w in line for w in words)
            if (name or q>=.84) and q>=.76 and y-x>=800 and len(candidates)==1:
                if result and result[-1][0]>=x-180 and result[-1][1]<=y and result[-1][1]<=a and not buckets[i-1]:
                    a,_,prev=result.pop()
                    raw=prev+raw
                    text=adjust(raw,evidence)
                # Whisper sometimes emits multiple tiny words for one subtitle.
                j=i
                while j+1<len(cues) and cues[j+1][1]<=y+170 and not buckets[j+1]:
                    j+=1
                    skip.add(j)
                    b=cues[j][1]
                    raw+=cues[j][2]
                    text=adjust(raw,evidence)
            ratio=SequenceMatcher(None,sound(text),sound(line)).ratio()
            fitted=(len(line)>=.65*len(text) and len(line)<=max(5,2*len(text)))
            if len(candidates)==1 and ((name and fitted and q>=.65 and (ratio>.35 or (y-x>=240 and x<=a+500)))
                or (fitted and q>=.82 and ratio>=.48 and len(line)>=4)
                or (q>=.86 and len(line)>=5 and x<=a+400 and y>=b-450 and len(line)>=len(text))):
                if not any(w in text and w not in line for w in words):
                    text=line
            if len(candidates)==1 and name and q>.75 and (y-x)>=.75*(b-a) and len(line)>=len(raw)*.65 and not any(w in text and w not in line for w in words):
                text=line
            if len(candidates)>=2 and abs(candidates[0][0]-a)<500 and abs(candidates[-1][1]-b)<520:
                combined="，".join(r[2] for r in candidates)
                if min(r[3] for r in candidates)>.75 and len(combined)>=.8*len(text) and any(w in combined for w in words):
                    text=combined
        if text!=raw:changes.append([a,raw,text])
        result.append((a,b,text))
    for a,b,t in extra:changes.append([a,"",t])
    merged=[]
    for a,b,t in sorted(result+extra):
        if merged and a<merged[-1][1]:
            a=merged[-1][1]
        if a<b:merged.append((a,b,t))
    if not merged:return cues,[],[]
    return merged,words,changes

def imported_names(rows,cues,limit):
    """Use timed, repeated screen evidence without resegmenting an imported SRT."""
    _,words,_=resolve(rows,cues,limit,False)
    # Only use a full name visible in independent lines. Never replace a
    # phrase by context alone, add missing dialogue, or repair unrelated lyrics.
    def repeated(word):
        # Alternative OCR readings of the same shot are not separate witnesses.
        sightings=[r for r in rows if r[0]<limit and r[5]>=.65 and word in r[4]]
        return any(a[4]!=b[4] and a[1]<b[0] for a in sightings for b in sightings)
    names=[w for w in words if len(w) in (3,4) and repeated(w)]
    if not names:return cues,[],[]
    try:
        from pypinyin import lazy_pinyin
    except ImportError:
        return cues,[],[]
    corrected=[]
    changes=[]
    confirmed=set()
    aliases={}
    for a,b,raw in cues:
        choices=set()
        for x,y,_,_,line,q,_ in rows:
            if q<.65 or min(b,y+160)-max(a,x-100)<200:continue
            for name in names:
                if name not in line:continue
                if name in raw:
                    confirmed.add(name)
                    continue
                left,_,right=line.partition(name)
                n=len(name)
                for k in range(len(raw)-n+1):
                    token=raw[k:k+n]
                    if not re.fullmatch(r"[\u4e00-\u9fff]+",token):continue
                    same=lazy_pinyin(token)==lazy_pinyin(name)
                    aligned=(q>=.80 and len(left)+len(right)>=2 and
                             raw[:k]==left and raw[k+n:]==right and
                             lazy_pinyin(token[0])==lazy_pinyin(name[0]))
                    if same or aligned:choices.add((k,name))
        text=raw
        if choices:
            # Multiple names can appear in one line. Reject ambiguous
            # overlaps and repeated tokens with multiple possible positions.
            spans=sorted(choices)
            if (all(i+len(first)<=j for (i,first),(j,_) in zip(spans,spans[1:]))
                    and len({name for _,name in spans})==len(spans)):
                for k,name in spans:
                    confirmed.add(name)
                    # A misheard first syllable can recur before a title. Learn
                    # only from an aligned full name, never a bare OCR glyph.
                    old=raw[k]
                    if (len(name)==3 and name[0] in SURNAMES and old not in SURNAMES
                            and lazy_pinyin(old)==lazy_pinyin(name[0])):
                        aliases.setdefault(old,set()).add(name[0])
                    text=text[:k]+name+text[k+len(name):]
        corrected.append((a,b,text))
    # Require independent evidence for the family and for the title
    # in this cue. Never rewrite arbitrary homophones across the project.
    for i,(a,b,text) in enumerate(corrected):
        raw=cues[i][2]
        match=re.match(r"^([一-鿿])(老爷子|老夫人|少爷|小姐|先生|太太|[一-鿿]两大家族)",raw)
        if match and text==raw:
            old,title=match.groups()
            candidates=aliases.get(old,set())
            if len(candidates)==1:
                family=next(iter(candidates))
                marker=title[1:] if title.endswith("两大家族") else title
                nearby=[line for x,y,_,_,line,q,_ in rows if q>=.75 and marker in line
                        and min(b,y+160)-max(a,x-100)>=150]
                if (nearby and not any(old+title in line for line in nearby)
                        and any(x<limit and q>=.8 and family+"家" in line for x,_,_,_,line,q,_ in rows)):
                    text=family+text[1:]
                    corrected[i]=(a,b,text)
        if text!=raw:changes.append([a,raw,text])
    return corrected,[w for w in names if w in confirmed],changes


def reconcile(rows,cues,limit,lyrics,vad,*,imported=False):
    if imported:
        return imported_names(rows,cues,limit)
    resolved,words,changes=resolve(rows,cues,limit,lyrics,vad)
    if all(t for _,_,t in cues):
        return resolved,words,changes
    # The worker masks manually protected lines with empty strings. Do not
    # accept merges, insertions or time shifts across those source boundaries.
    # Still allow an exact one-to-one OCR repair on every other recognized line.
    counts=Counter((a,b) for a,b,_ in cues)
    hits={(a,b):t for a,b,t in resolved if t and counts[a,b]==1}
    fixed=[(a,b,hits.get((a,b),t) if t else "") for a,b,t in cues]
    edits=[[a,old,new] for (a,_,old),(_,_,new) in zip(cues,fixed) if old!=new]
    return fixed,words,edits


def correct(video,cues,limit,folder,flip_x,flip_y,skip_lyrics,*,imported=False):
    import subprocess
    path=folder/"ocr-request.json"
    out=folder/"ocr-names.json"
    path.write_text(json.dumps([cues,limit,flip_x,flip_y,skip_lyrics,imported]),"utf8")
    try:
        subprocess.run([sys.executable,"-B","-X","utf8",__file__,str(video),str(out),str(path)],
                       stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,
                       creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0),check=True,
                       timeout=max(180,limit/1000))
        return json.loads(out.read_text("utf8"))
    finally:
        path.unlink(missing_ok=True)

if __name__=="__main__":
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"bin/Release/ComicOCR/ocrdeps"))
    rows=None
    if len(sys.argv)>3:
        cues,limit,fx,fy,lyrics,*flags=json.loads(Path(sys.argv[3]).read_text("utf8"))
        rows=scan(sys.argv[1],fx,fy)
        path=Path(sys.argv[2]).with_name("speech-vad.json")
        vad=json.loads(path.read_text("utf8")) if lyrics and path.is_file() else None
        result,words,changes=reconcile(rows,cues,limit,lyrics,vad,imported=bool(flags and flags[0]))
        rows=dict(cues=result,words=words,changes=changes,lines=len(rows))
    else:rows=scan(sys.argv[1])
    Path(sys.argv[2]).write_text(json.dumps(rows,ensure_ascii=False),"utf8")
