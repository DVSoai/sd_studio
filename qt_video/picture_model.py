"""Layer operations and non-destructive colour processing for the Qt photo editor."""
from dataclasses import dataclass, replace
from collections import deque
import numpy as np
from PySide6.QtCore import Qt, QPoint, QRect, QSize, QRectF
from PySide6.QtGui import (QColor,QFont,QFontMetricsF,QImage,QPainter,QPainterPath,QPen,QTransform)

FILTERS=("Gốc","Sống động","Điện ảnh","Ấm áp","Lạnh","Đen trắng","Hoài cổ","Tương phản cao")
BLENDS=("Bình thường","Nhân màu","Làm sáng","Phủ lớp")
MODES=(QPainter.CompositionMode_SourceOver,QPainter.CompositionMode_Multiply,
       QPainter.CompositionMode_Screen,QPainter.CompositionMode_Overlay)
ZERO=(0,0,0,0,0)

def blank(size,color=Qt.transparent):
    im=QImage(size,QImage.Format_ARGB32_Premultiplied)
    if im.isNull():raise ValueError("Không đủ bộ nhớ tạo ảnh.")
    im.fill(color)
    return im

def rgba(im):
    return np.frombuffer(im.bits(),np.uint8).reshape(im.height(),im.width(),4)

def adjust(im,values):
    if values==ZERO:return im
    fx,light,contrast,sat,warm=values
    out=im.convertToFormat(QImage.Format_RGBA8888)
    data=rgba(out)
    for y in range(0,out.height(),128):
        block=data[y:y+128,:,:3]
        x=block.astype(np.float32)/255
        if fx==1:
            mean=x.mean(2,keepdims=True)
            x=(mean+(x-mean)*1.32-.5)*1.12+.5
        elif fx==2:
            x=(x-.5)*1.16+.5
            l=x@np.array([.2126,.7152,.0722],np.float32)
            x[:,:,0]+=(l-.35)*.09
            x[:,:,2]+=(.55-l)*.11
            x=x*.94+.03
        elif fx==3:x*=[1.1,1.03,.9]
        elif fx==4:x*=[.91,1.01,1.12]
        elif fx==5:x[:]=((x@np.array([.299,.587,.114],np.float32))[:,:,None]-.5)*1.12+.5
        elif fx==6:x=x@np.array([[.393,.769,.189],[.349,.686,.168],[.272,.534,.131]],np.float32).T
        elif fx==7:
            x=(x-.5)*1.28+.52
            mean=x.mean(2,keepdims=True)
            x=mean+(x-mean)*1.12
        x+=light/220
        x=(x-.5)*(1+contrast/100 if contrast>=0 else 1/(1-contrast/100))+.5
        if sat:
            mean=(x@np.array([.299,.587,.114],np.float32))[:,:,None]
            x=mean+(x-mean)*(1+sat/100)
        x[:,:,0]+=warm/420
        x[:,:,2]-=warm/420
        block[:]=np.clip(x*255+.5,0,255).astype(np.uint8)
    return out

def _palette(rgb):
    h,w=rgb.shape[:2]
    band=min(8,max(2,min(h,w)//24))
    edge=np.concatenate([side.reshape(-1,3) for side in
                         (rgb[:band],rgb[-band:],rgb[:,:band],rgb[:,-band:])])
    edge=edge[::max(1,len(edge)//4000)]
    colors=[np.median(edge,axis=0)]
    # Seed each cluster at the sample least represented by the current palette.
    d2=np.full(len(edge),np.inf,np.float32)
    for _ in range(4):
        np.minimum(d2,((edge-colors[-1])**2).sum(1),out=d2)
        i=d2.argmax()
        if d2[i]<260:break
        colors.append(edge[i])
    for _ in range(5):
        best=np.argmin([((edge-c)**2).sum(1) for c in colors],axis=0)
        for i in range(len(colors)):
            group=edge[best==i]
            if len(group):colors[i]=group.mean(0)
    return colors


def _distance(rgb,color):
    r,g,b=np.moveaxis(rgb-color,-1,0)
    return np.sqrt(.30*r*r+.59*g*g+.11*b*b)


def _connected(rgb,dist,seeds,limit,step):
    h,w=dist.shape
    strict=dist<=limit
    relaxed=dist<=1.48*limit
    # Horizontal/vertical edges, measured once before the flood.
    across=_distance(rgb[:,1:],rgb[:,:-1])<=step
    down=_distance(rgb[1:],rgb[:-1])<=step
    picked=np.zeros_like(strict)
    q=deque()
    for y,x in seeds:
        if strict[y,x] and not picked[y,x]:
            picked[y,x]=True
            q.append((y,x))
    while q:
        y,x=q.popleft()
        for a,b in ((y-1,x),(y+1,x),(y,x-1),(y,x+1)):
            if not (0<=a<h and 0<=b<w) or picked[a,b] or not relaxed[a,b]:continue
            if strict[a,b] or (across[y,min(x,b)] if a==y else down[min(y,a),x]):
                picked[a,b]=True
                q.append((a,b))
    return picked


def cut_background(image,point=None,tolerance=38,feather=2,connected=True):
    from PIL import Image,ImageFilter
    if image.isNull():return image.copy()
    out=image.convertToFormat(QImage.Format_RGBA8888)
    data=rgba(out)
    h,w=data.shape[:2]
    auto=point is None
    scale=min(1.,(480 if auto else 520)/max(w,h)) if auto or connected else 1.
    scaled=scale<.99
    if scaled:
        sw,sh=max(16,round(w*scale)),max(16,round(h*scale))
        rgb=np.asarray(Image.fromarray(data[:,:,:3]).resize((sw,sh),Image.Resampling.BILINEAR),np.float32)
    else:
        sw,sh=w,h
        rgb=data[:,:,:3].astype(np.float32)
    if auto:
        dist=np.full((sh,sw),np.inf,np.float32)
        for c in _palette(rgb):np.minimum(dist,_distance(rgb,c),out=dist)
        limit=max(8,min(140,tolerance))
        seeds=[(y,x) for x in range(sw) for y in (0,sh-1)]
        seeds.extend((y,x) for y in range(1,sh-1) for x in (0,sw-1))
        mask=_connected(rgb,dist,seeds,limit,max(6,limit*.38))
        if min(sw,sh)>=24:
            mask=np.asarray(Image.fromarray(mask.astype('uint8')*255).filter(ImageFilter.MedianFilter(3)))>127
    else:
        x,y=min(w-1,max(0,int(point.x()))),min(h-1,max(0,int(point.y())))
        patch=data[max(0,y-1):y+2,max(0,x-1):x+2,:3]
        color=np.median(patch.reshape(-1,3).astype(np.float32),axis=0)
        limit=max(5,min(150,tolerance))
        dist=_distance(rgb,color)
        if connected:
            seed=(min(sh-1,round(y*scale)),min(sw-1,round(x*scale))) if scaled else (y,x)
            dist[seed]=0
            mask=_connected(rgb,dist,[seed],limit,max(5,limit*.34))
        else:mask=dist<=limit
    halo=(np.asarray(Image.fromarray(mask.astype('uint8')*255).filter(ImageFilter.MaxFilter(5)))>127)&~mask
    low=max(1,limit*.78)
    high=max(low+6,limit*1.28)
    alpha=np.where(mask,0,255).astype(np.uint8)
    alpha[halo]=(np.clip((dist[halo]-low)/(high-low),0,1)*255+.5).astype(np.uint8)
    matte=Image.fromarray(alpha)
    if feather>0:matte=matte.filter(ImageFilter.GaussianBlur(max(.5,feather*.75)))
    if scaled:matte=matte.resize((w,h),Image.Resampling.BILINEAR)
    # A mask must never restore pixels already made transparent by a previous edit.
    np.minimum(data[:,:,3],np.asarray(matte),out=data[:,:,3])
    return out.convertToFormat(QImage.Format_ARGB32_Premultiplied)

def pixelate(image,r):
    r=r.intersected(image.rect())
    if min(r.width(),r.height())<4:return
    thumb=image.copy(r).scaled(max(1,r.width()//12),max(1,r.height()//12),Qt.IgnoreAspectRatio,Qt.FastTransformation)
    with QPainter(image) as p:
        p.setCompositionMode(QPainter.CompositionMode_Source)
        p.drawImage(r,thumb)

@dataclass
class Layer:
    name:str
    image:QImage
    x:int=0
    y:int=0
    text:dict|None=None
    opacity:int=100
    blend:int=0
    visible:bool=True
    locked:bool=False

    def copy(self):
        # Implicit sharing keeps unchanged layers inexpensive across undo states.
        return replace(self,image=QImage(self.image),text=None if self.text is None else self.text.copy())

    def bounds(self):
        return QRect(QPoint(self.x,self.y),self.image.size())

    def paint(self,p):
        if self.visible:
            p.save()
            p.setOpacity(self.opacity/100)
            p.setCompositionMode(MODES[self.blend])
            p.drawImage(self.x,self.y,self.image)
            p.restore()

    def render_text(self):
        d=self.text
        center=self.bounds().center()
        f=QFont(d["family"])
        f.setPixelSize(d["size"])
        f.setBold(d["bold"])
        f.setItalic(d["italic"])
        fm=QFontMetricsF(f)
        lines=d["body"].split("\n")
        width=max(fm.horizontalAdvance(line) for line in lines)
        if width>8150 or len(lines)*fm.height()>8150:raise ValueError("Chữ quá lớn, hãy giảm cỡ hoặc chia dòng.")
        path=QPainterPath()
        path.setFillRule(Qt.WindingFill)
        for i,line in enumerate(lines):
            offset=(width-fm.horizontalAdvance(line))*(.5,0,1)[d["align"]]
            path.addText(offset,i*fm.height()+fm.ascent(),f,line)
        pad=round(5+d["stroke"]+(12 if d["glow"] else 0))
        bounds=path.boundingRect().united(QRectF(0,0,width,fm.height()*len(lines))).toAlignedRect().adjusted(-pad,-pad,pad,pad)
        im=blank(bounds.size())
        with QPainter(im) as p:
            p.setRenderHint(QPainter.Antialiasing)
            p.translate(-bounds.topLeft())
            if d["box"]:p.fillRect(bounds,QColor(15,23,42,220))
            if d["glow"]:
                c=QColor(d["halo"])
                c.setAlpha(40)
                for r in range(22,1,-3):
                    p.strokePath(path,QPen(c,r,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
            if d["stroke"]:
                p.strokePath(path,QPen(QColor(d["edge"]),2*d["stroke"],Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
            p.fillPath(path,QColor(d["color"]))
        self.image=im.transformed(QTransform().rotate(d["angle"]),Qt.SmoothTransformation)
        pt=center-self.image.rect().center()
        self.x,self.y=pt.x(),pt.y()

class Document:
    def __init__(self,base):
        self.size=base.size()
        self.layers=[Layer("Ảnh gốc",base.convertToFormat(QImage.Format_ARGB32_Premultiplied))]
        self.index=0
        self.values=ZERO

    @property
    def layer(self):return self.layers[self.index]

    def copy(self):
        import copy
        clone=copy.copy(self)
        clone.layers=[layer.copy() for layer in self.layers]
        return clone

    def result(self):
        im=blank(self.size)
        with QPainter(im) as p:
            for layer in self.layers:layer.paint(p)
        return adjust(im,self.values)

    def add(self,layer):
        self.index+=1
        self.layers.insert(self.index,layer)

    def raster(self):
        layer=self.layer
        if layer.locked:raise ValueError("Mở khóa layer trước khi sửa.")
        if layer.text is not None or layer.bounds()!=QRect(QPoint(),self.size):
            frame=blank(self.size)
            with QPainter(frame) as p:p.drawImage(layer.x,layer.y,layer.image)
            layer.x=layer.y=0
            layer.text=None
            layer.image=frame
        return layer.image

    def merge(self):
        if not self.index or any(l.locked for l in self.layers[self.index-1:self.index+1]):
            raise ValueError("Cần hai layer đã mở khóa.")
        im=blank(self.size)
        with QPainter(im) as p:
            for layer in self.layers[self.index-1:self.index+1]:layer.paint(p)
        self.layers[self.index-1:self.index+1]=[Layer("Đã gộp",im)]
        self.index-=1

    def transform(self,op,arg):
        old=self.size
        new=arg.size() if op=="crop" else arg if op in ("resize","frame") else old.transposed() if op=="rotate" else old
        for l in self.layers:
            if op=="crop":
                l.x-=arg.left()
                l.y-=arg.top()
                if not l.text:
                    tmp=blank(new)
                    with QPainter(tmp) as p:p.drawImage(l.x,l.y,l.image)
                    l.image=tmp
                    l.x=l.y=0
            elif op=="resize":
                sx,sy=new.width()/old.width(),new.height()/old.height()
                l.x,l.y=round(l.x*sx),round(l.y*sy)
                if l.text:
                    pt=QPoint(l.x,l.y)
                    l.text["size"]=min(400,max(10,round(l.text["size"]*(sx+sy)/2)))
                    l.render_text()
                    l.x,l.y=pt.x(),pt.y()
                else:l.image=l.image.scaled(max(1,round(l.image.width()*sx)),max(1,round(l.image.height()*sy)),Qt.IgnoreAspectRatio,Qt.SmoothTransformation)
            elif op=="rotate":
                x,y=l.x,l.y
                if arg>0:l.x,l.y=old.height()-y-l.image.height(),x
                else:l.x,l.y=y,old.width()-x-l.image.width()
                l.image=l.image.transformed(QTransform().rotate(arg))
                if l.text:l.text["angle"]=(l.text["angle"]+arg+180)%360-180
            elif op=="flip":
                if arg:l.x=old.width()-l.x-l.image.width()
                else:l.y=old.height()-l.y-l.image.height()
                l.image=l.image.flipped(Qt.Horizontal if arg else Qt.Vertical)
                l.text=None
        self.size=QSize(new)
