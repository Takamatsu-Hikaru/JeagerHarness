import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy, sr
bpy.ops.wm.read_factory_settings(use_empty=True)
root = sr.asset.load("car")
names = {}
for o in bpy.data.objects:
    if o.type == 'MESH':
        for m in o.data.materials:
            if m and m.name not in names:
                names[m.name] = 1
                bsdf = None
                if m.use_nodes:
                    for n in m.node_tree.nodes:
                        if n.type == 'BSDF_PRINCIPLED':
                            bsdf = n; break
                if bsdf:
                    bc = tuple(round(v,3) for v in bsdf.inputs['Base Color'].default_value[:3])
                    rough = round(bsdf.inputs['Roughness'].default_value,2)
                    print("MAT", m.name, "base", bc, "rough", rough)
                else:
                    print("MAT", m.name, "(no principled)")
