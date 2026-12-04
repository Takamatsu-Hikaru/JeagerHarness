"""Build an editable Blender train, animate the released joint tracks, photograph the actual assembly."""
import sys,json,math,os
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector,Matrix,Quaternion

root=Path(__file__).resolve().parents[2]
out=root/"notes/nose3/N3C/assembly"
live=root.parent/"toq-oh/export/scene_green_N3C"
version=sys.argv[sys.argv.index("--")+1] if "--" in sys.argv else "r1"
renders=out/version;renders.mkdir(parents=True,exist_ok=True)
spec=json.loads((live/"scene.json").read_text(encoding="utf-8"))
anim=json.loads((live/"animation.json").read_text(encoding="utf-8"))
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.unit_settings.system="METRIC";scene.unit_settings.scale_length=.001
scene.frame_start=0;scene.frame_end=anim["frame_count"]-1
scene.render.fps=anim["fps"]
materials={}
for name,m in spec["materials"].items():
    mat=bpy.data.materials.new(name)
    # Values in the workbench are the project palette in linear scene space.
    mat.diffuse_color=(*m["color"],1)
    mat.use_nodes=True
    bsdf=mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value=mat.diffuse_color
    bsdf.inputs["Roughness"].default_value=max(.16,m.get("roughness",.36))
    bsdf.inputs["Metallic"].default_value=m.get("metallic",0.)
    if name=="grey_pebble":
        noise=mat.node_tree.nodes.new("ShaderNodeTexNoise");noise.inputs["Scale"].default_value=19.
        coords=mat.node_tree.nodes.new("ShaderNodeTexCoord");mat.node_tree.links.new(coords.outputs["Object"],noise.inputs["Vector"])
        bump=mat.node_tree.nodes.new("ShaderNodeBump");bump.inputs["Strength"].default_value=.32;bump.inputs["Distance"].default_value=.055
        mat.node_tree.links.new(noise.outputs["Fac"],bump.inputs["Height"]);mat.node_tree.links.new(bump.outputs["Normal"],bsdf.inputs["Normal"])
    materials[name]=mat
clay=bpy.data.materials.new("Inspection clay");clay.diffuse_color=(.46,.48,.47,1)
clay.use_nodes=True
clay_bsdf=clay.node_tree.nodes.get("Principled BSDF")
clay_bsdf.inputs["Base Color"].default_value=clay.diffuse_color
clay_bsdf.inputs["Roughness"].default_value=.35
nodes={};groups={};all_objects=[]
local=out/"solids"
physical=json.loads((local/"parts.json").read_text())
def mesh_obj(name,v,f,mat_ids,palette,group,parent):
    mesh=bpy.data.meshes.new(name);mesh.vertices.add(len(v));mesh.vertices.foreach_set("co",v.ravel())
    mesh.loops.add(3*len(f));mesh.loops.foreach_set("vertex_index",f.ravel())
    mesh.polygons.add(len(f));mesh.polygons.foreach_set("loop_start",np.arange(0,3*len(f),3,dtype=np.int32))
    for m in palette:mesh.materials.append(m)
    if mat_ids is not None:mesh.polygons.foreach_set("material_index",mat_ids.astype(np.int32))
    mesh.update(calc_edges=True)
    mesh.set_sharp_from_angle(angle=math.radians(27))
    mesh.polygons.foreach_set("use_smooth",np.ones(len(f),bool))
    mesh.update()
    obj=bpy.data.objects.new(name,mesh);group.objects.link(obj);obj.parent=parent
    all_objects.append(obj);return obj

for part in spec["parts"]:
    key=part["id"];group=bpy.data.collections.new(key);scene.collection.children.link(group);groups[key]=group
    parent=bpy.data.objects.new(key+" | joint",None);group.objects.link(parent);nodes[key]=parent
    parent.empty_display_size=1.5
    if key=="f_nose":
        for record in physical:
            n=record["name"];data=np.load(local/(n+".npz"))
            mesh_obj(n,data["v"],data["f"],data["mat"],list(materials.values()),group,parent)
    else:
        for piece in part["pieces"]:
            path=live/piece["mesh"]
            tri=np.fromfile(path,dtype=[("n","<f4",3),("v","<f4",(3,3)),("a","<u2")],offset=84)["v"]
            v,idx=np.unique(tri.reshape(-1,3),axis=0,return_inverse=True);f=idx.reshape(-1,3).astype(np.int32)
            mesh_obj(piece["name"],v,f,None,[materials[piece["material"]]],group,parent)
    parent.rotation_mode="QUATERNION"
    prev=None
    for i,vals in enumerate(anim["tracks"][key]):
        matrix=Matrix(np.asarray(vals).reshape(4,4).tolist())
        loc,rot,scale=matrix.decompose()
        if prev is not None:rot.make_compatible(prev)
        prev=rot.copy()
        parent.location=loc;parent.rotation_quaternion=rot;parent.scale=scale
        for prop in ["location","rotation_quaternion","scale"]:parent.keyframe_insert(data_path=prop,frame=i,group=key)
for event in anim["events"]:scene.timeline_markers.new(event["name"],frame=event["frame"])
scene.frame_set(0)
camdata=bpy.data.cameras.new("Studio");camdata.type="ORTHO";camdata.clip_end=3500
camera=bpy.data.objects.new("Studio",camdata);scene.collection.objects.link(camera);scene.camera=camera
scene.render.engine="CYCLES";scene.cycles.samples=8;scene.cycles.use_denoising=True
s=scene.display.shading;s.light="STUDIO";s.color_type="MATERIAL";s.show_shadows=True
s.show_cavity=True;s.cavity_type="WORLD";s.cavity_ridge_factor=.77;s.cavity_valley_factor=.9
s.curvature_ridge_factor=.7;s.curvature_valley_factor=.7;s.show_specular_highlight=True
s.background_type="WORLD";scene.world=bpy.data.worlds.new("Backdrop");scene.world.use_nodes=True
bg=scene.world.node_tree.nodes["Background"];bg.inputs["Color"].default_value=(.36,.38,.40,1);bg.inputs["Strength"].default_value=.68
def softbox(name,at,size,power,focus):
    light=bpy.data.lights.new(name,"AREA");light.energy=power;light.shape="DISK";light.size=size
    obj=bpy.data.objects.new(name,light);scene.collection.objects.link(obj)
    obj.location=at;obj.rotation_euler=(Vector(focus)-obj.location).to_track_quat("-Z","Y").to_euler()
softbox("Long reflection",(-35,70,94),68,64000,(15,0,19))
softbox("Cab fill",(-65,-64,51),68,35000,(5,0,21))
softbox("Shoulder edge",(60,-12,92),47,63000,(18,0,20))
softbox("Car light",(265,45,145),170,125000,(198,0,22))
softbox("Window rail",(-25,5,108),60,31500,(0,0,27))
strip=bpy.data.lights["Window rail"];strip.shape="RECTANGLE";strip.size=58;strip.size_y=9
scene.view_settings.view_transform="AgX"
scene.render.resolution_percentage=100;scene.render.image_settings.file_format="PNG"
def shot(name,focus,eye,scale,w=880,h=640,clay_mode=False):
    direction=Vector(eye).normalized();center=Vector(focus)
    camera.location=center+direction*640
    camera.rotation_euler=(-direction).to_track_quat("-Z","Y").to_euler()
    camera.data.ortho_scale=scale;scene.render.resolution_x=w;scene.render.resolution_y=h
    s.color_type="SINGLE" if clay_mode else "MATERIAL";s.single_color=(.51,.52,.51)
    scene.view_layers[0].material_override=clay if clay_mode else None
    scene.render.filepath=str(renders/(name+".png"));bpy.ops.render.render(write_still=True)

# Close-ups keep the real fixed tongue, neighbouring car A and axle in view.
for mode in ["colour","clay"]:
    grey=mode=="clay"
    shot("side_"+mode,(9,0,22),(-.025,1,.065),96,920,500,grey)
    shot("oblique_"+mode,(4,0,21),(-.94,.72,.66),90,820,640,grey)
    shot("face_"+mode,(3,0,21),(-1,.035,.95),85,720,740,grey)
    shot("top_"+mode,(6,0,22),(-.12,.006,1),88,720,740,grey)
    shot("flank_"+mode,(9,0,17),(-.18,-1,.20),91,960,510,grey)
shot("skirt",(11,0,10),(.04,-1,-.09),87,1020,440)
shot("train",(186,0,25),(-.55,1,.48),465,1300,380)
for frame,name in [(40,"in_motion"),(55,"folded")]:
    scene.frame_set(frame)
    p=nodes["lower"].matrix_world@Vector((29,0,29))
    shot(name,p,(-.55,.90,.46),138,940,640)
scene.frame_set(0);shot("start",(9,0,21),(-.83,.80,.55),98,940,640)
scene.render.resolution_x=1100;scene.render.resolution_y=760
bpy.context.preferences.filepaths.save_version=0
for area in bpy.context.screen.areas:
    if area.type=="VIEW_3D":
        space=area.spaces.active;space.clip_end=3500;space.shading.color_type="MATERIAL"
        space.overlay.show_overlays=False
        space.region_3d.view_rotation=camera.rotation_euler.to_quaternion()
        space.region_3d.view_distance=102;space.region_3d.view_location=(9,0,21)
bpy.ops.wm.save_as_mainfile(filepath=str(out/"Green_F_train.blend"),compress=True)
