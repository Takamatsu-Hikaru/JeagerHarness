"""A protected local muzzle edit, evaluated with the saved front camera."""
from pathlib import Path
import sys,json
from mechharness.runtime import Runtime
root=Path(sys.argv[1]);rt=Runtime(root);base=root/'head-v4'/'head-study.blend'
spec={'blend_path':str(base),'object_name':'FACE_continuous_cast_sculpt','center':[0,-12,6.5],
      'radius':5,'delta':[0,-.4,.15],'protect_group':'silhouette_and_mounts'}
move=rt.refine('move',spec)
if not move['ok']:raise RuntimeError(move)
camera=str(root/'head-v4'/'head-camera.json')
before=rt.refine('render',{'blend_path':str(base),'camera_path':camera})
after=rt.refine('render',{'blend_path':move['result']['candidate_path'],'camera_path':camera})
compare=rt.reference('compare',{'reference_path':before['result']['render_path'],'render_path':after['result']['render_path'],'camera_path':camera,'crop':[320,660,570,380]})
(root/'head-refinement-trial.json').write_text(json.dumps({'move':move,'before':before,'after':after,'comparison':compare},indent=2),encoding='utf-8')
print(json.dumps({'move':move['result'],'comparison':compare['result']},indent=2))
