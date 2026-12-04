"""Lighting check for final local F solids, the A hinge, and the first few mm of A."""
import json
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Vector

root=Path(__file__).resolve().parents[2]
folder=root/'notes/nose3/Blue/F'/sys.argv[-1]
ref=root.parent/'toq-oh/export/scene_green_C5/scene.json'
materials=json.loads(ref.read_text(encoding='utf8'))['materials']
materials['axle_steel']={'color':[.039,.036,.034],'metallic':.73,'roughness':.37}
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
palette={}
for name,data in materials.items():
    mat=bpy.data.materials.new(name);mat.use_nodes=True
    node=mat.node_tree.nodes['Principled BSDF']
    rgb=data['color'] if name!='body' else [.022,.095,.38]
    node.inputs['Base Color'].default_value=(*rgb,1);node.inputs['Metallic'].default_value=data.get('metallic',0)
    node.inputs['Roughness'].default_value=data.get('roughness',.3)
    palette[name]=mat
def add_mesh(name,file,material):
    d=np.load(file);v=np.array(d['v'],np.float32,order='C');f=np.array(d['f'],np.int32,order='C')
    mesh=bpy.data.meshes.new(name);mesh.vertices.add(len(v));mesh.vertices.foreach_set('co',v.ravel())
    mesh.loops.add(f.size);mesh.loops.foreach_set('vertex_index',f.ravel())
    mesh.polygons.add(len(f));mesh.polygons.foreach_set('loop_start',np.arange(0,f.size,3,dtype=np.int32));mesh.update(calc_edges=True)
    for m in palette.values():mesh.materials.append(m)
    ids=d['face_id'].astype(int)-50000 if 'face_id' in d else np.full(len(f),list(palette).index(material))
    ids=np.where((ids>=0)&(ids<len(palette)),ids,list(palette).index(material))
    mesh.polygons.foreach_set('material_index',ids.astype(np.int32));mesh.set_sharp_from_angle(angle=np.deg2rad(29.0))
    mesh.polygons.foreach_set('use_smooth',np.ones(len(f),dtype=bool))
    obj=bpy.data.objects.new(name,mesh);scene.collection.objects.link(obj)
for rec in json.loads((folder/'closed_solids.json').read_text(encoding='utf8'))['parts']:
    add_mesh(rec['name'],folder/'solids'/(rec['name']+'.npz'),rec['material'])
for file in (folder/'fixed_interface').glob('*.npz'):
    with np.load(file) as d:material=str(d['material'].item())
    add_mesh(file.stem,file,material)
world=bpy.data.worlds.new('Studio grey');scene.world=world;world.use_nodes=True
world.node_tree.nodes['Background'].inputs[0].default_value=(.32,.34,.36,1);world.node_tree.nodes['Background'].inputs[1].default_value=.63
def area(name,at,target,w,h,power):
    l=bpy.data.lights.new(name,'AREA');l.shape='RECTANGLE';l.size=w;l.size_y=h;l.energy=power
    o=bpy.data.objects.new(name,l);scene.collection.objects.link(o);o.location=at;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
area('High forward bank',(-64,19,103),(0,0,25),42,66,68000)
area('Side fill',(-22,-78,52),(2,0,24),47,34,33500)
area('Rear reflection',(62,17,97),(15,0,30),62,37,68000)
cam=bpy.data.cameras.new('Review');obj=bpy.data.objects.new('Review',cam);scene.collection.objects.link(obj);scene.camera=obj
scene.render.engine='CYCLES';scene.cycles.samples=12;scene.cycles.use_denoising=True;scene.render.resolution_percentage=100
cam.clip_end=700;scene.render.image_settings.file_format='PNG'
for name,loc,at,lens,ratio in [('door_lit',(27,91,32),(27.5,19.,24.4),76,(720,690)),('front_lit',(-125,-4,91),(-4,0,24),59,(720,780)),('flank_lit',(8,167,42),(8,0,20),53,(820,480)),('oblique_lit',(-92,79,85),(-1,0,21),59,(740,630)),('top_lit',(-.5,.3,193),(8,0,20),58,(580,750))]:
    obj.location=loc
    quat=(Vector(at)-obj.location).to_track_quat('-Z','Y')
    if name=='top_lit':
        from mathutils import Matrix
        right=Vector((0,-1,0));back=(Vector(loc)-Vector(at)).normalized();up=back.cross(right).normalized();right=up.cross(back).normalized()
        quat=Matrix((right,up,back)).transposed().to_quaternion()
    obj.rotation_euler=quat.to_euler();cam.lens=lens;scene.render.resolution_x,scene.render.resolution_y=ratio
    scene.render.filepath=str(folder/(name+'.png'));bpy.ops.render.render(write_still=True)
