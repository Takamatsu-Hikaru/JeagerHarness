import bpy, math
from mathutils import Vector
sc = bpy.context.scene
cam = sc.camera
sc.frame_set(0)
dg = bpy.context.evaluated_depsgraph_get()
print("cam loc", tuple(round(v,3) for v in cam.matrix_world.translation))
fwd = cam.matrix_world.to_3x3() @ Vector((0,0,-1))
print("cam fwd", tuple(round(v,3) for v in fwd), "lens", cam.data.lens, "dof", cam.data.dof.use_dof, cam.data.dof.focus_distance, cam.data.dof.aperture_fstop)
for o in sc.objects:
    if o.type == 'LIGHT':
        print("light", o.name, o.data.type, "energy", o.data.energy, "rot", tuple(round(math.degrees(a),1) for a in o.rotation_euler))
# ray cast through frame centre and a few points
for name,(sx,sy) in {'centre':(0,0),'left':(-0.5,0),'right':(0.5,0),'bottom':(0,-0.6),'top':(0,0.6)}.items():
    # camera ray via view frame
    fr = cam.data.view_frame(scene=sc)
    # fr: 4 corners; interpolate
    x = sx; y = sy
    p = fr[0]*1.0
    # corners order: top-right, bottom-right, bottom-left, top-left (approx)
    tr, br, bl, tl = fr
    p = (tr*(0.5+0.5*x) + tl*(0.5-0.5*x))*0.5 + (br*(0.5+0.5*x) + bl*(0.5-0.5*x))*0.5
    # simpler bilinear
    p = (tl+tr)/2*(0.5+0.5*y) + (bl+br)/2*(0.5-0.5*y)
    p = p*(0.5+0.5*x) + ((tl+bl)/2*(0.5+0.5*y) + (tr+br)/2*(0.5-0.5*y))*(0.5-0.5*x)
    d = cam.matrix_world.to_3x3() @ p.normalized()
    hit, loc, nor, idx, obj, mat = sc.ray_cast(dg, cam.matrix_world.translation, d)
    print(name, "hit", hit, obj.name if obj else None, tuple(round(v,2) for v in loc) if hit else None)
print("volumes:", [o.name for o in sc.objects if o.type=='MESH' and any(m and m.get('sr_kind') for m in o.data.materials)])
for o in sc.objects:
    if o.type=='MESH':
        for m in o.data.materials:
            if m and m.get('sr_kind'): print("  volume-ish", o.name, m.get('sr_kind'), 'density node?', len(m.node_tree.nodes) if m.use_nodes else 0)
