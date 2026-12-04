import bpy
sc=bpy.context.scene
e=sc.eevee
keys=[p.identifier for p in e.bl_rna.properties if not p.is_readonly]
out=[]
for k in keys:
    try:
        v=getattr(e,k)
        if hasattr(v,'__len__') and not isinstance(v,str): v=tuple(v)
        out.append(f"{k}={v}")
    except Exception: pass
print("EEVEE " + " ".join(out))
print("RENDER use_motion", sc.render.use_motion_blur, "film_transparent", sc.render.film_transparent, "use_compositing", sc.render.use_compositing)
print("VIEW", sc.view_settings.view_transform, sc.view_settings.look, sc.view_settings.exposure, sc.view_settings.gamma)
