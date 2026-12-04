"""Fixed-camera local trials and geometry-derived feature masks."""
from pathlib import Path
import sys,json,argparse,hashlib
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bpy
from mathutils import Matrix,Vector
from build_model import setup_scene,studio_camera,light,render
from geometry import empty,material
from face_features import features

p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('--out',required=True,type=Path)
p.add_argument('--baseline-blend',type=Path)
a=p.parse_args(sys.argv[sys.argv.index('--')+1:]);a.out.mkdir(parents=True,exist_ok=True)
if a.baseline_blend:
    bpy.ops.wm.open_mainfile(filepath=str(a.baseline_blend));scene=bpy.context.scene
else:
    from head import head
    scene=setup_scene();master=empty('RED_RESSHA');master.scale=(.01,.01,.01);head(master)
    light('soft key',(-.65,-.8,1),(0,0,.18),12,.65)
    light('side fill',(.8,-.1,.4),(0,0,.17),4,.5)
    light('crown rim',(.2,.4,.8),(0,0,.2),16,.4)
    scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value=.55
face=bpy.data.objects['FACE_continuous_cast_sculpt']
reg=json.loads((a.root/'validation/head-registration.json').read_text());c=json.loads(Path(reg['camera_path']).read_text())
R=Matrix(c['world_to_camera_R']);t=Vector(c['world_to_camera_t'])
cam=studio_camera('Camera.detail.photo11',(0,0,0),(0,0,1))
cam.rotation_euler=(R.transposed() @ Matrix(((1,0,0),(0,-1,0),(0,0,-1)))).to_euler();cam.location=-(R.transposed() @ t)
cam.data.sensor_fit='HORIZONTAL';cam.data.lens=c['focal_px']/c['width']*cam.data.sensor_width
scene.render.film_transparent=True
render(scene,cam,a.out/'photo11.png',(c['width'],c['height']),64)
hero=studio_camera('Camera.detail.sculpt',(.68,-1.25,.49),(0,0,.18),90)
render(scene,hero,a.out/'hero.png',(1400,1400),64)
bpy.ops.wm.save_as_mainfile(filepath=str(a.out/'head-candidate.blend'))
visor=bpy.data.objects['smoke transparent curved goggles'];visor.hide_render=True
clay=material('detail_clay','A8ADB4',rough=.56);scene.view_layers[0].material_override=clay
render(scene,cam,a.out/'clay-photo11.png',(c['width'],c['height']),48)
render(scene,hero,a.out/'clay-hero.png',(1400,1400),48)
scene.view_layers[0].material_override=None;visor.hide_render=False
annotation=json.loads(Path(__file__).with_name('face_detail_reference.json').read_text())
black=material('feature_black','000000');white=material('feature_white','FFFFFF')
for mat,col in [(black,(0,0,0,1)),(white,(1,1,1,1))]:
    nt=mat.node_tree;nt.nodes.clear();em=nt.nodes.new('ShaderNodeEmission');em.inputs[0].default_value=col
    output=nt.nodes.new('ShaderNodeOutputMaterial');nt.links.new(em.outputs[0],output.inputs['Surface'])
for obj in bpy.data.objects:
    if obj.type in ('MESH','CURVE'):
        for j in range(len(obj.data.materials)):obj.data.materials[j]=black
face.data.materials.clear();face.data.materials.append(black);face.data.materials.append(white)
scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value=0
scene.render.film_transparent=False
for feature,index in [('nose',0),('mouth',1)]:
    threshold=annotation['features'][feature]['geometry_threshold_mm']
    for poly in face.data.polygons:
        # The side/back shell does not participate in the relief mask.
        # The baseline predates the explicit front-grid count property.
        valid=all(i<face.get('front_grid_vertex_count',161*97) for i in poly.vertices)
        if valid:
            values=[features(face.data.vertices[i].co.x,face.data.vertices[i].co.z,bool(a.baseline_blend))[index] for i in poly.vertices]
            valid=sum(values)/len(values)>threshold
        poly.material_index=int(valid)
    render(scene,cam,a.out/(feature+'-geometry-mask.png'),(c['width'],c['height']),8)
(a.out/'trial.json').write_text(json.dumps({'baseline':bool(a.baseline_blend),'camera_path':reg['camera_path'],
    'camera_sha256':hashlib.sha256(Path(reg['camera_path']).read_bytes()).hexdigest(),
    'head_source_sha256':hashlib.sha256((a.root/'face-detail/baseline/head-source.py' if a.baseline_blend else Path(__file__).with_name('head.py')).read_bytes()).hexdigest(),
    'feature_source_sha256':hashlib.sha256(Path(__file__).with_name('face_features.py').read_bytes()).hexdigest(),
    'mask_method':'actual front face polygons with signed local relief above fixed threshold; other geometry, including visor, occludes the feature'},indent=2))
