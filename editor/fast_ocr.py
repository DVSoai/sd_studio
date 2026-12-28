"""Local burned-in subtitle scanner. Runs in a separate process from Qt."""
import json
import re
import sys
from pathlib import Path
from collections import Counter

def scan(video):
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
            x=np.flatnonzero(band.sum(axis=0)>=max(1,size*.14))
            for run in np.split(x,np.flatnonzero(np.diff(x)>size*.92)+1):
                if len(run)<size*.65 or not run[0]<=center<=run[-1]:continue
                radius=min(center-run[0],run[-1]-center+1)
                if radius<size*.35:continue
                if abs(run[0]+run[-1]-w)>size*2.6 and radius<size:continue
                if mask[top:bt,center-radius:center+radius].mean()<.17:continue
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
        if current:group.append((now,*current))
    cap.release()
    return rows

if __name__=="__main__":
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"bin/Release/ComicOCR/ocrdeps"))
    Path(sys.argv[2]).write_text(json.dumps(scan(sys.argv[1]),ensure_ascii=False),"utf8")
