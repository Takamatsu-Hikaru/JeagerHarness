"""Make portable .blend files from the two published Studio scenes, keeping physical nose moulds."""
import json
import math
import sys
from pathlib import Path
import bpy
import numpy as np
from mathutils import Matrix,Vector

root=Path(__file__).resolve().parents[2]
out=root/"notes/nose3/N3C/chest"
args=sys.argv[sys.argv.index("--")+1:];combo=args[0]=="pair"
scene_path=root.parent/"toq-oh/export"/("scene_green_pink_S" if combo else "scene_green_S_final")
spec=json.loads((scene_path/"scene.json").read_text(encoding="utf8"))
anim=json.loads((scene_path/"animation.json").read_text(encoding="utf8"))
output=out/("Green_Pink_Dock.blend" if combo else "Green_S_final.blend")
geometry_type=np.dtype([("normal","<f4",3),("v","<f4",(3,3)),("attr","<u2")])
scene=bpy.context.scene
def import_stl(rec,group,node,name):
    triangles=np.fromfile(scene_path/rec["mesh"],dtype=geometry_type,offset=84)["v"]
    v,idx=np.unique(triangles.reshape(-1,3),axis=0,return_inverse=True);f=idx.reshape(-1,3)
    mesh=bpy.data.meshes.new(name);mesh.vertices.add(len(v));mesh.vertices.foreach_set("co",v.ravel())
    mesh.loops.add(3*len(f));mesh.loops.foreach_set("vertex_index",f.astype(np.int32).ravel())
    mesh.polygons.add(len(f));mesh.polygons.foreach_set("loop_start",np.arange(0,3*len(f),3,dtype=np.int32))
    mesh.materials.append(bpy.data.materials[rec["material"]]);mesh.update(calc_edges=True)
    mesh.set_sharp_from_angle(angle=math.radians(29));mesh.polygons.foreach_set("use_smooth",np.ones(len(f),bool));mesh.update()
    obj=bpy.data.objects.new(name,mesh);group.objects.link(obj);obj.parent=node

def track(node,key):
    node.animation_data_clear();node.rotation_mode="QUATERNION";prior=None
    for i,values in enumerate(anim["tracks"][key]):
        loc,q,sz=Matrix(np.asarray(values).reshape(4,4).tolist()).decompose()
        if prior is not None:q.make_compatible(prior)
        prior=q.copy()
        node.location=loc;node.rotation_quaternion=q;node.scale=sz
        for prop in ["location","rotation_quaternion","scale"]:node.keyframe_insert(data_path=prop,frame=i,group=key)

for k,m in spec["materials"].items():
    if bpy.data.materials.get(k):continue
    mat=bpy.data.materials.new(k);mat.diffuse_color=(*m["color"],1);mat.use_nodes=True
    b=mat.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value=mat.diffuse_color;b.inputs["Roughness"].default_value=m.get("roughness",.35)
    b.inputs["Metallic"].default_value=m.get("metallic",0.)
nodes={}
for part in spec["parts"]:
    key=part["id"];green=not combo or key.startswith("g_");short=key.removeprefix("g_")
    if green:
        group=bpy.data.collections[short];node=bpy.data.objects[short+" | joint"]
        if short in ("upper","arm_clip"):
            separate={"arm_cradle__body","arm_clip_shank__copper","d__body","arm_clip__copper"}
            for obj in list(node.children):
                if obj.name in separate:bpy.data.objects.remove(obj,do_unlink=True)
            for rec in part["pieces"]:
                name=rec["name"].removeprefix("g_")
                if name in separate:import_stl(rec,group,node,name)
    else:
        group=bpy.data.collections.new(key);scene.collection.children.link(group)
        node=bpy.data.objects.new(key+" | joint",None);group.objects.link(node);node.empty_display_size=1.5
        for q in part["pieces"]:import_stl(q,group,node,q["name"])
    if combo:
        group.name=key;node.name=key+" | joint"
    track(node,key);nodes[key]=node
scene.timeline_markers.clear()
for ev in anim["events"]:scene.timeline_markers.new(ev["name"],frame=ev["frame"])
scene.frame_start=0;scene.frame_end=anim["frame_count"]-1;scene.render.fps=anim["fps"]
cam=scene.camera
def view(centre,eye,span,size):
    v=Vector(eye).normalized();target=Vector(centre)
    cam.location=target+v*700;cam.rotation_euler=(-v).to_track_quat("-Z","Y").to_euler();cam.data.ortho_scale=span
    scene.render.resolution_x,scene.render.resolution_y=size
    for area in bpy.context.screen.areas:
        if area.type=="VIEW_3D":
            space=area.spaces.active;space.region_3d.view_rotation=cam.rotation_euler.to_quaternion()
            space.region_3d.view_distance=1.4*span;space.region_3d.view_location=target;space.clip_end=3500
            space.overlay.show_overlays=False;space.shading.color_type="MATERIAL"
if combo:
    centre=(-37,-33,278);eye=(-1,-.70,.38);span=248
    for obj in [x for x in scene.objects if x.type=="LIGHT"]:
        if obj.name=="Car light":
            obj.location=(-170,-78,475);target=Vector(centre)
        else:
            delta=obj.location-Vector((384,0,22));obj.location=Vector((-32,-26,324))+delta;target=Vector((-40,-28,320))
        obj.rotation_euler=(target-obj.location).to_track_quat("-Z","Y").to_euler()
    scene.frame_set(next(e["frame"] for e in anim["events"] if "回扣" in e["name"]))
    view(centre,eye,span,(810,900))
else:
    scene.frame_set(0);view((382,0,23),(1,-.86,.76),86,(830,620))
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(output),compress=True)
if combo:
    gallery=out/"dock_views";gallery.mkdir(exist_ok=True);scene.cycles.samples=7
    for name,frame,focus,dirn,scale,sz in [
        ("dock_assembly",149,centre,eye,span,(810,900)),
        ("dock_full",149,(-37,-32,194),(-1,-.67,.24),438,(780,990)),
        ("preseat",47,(-31,-44,331),(-.85,-.18,.42),121,(900,620)),
        ("seated",149,(-31,-44,331),(-.85,-.18,.42),121,(900,620)),
        ("withdrawn",282,(-31,-44,331),(-.85,-.18,.42),121,(900,620))]:
        scene.frame_set(frame);view(focus,dirn,scale,sz)
        scene.render.filepath=str(gallery/(name+".png"));bpy.ops.render.render(write_still=True)
