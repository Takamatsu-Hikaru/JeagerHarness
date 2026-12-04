import bpy, math
sc=bpy.context.scene
for o in sc.objects:
    if o.type=='LIGHT':
        d=o.data
        props={p.identifier: getattr(d,p.identifier) for p in d.bl_rna.properties if not p.is_readonly and p.identifier in ('volume_factor','use_shadow','energy','use_volumetric','shadow_soft_size','angle','use_custom_distance','cutoff_distance','diffuse_factor','specular_factor','transmission_factor')}
        print(o.name, d.type, props, 'rotq', tuple(round(v,3) for v in o.rotation_quaternion) if o.rotation_mode=='QUATERNION' else 'euler')
print('camera clip', sc.camera.data.clip_start, sc.camera.data.clip_end)
print('view layer passes', [(p.identifier, getattr(sc.view_layers[0], p.identifier, None)) for p in sc.view_layers[0].bl_rna.properties if p.identifier.startswith('use_pass') and getattr(sc.view_layers[0],p.identifier,False)])
