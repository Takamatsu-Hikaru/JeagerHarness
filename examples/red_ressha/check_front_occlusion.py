"""Render the folded assembly from the locomotive/head front, retaining geometry."""
from pathlib import Path
import bpy,sys,json
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build_model import studio_camera,render

out=Path(sys.argv[sys.argv.index('--')+1]);out.mkdir(exist_ok=True,parents=True)
scene=bpy.context.scene;scene.frame_set(200);bpy.context.view_layer.update()
def bounds(obj):
    verts=[];deps=bpy.context.evaluated_depsgraph_get()
    for o in [obj,*obj.children_recursive]:
        if o.type not in ('MESH','CURVE'):continue
        ev=o.evaluated_get(deps);mesh=ev.to_mesh();verts += [o.matrix_world @ v.co for v in mesh.vertices];ev.to_mesh_clear()
    return [[min(v[i] for v in verts),max(v[i] for v in verts)] for i in range(3)]
report={n:bounds(bpy.data.objects[n]) for n in ['HEAD_sculpture','LOCOMOTIVE_car','MID_car']}
face=bpy.data.objects.get('FACE_continuous_cast_sculpt')
if face:report['face']=bounds(face)
cam=studio_camera('Camera.front.occlusion',(-6,0,1.3),(0,0,1.3),90,ortho=1.35)
bpy.data.objects['studio floor'].hide_render=True
render(scene,cam,out/'folded-front.png',(1000,1500),48)
from geometry import material
import numpy as np
black=material('occ_black','000000');white=material('occ_white','FFFFFF')
for mat,col in [(black,(0,0,0,1)),(white,(1,1,1,1))]:
    nt=mat.node_tree;nt.nodes.clear();em=nt.nodes.new('ShaderNodeEmission');em.inputs[0].default_value=col
    output=nt.nodes.new('ShaderNodeOutputMaterial');nt.links.new(em.outputs[0],output.inputs['Surface'])
for obj in bpy.data.objects:
    if obj.type in ('MESH','CURVE'):
        for j in range(len(obj.data.materials)):obj.data.materials[j]=white if obj==face else black
scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value=0
# The visor is removed in both masks to measure obstruction by the chest only.
bpy.data.objects['smoke transparent curved goggles'].hide_render=True
render(scene,cam,out/'face-visible-mask.png',(1000,1500),4)
def pixels():
    im=bpy.data.images.load(str(scene.render.filepath),check_existing=False)
    data=np.array(im.pixels[:]).reshape(-1,4);n=int(np.count_nonzero(data[:,:3].mean(axis=1)>.5))
    bpy.data.images.remove(im);return n
visible=pixels()
head_objects={bpy.data.objects['HEAD_sculpture'],*bpy.data.objects['HEAD_sculpture'].children_recursive}
for obj in bpy.data.objects:
    if obj.type in ('MESH','CURVE') and obj not in head_objects:obj.hide_render=True
render(scene,cam,out/'face-unobstructed-mask.png',(1000,1500),4)
full=pixels();report['frontal_face_visibility']={'visible_pixels':visible,'head_only_pixels':full,
    'ratio':visible/full if full else None,'scope':'external chest occlusion, same orthographic front camera, visor removed in both masks'}
(out/'front-bounds.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report))
