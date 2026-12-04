"""Final native preview, clay detail views, tree export and animation frames."""
from pathlib import Path
import sys,json,math,argparse,hashlib
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bpy
import numpy as np
from mathutils import Vector
from build_model import studio_camera,render,material

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',required=True);p.add_argument('--animate',action='store_true');p.add_argument('--preview',action='store_true');p.add_argument('--export-only',action='store_true')
    a=p.parse_args(sys.argv[sys.argv.index('--')+1:]);out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    scene=bpy.context.scene;master=bpy.data.objects['RED_RESSHA']
    scene.cycles.use_denoising=True
    scene.render.use_persistent_data=True
    # The same device choice as the native build; local, not a persistent preference save.
    try:
        prefs=bpy.context.preferences.addons['cycles'].preferences;prefs.compute_device_type='OPTIX';prefs.get_devices()
        for d in prefs.devices:d.use=d.type!='CPU'
        scene.cycles.device='GPU'
    except Exception:pass
    if a.animate or a.preview:
        bpy.data.objects['studio floor'].hide_render=True
        scene.world.node_tree.nodes['Background'].inputs['Color'].default_value=(.065,.079,.10,1)
        cam=studio_camera('Camera.transformation',(-5,-7,4),(0,0,.3),52)
        scene.camera=cam
        # Fixed view direction, with a measured bounding sphere for unobscured framing.
        offsets=[];distances=[]
        direction=Vector((-5,-7,3.2)).normalized()
        right=Vector((direction.y,-direction.x,0)).normalized();up=direction.cross(right).normalized()
        for frame in range(1,241):
            scene.frame_set(frame);bpy.context.view_layer.update()
            points=[o.matrix_world @ Vector(p) for o in bpy.data.objects if o.type=='MESH' and o.name!='studio floor' for p in o.bound_box]
            lo=Vector([min(v[i] for v in points) for i in range(3)]);hi=Vector([max(v[i] for v in points) for i in range(3)])
            center=(lo+hi)*.5;offsets.append(center)
            distances.append(max(max((v-center).dot(direction)+1.20*abs((v-center).dot(right))/(18/52),
                                     (v-center).dot(direction)+1.20*abs((v-center).dot(up))/(18/52*.75)) for v in points))
        smooth=[sum(offsets[max(0,i-8):min(240,i+9)],Vector())/len(offsets[max(0,i-8):min(240,i+9)]) for i in range(240)]
        frames=[1,48,96,126,153,174,190,200] if a.preview else range(1,241)
        folder=out/('animation-preview' if a.preview else 'frames');folder.mkdir(exist_ok=True)
        for frame in frames:
            scene.frame_set(frame)
            target=smooth[frame-1]
            d=max(distances[max(0,frame-5):min(240,frame+4)])
            cam.location=target+direction*d
            cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler()
            render(scene,cam,folder/f'{frame:04d}.png',(1280,960),24)
        return
    if not a.export_only:
        scene.frame_set(1)
        render(scene,bpy.data.objects['Camera.train.hero'],out/'train-hero.png',(2000,1250),96)
        render(scene,bpy.data.objects['Camera.train.side'],out/'train-side.png',(2400,840),72)
        nose=studio_camera('Camera.locomotive.detail',(-2.20,-1.8,1.05),(-1.03,0,.27),85)
        render(scene,nose,out/'locomotive-detail.png',(1600,1200),96)
        scene.frame_set(200)
        render(scene,bpy.data.objects['Camera.folded.hero'],out/'folded-hero.png',(1600,1800),96)
        rear=studio_camera('Camera.folded.reverse',(3.4,4.7,2.9),(-.3,0,.95),85)
        render(scene,rear,out/'folded-reverse.png',(1600,1800),72)
        # Neutral material overrides expose the actual relief instead of hiding it in paint.
        clay=material('inspection_clay','A8ADB4',rough=.56)
        scene.view_layers[0].material_override=clay
        scene.frame_set(1);render(scene,nose,out/'locomotive-clay.png',(1600,1200),64)
        scene.view_layers[0].material_override=None
    scene.frame_set(200);scene.camera=bpy.data.objects['Camera.folded.hero']
    scene.render.resolution_x=1600;scene.render.resolution_y=1800
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                space=area.spaces.active;space.shading.type='MATERIAL';space.region_3d.view_perspective='CAMERA'
    tree=[]
    model_objects={master,*master.children_recursive}
    for o in bpy.data.objects:
        if o in model_objects:
            item={'name':o.name,'type':o.type,'parent':o.parent.name if o.parent else None,
                  'matrix_local':[list(row) for row in o.matrix_local],
                  'location':list(o.location),'rotation_degrees':[math.degrees(v) for v in o.rotation_euler],
                  'scale':list(o.scale)}
            if o.type=='MESH':item.update(vertices=len(o.data.vertices),polygons=len(o.data.polygons),materials=[m.name for m in o.data.materials])
            if o.type=='EMPTY':item.update(location=list(o.location),rotation_radians=list(o.rotation_euler))
            if o.type in ('MESH','CURVE'):
                ev=o.evaluated_get(bpy.context.evaluated_depsgraph_get());m=ev.to_mesh()
                vertices=np.empty(len(m.vertices)*3,dtype=np.float32);indices=np.empty(len(m.loops),dtype=np.int32)
                m.vertices.foreach_get('co',vertices);m.loops.foreach_get('vertex_index',indices)
                item['evaluated_geometry_sha256']=hashlib.sha256(vertices.tobytes()+indices.tobytes()).hexdigest()
                item['evaluated_vertices']=len(m.vertices);item['evaluated_polygons']=len(m.polygons)
                ev.to_mesh_clear()
            tree.append(item)
    poses=[]
    joints=[o for o in bpy.data.objects if o.name.startswith(('JOINT_','HEAD_door_'))]
    for frame in range(1,201):
        scene.frame_set(frame)
        poses.append({'frame':frame,'joints':{o.name:list(o.rotation_euler) for o in joints}})
    scene.frame_set(200)
    (out/'assembly-tree.json').write_text(json.dumps(tree,indent=2),encoding='utf-8')
    (out/'joint-trajectory.json').write_text(json.dumps(poses,indent=2),encoding='utf-8')
    (out/'source-hashes.json').write_text(json.dumps({p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in Path(__file__).parent.glob('*.py')},indent=2),encoding='utf-8')
    bpy.ops.wm.save_as_mainfile(filepath=str(out/'red-ressha.blend'))

if __name__=='__main__':main()
