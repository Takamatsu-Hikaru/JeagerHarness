"""Reopen a shipped Blender file and compare source triangles, materials and every joint frame."""
import bpy
import json
import sys
from pathlib import Path
import numpy as np

root=Path(__file__).resolve().parents[2];out=root/"notes/nose3/N3C/chest"
pair="pair" in sys.argv
src=root.parent/"toq-oh/export"/("scene_green_pink_S" if pair else "scene_green_S_final")
if "--scene-dir" in sys.argv:src=Path(sys.argv[sys.argv.index("--scene-dir")+1])
report=Path(sys.argv[sys.argv.index("--report-dir")+1]) if "--report-dir" in sys.argv else out
def read(path):return json.loads(path.read_text(encoding="utf8"))
s=read(src/"scene.json");a=read(src/"animation.json");scene=bpy.context.scene
dt=np.dtype([("normal","<f4",3),("v","<f4",(3,3)),("attr","<u2")])
node_map={};total=0;tri_count=0;max_error=0
for part in s["parts"]:
    key=part["id"];node=bpy.data.objects[key+" | joint"];node_map[key]=node
    physical=key.removeprefix("g_") in ("s_nose","f_nose")
    if physical:
        foot=key.endswith("f_nose")
        folder=(root/"notes/nose3/N3C/assembly" if foot else out)/"solids"
        records=read(folder/"parts.json")
        assert len(node.children)==len(records),(key,len(node.children),len(records))
        for rec in records:
            name=rec["name"];obj=bpy.data.objects[name if foot else "S | "+name];assert obj.parent==node
            data=np.load(folder/(name+".npz"));v=np.empty_like(data["v"]);obj.data.vertices.foreach_get("co",v.ravel())
            f=np.empty((len(obj.data.loops),),np.int32);obj.data.loops.foreach_get("vertex_index",f)
            mat=np.empty(len(obj.data.polygons),np.int32);obj.data.polygons.foreach_get("material_index",mat)
            assert np.array_equal(v,data["v"]) and np.array_equal(f,data["f"].ravel()) and np.array_equal(mat,data["mat"]),name
            for ix in np.unique(mat):assert obj.data.materials[ix].name==list(s["materials"])[ix]
            total+=1;tri_count+=len(mat)
    else:
        assert len(node.children)==len(part["pieces"]),(key,len(node.children),len(part["pieces"]))
        for rec in part["pieces"]:
            obj=bpy.data.objects[rec["name"].removeprefix("g_")];assert obj.parent==node,rec["name"]
            ref=np.memmap(src/rec["mesh"],dtype=dt,mode="r",offset=84)["v"]
            v=np.empty((len(obj.data.vertices),3),np.float32);obj.data.vertices.foreach_get("co",v.ravel())
            f=np.empty(len(obj.data.loops),np.int32);obj.data.loops.foreach_get("vertex_index",f)
            assert np.array_equal(v[f].reshape(-1,3,3),ref) and obj.data.materials[0].name==rec["material"],rec["name"]
            total+=1;tri_count+=len(ref)
for i in range(a["frame_count"]):
    scene.frame_set(i)
    for key,node in node_map.items():
        err=np.abs(np.array(node.matrix_world)-np.array(a["tracks"][key][i]).reshape(4,4)).max()
        max_error=max(max_error,float(err))
assert max_error<.0002,max_error
assert [(x.name,x.frame) for x in scene.timeline_markers]==[(e["name"],e["frame"]) for e in a["events"]]
result=dict(file=Path(bpy.data.filepath).name,groups=len(node_map),meshes=total,triangles=tri_count,frames=a["frame_count"],
            geometry_and_materials_match=True,events_match=True,max_matrix_component_error=max_error)
label="pair" if pair else "green"
(report/f"native_{label}.json").write_text(json.dumps(result,indent=2),encoding="utf8")
print(result)
