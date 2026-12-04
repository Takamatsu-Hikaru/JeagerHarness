"""Native Cycles head views, transparent-shell inspection and fixed-camera masks."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bpy
from mathutils import Matrix,Vector
from build_model import setup_scene,studio_camera,light,render,camera_record
from geometry import empty,material
from head import head

root=Path(sys.argv[sys.argv.index('--')+1]);out=root/'head-final';out.mkdir(exist_ok=True)
scene=setup_scene();master=empty('RED_RESSHA');master.scale=(.01,.01,.01)
h,doors,face=head(master)
light('soft key',(-.65,-.8,1),(0,0,.18),12,.65)
light('side fill',(.8,-.1,.4),(0,0,.17),4,.5)
light('crown rim',(.2,.4,.8),(0,0,.2),16,.4)
front=studio_camera('Camera.head.front',(0,-1.6,.18),(0,-.02,.18),100)
hero=studio_camera('Camera.head.hero',(.68,-1.25,.49),(0,0,.18),90)
side=studio_camera('Camera.head.side',(.9,-.3,.3),(0,0,.18),80)
scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value=.55
render(scene,front,out/'head-front.png',(1400,1400),96)
render(scene,hero,out/'head-hero.png',(1400,1400),96)
render(scene,side,out/'head-side.png',(1400,1400),64)
visor=bpy.data.objects['smoke transparent curved goggles'];visor.hide_render=True
render(scene,front,out/'head-visor-removed.png',(1400,1400),64)
clay=material('inspection_clay','A8ADB4',rough=.56)
scene.view_layers[0].material_override=clay
render(scene,hero,out/'head-clay.png',(1400,1400),64)
scene.view_layers[0].material_override=None;visor.hide_render=False
# Photo camera: no post-render stretching or changing view per model version.
reg=json.loads((root/'validation/head-registration.json').read_text())
c=json.loads(Path(reg['camera_path']).read_text());R=Matrix(c['world_to_camera_R']);t=Vector(c['world_to_camera_t'])
cam=studio_camera('Camera.photo11',(0,0,0),(0,0,1))
cam.rotation_euler=(R.transposed() @ Matrix(((1,0,0),(0,-1,0),(0,0,-1)))).to_euler()
cam.location=-(R.transposed() @ t)
cam.data.sensor_fit='HORIZONTAL';cam.data.lens=c['focal_px']/c['width']*cam.data.sensor_width
scene.render.film_transparent=True
render(scene,cam,out/'head-photo11.png',(c['width'],c['height']),96)
# Opaque white model silhouettes include the real goggle boundary.
white=material('mask_white','FFFFFF');nt=white.node_tree;nt.nodes.clear();em=nt.nodes.new('ShaderNodeEmission');outn=nt.nodes.new('ShaderNodeOutputMaterial');nt.links.new(em.outputs[0],outn.inputs['Surface'])
scene.view_layers[0].material_override=white
render(scene,cam,out/'head-photo11-mask-rgba.png',(c['width'],c['height']),8)
scene.view_layers[0].material_override=None
# Control cage wire view, same hero camera and actual geometry.
wire=material('control_wire','314D59',rough=.7)
for obj in list(master.children_recursive):
    if obj.type=='MESH':
        copy=obj.copy();copy.data=obj.data.copy();bpy.context.collection.objects.link(copy)
        copy.modifiers.clear();copy.data.materials.clear();copy.data.materials.append(wire)
        mod=copy.modifiers.new('control mesh edges','WIREFRAME');mod.thickness=.035;mod.use_replace=True
        copy['inspection_overlay']=True
scene.render.film_transparent=False
render(scene,hero,out/'head-wire.png',(1400,1400),48)
for obj in list(bpy.data.objects):
    if obj.get('inspection_overlay'):bpy.data.objects.remove(obj,do_unlink=True)
scene.camera=hero
bpy.ops.wm.save_as_mainfile(filepath=str(out/'head-study.blend'))
print('HEAD_EVIDENCE_READY')
