"""Isolated OCR worker. The parent owns translation and project files."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent/"ocrdeps"))
import cv2
import numpy as np
from rapidocr_onnxruntime import RapidOCR

def analyze(path,size=1536):
    image=cv2.imdecode(np.fromfile(path,dtype=np.uint8),cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError("Unsupported image")
    cv2.setNumThreads(2)
    engine=RapidOCR(det_model_path=None,det_limit_type="max",det_limit_side_len=size,intra_op_num_threads=2,inter_op_num_threads=1)
    result,_=engine(image,use_cls=False)
    lines=[]
    for points,text,score in result or []:
        if float(score)<.53 or not text.strip():continue
        x,y,w,h=cv2.boundingRect(np.int32(points))
        lines.append(dict(text=text,words=[dict(x=x,y=y,w=w,h=h)]))
    return lines

if __name__=="__main__":
    Path(sys.argv[2]).write_text(json.dumps(analyze(sys.argv[1],int(sys.argv[3]) if len(sys.argv)>3 else 1536)),encoding="utf8")

