"""Actual head surface sweep and rigid carrier/panel transform checks."""
from pathlib import Path
import sys,json,math,hashlib
sys.path.insert(0,str(Path(__file__).parent))
import bpy
from mathutils import Matrix
from audit_mesh_motion import combined
from build_model import studio_camera,render
import door_mechanism as d
out=Path(sys.argv[sys.argv.index('--')+1]);out.mkdir(parents=True,exist_ok=True)
scene=bpy.context.scene
roots=[bpy.data.objects['HEAD_door_'+s] for s in ('L','R')]
groups={s:list(r.children_recursive) for s,r in zip(('L','R'),roots)}
groups['static']=[o for o in bpy.data.objects['HEAD_sculpture'].children_recursive if o.type in ('MESH','CURVE') and o not in groups['L']+groups['R']]
results=[];fixed={o.name:o.matrix_local.copy() for r in roots for o in r.children_recursive}
cases=[(i,i) for i in range(0,101,2)]+[(l,r) for l in range(0,101,20) for r in range(0,101,20) if l!=r]
for left,right in cases:
    roots[0].rotation_euler.z=math.radians(left);roots[1].rotation_euler.z=-math.radians(right);bpy.context.view_layer.update()
    meshes={k:combined(v,0) for k,v in groups.items()};hits=[]
    for a,b in [('L','R'),('L','static'),('R','static')]:
        overlap=meshes[a][0].overlap(meshes[b][0])
        if overlap:hits.append({'pair':[a,b],'objects':sorted(set((meshes[a][3][i],meshes[b][3][j]) for i,j in overlap))})
    results.append({'left_angle':left,'right_angle':right,'crossings':hits})
rigid=max(max(abs(o.matrix_local[i][j]-fixed[o.name][i][j]) for i in range(4) for j in range(4)) for r in roots for o in r.children_recursive)
report={'blend_sha256':hashlib.sha256(Path(bpy.data.filepath).read_bytes()).hexdigest(),'samples':results,
        'failed_samples':sum(bool(r['crossings']) for r in results),'rigid_panel_carrier_max_matrix_delta':rigid,
        'scope':'51 synchronous plus 30 asymmetric poses, evaluated mesh surface crossings; rigid identity check. No elastic/continuous collision claim.'}
(out/'door-check.json').write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)
if '--no-render' not in sys.argv:
    camera=studio_camera('Camera.door.action',(.7,-1.5,.62),(0,0,.18),90)
    for angle in (0,25,50,75,100):
        roots[0].rotation_euler.z=math.radians(angle);roots[1].rotation_euler.z=-math.radians(angle)
        render(scene,camera,out/f'door-{angle:03d}.png',(1000,1000),32)
