"""Frozen manual feature masks compared with actual projected relief polygons."""
from pathlib import Path
import sys,json,hashlib
import numpy as np
from PIL import Image,ImageDraw
from scipy.ndimage import binary_erosion,distance_transform_edt
from mechharness.runtime import Runtime

root=Path(sys.argv[1]);trial=Path(sys.argv[2]);out=trial/'comparison';out.mkdir(exist_ok=True)
ann_path=Path(__file__).with_name('face_detail_reference.json');ann=json.loads(ann_path.read_text())
reg=json.loads((root/'validation/head-registration.json').read_text());rt=Runtime(root)
report={'annotation_sha256':hashlib.sha256(ann_path.read_bytes()).hexdigest(),
    'camera_path':reg['camera_path'],
    'camera_sha256':hashlib.sha256(Path(reg['camera_path']).read_bytes()).hexdigest(),
    'render_sha256':hashlib.sha256((trial/'photo11.png').read_bytes()).hexdigest(),
    'native_head_sha256':hashlib.sha256((trial/'head-candidate.blend').read_bytes()).hexdigest(),
    'uncertainty_px':ann['uncertainty_px'],'features':{}}
for name,spec in ann['features'].items():
    ref=Image.new('L',(1024,1366));ImageDraw.Draw(ref).polygon([tuple(p) for p in spec['polygon']],fill=255)
    ref_path=out/(name+'-reference-mask.png');ref.save(ref_path)
    pred=np.asarray(Image.open(trial/(name+'-geometry-mask.png')).convert('RGB')).mean(axis=2)>127
    model_path=out/(name+'-model-mask.png');Image.fromarray((pred*255).astype('uint8')).save(model_path)
    target=np.array(ref)>127;rb=target^binary_erosion(target);mb=pred^binary_erosion(pred)
    def bbox(mask):
        y,x=np.where(mask);return [int(x.min()),int(y.min()),int(x.max()),int(y.max())] if len(x) else None
    rbox,pbox=bbox(target),bbox(pred)
    distance=(distance_transform_edt(~rb)[mb].mean()+distance_transform_edt(~mb)[rb].mean())/2 if mb.any() else None
    result=rt.reference('compare',{'reference_path':reg['reference']['reference_path'],
        'render_path':str(trial/'photo11.png'),'reference_mask_path':str(ref_path),
        'render_mask_path':str(model_path),'camera_path':reg['camera_path'],
        'crop':[ann['crop'][0],ann['crop'][1],ann['crop'][2]-ann['crop'][0],ann['crop'][3]-ann['crop'][1]]})
    y,x=np.where(target);py,px=np.where(pred)
    report['features'][name]={'iou':float((target&pred).sum()/(target|pred).sum()),
        'symmetric_boundary_distance_px':float(distance) if distance is not None else None,
        'center_error_px':float(np.hypot(px.mean()-x.mean(),py.mean()-y.mean())) if len(px) else None,
        'reference_bbox_xyxy':rbox,'model_bbox_xyxy':pbox,
        'reference_area_px':int(target.sum()),'model_area_px':int(pred.sum()),
        'model_mask_sha256':hashlib.sha256(model_path.read_bytes()).hexdigest(),
        'geometry_threshold_mm':spec['geometry_threshold_mm'],'scope':spec['scope'],
        'harness_comparison':result['output_dir']}
    # Transparent measurement overlay, not a generative or photometric edit.
    overlay=Image.open(trial/'photo11.png').convert('RGBA');layer=np.zeros((1366,1024,4),dtype=np.uint8)
    layer[target]=(255,85,70,100);layer[pred]=(40,210,255,100);layer[target&pred]=(80,230,120,110)
    overlay=Image.alpha_composite(overlay,Image.fromarray(layer)).crop(tuple(ann['crop']))
    overlay.save(out/(name+'-mask-overlay.png'))
(trial/'detail-metrics.json').write_text(json.dumps(report,indent=2),encoding='utf8')
print(json.dumps(report,indent=2))
