"""Manual photographic annotation and a fixed-focal camera hypothesis.

Coordinates are inspectable approximations, not scanner ground truth.
This camera is frozen for subsequent model versions.
"""
from pathlib import Path
import sys,json,math
from PIL import Image,ImageDraw
from mechharness.runtime import Runtime

root=Path(sys.argv[1]);out=root/'validation';out.mkdir(exist_ok=True)
refs=json.loads((root/'references.json').read_text(encoding='utf-8'))['references']
ref=next(r for r in refs if r['image_number']==11)
points=[[-12.4,-6.3,32],[12.4,-6.3,32],[0,-9.3,36.2],[-5.5,-10.55,24.4],[5.5,-10.55,24.4],
        [-12.2,-13,17],[12.2,-13,17],[0,-10.6,.3],[-17.5,-13.7,32],[17.5,-13.7,32]]
pixels=[[275,462],[651,474],[468,379],[384,548],[549,548],[282,694],[648,698],[470,950],[98,427],[791,435]]
holdout=[[0,-.1303,.086],[-.055,-.1203,.145],[.055,-.1203,.145]]
hp=[[465,806],[366,740],[571,743]]
spec={'reference_path':ref['reference_path'],'world_points':[[a*.01 for a in p] for p in points],
      'image_points':pixels,'focal_px':1600,
      'initial_camera':{'rotation_vector':[math.pi/2,0,0],'translation':[-.025,.18,1.15],'focal_px':1600},
      'holdout_world_points':holdout,'holdout_image_points':hp}
rt=Runtime(root);fit=rt.reference('fit',spec)
if not fit['ok']:raise RuntimeError(fit)
poly=[(58,923),(56,791),(70,415),(94,391),(134,396),(183,447),(209,599),(257,600),
      (273,485),(270,449),(288,388),(308,370),(439,373),(448,364),(489,370),(496,382),
      (616,382),(638,395),(654,434),(659,478),(686,599),(716,601),(737,464),(791,407),
      (829,443),(849,789),(855,914),(824,935),(750,923),(722,894),(718,700),(696,700),
      (697,947),(590,949),(514,959),(424,959),(351,951),(222,951),(217,877),(194,876),(182,920),(110,936)]
mask=Image.new('L',(ref['width'],ref['height']));ImageDraw.Draw(mask).polygon(poly,fill=255)
mask.save(out/'head-reference-mask.png')
img=Image.open(ref['reference_png']).convert('RGB');draw=ImageDraw.Draw(img)
draw.line(poly+[poly[0]],fill='#21e6ce',width=3)
for i,(x,y) in enumerate(pixels):draw.ellipse((x-5,y-5,x+5,y+5),fill='#ffb329');draw.text((x+6,y),str(i),fill='#ffb329')
img.save(out/'head-reference-annotation.png')
result={'reference':ref,'fit':fit,'camera_path':fit['result']['camera_path'],
        'mask':str(out/'head-reference-mask.png'),'outline_polygon':poly,'fit_spec':spec,
        'scope':'Photo 11 head outline, approximate hand annotation; camera assumes focal=1600px; no texture/likeness aggregate score.'}
(out/'head-registration.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(fit['result'],indent=2))
