"""Score frozen manual masks; retain overlays and per-region errors."""
from pathlib import Path
import argparse,json,hashlib
import cv2
import numpy as np
p=argparse.ArgumentParser();p.add_argument('trial',type=Path);a=p.parse_args()
s=json.loads(Path(__file__).with_name('face_regions.json').read_text());ref=cv2.imread(s['reference']);h,w=ref.shape[:2]
detail=json.loads(Path(__file__).with_name('face_detail_reference.json').read_text())
regions=dict(s['regions'])
for name in ('nose','mouth'):regions[name]={'polygon':detail['features'][name]['polygon']}
result={}
for name,r in regions.items():
    target=np.zeros((h,w),np.uint8);cv2.fillPoly(target,[np.array(r['polygon'],np.int32)],255)
    for hole in r.get('holes',[]):cv2.fillPoly(target,[np.array(hole,np.int32)],0)
    pred=cv2.imread(str(a.trial/(name+'-mask.png')),0)>127;truth=target>0
    intersection=int((pred&truth).sum());union=int((pred|truth).sum())
    edgep=cv2.morphologyEx(pred.astype('uint8'),cv2.MORPH_GRADIENT,np.ones((3,3),np.uint8))>0
    edget=cv2.morphologyEx(truth.astype('uint8'),cv2.MORPH_GRADIENT,np.ones((3,3),np.uint8))>0
    dtp=cv2.distanceTransform((~edgep).astype('uint8'),cv2.DIST_L2,5);dtt=cv2.distanceTransform((~edget).astype('uint8'),cv2.DIST_L2,5)
    result[name]={'iou':intersection/union,'boundary_px':float((dtp[edget].mean()+dtt[edgep].mean())/2),
                  'reference_pixels':int(truth.sum()),'model_pixels':int(pred.sum())}
    overlay=ref.copy();overlay[truth&~pred]=(40,210,40);overlay[pred&~truth]=(210,40,220);overlay[truth&pred]=(220,220,240)
    x0,y0,x1,y1=s['crop'];cv2.imwrite(str(a.trial/(name+'-overlay.png')),overlay[y0:y1,x0:x1]);cv2.imwrite(str(a.trial/(name+'-reference.png')),target)
names=[n for n in regions if n!='face_outline']
out={'metric':'equal-weight IoU of 8 frozen visible feature regions; face_outline reported separately; not a calibrated 3D likeness score',
     'regions':result,'mean_feature_iou':float(np.mean([result[n]['iou'] for n in names])),
     'annotation_sha256':hashlib.sha256(Path(__file__).with_name('face_regions.json').read_bytes()).hexdigest()}
(a.trial/'metrics.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2))
