"""Local render helper used until tools/render.sh exists (and for quick probes).
usage: bash tools/bl.sh --blend shots/x05_ignition/scene.blend shots/x05_ignition/render_local.py -- 587,600,620 [preview]
"""
import os
import sys

sys.path.insert(0, r"D:\Craft\projects\shot-replica")

import bpy

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
frames = [int(x) for x in (argv[0] if argv else "587").split(",")]
quality = argv[1] if len(argv) > 1 else None
out = argv[2] if len(argv) > 2 else None

HERE = os.path.dirname(os.path.abspath(__file__))
sc = bpy.context.scene
if quality:
    import sr
    sr.scene.quality(quality)
qtag = sc.get("sr_quality", quality or "preview")
outdir = out or os.path.join(HERE, "out", qtag)
os.makedirs(outdir, exist_ok=True)
sc.render.image_settings.file_format = 'PNG'
for f in frames:
    sc.frame_set(f)
    sc.render.filepath = os.path.join(outdir, f"{f:04d}.png")
    bpy.ops.render.render(write_still=True)
    print("[render_local]", f)
