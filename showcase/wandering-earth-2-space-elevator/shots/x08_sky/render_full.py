"""Render selected frames at full resolution with preview samples (for judging detail).
usage: bash tools/bl.sh --blend shots/x08_sky/scene.blend shots/x08_sky/render_full.py -- 1069,1146"""
import os, sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy, sr
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
frames = [int(x) for x in (argv[0] if argv else "1069").split(",")]
HERE = os.path.dirname(os.path.abspath(__file__))
sc = bpy.context.scene
sr.scene.quality("preview")
sc.render.resolution_percentage = 100
out = os.path.join(HERE, "out", "full")
os.makedirs(out, exist_ok=True)
for f in frames:
    sc.frame_set(f)
    sc.render.filepath = os.path.join(out, f"{f:04d}.png")
    bpy.ops.render.render(write_still=True)
    print("[full]", f)
