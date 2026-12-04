"""Frozen reference patch comparison; material area and full lip envelope."""
from pathlib import Path
import cv2,numpy as np,json,sys,hashlib
folder=Path(sys.argv[1]);specpath=Path(__file__).with_name('face_patch_reference.json');spec=json.loads(specpath.read_text())
ref=cv2.imread(spec['reference']);h,w=ref.shape[:2];results={}
for name,s in spec['regions'].items():
    target=np.zeros((h,w),np.uint8);cv2.fillPoly(target,[np.array(s['polygon'],np.int32)],255)
    pred=cv2.imread(str(folder/(name+'-mask.png')),0)>127;truth=target>127
    if 'evaluation_roi_xyxy' in s:
        x0,y0,x1,y1=s['evaluation_roi_xyxy'];roi=np.zeros((h,w),bool);roi[y0:y1,x0:x1]=True;pred&=roi;truth&=roi
    results[name]={'iou':float((pred&truth).sum()/(pred|truth).sum()),'reference_pixels':int(truth.sum()),'model_pixels':int(pred.sum())}
    overlay=ref.copy();overlay[truth&~pred]=(50,220,50);overlay[pred&~truth]=(220,50,220);overlay[truth&pred]=(200,200,240)
    cv2.imwrite(str(folder/(name+'-overlay.png')),overlay[740:985,300:630]);cv2.imwrite(str(folder/(name+'-reference.png')),target)
(folder/'patch-metrics.json').write_text(json.dumps({'regions':results,'annotation_sha256':hashlib.sha256(specpath.read_bytes()).hexdigest(),'scope':'2D region correspondence, no depth or aesthetic score; lip-envelope threshold fixed 0.012 mm'},indent=2));print(results)
