"""Build and render the native Red Ressha Blender model.

blender --background --factory-startup --python build_model.py -- --out DIR --head-only
"""
from pathlib import Path
import sys, argparse, math, json
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bpy
from mathutils import Vector
from geometry import *
from head import head

def studio_camera(name,pos,target,lens=70,ortho=None):
    data=bpy.data.cameras.new(name);obj=bpy.data.objects.new(name,data)
    bpy.context.collection.objects.link(obj);obj.location=pos
    obj.rotation_euler=(Vector(target)-obj.location).to_track_quat('-Z','Y').to_euler()
    data.lens=lens;data.clip_start=.001;data.clip_end=100
    if ortho:data.type='ORTHO';data.ortho_scale=ortho
    return obj

def light(name,pos,target,energy,size,color=(1,1,1),size_y=None):
    data=bpy.data.lights.new(name,'AREA');data.energy=energy;data.shape='RECTANGLE';data.size=size;data.size_y=size_y or size
    data.color=color;obj=bpy.data.objects.new(name,data);bpy.context.collection.objects.link(obj)
    obj.location=pos;obj.rotation_euler=(Vector(target)-obj.location).to_track_quat('-Z','Y').to_euler()
    return obj

def setup_scene():
    bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
    materials()
    scene=bpy.context.scene
    scene.unit_settings.system='METRIC';scene.unit_settings.scale_length=.1
    scene.render.engine='CYCLES';scene.cycles.samples=32
    scene.cycles.use_denoising=True
    # Local machine GPU detection; fall back to CPU without changing global preferences.
    try:
        prefs=bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type='OPTIX';prefs.get_devices()
        usable=[d for d in prefs.devices if d.type!='CPU']
        if usable:
            for d in prefs.devices:d.use=d.type!='CPU'
            scene.cycles.device='GPU'
    except Exception:pass
    scene.render.resolution_x=1600;scene.render.resolution_y=1000;scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGBA'
    scene.render.film_transparent=False
    scene.world.color=(.13,.13,.13)
    scene.world.use_nodes=True;scene.world.node_tree.nodes.get('Background').inputs['Color'].default_value=(.16,.18,.22,1)
    scene.world.node_tree.nodes.get('Background').inputs['Strength'].default_value=.35
    scene.view_settings.view_transform='AgX';scene.view_settings.look='AgX - Medium High Contrast'
    scene.render.fps=24
    return scene

def render(scene,camera,path,size=(1600,1000),samples=48):
    scene.camera=camera;scene.render.resolution_x=size[0];scene.render.resolution_y=size[1]
    scene.cycles.samples=samples;scene.render.filepath=str(path)
    bpy.context.view_layer.update();bpy.ops.render.render(write_still=True)

def camera_record(scene,camera):
    from mathutils import Matrix
    R=Matrix(((1,0,0),(0,-1,0),(0,0,-1))) @ camera.matrix_world.to_3x3().transposed()
    t=-(R @ camera.location)
    return {'kind':'pinhole','width':scene.render.resolution_x,'height':scene.render.resolution_y,
            'focal_px':camera.data.lens/camera.data.sensor_width*scene.render.resolution_x,
            'principal_px':[scene.render.resolution_x/2,scene.render.resolution_y/2],
            'world_to_camera_R':[list(row) for row in R],'world_to_camera_t':list(t)}

def main():
    args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    p=argparse.ArgumentParser();p.add_argument('--out',required=True);p.add_argument('--head-only',action='store_true');p.add_argument('--no-render',action='store_true')
    options=p.parse_args(args);out=Path(options.out);out.mkdir(parents=True,exist_ok=True)
    scene=setup_scene()
    master=empty('RED_RESSHA');master.scale=(.01,.01,.01)
    if options.head_only:
        model,doors,face=head(master)
        light('large soft key',(-.65,-.8,1.0),(0,0,.18),12,.65)
        light('face fill',(.8,-.1,.4),(0,0,.17),4.0,.5)
        light('crown rim',(.2,.4,.8),(0,0,.2),16,.4)
        front=studio_camera('Camera.head.front',(0,-1.6,.18),(0,-.02,.18),100)
        hero=studio_camera('Camera.head.hero',(.68,-1.25,.49),(0,0,.18),90)
        side=studio_camera('Camera.head.side',(.9,-.3,.3),(0,0,.18),80)
        scene.camera=hero
        bpy.ops.wm.save_as_mainfile(filepath=str(out/'head-study.blend'))
        if not options.no_render:
            render(scene,front,out/'head-front.png',(1200,1200),48)
            render(scene,hero,out/'head-hero.png',(1200,1200),48)
            render(scene,side,out/'head-side.png',(1200,1200),48)
        (out/'head-camera.json').write_text(json.dumps(camera_record(scene,front),indent=2),encoding='utf-8')
    else:
        from train import train,animate
        assembly=train(master);animate(master,assembly)
        light('long key strip',(-1.0,-3.5,4.3),(0,0,.4),170,4.5,size_y=2)
        light('soft fill',(3,-1,1.7),(.5,0,.6),70,3)
        light('rear rim',(.5,2.2,3),(0,0,.6),230,3.5,size_y=1)
        light('low relief strip',(-1.5,-4.2,.7),(0,0,.3),100,3.5,size_y=.6)
        floor=material('studio_ground','363E49',rough=.56)
        box('studio floor',(0,0,-.06),(200,200,.08),floor,None,0)
        traincam=studio_camera('Camera.train.hero',(-3.0,-5.1,2.6),(.25,0,.16),65)
        sidecam=studio_camera('Camera.train.side',(.38,-7,.24),(.38,0,.24),62)
        robotcam=studio_camera('Camera.folded.hero',(-3.8,-4.3,2.5),(-.45,0,.8),78)
        scene.frame_set(1);scene.camera=traincam
        bpy.ops.wm.save_as_mainfile(filepath=str(out/'red-ressha.blend'))
        if not options.no_render:
            render(scene,traincam,out/'train-hero.png')
            render(scene,sidecam,out/'train-side.png',(2000,700))
            scene.frame_set(200);render(scene,robotcam,out/'folded-hero.png',(1400,1600))
        (out/'build.json').write_text(json.dumps({'objects':len(bpy.data.objects),'source':str(Path(__file__).resolve()),
            'scale':'approximate millimetres, root scale .01','poses':{'train':1,'folded':200}},indent=2),encoding='utf-8')

if __name__=='__main__':main()
