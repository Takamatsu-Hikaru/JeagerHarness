"""Run in Blender after chest_check.py to see the fitted S-end in train coordinates."""
import math
import json
import sys
from pathlib import Path
import bpy
from mathutils import Vector
import numpy as np

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'notes/nose3/Blue/S';SCRATCH=OUT/'inspect'
scene=bpy.context.scene
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete()
scene.render.engine='CYCLES';scene.cycles.samples=13;scene.cycles.use_denoising=False
scene.render.film_transparent=False
scene.world.use_nodes=True
scene.world.node_tree.nodes['Background'].inputs['Color'].default_value=(.52,.59,.64,1)
scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value=.37
scene.view_settings.view_transform='AgX'
blue=json.loads((ROOT.parent/'toq-oh-wt-E5/export/scene_blue/scene.json').read_text())
palette=blue['materials'];palette['pane_recess']={'color':[.016,.022,.028],'metallic':.07,'roughness':.35}
mats=[]
for name,attr in palette.items():
    m=bpy.data.materials.new(name);m.use_nodes=True;n=m.node_tree.nodes['Principled BSDF']
    n.inputs['Base Color'].default_value=(*attr['color'],1);n.inputs['Roughness'].default_value=attr['roughness']
    n.inputs['Metallic'].default_value=attr['metallic'];mats.append(m)


def make(name,v,f,ids):
    vv=np.asarray(v,np.float32,order='C');ff=np.asarray(f,np.int32,order='C')
    m=bpy.data.meshes.new(name);m.vertices.add(len(vv));m.vertices.foreach_set('co',vv.ravel())
    m.loops.add(ff.size);m.loops.foreach_set('vertex_index',ff.ravel());m.polygons.add(len(ff))
    m.polygons.foreach_set('loop_start',np.arange(0,ff.size,3,dtype=np.int32))
    for mat in mats:m.materials.append(mat)
    m.polygons.foreach_set('material_index',np.asarray(ids,dtype=np.int32));m.update(calc_edges=True)
    m.set_sharp_from_angle(angle=math.radians(25))
    m.polygons.foreach_set('use_smooth',np.full(len(ff),True));m.update()
    obj=bpy.data.objects.new(name,m);scene.collection.objects.link(obj)


for record in json.loads((OUT/'checks.json').read_text())['parts']:
    name=record['name']
    with np.load(SCRATCH/(name+'.npz')) as f:make(name,f['v'],f['f'],f['mat'])
c5=ROOT.parent/'toq-oh/export/scene_green_C5'
green=json.loads((c5/'scene.json').read_text())
stl=np.dtype([('n','<f4',3),('v','<f4',(3,3)),('att','<u2')])
for gr in green['parts']:
    for p in gr['pieces']:
        if not (p['name'].startswith('d__') or p['name'].startswith('d_cap_key') or gr['id'] in ('s_core','arm_clip')):continue
        tri=np.fromfile(c5/p['mesh'],dtype=stl,offset=84)['v'].copy()
        tri[:,:,1]*=-1
        v,idx=np.unique(tri[:,::-1].reshape(-1,3),axis=0,return_inverse=True)
        make(p['name'],v,idx.reshape(-1,3),np.full(len(tri),list(palette).index(p['material'])))

cam=bpy.data.objects.new('Chest camera',bpy.data.cameras.new('Orthographic'));scene.collection.objects.link(cam)
cam.data.type='ORTHO';cam.data.clip_end=2500;scene.camera=cam
lights=[]
for i in range(4):
    light=bpy.data.lights.new('softbox','AREA');obj=bpy.data.objects.new('softbox',light)
    scene.collection.objects.link(obj);lights.append(obj)


def shot(name,focus,direction,span,w,h):
    if '--' in sys.argv and name not in sys.argv[sys.argv.index('--')+1:]:
        return
    focus=Vector(focus);unit=Vector(direction).normalized()
    cam.location=focus+unit*500;cam.rotation_euler=(-unit).to_track_quat('-Z','Y').to_euler();cam.data.ortho_scale=span
    sign=-1 if unit.y<0 else 1
    settings=[((-47,sign*28,70),52000,37),((33,-sign*42,37),56000,36),
              ((51,sign*38,18),28000,38),((-36,-sign*8,91),26000,70)]
    for obj,(vec,power,size) in zip(lights,settings):
        obj.location=focus+Vector(vec);obj.rotation_euler=(focus-obj.location).to_track_quat('-Z','Y').to_euler()
        obj.data.energy=power;obj.data.size=size
    scene.render.resolution_percentage=100;scene.render.resolution_x=w;scene.render.resolution_y=h
    scene.render.filepath=str(OUT/(name+'.png'));bpy.ops.render.render(write_still=True)


shot('plan',(384.8,0,22),(.010,.0002,1),83,780,710)
shot('face',(385,0,23),(1,-.06,.85),70,780,680)
shot('flank_clean',(379,0,23),(.06,-1,.14),87,1000,510)
shot('flank_bores',(374,0,23),(.085,1,.20),104,1000,510)
shot('profile_clean',(383,0,22),(0,-1,.012),70,975,590)
