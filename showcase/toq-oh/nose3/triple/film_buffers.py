"""Export the render buffers and the nine evaluated cameras from the native scene."""
import bpy
import json
from pathlib import Path
import numpy as np

root=Path(__file__).resolve().parents[2]
dest=root/"notes/triple/film/buffers"
dest.mkdir(exist_ok=True,parents=True)
studio=root.parent/"toq-oh/export/scene_triple_RGB"
spec=json.loads((studio/"scene.json").read_text(encoding="utf8"))
groups=[]
for group in spec["parts"]:
    gid=group["id"]
    node=bpy.data.objects[gid]
    for obj in node.children:
        mesh=obj.data
        mesh.calc_loop_triangles()
        tri=np.empty((len(mesh.loop_triangles),3),np.int32)
        mesh.loop_triangles.foreach_get("loops",tri.ravel())
        mat=np.empty(len(tri),np.int32)
        mesh.loop_triangles.foreach_get("material_index",mat)
        idx=np.empty(len(mesh.loops),np.int32)
        mesh.loops.foreach_get("vertex_index",idx)
        vert=np.empty((len(mesh.vertices),3),np.float32)
        mesh.vertices.foreach_get("co",vert.ravel())
        norm=np.empty((len(mesh.loops),3),np.float32)
        mesh.corner_normals.foreach_get("vector",norm.ravel())
        for mi in np.unique(mat):
            loops=tri[mat==mi].ravel()
            arr=np.column_stack([vert[idx[loops]],norm[loops]])
            key=str(len(groups))
            arr.tofile(dest/(key+".bin"))
            groups.append([gid,mesh.materials[mi].name,key])

scene=bpy.context.scene
cameras=[]
for i in range(scene.frame_end+1):
    scene.frame_set(i)
    cam=scene.camera
    projection=cam.calc_matrix_camera(bpy.context.evaluated_depsgraph_get(),x=1280,y=720)
    cameras.append([np.asarray(projection@cam.matrix_world.inverted()).tolist(),list(cam.matrix_world.translation)])
(dest/"scene.json").write_text(json.dumps(dict(groups=groups,cameras=cameras,materials=spec["materials"])),encoding="utf8")
