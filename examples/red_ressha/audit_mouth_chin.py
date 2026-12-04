"""Read-only native mouth/chin audit; never changes or saves the source model."""
from pathlib import Path
import sys,json,hashlib
sys.path.insert(0,str(Path(__file__).parent))
import bpy
from mathutils import Vector
from check_head_surfaces import geometry
from face_features import features,lip_planes,mouth_center

out=Path(sys.argv[sys.argv.index('--')+1]);out.mkdir(parents=True,exist_ok=True)
source=Path(bpy.data.filepath);before=hashlib.sha256(source.read_bytes()).hexdigest()
bpy.context.view_layer.update()
root=bpy.data.objects['HEAD_sculpture']
names=['FACE_continuous_cast_sculpt','blue chin frame','blue solid jaw backing']
geo={n:geometry(bpy.data.objects[n]) for n in names}
face=bpy.data.objects[names[0]]
front_count=int(face['front_grid_vertex_count']);cols=193
front_polygons=(front_count//cols-1)*(cols-1)

def ray(origin,direction):
    hits=[]
    for name,(_,tree) in geo.items():
        loc,normal,index,distance=tree.ray_cast(Vector(origin),Vector(direction),1000)
        if loc is not None:
            zone='front surface' if name==names[0] and index<front_polygons else 'side/bottom return' if name==names[0] else name
            hits.append({'object':name,'zone':zone,'point':list(loc),'normal':list(normal),'polygon':index,'distance':distance})
    return sorted(hits,key=lambda r:r['distance'])

cam=bpy.data.objects['Camera.regions.photo11'];W,H=1024,1366
f=cam.data.lens/cam.data.sensor_width*W
to_local=root.matrix_world.inverted();origin=to_local@cam.matrix_world.translation
pixels=[]
for x,y in [(460,860),(460,885),(460,900),(460,910),(460,915),(460,920),(460,924),(460,930),(460,945),(410,918),(430,921),(490,921)]:
    direction=to_local.to_3x3()@cam.matrix_world.to_3x3()@Vector(((x-W/2)/f,-(y-H/2)/f,-1))
    hits=ray(origin,direction.normalized())
    pixels.append({'pixel':[x,y],'hits':hits})

bottom=[]
for i in (0,48,96,144,192):
    v=face.data.vertices[i].co.copy()
    near=[]
    for name in names[1:]:
        loc,normal,index,distance=geo[name][1].find_nearest(v)
        near.append({'object':name,'distance':distance,'nearest':list(loc)})
    bottom.append({'front_grid_index':i,'point':list(v),'nearest_blue_surfaces':near})

sections={}
for x in (-3,-2,-.41,0,2,3):
    samples=[]
    for j in range(421):
        z=.5+j*.025;hits=ray((x,-50,z),(0,1,0))
        samples.append({'z':z,'hits':[{k:v for k,v in h.items() if k in ('object','zone','point','normal')} for h in hits]})
    sections[str(x)]=samples
profiles=[]
for j in range(341):
    z=4.5+j*.01;seam=features(-.41,z)[1];lips=lip_planes(-.41,z)
    profiles.append({'z':z,'seam_recess':seam,'lip_added_depth':lips,'total_feature_depth':seam+lips})
result={'blend':str(source),'blend_sha256':before,'geometry_changed':False,
    'front_vertices':front_count,'front_polygons':front_polygons,'bottom_edge':bottom,
    'camera_pixels':pixels,'vertical_sections':sections,'central_relief_profile':profiles,
    'method':'Native evaluated mesh ray intersections in head-local approximate mm; pixel rays use the frozen photo11 camera. No model edits or resaving.'}
assert before==hashlib.sha256(source.read_bytes()).hexdigest()
(out/'native-audit.json').write_text(json.dumps(result,indent=2))
print(json.dumps({'bottom_edge':bottom,'pixel_surface':[{**p,'hits':p['hits'][:1]} for p in pixels],
    'seam_recess_peak_mm':max(p['seam_recess'] for p in profiles),
    'net_lip_projection_peak_mm':-min(p['total_feature_depth'] for p in profiles),'unchanged_sha256':before},indent=2))
