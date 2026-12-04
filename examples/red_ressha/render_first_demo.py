"""Black-stage product film from the accepted train; geometry is read-only.

Native Cycles frames, preserved/retimed joint curves, presentation-only entry
and turntable movement. No mesh generation and no close-up shot.
"""
from pathlib import Path
import argparse
import hashlib
import json
import math
import sys

import bpy
import numpy as np
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

REPO=Path(__file__).resolve().parents[2]
OUT=REPO/'workspaces/red-ressha-first-demo'
SOURCE=REPO/'workspaces/red-ressha-final-20261106/red-ressha-final.blend'
FPS=24
END=480
START_TRANSFORM=97
END_TRANSFORM=336


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def dump(name,value):(OUT/name).write_text(json.dumps(value,indent=2),encoding='utf-8')


def action_curves(action):
    if hasattr(action,'fcurves'):
        return list(action.fcurves)
    return [fc for layer in action.layers for strip in layer.strips
            for bag in strip.channelbags for fc in bag.fcurves]


def gpu(scene):
    prefs=bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type='OPTIX';prefs.get_devices()
    devices=[d for d in prefs.devices if d.type=='OPTIX']
    if not devices:raise RuntimeError('Expected local OptiX GPU not available')
    for d in prefs.devices:d.use=d.type=='OPTIX'
    scene.cycles.device='GPU'
    return [d.name for d in devices]


def points(objects):
    return np.array([list(o.matrix_world@Vector(p)) for o in objects for p in o.bound_box])


def center(p):return (p.min(axis=0)+p.max(axis=0))*.5
def mapped(frame):return START_TRANSFORM+(frame-1)*(END_TRANSFORM-START_TRANSFORM)/199


def prepare():
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE))
    scene=bpy.context.scene
    master=bpy.data.objects['RED_RESSHA']
    meshes=[o for o in master.children_recursive if o.type in {'MESH','CURVE'} and not o.hide_render]
    original_geometry={o.name:sha_mesh(o) for o in meshes}
    source_states={}
    bodies=[master,*[o for o in master.children_recursive if o.type=='EMPTY']]
    samples={}
    for f in range(1,201):
        scene.frame_set(f);bpy.context.view_layer.update()
        p=points(meshes)
        samples[f]={'center':center(p).tolist(),'points':p}
        if f in (1,48,72,96,126,153,174,190,200):
            source_states[f]={o.name:[list(row) for row in o.matrix_world] for o in bodies}
    head=bpy.data.objects['HEAD_sculpture']
    forward=(head.matrix_world.to_3x3()@Vector((0,-1,0))).normalized()
    direction=Vector((-.72,-.69,.16)).normalized()
    right=Vector((-direction.y,direction.x,0)).normalized()
    up=direction.cross(right)
    yaw=math.atan2(direction.y,direction.x)-math.atan2(forward.y,forward.x)
    yaw=(yaw+math.pi)%(2*math.pi)-math.pi
    final_center=Vector(samples[200]['center'])
    film_root=bpy.data.objects.new('DEMO_entry_and_reveal',None)
    scene.collection.objects.link(film_root);film_root.location=final_center
    bpy.context.view_layer.update()
    master.parent=film_root
    master.matrix_parent_inverse=film_root.matrix_world.inverted()
    # Uniform affine retiming preserves native Bezier handles and joint paths.
    actions={o.animation_data.action for o in bodies if o.animation_data and o.animation_data.action}
    for act in actions:
        for fc in action_curves(act):
            for k in fc.keyframe_points:
                k.co.x=mapped(k.co.x)
                k.handle_left.x=mapped(k.handle_left.x)
                k.handle_right.x=mapped(k.handle_right.x)
            fc.update()
    for obj in list(bpy.data.objects):
        if obj.type=='LIGHT':obj.hide_render=True
    if bpy.data.objects.get('studio floor'):bpy.data.objects['studio floor'].hide_render=True
    scene.world.use_nodes=True
    bg=scene.world.node_tree.nodes.get('Background')
    bg.inputs['Color'].default_value=(0,0,0,1)
    bg.inputs['Strength'].default_value=0
    scene.render.film_transparent=False
    sys.path.insert(0,str(Path(__file__).parent))
    from build_model import light,studio_camera
    light('DEMO broad key',(-3.8,-4.5,6.0),(0,0,.7),650,5.0,size_y=3.5)
    light('DEMO front soft fill',(-5.0,2.0,2.8),(0,0,.9),330,4.0,size_y=4.5)
    light('DEMO red-shell rim',(2.5,3.0,4.0),(0,0,.9),750,3.0,size_y=4.0)
    light('DEMO top ribbon',(0,-.2,6),(0,0,0),230,4.5,size_y=1.5)
    scene.render.engine='CYCLES';devices=gpu(scene)
    scene.cycles.samples=80;scene.cycles.use_adaptive_sampling=True
    scene.cycles.adaptive_threshold=.018;scene.cycles.adaptive_min_samples=24
    scene.cycles.use_denoising=True
    scene.cycles.denoiser='OPENIMAGEDENOISE'
    scene.cycles.denoising_use_gpu=True
    scene.cycles.max_bounces=10;scene.cycles.transmission_bounces=8
    scene.cycles.transparent_max_bounces=8
    scene.render.use_persistent_data=True
    scene.render.resolution_x=1920;scene.render.resolution_y=1080
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGB'
    scene.render.image_settings.color_depth='8';scene.render.image_settings.compression=20
    scene.render.fps=FPS;scene.frame_start=1;scene.frame_end=END
    scene.render.use_motion_blur=False
    scene.view_settings.view_transform='AgX';scene.view_settings.look='AgX - Medium High Contrast'
    scene.view_settings.exposure=0
    scene.use_nodes=False
    # Fixed lens and distance fit both the longest train and every folded pose.
    lens=55.0;tan_h=18/lens;tan_v=tan_h*1080/1920
    smooth_centers={f:np.mean([samples[j]['center'] for j in range(max(1,f-10),min(200,f+10)+1)],axis=0)
                    for f in range(1,201)}
    smooth_centers[1]=np.array(samples[1]['center']);smooth_centers[200]=np.array(samples[200]['center'])
    dist=0
    for f in range(1,201):
        q=samples[f]['points']-smooth_centers[f]
        dist=max(dist,float(np.max(q@np.array(direction)+np.abs(q@np.array(right))/(tan_h*.84))),
                 float(np.max(q@np.array(direction)+np.abs(q@np.array(up))/(tan_v*.82))))
    for angle in np.linspace(0,yaw,17):
        c,s=math.cos(angle),math.sin(angle)
        rot=np.array([[c,-s,0],[s,c,0],[0,0,1]])
        q=(samples[200]['points']-np.array(final_center))@rot.T
        dist=max(dist,float(np.max(q@np.array(direction)+np.abs(q@np.array(right))/(tan_h*.84))),
                 float(np.max(q@np.array(direction)+np.abs(q@np.array(up))/(tan_v*.82))))
    dist*=1.04
    track=bpy.data.objects.new('DEMO_whole_model_framing',None);scene.collection.objects.link(track)
    cam=studio_camera('Camera.DEMO.full_shot',direction*dist,(0,0,0),lens)
    cam.parent=track;scene.camera=cam
    for frame in (1,72,96):
        track.location=samples[1]['center'];track.keyframe_insert(data_path='location',frame=frame)
    for f in range(1,201):
        track.location=smooth_centers[f];track.keyframe_insert(data_path='location',frame=mapped(f))
    track.location=final_center
    for frame in (END_TRANSFORM,408,END):track.keyframe_insert(data_path='location',frame=frame)
    for fc in action_curves(track.animation_data.action):
        for k in fc.keyframe_points:k.interpolation='LINEAR'
    # Front is -X: entering along -X gives a natural forward approach.
    length=samples[1]['points'][:,0].ptp() if hasattr(samples[1]['points'][:,0],'ptp') else np.ptp(samples[1]['points'][:,0])
    entry=length*1.18
    for f,offset in [(1,entry),(72,0),(96,0),(END,0)]:
        film_root.location=final_center+Vector((offset,0,0))
        film_root.keyframe_insert(data_path='location',frame=f)
    for f,angle in [(1,0),(END_TRANSFORM,0),(408,yaw),(END,yaw)]:
        film_root.rotation_euler.z=angle
        film_root.keyframe_insert(data_path='rotation_euler',frame=f)
    for fc in action_curves(film_root.animation_data.action):
        for k in fc.keyframe_points:
            k.interpolation='BEZIER';k.handle_left_type='AUTO_CLAMPED';k.handle_right_type='AUTO_CLAMPED'
    # Verify retimed mechanics before adding display motion to the proof.
    motion_error=0
    for old,expected in source_states.items():
        f=mapped(old);scene.frame_set(int(f),subframe=f-int(f));bpy.context.view_layer.update()
        for ob in bodies:
            motion_error=max(motion_error,max(abs(ob.matrix_world[i][j]-expected[ob.name][i][j]) for i in range(4) for j in range(4)))
    assert motion_error<2e-5,motion_error
    assert original_geometry=={o.name:sha_mesh(o) for o in meshes}
    framing=[]
    for f in range(72,END+1,3):
        scene.frame_set(f);bpy.context.view_layer.update()
        xy=[world_to_camera_view(scene,cam,o.matrix_world@Vector(p)) for o in meshes for p in o.bound_box]
        bounds=[min(p.x for p in xy),min(p.y for p in xy),max(p.x for p in xy),max(p.y for p in xy)]
        if min(bounds[:2])<.02 or max(bounds[2:])>.98:raise RuntimeError(('framing crop',f,bounds))
        framing.append({'frame':f,'bounds':bounds})
    scene.timeline_markers.clear()
    for label,f in [('TRAIN ARRIVES',1),('SETTLED',72),('TRANSFORM',97),('REVEAL FRONT',336),('FRONT HOLD',408)]:scene.timeline_markers.new(label,frame=f)
    scene.frame_set(408)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'red-ressha-demo.blend'))
    dump('film-plan.json',{'source':str(SOURCE),'source_sha256':sha(SOURCE),'native_scene':str(OUT/'red-ressha-demo.blend'),
         'fps':FPS,'frames':END,'duration_seconds':END/FPS,'resolution':[1920,1080],
         'renderer':'Cycles / OptiX','devices':devices,'samples':80,'fixed_lens_mm':lens,'fixed_camera_distance':dist,
         'front_reveal_rotation_degrees':math.degrees(yaw),'camera_direction':list(direction),'source_head_forward':list(forward),
         'geometry_unchanged':True,'retimed_joint_transform_max_error':motion_error,'framing':framing,
         'stages':{'arrive':[1,72],'settle':[73,96],'transform':[97,336],'turn_to_front':[337,408],'hold':[409,480]}})
    print('FILM_PREPARED',json.dumps({'distance':dist,'yaw':math.degrees(yaw),'error':motion_error,'devices':devices}))


def sha_mesh(ob):
    if ob.type=='MESH':
        v=np.empty(len(ob.data.vertices)*3,dtype=np.float32);ob.data.vertices.foreach_get('co',v)
        p=np.empty(len(ob.data.loops),dtype=np.int32);ob.data.loops.foreach_get('vertex_index',p)
        return hashlib.sha256(v.tobytes()+p.tobytes()).hexdigest()
    return str(ob.data.name)


def render_frames(preview=False,start=1,end=END):
    bpy.ops.wm.open_mainfile(filepath=str(OUT/'red-ressha-demo.blend'))
    scene=bpy.context.scene;gpu(scene)
    scene.cycles.denoising_use_gpu=True
    if preview:
        scene.render.resolution_percentage=50;scene.cycles.samples=32
        scene.cycles.adaptive_min_samples=16
        folder=OUT/'storyboard';frames=[36,72,144,192,240,288,336,408]
    else:
        folder=OUT/'frames';frames=range(start,end+1)
    folder.mkdir(parents=True,exist_ok=True)
    for f in frames:
        path=folder/f'{f:04d}.png'
        if path.exists():continue
        if not preview and f>408:
            # The last three seconds are a stationary hold of the rendered final pose.
            import shutil
            shutil.copyfile(folder/'0408.png',path);continue
        scene.frame_set(f);scene.render.filepath=str(path)
        bpy.ops.render.render(write_still=True)
        print('DEMO_FRAME',f,flush=True)
    if not preview and end==END:
        paths=[folder/f'{f:04d}.png' for f in range(1,END+1)]
        if not all(p.is_file() and p.stat().st_size>0 for p in paths):
            raise RuntimeError('Incomplete sequence')
        dump('render-complete.json',{'frames':END,'fps':FPS,'resolution':[1920,1080],
             'native_rendered_frames':408,'stationary_hold_frames':72,
             'scene_sha256':sha(OUT/'red-ressha-demo.blend'),
             'sequence_sha256':hashlib.sha256(''.join(sha(p) for p in paths).encode()).hexdigest()})


def main():
    p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','storyboard','render','gpu-denoise'])
    p.add_argument('--start',type=int,default=1);p.add_argument('--end',type=int,default=END)
    a=p.parse_args(sys.argv[sys.argv.index('--')+1:]);OUT.mkdir(parents=True,exist_ok=True)
    if a.action=='prepare':prepare()
    elif a.action=='gpu-denoise':
        bpy.ops.wm.open_mainfile(filepath=str(OUT/'red-ressha-demo.blend'))
        scene=bpy.context.scene;devices=gpu(scene);scene.cycles.denoising_use_gpu=True
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'red-ressha-demo.blend'))
        plan=json.loads((OUT/'film-plan.json').read_text(encoding='utf-8'))
        plan.update(devices=devices,denoiser='OpenImageDenoise, GPU enabled')
        dump('film-plan.json',plan)
    else:render_frames(a.action=='storyboard',a.start,a.end)


if __name__=='__main__':main()
