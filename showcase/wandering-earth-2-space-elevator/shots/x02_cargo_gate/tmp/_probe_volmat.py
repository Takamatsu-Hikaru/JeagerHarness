import sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy
m = bpy.data.materials.get("steam_1_smoke")
print("[v] mat", m, "use_nodes", m.use_nodes if m else None)
if m:
    nt = m.node_tree
    out = next((n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'), None)
    print("[v] output volume linked", out.inputs["Volume"].is_linked if out else None,
          "surface linked", out.inputs["Surface"].is_linked if out else None)
    for n in nt.nodes:
        if n.type == 'PRINCIPLED_VOLUME':
            print("[v] principled volume density linked", n.inputs['Density'].is_linked,
                  "emission strength", n.inputs['Emission Strength'].default_value)
o = bpy.data.objects.get("steam_1")
if o:
    print("[v] obj visible", o.visible_get(), "hide_render", o.hide_render, "bounds", tuple(round(v,1) for v in o.dimensions))
