"""Diagnostic: render a frame at final settings with motion blur off (and on)."""
import sys

sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy
import sr

sc = bpy.context.scene
args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
frames = [int(x) for x in args[0].split(",")]
mblur = args[1] == "on"

sr.scene.quality("final")
sc.render.use_motion_blur = mblur
sc.render.use_compositing = True
sc.render.image_settings.file_format = 'PNG'
for f in frames:
    sc.frame_set(f)
    sc.render.filepath = (r"D:\Craft\projects\shot-replica\shots\n01_seat_lock\out\diag"
                          + "\\" + f"{f:04d}_mb{'on' if mblur else 'off'}.png")
    bpy.ops.render.render(write_still=True)
    print("[diag] wrote", sc.render.filepath)
