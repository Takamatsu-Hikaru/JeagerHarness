"""Replace only revised carriage meshes in the editable, animated S4 train or paired assembly."""
import bpy
from pathlib import Path
import sys,json,math
import numpy as np
from mathutils import Vector

root=Path(__file__).resolve().parents[2];out=root/"notes/nose3/N3C/carriage"
combo="pair" in sys.argv
src=root.parent/"toq-oh/export"/("scene_green_pink_C5" if combo else "scene_green_C5")
spec=json.loads((src/"scene.json").read_text(encoding="utf8"))
changed=set(spec["source"]["carriage"]["moulds"])
dt=np.dtype([("normal","<f4",3),("v","<f4",(3,3)),("attr","<u2")])
for group in spec["parts"]:
    for rec in group["pieces"]:
        name=rec["name"].removeprefix("g_")
        if name not in changed:continue
        obj=bpy.data.objects[name]
        tri=np.fromfile(src/rec["mesh"],dtype=dt,offset=84)["v"]
        v,idx=np.unique(tri.reshape(-1,3),axis=0,return_inverse=True)
        mesh=bpy.data.meshes.new(name+" C5");mesh.vertices.add(len(v));mesh.vertices.foreach_set("co",v.ravel())
        mesh.loops.add(idx.size);mesh.loops.foreach_set("vertex_index",idx.ravel().astype(np.int32))
        mesh.polygons.add(len(tri));mesh.polygons.foreach_set("loop_start",np.arange(0,idx.size,3,dtype=np.int32))
        mesh.materials.append(bpy.data.materials[rec["material"]]);mesh.update(calc_edges=True)
        mesh.set_sharp_from_angle(angle=math.radians(26))
        # Keep the broad flat wall flat even where a tiny bevel meets a large triangle.
        normals=np.empty((len(tri),3),np.float32);mesh.polygons.foreach_get("normal",normals.ravel())
        mesh.polygons.foreach_set("use_smooth",np.max(np.abs(normals),axis=1)<.99997);mesh.update()
        old=obj.data;obj.data=mesh
        if old.users==0:bpy.data.meshes.remove(old)
scene=bpy.context.scene
if not combo:
    centre=Vector((206,0,23));unit=Vector((-.21,-1,.33)).normalized();camera=scene.camera
    camera.location=centre+unit*650;camera.rotation_euler=(-unit).to_track_quat("-Z","Y").to_euler()
    camera.data.ortho_scale=338;scene.render.resolution_x=1450;scene.render.resolution_y=480
    for light in [o for o in scene.objects if o.type=="LIGHT"]:
        x,y,z,power,size={"Long reflection":(91,-69,116,180000,94),"Cab fill":(225,-72,101,150000,95),
                          "Shoulder edge":(316,49,106,185000,83),"Window rail":(321,-91,55,81000,92),
                          "Car light":(150,59,160,105000,130)}.get(light.name,(206,-80,120,70000,100))
        light.location=(x,y,z);light.rotation_euler=(Vector((x,0,24))-light.location).to_track_quat("-Z","Y").to_euler()
        light.data.energy=power;light.data.size=size
    for area in bpy.context.screen.areas:
        if area.type=="VIEW_3D":
            space=area.spaces.active;space.region_3d.view_rotation=camera.rotation_euler.to_quaternion()
            space.region_3d.view_location=centre;space.region_3d.view_distance=405
bpy.context.preferences.filepaths.save_version=0
file=out/("Green_Pink_C5.blend" if combo else "Green_C5.blend")
bpy.ops.wm.save_as_mainfile(filepath=str(file),compress=True)
