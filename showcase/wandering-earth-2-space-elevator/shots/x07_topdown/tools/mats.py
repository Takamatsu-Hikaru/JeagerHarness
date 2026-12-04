import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy
for m in bpy.data.materials:
    if not m.use_nodes: continue
    n=m.node_tree.nodes.get("Principled BSDF")
    if not n: continue
    bc=tuple(round(v,3) for v in n.inputs["Base Color"].default_value)
    print(m.name, 'base',bc, 'rough',round(n.inputs["Roughness"].default_value,2))
