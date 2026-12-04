import sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy

sc = bpy.context.scene
sc.frame_set(2475)
print("[dbg] frame", sc.frame_current, "camera", sc.camera.name, sc.camera.location[:], sc.camera.rotation_mode)
for ob in bpy.data.objects:
    if ob.type == 'LIGHT':
        print("[dbg] light", ob.name, ob.data.type, "energy", round(ob.data.energy, 1),
              "loc", [round(v, 1) for v in ob.location])
    if ob.type == 'MESH' and ob.name.startswith(("bay_", "wk_")):
        print("[dbg] obj", ob.name, "hide_render", ob.hide_render,
              "world", [round(v, 1) for v in ob.matrix_world.translation])
print("[dbg] exposure", sc.view_settings.exposure, "look", sc.view_settings.look, sc.view_settings.view_transform)
