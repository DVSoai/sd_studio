"""Restore only ink inside detected lines. Runs outside the Qt process."""
import asyncio
import json
import os
from pathlib import Path
import sys

here=Path(__file__).resolve().parent
sys.path.insert(0,str(here))
if len(sys.argv)==3:
    sys.path.insert(0,str(here/"ocrdeps"))
import numpy as np
import cv2


def make_mask(image,regions):
    gray=cv2.cvtColor(image,cv2.COLOR_BGR2GRAY)
    mask=np.zeros_like(gray)
    height,width=gray.shape
    for lines in regions:
        for x,y,w,h in lines:
            left,top=max(0,x),max(0,y)
            right,bottom=min(width,x+w),min(height,y+h)
            if right<=left or bottom<=top:continue
            crop=gray[top:bottom,left:right]
            rim=np.concatenate((crop[0],crop[-1],crop[:,0],crop[:,-1]))
            level=np.median(rim)
            light=level>=128
            contrast=crop if light else 255-crop
            threshold=max(64,min(215,(level if light else 255-level)-30))
            ink=(contrast<threshold).astype('uint8')
            # Reject connected illustration strokes extending past a side of the OCR box.
            count,labels,stats,_=cv2.connectedComponentsWithStats(ink)
            valid=np.ones(count,dtype='uint8')
            valid[0]=0
            for i in range(1,count):
                a,b,c,d,area=stats[i]
                if (a==0 or a+c==crop.shape[1]) and d>h*.3 and (c<w*.24 or area>w*h*.3):
                    valid[i]=0
                if c>w*.82 and d<h*.25:valid[i]=0
            strokes=cv2.dilate(valid[labels],np.ones((3,3),np.uint8))
            mask[top:bottom,left:right]|=strokes*255
    return mask


async def lama(image,mask,root,size):
    from manga_ocr_worker import configure_runtime,local_model
    configure_runtime(root if len(sys.argv)>4 else root/"runtime")
    import torch
    from manga_translator.config import InpainterConfig
    from manga_translator.inpainting.inpainting_lama_mpe import LamaMPEInpainter
    model=local_model(LamaMPEInpainter,Path(sys.argv[4]) if len(sys.argv)>4 else root/"models"/"inpainting")
    await model.load("cpu")
    try:
        with torch.inference_mode():
            restored=await model.inpaint(cv2.cvtColor(image,cv2.COLOR_BGR2RGB),mask,
                                         InpainterConfig(inpainting_precision="fp32"),size)
        return cv2.cvtColor(restored.astype(np.uint8),cv2.COLOR_RGB2BGR)
    finally:
        await model.unload()


if __name__=="__main__":
    cv2.setNumThreads(2)
    request=json.loads(Path(sys.argv[1]).read_text("utf8"))
    image=cv2.imdecode(np.fromfile(request["path"],dtype=np.uint8),cv2.IMREAD_COLOR)
    if image is None:raise ValueError("Invalid image")
    mask=make_mask(image,request["regions"])
    if len(sys.argv)>3 and mask.any():
        os.environ.update(HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",TORCH_FORCE_WEIGHTS_ONLY_LOAD="1")
        out=asyncio.run(lama(image,mask,Path(sys.argv[3]),request.get("size",1024)))
    else:
        out=cv2.inpaint(image,mask,3,cv2.INPAINT_NS)
    out[mask==0]=image[mask==0]
    ok,buf=cv2.imencode(".png",out)
    if not ok:raise OSError("PNG")
    buf.tofile(sys.argv[2])
