"""Open the released editable R9 train in Blender, replace S by its physical moulds."""
import bpy
import json
import math
import sys
from pathlib import Path
import numpy as np
from mathutils import Vector

root=Path(__file__).resolve().parents[2]
out=root/"notes/nose3/N3C/chest"
args=sys.argv[sys.argv.index("--")+1:]
version=args[0];dest=out/version;dest.mkdir(parents=True,exist_ok=True)
scene=bpy.context.scene
spec=json.loads((root.parent/"toq-oh/export/scene_green_S/scene.json").read_text(encoding="utf8"))
joint=bpy.data.objects["s_nose | joint"];group=bpy.data.collections["s_nose"]
if "old" not in args:
    for obj in list(joint.children):bpy.data.objects.remove(obj,do_unlink=True)
    for rec in json.loads((out/"solids/parts.json").read_text(encoding="utf8")):
        name=rec["name"];a=np.load(out/"solids"/(name+".npz"))
        verts=a["v"].astype(np.float32);faces=a["f"].astype(np.int32)
        mesh=bpy.data.meshes.new(name)
        mesh.vertices.add(len(verts));mesh.vertices.foreach_set("co",verts.ravel())
        mesh.loops.add(3*len(faces));mesh.loops.foreach_set("vertex_index",faces.ravel())
        mesh.polygons.add(len(faces));mesh.polygons.foreach_set("loop_start",np.arange(0,3*len(faces),3,dtype=np.int32))
        for k in spec["materials"]:mesh.materials.append(bpy.data.materials[k])
        mesh.polygons.foreach_set("material_index",a["mat"].astype(np.int32))
        mesh.update(calc_edges=True);mesh.set_sharp_from_angle(angle=math.radians(30))
        mesh.polygons.foreach_set("use_smooth",np.ones(len(faces),bool));mesh.update()
        obj=bpy.data.objects.new("S | "+name,mesh);group.objects.link(obj);obj.parent=joint
scene.frame_set(0)
for obj in [o for o in scene.objects if o.type=="LIGHT" and o.name!="Car light"]:
    obj.location.x=387-obj.location.x
    obj.rotation_euler=(Vector((384,0,23))-obj.location).to_track_quat("-Z","Y").to_euler()
cam=scene.camera;scene.render.resolution_percentage=100;scene.cycles.samples=5
clay=bpy.data.materials.get("Inspection clay") or bpy.data.materials.new("Inspection clay")
clay.diffuse_color=(.46,.48,.47,1);clay.use_nodes=True;clay.use_fake_user=True
clay.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value=clay.diffuse_color
def setview(focus,eye,scale,w,h):
    direction=Vector(eye).normalized()
    cam.location=Vector(focus)+direction*660;cam.rotation_euler=(-direction).to_track_quat("-Z","Y").to_euler()
    cam.data.ortho_scale=scale;scene.render.resolution_x=w;scene.render.resolution_y=h
def shot(name,focus,eye,scale,w,h,grey=False):
    setview(focus,eye,scale,w,h)
    scene.view_layers[0].material_override=clay if grey else None
    scene.render.filepath=str(dest/(name+".png"));bpy.ops.render.render(write_still=True)
default=((382,0,23),(1,-.86,.76),85,830,620)
setview(*default)
scene.view_layers[0].material_override=None
for area in bpy.context.screen.areas:
    if area.type=="VIEW_3D":
        sp=area.spaces.active;sp.clip_end=3500;sp.overlay.show_overlays=False;sp.shading.color_type="MATERIAL"
        sp.region_3d.view_location=(382,0,23);sp.region_3d.view_distance=100;sp.region_3d.view_rotation=cam.rotation_euler.to_quaternion()
bpy.context.preferences.filepaths.save_version=0
if "old" not in args:bpy.ops.wm.save_as_mainfile(filepath=str(out/"Green_S_train.blend"),compress=True)
for name,view in [
    ("holed",((382,0,22),(.06,-1,.095),82,880,510)),
    ("clear",((384,0,22),(.04,1,.09),78,880,510)),
    ("face",((383,0,21),(1,.01,.90),74,650,670)),
    ("top",((384,0,22),(.08,0,1),80,650,680)),
    ("oblique",default)]:
    shot(name,*view)
if "full" in args:
    shot("oblique_clay",*default,True)
    shot("clear_clay",(384,0,22),(.04,1,.16),78,880,510,True)
    shot("train",(186,0,25),(.50,-1,.48),460,1250,370)
    for fr in [120,168,224]:
        scene.frame_set(fr)
        p=joint.matrix_world@Vector((383,0,22))
        shot(f"fold_{fr}",p,(1,-1,.58),135,880,580)
