import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy, sr
bpy.ops.wm.read_factory_settings(use_empty=True)
root = sr.asset.load("car")
for nm in ("car_white","car_grey","car_pad","car_belly","car_glass"):
    m = bpy.data.materials.get(nm)
    if not m: continue
    print("====", nm, "nodes", len(m.node_tree.nodes))
    for n in m.node_tree.nodes:
        ins = [(i.name, getattr(i,'default_value',None) if not i.is_linked else 'LINKED') for i in n.inputs]
        print("  ", n.type, n.name, ins[:5])
    b = [n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED'][0]
    print("  basecolor linked:", b.inputs['Base Color'].is_linked, "from", b.inputs['Base Color'].links[0].from_node.type if b.inputs['Base Color'].is_linked else None)
