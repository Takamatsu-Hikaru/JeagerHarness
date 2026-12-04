"""One-off: add arm retraction rig to build.py."""
p = r"D:\Craft\projects\shot-replica\shots\x03_platform\build.py"
s = open(p, encoding="utf-8").read()

s = s.replace("import math\nimport json\nimport random\nimport sys",
              "import math\nimport json\nimport random\nimport sys\nfrom math import radians")

s = s.replace("def image_emit(name, path, strength=1.0):", '''def pivot(name, loc, parent=None):
    e = bpy.data.objects.new(name, None)
    e.empty_display_type = 'PLAIN_AXES'
    e.empty_display_size = 1.0
    bpy.context.scene.collection.objects.link(e)
    e.matrix_world = Matrix.Translation(Vector(loc))
    if parent is not None:
        e.parent = parent
        e.matrix_parent_inverse = parent.matrix_world.inverted()
    return e


def group_under(pnt, objs):
    for o in objs:
        mw = o.matrix_world.copy()
        o.parent = pnt
        o.matrix_parent_inverse = pnt.matrix_world.inverted()
        o.matrix_world = mw


def image_emit(name, path, strength=1.0):''')

s = s.replace('''    # upper link: thick sleeve + bright rod
    sr.geo.tube(f"arm{tag}_upper", Mx, Ex, 1.7, verts=16, mat=M["arm"])
    sr.geo.tube(f"arm{tag}_upper_rod", Mx + (Ex - Mx) * 0.58, Ex - d1 * 0.4, 0.85, verts=12, mat=M["hydraulic"])
    # hydraulic ram alongside the upper link
    side_vec = d1.cross(Vector((0, 0, 1))).normalized()
    off = side_vec * 2.9 + Vector((0, 0, -0.6))
    sr.geo.tube(f"arm{tag}_ram_sleeve", Mx + off, Mx + off + (Ex - Mx) * 0.52, 1.0, verts=12, mat=M["arm"])
    sr.geo.tube(f"arm{tag}_ram", Mx + off + (Ex - Mx) * 0.42, Ex + off * 0.55, 0.6, verts=10, mat=M["hydraulic"])
    # lower link: long cylinder with rings
    sr.geo.tube(f"arm{tag}_lower", Ex, Cx, 1.45, verts=16, mat=M["arm"])
    sr.geo.tube(f"arm{tag}_lower_end", Ex + (Cx - Ex) * 0.55, Cx - d2 * 0.5, 0.95, verts=12, mat=M["arm_light"])''',
'''    up_objs = []
    lo_objs = []
    # upper link: thick sleeve + bright rod
    up_objs.append(sr.geo.tube(f"arm{tag}_upper", Mx, Ex, 1.7, verts=16, mat=M["arm"]))
    up_objs.append(sr.geo.tube(f"arm{tag}_upper_rod", Mx + (Ex - Mx) * 0.58, Ex - d1 * 0.4, 0.85, verts=12, mat=M["hydraulic"]))
    # hydraulic ram alongside the upper link
    side_vec = d1.cross(Vector((0, 0, 1))).normalized()
    off = side_vec * 2.9 + Vector((0, 0, -0.6))
    up_objs.append(sr.geo.tube(f"arm{tag}_ram_sleeve", Mx + off, Mx + off + (Ex - Mx) * 0.52, 1.0, verts=12, mat=M["arm"]))
    up_objs.append(sr.geo.tube(f"arm{tag}_ram", Mx + off + (Ex - Mx) * 0.42, Ex + off * 0.55, 0.6, verts=10, mat=M["hydraulic"]))
    # lower link: long cylinder with rings
    lo_objs.append(sr.geo.tube(f"arm{tag}_lower", Ex, Cx, 1.45, verts=16, mat=M["arm"]))
    lo_objs.append(sr.geo.tube(f"arm{tag}_lower_end", Ex + (Cx - Ex) * 0.55, Cx - d2 * 0.5, 0.95, verts=12, mat=M["arm_light"]))''')

s = s.replace('''        rings.append(sr.geo.cyl(f"arm{tag}_ring_{int(t*100)}", 1.62, 0.6, loc=p, verts=16, mat=M["arm"]))
        ring.rotation_mode = 'QUATERNION'
        ring.rotation_quaternion = (Cx - Ex).to_track_quat('Z', 'Y')''',
'''        ring = sr.geo.cyl(f"arm{tag}_ring_{int(t*100)}", 1.62, 0.6, loc=p, verts=16, mat=M["arm"])
        ring.rotation_mode = 'QUATERNION'
        ring.rotation_quaternion = (Cx - Ex).to_track_quat('Z', 'Y')
        lo_objs.append(ring)''')

s = s.replace('''    sr.geo.tube(f"arm{tag}_lower_rod",
                Ex + (Cx - Ex) * 0.10 + Vector((0, 0, 1.6)),
                Ex + (Cx - Ex) * 0.72 + Vector((0, 0, 1.4)), 0.45, verts=8, mat=M["hydraulic"])''',
'''    lo_objs.append(sr.geo.tube(f"arm{tag}_lower_rod",
                Ex + (Cx - Ex) * 0.10 + Vector((0, 0, 1.6)),
                Ex + (Cx - Ex) * 0.72 + Vector((0, 0, 1.4)), 0.45, verts=8, mat=M["hydraulic"]))''')

s = s.replace('''    sr.geo.box(f"arm{tag}_head", (4.4, 3.8, 3.2), loc=Cx + Vector((0, 0, -1.6)), mat=M["arm"])
    sr.geo.box(f"arm{tag}_finger_a", (1.5, 1.7, 4.2), loc=Cx + Vector((1.9, 0, -4.2)), mat=M["hose"])
    sr.geo.box(f"arm{tag}_finger_b", (1.5, 1.7, 4.2), loc=Cx + Vector((-1.9, 0, -4.2)), mat=M["hose"])
    sr.geo.cyl(f"arm{tag}_head_pin", 0.8, 5.0, loc=Cx + Vector((0, 0, -1.6)), rot=(0, 90, 0),
               verts=12, mat=M["hydraulic"])
    sr.geo.box(f"arm{tag}_pad", (3.4, 2.6, 0.9), loc=Cx + Vector((0, 0, -6.4)), mat=M["hose"])''',
'''    lo_objs.append(sr.geo.box(f"arm{tag}_head", (4.4, 3.8, 3.2), loc=Cx + Vector((0, 0, -1.6)), mat=M["arm"]))
    lo_objs.append(sr.geo.box(f"arm{tag}_finger_a", (1.5, 1.7, 4.2), loc=Cx + Vector((1.9, 0, -4.2)), mat=M["hose"]))
    lo_objs.append(sr.geo.box(f"arm{tag}_finger_b", (1.5, 1.7, 4.2), loc=Cx + Vector((-1.9, 0, -4.2)), mat=M["hose"]))
    lo_objs.append(sr.geo.cyl(f"arm{tag}_head_pin", 0.8, 5.0, loc=Cx + Vector((0, 0, -1.6)), rot=(0, 90, 0),
               verts=12, mat=M["hydraulic"]))
    lo_objs.append(sr.geo.box(f"arm{tag}_pad", (3.4, 2.6, 0.9), loc=Cx + Vector((0, 0, -6.4)), mat=M["hose"]))''')

s = s.replace('''    hose(f"arm{tag}_hose", [Mx + Vector((0, 1.5, -5)), mid + Vector((0, 8, -20)),
                            Ex + Vector((0, 6, -14)), Ex + Vector((0, 2.2, -2.0))],
         0.30, M["hose"])
    hose(f"arm{tag}_hose2", [Ex + Vector((0, 0, -2.5)), Cx + Vector((0, 5, -9)),
                             Cx + Vector((0, 0, -2.5))], 0.24, M["hose"])''',
'''    up_objs.append(hose(f"arm{tag}_hose", [Mx + Vector((0, 1.5, -5)), mid + Vector((0, 8, -20)),
                            Ex + Vector((0, 6, -14)), Ex + Vector((0, 2.2, -2.0))],
         0.30, M["hose"]))
    lo_objs.append(hose(f"arm{tag}_hose2", [Ex + Vector((0, 0, -2.5)), Cx + Vector((0, 5, -9)),
                             Cx + Vector((0, 0, -2.5))], 0.24, M["hose"]))''')

s = s.replace('''    sr.geo.box(f"arm{tag}_carriage", (4.0, 4.5, 3.0), loc=b1 - (b1 - b0).normalized() * 8,
               mat=M["tower_rib"])''',
'''    sr.geo.box(f"arm{tag}_carriage", (4.0, 4.5, 3.0), loc=b1 - (b1 - b0).normalized() * 8,
               mat=M["tower_rib"])
    # ---- retraction: upper link pivots at M, lower link at E (follows the upper pivot)
    axis = (bpy.context.scene.camera.matrix_world.to_quaternion() @ Vector((0, 0, -1))).normalized()
    pU = pivot(f"arm{tag}_pivotU", Mx)
    group_under(pU, up_objs)
    pE = pivot(f"arm{tag}_pivotE", Ex, parent=pU)
    group_under(pE, lo_objs)
    sgn = -1.0 if side > 0 else 1.0
    for p_, deg in ((pU, 1.0), (pE, 5.0)):
        p_.rotation_mode = 'QUATERNION'
        p_.rotation_quaternion = Quaternion(axis, 0.0)
        p_.keyframe_insert("rotation_quaternion", frame=F0)
        p_.rotation_quaternion = Quaternion(axis, radians(sgn * deg))
        p_.keyframe_insert("rotation_quaternion", frame=F1)''')

open(p, "w", encoding="utf-8").write(s)
print("patched arms")
