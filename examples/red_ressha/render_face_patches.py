"""Native masks for blue material area and complete modelled lip relief."""
import bpy,sys,json,importlib.util
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from geometry import material
from build_model import render
out=Path(sys.argv[sys.argv.index('--')+1]);out.mkdir(parents=True,exist_ok=True)
source=Path(sys.argv[sys.argv.index('--')+2])
sp=importlib.util.spec_from_file_location('patch_features',source);f=importlib.util.module_from_spec(sp);sp.loader.exec_module(f)
scene=bpy.context.scene;scene.cycles.use_denoising=False;scene.render.film_transparent=False;scene.view_settings.view_transform='Standard'
scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value=0
mats=[]
for name,color in [('patch_black',(0,0,0,1)),('patch_white',(1,1,1,1))]:
    m=material(name,'FFFFFF');nt=m.node_tree;nt.nodes.clear();n=nt.nodes.new('ShaderNodeEmission');n.inputs[0].default_value=color
    nt.links.new(n.outputs[0],nt.nodes.new('ShaderNodeOutputMaterial').inputs['Surface']);mats.append(m)
objects=[o for o in scene.objects if o.type in ('MESH','CURVE')]
for o in objects:
    o.data.materials.clear();o.data.materials.append(mats[0])
    for poly in getattr(o.data,'polygons',[]):poly.material_index=0
band=bpy.data.objects['blue chin frame'];band.data.materials[0]=mats[1]
cam=bpy.data.objects['Camera.regions.photo11'];render(scene,cam,out/'blue_chin-mask.png',(1024,1366),1)
band.data.materials[0]=mats[0];face=bpy.data.objects['FACE_continuous_cast_sculpt'];face.data.materials.append(mats[1])
support={}
def in_envelope(x,z):
    key=round(x,2)
    if key not in support:
        zs=[4+i*.01 for i in range(551) if abs(f.mouth_relief(key,4+i*.01))>.012]
        support[key]=(min(zs),max(zs)) if zs else (1,0)
    lo,hi=support[key];return lo<=z<=hi
for p in face.data.polygons:
    p.material_index=int(all(i<321*193 for i in p.vertices) and
        in_envelope(sum(face.data.vertices[i].co.x for i in p.vertices)/len(p.vertices),sum(face.data.vertices[i].co.z for i in p.vertices)/len(p.vertices)))
render(scene,cam,out/'lip_envelope-mask.png',(1024,1366),1)
(out/'patch-mask-method.json').write_text(json.dumps({'blue_chin':'actual visible blue mesh material','lip_envelope':'outer support of actual signed lip relief > 0.012 authoring mm; fill internal zero crossings to cover the complete lip region, including the seam','feature_source':str(source),'reference':'independent manual annotation, frozen before candidate inspection'},indent=2))
