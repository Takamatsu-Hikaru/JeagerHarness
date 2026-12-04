"""Compare actual native render to a saved manual outline through the harness."""
from pathlib import Path
import sys,json,argparse
import numpy as np
from scipy.ndimage import binary_erosion,distance_transform_edt
from PIL import Image
from mechharness.runtime import Runtime

p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('--head-dir',type=Path);p.add_argument('--output',type=Path);a=p.parse_args()
root=a.root;reg=json.loads((root/'validation/head-registration.json').read_text())
out=a.head_dir or root/'head-final';mask=Image.open(out/'head-photo11-mask-rgba.png').getchannel('A').point(lambda x:255 if x>=128 else 0)
mask.save(out/'head-photo11-mask.png')
spec={'reference_path':reg['reference']['reference_path'],'render_path':str(out/('photo11.png' if a.head_dir else 'head-photo11.png')),
      'reference_mask_path':reg['mask'],'render_mask_path':str(out/'head-photo11-mask.png'),
      'camera_path':reg['camera_path'],'crop':[25,330,870,670],
      'world_points':reg['fit_spec']['holdout_world_points'],'image_points':reg['fit_spec']['holdout_image_points']}
result=Runtime(root).reference('compare',spec)
r=np.array(Image.open(reg['mask']))>127;m=np.array(mask)>127
rb=r^binary_erosion(r);mb=m^binary_erosion(m)
chamfer=(distance_transform_edt(~rb)[mb].mean()+distance_transform_edt(~mb)[rb].mean())/2
result['manual_outline_iou']=float((r&m).sum()/(r|m).sum())
result['symmetric_outline_distance_px']=float(chamfer)
result['scope']=reg['scope'];result['annotation_tolerance_note']='Hand-read boundary uncertainty approximately 5–15 pixels; fit and held-out errors are reported separately.'
(a.output or root/'validation/head-result.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result,indent=2))
