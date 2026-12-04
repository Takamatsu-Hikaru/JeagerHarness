import bpy
o=bpy.data.objects['ped_bridge']
print("slots", [m.name if m else None for m in o.data.materials])
from collections import Counter
c=Counter(p.material_index for p in o.data.polygons)
print("faces per slot", dict(c))
print("verts", len(o.data.vertices), "polys", len(o.data.polygons))
print("loc", tuple(round(v,2) for v in o.location))
for m in o.data.materials:
    if m and m.name.startswith('bridge_glass'):
        print("glass mat", m.name, "nodes", [(n.bl_idname, n.inputs.get('Strength').default_value if n.bl_idname=='ShaderNodeEmission' else '') for n in m.node_tree.nodes])
