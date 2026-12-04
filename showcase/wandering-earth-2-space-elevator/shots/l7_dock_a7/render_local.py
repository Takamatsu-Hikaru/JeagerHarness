"""Local render helper (tools/render.sh did not exist when this shot was built).
usage: bash tools/bl.sh --blend shots/l7_dock_a7/scene.blend shots/l7_dock_a7/render_local.py -- <frames> <quality> [tag]
frames comma-separated, e.g. 2610,2650,2690. Writes shots/l7_dock_a7/out/<quality><tag>/NNNN.png
"""
import os
import sys
import time

import bpy

sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr

HERE = os.path.dirname(os.path.abspath(__file__))
argv = [a for a in (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []) if a != "--"]
frames = [int(x) for x in argv[0].split(",") if x.strip()]
quality = argv[1] if len(argv) > 1 else "preview"
tag = argv[2] if len(argv) > 2 else ""
outdir = os.path.join(HERE, "out", quality + tag)
os.makedirs(outdir, exist_ok=True)

sr.scene.quality(quality)
sc = bpy.context.scene
sc.render.image_settings.file_format = 'PNG'
t_all = time.time()
for f in frames:
    t0 = time.time()
    sc.frame_set(f)
    sc.render.filepath = os.path.join(outdir, "%04d.png" % f)
    bpy.ops.render.render(write_still=True)
    print("[render] %d %.2fs" % (f, time.time() - t0))
print("[render] total %.1fs" % (time.time() - t_all))
