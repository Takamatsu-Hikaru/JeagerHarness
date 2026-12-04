import sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy
sc = bpy.context.scene
for nm in ["flame_body_far", "flame_core_far", "flame_merge_body", "flame_merge_core"]:
    ob = bpy.data.objects.get(nm)
    if not ob:
        print("[st] missing", nm); continue
    m = ob.data.materials[0]
    nd = m.node_tree.nodes.get("strength")
    ad = m.node_tree.animation_data
    nfc = len(ad.action.fcurves) if ad and ad.action else 0
    print("[st]", nm, "node", nd.name if nd else None, "mat_fcurves", nfc)
for f in (587, 659):
    sc.frame_set(f)
    for nm in ["flame_body_far", "flame_merge_body", "flame_merge_core"]:
        ob = bpy.data.objects.get(nm); nd = ob.data.materials[0].node_tree.nodes.get("strength")
        val = nd.inputs[1].default_value
        print(f"[st] frame {f} {nm} strength={val:.2f}")
