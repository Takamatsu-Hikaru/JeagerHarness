"""Blender side: load one built asset into an empty scene and save it as a plain .blend for the workbench converter.
usage: bash tools/bl.sh tools/export_for_workbench.py -- <asset> <out.blend>"""
import sys
import bpy

sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr  # noqa: E402

asset, out = sys.argv[sys.argv.index("--") + 1:][:2]
sr.scene.reset(shot_id=f"wb_{asset}", f0=1, f1=1)
root = sr.asset.load(asset)
# keep only geometry the converter can use; drop lights/cameras that came with the asset
for ob in list(bpy.data.objects):
    if ob.type in {"LIGHT", "CAMERA"}:
        bpy.data.objects.remove(ob, do_unlink=True)
bpy.context.view_layer.update()
dropped = 0
for ob in list(bpy.data.objects):          # zero-scale objects (used to hide things) break the converter's matrix inverse
    if ob.type != "EMPTY" and abs(ob.matrix_world.to_3x3().determinant()) < 1e-12:
        bpy.data.objects.remove(ob, do_unlink=True); dropped += 1
if dropped:
    print(f"[wb] {asset}: dropped {dropped} zero-scale objects")
n = sum(1 for ob in bpy.data.objects if ob.type in {"MESH", "CURVE", "SURFACE", "FONT", "META"})
bpy.ops.wm.save_as_mainfile(filepath=out)
print(f"[wb] {asset}: {n} geometry objects -> {out}")
