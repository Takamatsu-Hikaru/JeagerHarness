"""Check the accepted local edit against the saved native head baseline."""
from pathlib import Path
import bpy,sys,json,hashlib
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from face_features import features

root=Path(sys.argv[sys.argv.index('--')+1]);baseline=root/'face-detail/baseline/head-study.blend'
candidate=root/'face-detail/accepted/head-candidate.blend'
def read(path):
    bpy.ops.wm.open_mainfile(filepath=str(path));bpy.context.view_layer.update();result={}
    h=bpy.data.objects['HEAD_sculpture']
    for o in [h,*h.children_recursive]:
        item={'parent':o.parent.name if o.parent else None,'matrix':np.array(o.matrix_local).tolist()}
        if o.type in ('MESH','CURVE'):
            ev=o.evaluated_get(bpy.context.evaluated_depsgraph_get());m=ev.to_mesh()
            xyz=np.array([v.co[:] for v in m.vertices],dtype=np.float32)
            item['geometry']=hashlib.sha256(xyz.tobytes()+str([tuple(p.vertices) for p in m.polygons]).encode()).hexdigest()
            ev.to_mesh_clear()
        result[o.name]=item
    face=bpy.data.objects['FACE_continuous_cast_sculpt']
    return result,np.array([v.co[:] for v in face.data.vertices])
old,oldface=read(baseline);new,newface=read(candidate)
changed=[n for n in old.keys()|new.keys() if old.get(n)!=new.get(n)]
# Candidate samples retain every original boundary point at doubled row/column.
ids=[(j,i) for j in range(161) for i in range(97) if j in (0,160) or i in (0,96)]
delta=max(float(np.linalg.norm(oldface[j*97+i]-newface[(j*2)*193+i*2])) for j,i in ids)
amount=[]
for base in (True,False):
    m=[features(float(x),float(z),base)[1] for x in np.linspace(-4.7,4.7,95) for z in np.linspace(5,8,121)]
    amount.append({'maximum_outward_lip_mm':max(0.,-min(m)),'maximum_mouth_recess_mm':max(m)})
result={'changed_head_objects':changed,'protected_boundary_max_displacement_mm':delta,
    'baseline_relief':amount[0],'candidate_relief':amount[1],
    'scope':'evaluated geometry and local matrices for every head object; original face boundary samples retained in denser control grid',
    'pass':changed==['FACE_continuous_cast_sculpt'] and delta<1e-5}
(root/'face-detail/preservation.json').write_text(json.dumps(result,indent=2))
print(json.dumps(result))
if not result['pass']:raise RuntimeError('Unexpected changes outside facial relief')
