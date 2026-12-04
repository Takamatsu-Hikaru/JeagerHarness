"""Build-only diagnostic for hinge, connector and actual feature anchors."""
import sys,json
from pathlib import Path
import bpy
here=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(here),str(here.parents[1])]
import sr,hero_r2
sc=sr.scene.reset('l4_car01')
cam=sr.cam.make(lens=52.45)
sr.cam.set_keys(cam,json.loads((here/'cameras.json').read_text()))
hero=hero_r2.build(sc,cam)
for f,trace in json.loads((here/'hero_lines.json').read_text())['frames'].items():
    sc.frame_set(int(f))
    errs=[]
    for name,p in trace['anchors'].items():
        a=bpy.data.objects['anchor:'+name]
        u,v,_=sr.proj.project(cam,int(f),a.matrix_world.translation)
        errs.append((name,round(((u-p[0])**2+(v-p[1])**2)**.5,1)))
    print(f,errs)
print('fold markings',[(o.name,len(o.data.vertices)) for o in hero.children_recursive if o.parent and 'hinge' in o.parent.name and 'label' in o.name])
