import bpy, math
from mathutils import Vector
sc = bpy.context.scene
sc.frame_set(701)
print("view", sc.view_settings.view_transform, "look", sc.view_settings.look, "exp", sc.view_settings.exposure)
print("world", sc.world.name if sc.world else None, "nodes", sc.world.use_nodes if sc.world else None)
if sc.world and sc.world.use_nodes:
    for n in sc.world.node_tree.nodes:
        if n.type=='BACKGROUND': print("  bg", round(n.inputs['Strength'].default_value,3), tuple(round(v,2) for v in n.inputs['Color'].default_value))
        if n.type=='TEX_SKY': print("  sky", n.sky_type, 'el', round(math.degrees(n.sun_elevation),1), 'rot', round(math.degrees(n.sun_rotation),1), 'dust', round(n.dust_density,2))
for o in sc.objects:
    if o.type=='LIGHT':
        print("light", o.name, o.data.type, "energy", o.data.energy, "volume_factor", getattr(o.data,'volume_factor',None), "use_shadow", o.data.use_shadow)
        if o.data.type=='SUN': print("   angle", round(math.degrees(o.data.angle),1))
for o in sc.objects:
    if o.type=='MESH' and o.data.materials and any(m and m.get('sr_kind') in ('smoke','steam') for m in o.data.materials):
        m=[m for m in o.data.materials if m and m.get('sr_kind') in ('smoke','steam')][0]
        print("smoke", o.name, "dims", tuple(round(v,1) for v in o.dimensions), "loc", tuple(round(v,1) for v in o.location), "kind", m.get('sr_kind'), "ms", m.get('sr_ms'))
        for n in m.node_tree.nodes:
            if n.bl_idname=='ShaderNodeVolumePrincipled':
                print("   density linked", n.inputs['Density'].is_linked, "emis linked", n.inputs['Emission Strength'].is_linked, "aniso", n.inputs['Anisotropy'].default_value)
        break
print("compositor", sc.use_nodes, [n.bl_idname for n in sc.node_tree.nodes] if sc.use_nodes else None)
