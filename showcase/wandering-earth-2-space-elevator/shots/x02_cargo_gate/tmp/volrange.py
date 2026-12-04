import bpy
e=bpy.context.scene.eevee
for p in e.bl_rna.properties:
    if 'volum' in p.identifier: print(p.identifier,getattr(e,p.identifier),p.description)
for o in bpy.context.scene.objects:
    if o.name.startswith('rolling vapour'):
        print(o.name,[round(x,2) for x in o.location],[round(x,2) for x in o.dimensions])
