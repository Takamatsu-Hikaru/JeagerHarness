import bpy, sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
sc = bpy.context.scene
sc.frame_set(270)
far = bpy.data.objects.get("bg_far")
print("FAR", far, far.location, far.dimensions)
me = far.data
print("uv layers", [l.name for l in me.uv_layers])
for p in me.polygons:
    for li in p.loop_indices:
        uv = me.uv_layers.active.data[li].uv
        if li % 2 == 0:
            print("uv", li, round(uv.x,3), round(uv.y,3))
m = far.data.materials[0]
print("mat", m.name)
for n in m.node_tree.nodes:
    print("node", n.type, getattr(getattr(n,'image',None),'filepath',None), getattr(getattr(n,'image',None),'size',None))
for o in bpy.data.objects:
    if o.type != 'CAMERA' and o.name not in ("bg_far",):
        o.hide_render = True
sc.render.filepath = r"D:\Craft\projects\shot-replica\shots\x03_platform\out\debug\far.png"
sc.render.resolution_percentage = 100
bpy.ops.render.render(write_still=True)
