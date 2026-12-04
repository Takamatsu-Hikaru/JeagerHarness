"""Check the saved Blender rig, including the frame the entire shell clears the crop."""
import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica"); import sr
import json
from pathlib import Path

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sc = bpy.context.scene
root = sc.objects["Windowed transfer cabin"]
marks = json.loads((HERE/"lines"/"rail_marks.json").read_text())
bbox = [root.matrix_world.inverted() @ child.matrix_world @ Vector(co)
        for child in root.children for co in child.bound_box]
rows = []
in_frame = []
for frame in range(sc.frame_start,sc.frame_end+1):
    sc.frame_set(frame)
    def project(p):
        return world_to_camera_view(sc,sc.camera,root.matrix_world @ Vector(p))
    p = project((0,0,.88))
    pixel = Vector((p.x*1280,(1-p.y)*564))
    if str(frame) in marks:
        group,xy = marks[str(frame)]
        rows.append(f"{frame} {group:17s} {xy[0]:5.0f} {xy[1]:5.0f} "
                    f"{pixel.x:8.2f} {pixel.y:8.2f} {(pixel-Vector(xy)).length:7.2f}")
    # Homogeneous frustum planes: rejection on any one plane proves that the
    # whole assembly is outside. Test the corners of every visible part.
    pts = [project(corner) for corner in bbox]
    if not any(all(test(q) for q in pts) for test in (
        lambda q:q.z<sc.camera.data.clip_start,lambda q:q.x<0,lambda q:q.x>1,
        lambda q:q.y<0,lambda q:q.y>1)):
        in_frame.append(frame)
body = "Frame Set               Ref x Ref y   Rig x    Rig y   Error px\n" + "\n".join(rows)
body += f"\nLast frame overlapping camera crop (all mesh bounds): {max(in_frame)}\n"
print(body)
(HERE/"lines"/"rail_errors.txt").write_text(body)
