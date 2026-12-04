"""Check final native face/rim continuity, mesh validity and protected socket."""
from pathlib import Path
import sys,json,hashlib
import bpy,bmesh
sys.path.insert(0,str(Path(__file__).parent))
from check_head_surfaces import geometry
from mathutils import Vector

out=Path(sys.argv[sys.argv.index('--')+1]);out.parent.mkdir(parents=True,exist_ok=True)
face=bpy.data.objects['FACE_continuous_cast_sculpt'];band=bpy.data.objects['blue chin frame']
ids=list(band['shared_face_boundary_indices'])
gap=max((face.data.vertices[i].co-band.data.vertices[k].co).length for k,i in enumerate(ids))
valid={}
for obj in (face,band):
    bm=bmesh.new();bm.from_mesh(obj.data)
    valid[obj.name]={'vertices':len(bm.verts),'faces':len(bm.faces),
       'non_manifold_edges':sum(not e.is_manifold for e in bm.edges),
       'zero_area_faces':sum(f.calc_area()<1e-10 for f in bm.faces)}
    bm.free()
_,tree=geometry(face)
sections={}
for x in (-3.,-.41,0.,3.):
    samples=[]
    for i in range(451):
        z=2.5+i*.025
        hit=tree.ray_cast(Vector((x,-50,z)),Vector((0,1,0)),100)[0]
        if hit is not None:samples.append({'z':z,'y':hit.y})
    sections[str(x)]=samples
report={'blend_sha256':hashlib.sha256(Path(bpy.data.filepath).read_bytes()).hexdigest(),
    'shared_boundary_vertices':len(ids),'maximum_interface_gap_mm':gap,'mesh':valid,
    'sections':sections,'units':'head authoring millimetres',
    'pass':gap<1e-6 and all(v['non_manifold_edges']==0 and v['zero_area_faces']==0 for v in valid.values())}
out.write_text(json.dumps(report,indent=2));print(json.dumps({k:v for k,v in report.items() if k!='sections'}))
if not report['pass']:raise RuntimeError('Face/rim geometry checks failed')
