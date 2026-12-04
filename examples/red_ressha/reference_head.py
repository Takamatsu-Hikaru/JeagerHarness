"""Fit and lock a photographic camera; render the actual head through the harness.

Landmarks are manually read from photo 11. Residuals include geometry and manual
annotation error; this is a comparison view, not measured camera calibration.
"""
import json,math,sys
from pathlib import Path
from mechharness.runtime import Runtime

root=Path(sys.argv[1]);blend=Path(sys.argv[2]);rt=Runtime(root)
refs=json.loads((root/'references.json').read_text(encoding='utf-8'))['references']
ref=next(r for r in refs if r['image_number']==11)['reference_path']
points=[[-12.4,-6.3,32],[12.4,-6.3,32],[0,-9.3,36.2],[-5.5,-10.55,24.4],[5.5,-10.55,24.4],
        [-12.2,-13,17],[12.2,-13,17],[0,-10.6,.3],[-17.5,-13.7,32],[17.5,-13.7,32]]
image=[[275,462],[651,474],[460,379],[384,548],[549,548],[282,694],[648,698],[470,942],[98,427],[791,435]]
spec={'reference_path':ref,'world_points':[[a*.01 for a in p] for p in points],'image_points':image,
      'initial_camera':{'rotation_vector':[math.pi/2,0,0],'translation':[-.025,.225,.65],'focal_px':900},
      'holdout_world_points':[[0,-.1303,.086],[-.055,-.1203,.145],[.055,-.1203,.145]],
      'holdout_image_points':[[465,806],[366,740],[571,743]]}
fit=rt.reference('fit',spec)
(root/'head-photo-fit.json').write_text(json.dumps(fit,indent=2),encoding='utf-8')
if not fit['ok']:raise RuntimeError(fit)
camera=fit['result']['camera_path']
render=rt.refine('render',{'blend_path':str(blend),'camera_path':camera})
(root/'head-photo-render.json').write_text(json.dumps(render,indent=2),encoding='utf-8')
if not render['ok']:raise RuntimeError(render)
compare=rt.reference('compare',{'reference_path':ref,'render_path':render['result']['render_path'],'camera_path':camera,'crop':[30,340,900,990]})
(root/'head-photo-comparison.json').write_text(json.dumps(compare,indent=2),encoding='utf-8')
print(json.dumps({'fit':fit['result'],'compare':compare['result']},indent=2))
