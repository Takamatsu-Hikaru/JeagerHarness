import bpy
for ob in bpy.data.objects:
    if 'throat' in ob.name.lower() or 'flame' in ob.name.lower():
        print(ob.name, ob.type, 'hide_render=', ob.hide_render, 'children=', [c.name for c in ob.children])
