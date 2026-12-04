"""Blender-side renderer used by tools/render.sh (do not call directly).
args after --: --frames 660,670 --quality preview --out <dir>"""
import argparse
import os
import sys
import time

import bpy

sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--frames", required=True)
ap.add_argument("--quality", default="preview")
ap.add_argument("--out", required=True)
a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
frames = [int(x) for x in a.frames.split(",") if x.strip()]
sc = bpy.context.scene
if sc.camera is None:
    raise RuntimeError("[sr] render: scene has no camera (sr.cam.make sets scene.camera)")
sr.scene.quality(a.quality)
sc.render.use_compositing = True
sc.render.image_settings.file_format = 'PNG'
sc.render.image_settings.color_mode = 'RGB'
os.makedirs(a.out, exist_ok=True)
if not (sc.frame_start <= min(frames) and max(frames) <= sc.frame_end):
    print(f"[sr] WARNING frames {min(frames)}..{max(frames)} outside scene range {sc.frame_start}..{sc.frame_end}")
times = []
for f in frames:
    t = time.time()
    sc.frame_set(f)
    sc.render.filepath = os.path.join(a.out, f"{f:04d}.png")
    bpy.ops.render.render(write_still=True)
    dt = time.time() - t
    times.append(dt)
    print(f"[sr] frame {f:04d}  {dt:6.1f} s  -> {sc.render.filepath}", flush=True)
print(f"[sr] rendered {len(frames)} frames at '{a.quality}', mean {sum(times)/len(times):.1f} s/frame, "
      f"{sc.render.resolution_x * sc.render.resolution_percentage // 100}x"
      f"{sc.render.resolution_y * sc.render.resolution_percentage // 100}", flush=True)
