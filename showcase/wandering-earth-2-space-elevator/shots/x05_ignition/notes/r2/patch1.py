import re
p = 'shots/x05_ignition/build.py'
s = open(p, encoding='utf-8').read()
orig = s

def rep(a, b, count=1):
    global s
    if a not in s:
        print('MISS:', a.splitlines()[0][:80])
        return
    s = s.replace(a, b, count)

# 1) screen_poly: fix normals toward camera
rep("""    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in vs], [], [tuple(range(len(vs)))])
    me.validate()
    ob = bpy.data.objects.new(name, me)""",
"""    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in vs], [], [tuple(range(len(vs)))])
    me.validate()
    me.update()
    # make the face point at the camera (winding must face -view)
    if len(vs) >= 3:
        n = (vs[1] - vs[0]).cross(vs[2] - vs[0])
        if n.dot(-c) < 0:
            me.flip_normals()
    ob = bpy.data.objects.new(name, me)""")

# 2) add screen_bar before screen_ring
rep("""def screen_ring(name, cxy, rx, ry, depth, radius, mat, n=48, tilt=0.0, dy=0.0):""",
"""def screen_bar(name, a, b, width_px, thick_m, mat):
    \"\"\"Camera-facing bar between two (fx, fy, depth) points with a width in reference pixels.\"\"\"
    ax, ay = a[0] * 1280.0, a[1] * 564.0
    bx, by = b[0] * 1280.0, b[1] * 564.0
    dx, dy = bx - ax, by - ay
    L = max(1e-6, math.hypot(dx, dy))
    nx, ny = -dy / L, dx / L
    hw = width_px * 0.5
    front = []
    for x, y, d in ((ax, ay, a[2]), (bx, by, b[2])):
        for s in (1, -1):
            front.append(world(((x + nx * hw * s) / 1280.0, (y + ny * hw * s) / 564.0, d)))
    fwd = world((a[0], a[1], a[2] + thick_m)) - world((a[0], a[1], a[2]))
    back = [p + fwd for p in front]
    vs = front + back
    c = sum(vs, Vector()) / len(vs)
    me = bpy.data.meshes.new(name)
    faces = [(0, 1, 3, 2), (7, 6, 4, 5), (0, 2, 6, 4), (1, 5, 7, 3), (2, 3, 7, 6), (0, 4, 5, 1)]
    me.from_pydata([tuple(v - c) for v in vs], [], faces)
    me.validate()
    me.update()
    ob = bpy.data.objects.new(name, me)
    ob.location = c
    bpy.context.collection.objects.link(ob)
    if mat:
        me.materials.append(mat)
    return ob


def screen_ring(name, cxy, rx, ry, depth, radius, mat, n=48, tilt=0.0, dy=0.0):""")

# 3) pod ribs/grille
rep("""        objs.append(beam(f"pod_rib_{i}", (x, y, 12.15),
                         (x + 0.020 * math.cos(a), y + 0.011 * math.sin(a), 12.15),
                         0.0035, 0.003, M["under2"]))""",
"""        objs.append(screen_bar(f"pod_rib_{i}", (x, y, 12.15),
                               (x + 0.020 * math.cos(a), y + 0.011 * math.sin(a), 12.15),
                               3.0, 0.05, M["under2"]))""")
rep("""        objs.append(beam(f"pod_grille_{i}", (0.665, yy, 12.35), (0.728, yy + 0.008, 12.3),
                         0.0045, 0.0035, M["rim"]))""",
"""        objs.append(screen_bar(f"pod_grille_{i}", (0.665, yy, 12.35), (0.728, yy + 0.008, 12.3),
                               3.0, 0.05, M["rim"]))""")
rep('objs.append(sr.geo.tube(f"pod_pipe_{i}", tuple(A), tuple(B), 0.022, verts=8,',
    'objs.append(sr.geo.tube(f"pod_pipe_{i}", tuple(A), tuple(B), 0.035, verts=8,')

# 4) strut
rep('objs.append(beam("pod_strut", (0.600, 0.165, 11.75), (0.447, 0.558, 9.10),\n                     0.105, 0.16, M["rim2"]))',
    'objs.append(beam("pod_strut", (0.600, 0.165, 11.45), (0.447, 0.558, 8.75),\n                     0.20, 0.22, M["rim2"]))')
rep('objs.append(beam("pod_strut_tip", (0.462, 0.495, 9.75), (0.443, 0.563, 9.05),\n                     0.060, 0.075, M["dark"]))',
    'objs.append(beam("pod_strut_tip", (0.462, 0.495, 9.40), (0.443, 0.563, 8.72),\n                     0.09, 0.10, M["dark"]))')

# 5) remove stray shell
rep("""    # outer flared shell: wide at the mouth (local +Z = axis)
    loc = M0 - axis * (BELL_LEN * 0.5)
    q = axis.to_track_quat('Z', 'Y')
    shell = sr.geo.cyl(f"noz_shell_{nm}", R * 0.60, BELL_LEN, loc=tuple(loc),
                       rot=tuple(math.degrees(a) for a in q.to_euler()), verts=48,
                       mat=M["bell"])
    # cylinder sits centred; shift so the wide (radius R) end is at the mouth: rebuild as cone
    bpy.data.objects.remove(shell, do_unlink=True)
    shell = _cone_at(f"noz_shell_{nm}", R * 0.60, R, BELL_LEN, M0, axis, M["bell"], 48)""",
"""    # outer flared shell: wide at the mouth (local +Z = axis)
    shell = _cone_at(f"noz_shell_{nm}", R * 0.60, R, BELL_LEN, M0, axis, M["bell"], 48)""")

# 6) left details
rep("""        objs.append(beam(f"left_machine_rib_{i}", (x, 0.005, 14.6), (x + 0.012, 0.13, 13.6),
                         0.006, 0.006, M["hull2"]))""",
"""        objs.append(screen_bar(f"left_machine_rib_{i}", (x, 0.005, 14.6),
                               (x + 0.012, 0.13, 13.6), 4.0, 0.06, M["hull2"]))""")
rep('objs.append(beam("left_arm", (-0.03, 0.192, 13.2), (0.232, 0.246, 11.6),\n                     0.030, 0.052, M["hull"]))',
    'objs.append(beam("left_arm", (-0.03, 0.192, 13.2), (0.232, 0.246, 11.6),\n                     0.30, 0.42, M["hull"]))')
rep('objs.append(beam("left_arm_low", (-0.03, 0.262, 13.0), (0.196, 0.292, 11.8),\n                     0.020, 0.030, M["hull2"]))',
    'objs.append(beam("left_arm_low", (-0.03, 0.262, 13.0), (0.196, 0.292, 11.8),\n                     0.18, 0.24, M["hull2"]))')
rep('objs.append(beam("left_bracket", (0.218, 0.222, 11.9), (0.255, 0.272, 11.4),\n                     0.055, 0.060, M["grey"]))',
    'objs.append(beam("left_bracket", (0.218, 0.222, 11.9), (0.255, 0.272, 11.4),\n                     0.26, 0.34, M["grey"]))')
rep('objs.append(beam("left_brace", (0.240, 0.255, 11.5), (0.272, 0.340, 10.9),\n                     0.030, 0.040, M["grey"]))',
    'objs.append(beam("left_brace", (0.240, 0.255, 11.5), (0.272, 0.340, 10.9),\n                     0.14, 0.18, M["grey"]))')
rep('objs.append(beam("left_wall_edge", (0.228, 0.295, 11.55), (0.258, 1.02, 5.5),\n                     0.020, 0.030, M["metal"]))',
    'objs.append(screen_bar("left_wall_edge", (0.228, 0.295, 11.55), (0.258, 1.02, 5.5),\n                       16.0, 0.30, M["metal"]))')
rep('objs.append(beam("left_wall_slot", (0.243, 0.30, 11.3), (0.268, 1.0, 5.6),\n                     0.008, 0.018, M["soot"]))',
    'objs.append(screen_bar("left_wall_slot", (0.243, 0.30, 11.3), (0.268, 1.0, 5.6),\n                       4.0, 0.20, M["soot"]))')
rep('objs.append(beam(f"left_wall_rib_{i}", (x0, 0.40, 9.8), (x1, 1.0, 5.6),\n                         0.010, 0.012, M["hull2"]))',
    'objs.append(screen_bar(f"left_wall_rib_{i}", (x0, 0.40, 9.8), (x1, 1.0, 5.6),\n                               5.0, 0.12, M["hull2"]))')
rep('objs.append(beam(f"left_wall_joint_{j}", (0.262, yy, 8.9 - 2.0 * yy),\n                         (0.372, yy + 0.012, 8.8 - 2.0 * yy), 0.006, 0.007, M["soot"]))',
    'objs.append(screen_bar(f"left_wall_joint_{j}", (0.262, yy, 8.9 - 2.0 * yy),\n                               (0.372, yy + 0.012, 8.8 - 2.0 * yy), 3.0, 0.08, M["soot"]))')
rep('objs.append(_tube_obj("left_pipe", world((0.300, 0.32, 11.0)),\n                          world((0.345, 0.95, 5.8)), 0.035, M["metal"]))',
    'objs.append(_tube_obj("left_pipe", world((0.300, 0.32, 11.0)),\n                          world((0.345, 0.95, 5.8)), 0.06, M["metal"]))')

# 7) right details
rep('objs.append(_tube_obj("right_rod", world((0.905, 0.208, 13.5)),\n                          world((0.848, 0.318, 12.6)), 0.045, M["dark"], 10))',
    'objs.append(_tube_obj("right_rod", world((0.905, 0.208, 13.5)),\n                          world((0.848, 0.318, 12.6)), 0.09, M["dark"], 10))')
rep('objs.append(beam("right_bracket", (0.910, 0.115, 13.8), (0.965, 0.135, 13.7),\n                     0.045, 0.055, M["grey"]))',
    'objs.append(beam("right_bracket", (0.910, 0.115, 13.8), (0.965, 0.135, 13.7),\n                     0.18, 0.22, M["grey"]))')

# 8) smoke sizes
rep('vol("smoke_pale_right", (0.84, 0.36), 17.0, (16, 12, 11), 0.20, (0.86, 0.75, 0.64),',
    'vol("smoke_pale_right", (0.84, 0.36), 17.0, (10, 8, 8), 0.22, (0.86, 0.75, 0.64),')
rep('vol("smoke_pale_right2", (0.75, 0.50), 13.0, (12, 9, 9), 0.13, (0.92, 0.82, 0.70),',
    'vol("smoke_pale_right2", (0.80, 0.55), 14.0, (8, 6, 6), 0.14, (0.92, 0.82, 0.70),')
rep('vol("smoke_right_low", (0.90, 0.72), 11.5, (11, 9, 9), 0.24, (0.52, 0.41, 0.34),',
    'vol("smoke_right_low", (0.90, 0.72), 11.5, (7, 6, 6), 0.26, (0.52, 0.41, 0.34),')
rep('vol("smoke_back_glow", (0.48, 0.40), 25.0, (22, 15, 14), 0.10, (1.0, 0.66, 0.44),',
    'vol("smoke_back_glow", (0.48, 0.40), 25.0, (16, 12, 12), 0.11, (1.0, 0.66, 0.44),')
rep('vol("smoke_left_mid", (0.16, 0.46), 12.0, (11, 9, 10), 0.14, (0.72, 0.50, 0.36),',
    'vol("smoke_left_mid", (0.16, 0.46), 12.0, (7, 6, 7), 0.16, (0.72, 0.50, 0.36),')
rep('vol("smoke_left_low", (0.10, 0.82), 8.0, (12, 9, 9), 0.20, (0.42, 0.29, 0.20),',
    'vol("smoke_left_low", (0.10, 0.82), 8.0, (8, 6, 6), 0.22, (0.42, 0.29, 0.20),')
rep('vol("smoke_front_1", (0.40, 0.52), 6.2, (9, 7, 8), 0.045, (1.0, 0.72, 0.52),',
    'vol("smoke_front_1", (0.40, 0.52), 6.2, (5, 4, 5), 0.05, (1.0, 0.72, 0.52),')
rep('vol("smoke_front_2", (0.55, 0.75), 6.8, (10, 7, 7), 0.055, (1.0, 0.66, 0.44),',
    'vol("smoke_front_2", (0.55, 0.75), 6.8, (6, 4, 4), 0.06, (1.0, 0.66, 0.44),')
rep('vol("smoke_bottom_left", (0.16, 0.95), 5.2, (10, 7, 6), 0.20, (0.36, 0.24, 0.16),',
    'vol("smoke_bottom_left", (0.16, 0.95), 5.2, (7, 5, 4), 0.22, (0.36, 0.24, 0.16),')

# 9) central plume hidden early
rep('        base = 0.55 if ob.name == "flame_merge" else 0.92',
    '        base = 0.05 if ob.name == "flame_merge" else 0.92')
rep("""        for f_, s in ((F0, base), (610, base + 0.15), (630, base + 0.45),
                      (645, base + 0.85), (F1, base + 1.05)):""",
"""        ramp = [(F0, base), (610, base + 0.15), (630, base + 0.45),
                (645, base + 0.85), (F1, base + 1.05)]
        if ob.name == "flame_merge":
            ramp = [(F0, base), (615, base), (632, 0.55), (645, 1.05), (F1, 1.35)]
        for f_, s in ramp:""")

open(p, 'w', encoding='utf-8').write(s)
print('patched, changed:', s != orig)
