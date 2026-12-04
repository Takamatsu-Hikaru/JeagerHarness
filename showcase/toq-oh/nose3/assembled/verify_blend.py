"""Read back the saved editable train, then compare meshes and the played joint transforms."""
from pathlib import Path
import json
import bpy
import numpy as np

project=Path(__file__).resolve().parents[2]
live=project.parent/"toq-oh/export/scene_green_N3C"
out=project/"notes/nose3/N3C/assembly"
source=json.loads((live/"scene.json").read_text(encoding="utf8"))
anim=json.loads((live/"animation.json").read_text(encoding="utf8"))
scene=bpy.context.scene;assert scene.frame_end==anim["frame_count"]-1
moulds=json.loads((out/"solids/parts.json").read_text())
for part in moulds:
    name=part["name"];ob=bpy.data.objects[name];data=np.load(out/"solids"/(name+".npz"))
    assert ob.parent.name=="f_nose | joint" and len(ob.data.polygons)==len(data["f"])
    coords=np.empty(3*len(data["v"]),dtype=np.float32)
    ob.data.vertices.foreach_get("co",coords)
    assert np.array_equal(coords.reshape(-1,3),data["v"])
    material_ids=np.empty(len(data["f"]),dtype=np.int32)
    ob.data.polygons.foreach_get("material_index",material_ids)
    assert np.array_equal(material_ids,data["mat"])
err=0.
for frame in range(anim["frame_count"]):
    scene.frame_set(frame)
    for key,track in anim["tracks"].items():
        actual=np.array(bpy.data.objects[key+" | joint"].matrix_world)
        err=max(err,float(abs(actual-np.array(track[frame]).reshape(4,4)).max()))
assert err<.0002
assert {m.name:m.frame for m in scene.timeline_markers}=={m["name"]:m["frame"] for m in anim["events"]}
result=dict(scene=source["source"]["revision"],blend=Path(bpy.data.filepath).name,
            vertex_material_readback=len(moulds),animated_groups=len(anim["tracks"]),
            sampled_frames=anim["frame_count"],max_matrix_element_error=err,markers=len(anim["events"]))
(out/result["scene"]/"blend-check.json").write_text(json.dumps(result,indent=2))
print(result)
