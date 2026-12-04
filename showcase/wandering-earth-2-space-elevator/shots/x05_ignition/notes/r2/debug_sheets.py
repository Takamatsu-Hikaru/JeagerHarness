import sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy

sc = bpy.context.scene
names = [o.name for o in sc.objects if o.name.startswith("flame")]
print("[dbg] objects:", names)
for nm in ["flame_body_far", "flame_core_far", "flame_body_near", "flame_core_near"]:
    ob = bpy.data.objects.get(nm)
    if ob is None:
        print("[dbg] missing", nm); continue
    mats = [m.name for m in ob.data.materials]
    print("[dbg]", nm, "verts", len(ob.data.vertices), "uv", len(ob.data.uv_layers), "mats", mats,
          "hide", ob.hide_render, "scale", tuple(ob.scale))
    if mats:
        m = bpy.data.materials[mats[0]]
        n = m.node_tree.nodes.get("Emission", None)
        for node in m.node_tree.nodes:
            if node.type == 'EMISSION':
                print("[dbg]   emission strength linked", node.inputs["Strength"].is_linked,
                      "color", tuple(round(v, 2) for v in node.inputs["Color"].default_value))
# hide everything except sheets, backdrop, nozzle glows, then render
keep = ("flame_body", "flame_core", "backdrop", "noz_", "pod_")
for o in list(sc.objects):
    if o.type in {'MESH', 'CURVE'} and not any(o.name.startswith(k) for k in keep):
        o.hide_render = True
sc.render.resolution_percentage = 50
sc.frame_set(587)
sc.render.filepath = r"D:\Craft\projects\shot-replica\shots\x05_ignition\notes\r2\debug_sheets.png"
bpy.ops.render.render(write_still=True)
print("[dbg] wrote", sc.render.filepath)
