"""Frozen-camera semantic masks from evaluated native geometry, plus beauty/clay."""
from pathlib import Path
import sys,json,argparse,hashlib,importlib.util
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bpy
from mathutils import Matrix,Vector
from build_model import setup_scene,studio_camera,light,render
from geometry import empty,material

p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('--out',type=Path,required=True)
p.add_argument('--blend',type=Path);p.add_argument('--features',type=Path);p.add_argument('--masks-only',action='store_true')
a=p.parse_args(sys.argv[sys.argv.index('--')+1:]);a.out.mkdir(parents=True,exist_ok=True)
if a.blend:
    bpy.ops.wm.open_mainfile(filepath=str(a.blend));scene=bpy.context.scene
else:
    from head import head
    scene=setup_scene();master=empty('RED_RESSHA');master.scale=(.01,.01,.01);head(master)
    light('soft key',(-.65,-.8,1),(0,0,.18),12,.65)
    light('side fill',(.8,-.1,.4),(0,0,.17),4,.5)
    light('crown rim',(.2,.4,.8),(0,0,.2),16,.4)
    scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value=.55
reg=json.loads((a.root/'validation/head-registration.json').read_text());cp=Path(reg['camera_path']);c=json.loads(cp.read_text())
R=Matrix(c['world_to_camera_R']);t=Vector(c['world_to_camera_t'])
cam=studio_camera('Camera.regions.photo11',(0,0,0),(0,0,1))
cam.rotation_euler=(R.transposed()@Matrix(((1,0,0),(0,-1,0),(0,0,-1)))).to_euler();cam.location=-(R.transposed()@t)
cam.data.sensor_fit='HORIZONTAL';cam.data.lens=c['focal_px']/c['width']*cam.data.sensor_width
scene.render.film_transparent=True;size=(c['width'],c['height'])
if not a.masks_only:
    render(scene,cam,a.out/'photo11.png',size,64)
    hero=studio_camera('Camera.regions.hero',(.68,-1.25,.49),(0,0,.18),90)
    render(scene,hero,a.out/'hero.png',(1200,1200),64)
    side=studio_camera('Camera.regions.side',(.9,-.3,.3),(0,0,.18),80)
    render(scene,side,a.out/'side.png',(1200,1200),48)
    bpy.ops.wm.save_as_mainfile(filepath=str(a.out/'head-study.blend'))
    clay=material('region_clay','A8ADB4',rough=.56);scene.view_layers[0].material_override=clay
    bpy.data.objects['smoke transparent curved goggles'].hide_render=True
    render(scene,cam,a.out/'clay.png',size,48)
    scene.view_layers[0].material_override=None;bpy.data.objects['smoke transparent curved goggles'].hide_render=False
spec=json.loads(Path(__file__).with_name('face_regions.json').read_text());objects=[o for o in bpy.data.objects if o.type in ('MESH','CURVE')]
black=material('mask_black','000000');white=material('mask_white','FFFFFF')
for mat,col in [(black,(0,0,0,1)),(white,(1,1,1,1))]:
    nt=mat.node_tree;nt.nodes.clear();em=nt.nodes.new('ShaderNodeEmission');em.inputs[0].default_value=col
    output=nt.nodes.new('ShaderNodeOutputMaterial');nt.links.new(em.outputs[0],output.inputs['Surface'])
scene.view_layers[0].material_override=white;scene.render.film_transparent=True
render(scene,cam,a.out/'head-photo11-mask-rgba.png',size,4)
scene.view_layers[0].material_override=None
scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value=0;scene.render.film_transparent=False
scene.cycles.use_denoising=False;scene.view_settings.view_transform='Standard'
for name,s in spec['regions'].items():
    for o in objects:
        o.hide_render=any(o.name.startswith(pre) for pre in s.get('hide',[]))
        o.data.materials.clear();o.data.materials.append(white if any(o.name.startswith(pre) for pre in s['prefixes']) else black)
        for poly in getattr(o.data,'polygons',[]):poly.material_index=0
    render(scene,cam,a.out/(name+'-mask.png'),size,1)
for o in objects:o.hide_render=False;o.data.materials.clear();o.data.materials.append(black)
feature_path=a.features or Path(__file__).with_name('face_features.py')
modspec=importlib.util.spec_from_file_location('measured_features',feature_path);mod=importlib.util.module_from_spec(modspec);modspec.loader.exec_module(mod)
face=bpy.data.objects['FACE_continuous_cast_sculpt'];face.data.materials.append(white)
local=json.loads(Path(__file__).with_name('face_detail_reference.json').read_text())
for feature,index in [('nose',0),('mouth',1)]:
    threshold=local['features'][feature]['geometry_threshold_mm']
    # The philtrum is a separate upper-face recess, outside the frozen seam
    # annotation. Classify the actual signed mouth cross-section only.
    def relief(v):
        if feature=='mouth' and hasattr(mod,'mouth_relief'):
            return max(0.,mod.mouth_relief(v.co.x,v.co.z))
        return mod.features(v.co.x,v.co.z)[index]
    for poly in face.data.polygons:
        valid=all(i<face.get('front_grid_vertex_count',321*193) for i in poly.vertices)
        if valid:valid=sum(relief(face.data.vertices[i]) for i in poly.vertices)/len(poly.vertices)>threshold
        poly.material_index=int(valid)
    render(scene,cam,a.out/(feature+'-mask.png'),size,1)
(a.out/'provenance.json').write_text(json.dumps({'camera_sha256':hashlib.sha256(cp.read_bytes()).hexdigest(),
    'annotation_sha256':hashlib.sha256(Path(__file__).with_name('face_regions.json').read_bytes()).hexdigest(),
    'blend_input':str(a.blend),'features_sha256':hashlib.sha256(feature_path.read_bytes()).hexdigest(),
    'source_hashes':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in Path(__file__).parent.glob('*.py')}},indent=2))
