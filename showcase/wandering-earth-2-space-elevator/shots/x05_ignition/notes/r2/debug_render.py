"""Render x05 scene at frame(s) with object-name groups hidden.
usage: bash tools/bl.sh --blend shots/x05_ignition/scene.blend \
       shots/x05_ignition/notes/r2/debug_render.py -- 587,620 "halo,smoke" out_name
Hide groups by prefix keywords: halo, smoke, flame, backdrop, pod, left, right, lights
"""
import os
import sys

sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy
import sr

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
frames = [int(x) for x in (argv[0] if argv else "587").split(",")]
groups = [g.strip() for g in (argv[1] if len(argv) > 1 else "").split(",") if g.strip()]
tag = argv[2] if len(argv) > 2 else "dbg"

HERE = os.path.dirname(os.path.abspath(__file__))
SC = bpy.context.scene
sr.scene.quality("preview")
outdir = os.path.join(HERE, "dbg")
os.makedirs(outdir, exist_ok=True)
hidden = []
for ob in SC.objects:
    n = ob.name.lower()
    for g in groups:
        if g == "light":
            if ob.type == 'LIGHT':
                ob.hide_render = True; hidden.append(ob.name)
        elif g in n:
            ob.hide_render = True; hidden.append(ob.name)
            break
print("[dbg] hidden", len(hidden), sorted(hidden)[:40])
SC.render.image_settings.file_format = 'PNG'
for f in frames:
    SC.frame_set(f)
    SC.render.filepath = os.path.join(outdir, f"{tag}_{f:04d}.png")
    bpy.ops.render.render(write_still=True)
    print("[dbg] rendered", f)
