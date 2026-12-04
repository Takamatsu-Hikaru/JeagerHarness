p = 'shots/x05_ignition/build.py'
s = open(p, encoding='utf-8').read()


def rep(a, b, n=1):
    global s
    if a not in s:
        print('MISS:', a[:110])
        return
    s = s.replace(a, b, n)


# ================= bells: smooth scalloped lip (no cog petals), cone, hot throat =============
old = '''    # scalloped lip: chunky cream petals around the mouth
    n = 9
    for i in range(n):
        a = 2 * math.pi * i / n + 0.30
        radial = e1 * math.cos(a) + e2 * math.sin(a)
        pos = M0 + radial * (R * 1.04) - axis * 0.035
        tang = -e1 * math.sin(a) + e2 * math.cos(a)
        rot = Matrix((radial, tang, axis)).transposed().to_4x4()
        me = bpy.data.meshes.new(f"noz_petal_{nm}_{i}")
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=(R * 0.30, R * 0.20, R * 0.12), verts=bm.verts)
        bm.to_mesh(me)
        bm.free()
        me.materials.append(M["rim"])
        ob = bpy.data.objects.new(f"noz_petal_{nm}_{i}", me)
        ob.matrix_world = Matrix.Translation(pos) @ rot
        bpy.context.collection.objects.link(ob)
        objs.append(ob)'''
new = '''    # scalloped cream bell lip: one smooth wavy ring (reads as the merged petals)
    pts = []
    nseg = 96
    for i in range(nseg):
        a = 2 * math.pi * i / nseg
        wave = 1.0 + 0.045 * math.cos(11 * a + 0.4)
        radial = e1 * math.cos(a) + e2 * math.sin(a)
        pts.append(M0 + radial * (R * 1.03 * wave) - axis * 0.035)
    objs.append(curve_tube(f"noz_lipwave_{nm}", pts, R * 0.085, M["rim"], cyclic=True, res=4))
    # ten shallow cream tabs behind the lip give the scalloped silhouette
    for i in range(10):
        a = 2 * math.pi * i / 10 + 0.32
        radial = e1 * math.cos(a) + e2 * math.sin(a)
        pos = M0 + radial * (R * 1.10) - axis * 0.010
        tang = -e1 * math.sin(a) + e2 * math.cos(a)
        rot = Matrix((radial, tang, axis)).transposed().to_4x4()
        me = bpy.data.meshes.new(f"noz_petal_{nm}_{i}")
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=(R * 0.22, R * 0.20, R * 0.07), verts=bm.verts)
        bm.to_mesh(me)
        bm.free()
        me.materials.append(M["rim"])
        ob = bpy.data.objects.new(f"noz_petal_{nm}_{i}", me)
        ob.matrix_world = Matrix.Translation(pos) @ rot
        bpy.context.collection.objects.link(ob)
        objs.append(ob)'''
rep(old, new)
# remove the old smooth lip ring (duplicate now) and widen the hot throat
rep('    objs.append(_ring_at(f"noz_lip_{nm}", R * 1.00, R * 0.085, M0, axis, M["rim2"], 48))',
    '    objs.append(_ring_at(f"noz_lip_{nm}", R * 0.98, R * 0.055, M0, axis, M["rim2"], 48))')
rep('''    objs.append(_disc_at(f"noz_throat_{nm}", R * 0.72, M0 - axis * 0.030, axis,
                         M["throat_grad"], 48))
    objs.append(_disc_at(f"noz_core_{nm}", R * 0.38, M0 - axis * 0.045, axis, M["hot_core"], 40))''',
'''    objs.append(_disc_at(f"noz_throat_{nm}", R * 0.74, M0 - axis * 0.055, axis,
                         M["throat_grad"], 48))
    objs.append(_disc_at(f"noz_core_{nm}", R * 0.36, M0 - axis * 0.070, axis, M["hot_core"], 40))''')

# ================= pod plate: smoother outline, subtler trim, warmer patches =================
old_pts = '''PLATE_PTS = [
    (0.292, 0.015, 12.9), (0.360, -0.005, 13.4), (0.470, -0.012, 13.7),
    (0.580, -0.008, 13.7), (0.665, 0.012, 13.3), (0.700, 0.045, 12.9),
    (0.718, 0.095, 12.3), (0.716, 0.150, 11.8), (0.700, 0.200, 11.4),
    (0.668, 0.245, 11.0), (0.625, 0.285, 10.8), (0.575, 0.325, 10.6),
    (0.520, 0.360, 10.5), (0.455, 0.398, 10.5), (0.390, 0.420, 10.6),
    (0.335, 0.398, 10.8), (0.302, 0.345, 11.1), (0.284, 0.275, 11.5),
    (0.276, 0.190, 12.0), (0.276, 0.100, 12.4)]'''
new_pts = '''PLATE_PTS = [
    (0.298, 0.060, 12.6), (0.305, 0.028, 12.9), (0.330, 0.008, 13.2),
    (0.380, -0.004, 13.5), (0.450, -0.010, 13.7), (0.530, -0.010, 13.7),
    (0.600, -0.003, 13.5), (0.652, 0.014, 13.2), (0.688, 0.038, 12.9),
    (0.708, 0.072, 12.5), (0.717, 0.112, 12.1), (0.718, 0.152, 11.8),
    (0.710, 0.190, 11.5), (0.693, 0.224, 11.2), (0.665, 0.255, 10.9),
    (0.628, 0.288, 10.7), (0.585, 0.320, 10.6), (0.535, 0.348, 10.5),
    (0.480, 0.372, 10.5), (0.430, 0.396, 10.5), (0.382, 0.410, 10.6),
    (0.340, 0.398, 10.8), (0.314, 0.372, 11.0), (0.299, 0.335, 11.2),
    (0.289, 0.292, 11.4), (0.282, 0.244, 11.7), (0.278, 0.192, 12.0),
    (0.278, 0.140, 12.3), (0.284, 0.098, 12.5)]'''
rep(old_pts, new_pts)
rep('objs.append(curve_tube("pod_edge_trim", [world(p) for p in trim], 0.045, M["rim"],',
    'objs.append(curve_tube("pod_edge_trim", [world(p) for p in trim], 0.032, M["rim"],')
rep('M["plate3"] = sr.mat.paint("x05_plate_warm", (0.060, 0.038, 0.021), rough=0.62, wear=0.4)',
    'M["plate3"] = sr.mat.paint("x05_plate_warm", (0.085, 0.052, 0.028), rough=0.62, wear=0.4)')
# plate warm patch bigger
rep('''    objs.append(screen_poly("pod_plate_warm", [
        (0.360, 0.230, 11.25), (0.470, 0.210, 11.30), (0.560, 0.235, 11.05),
        (0.610, 0.285, 10.75), (0.545, 0.320, 10.75), (0.450, 0.345, 10.80),
        (0.380, 0.315, 11.00)], M["plate3"]))''',
'''    objs.append(screen_poly("pod_plate_warm", [
        (0.330, 0.250, 11.15), (0.470, 0.215, 11.30), (0.580, 0.245, 11.02),
        (0.630, 0.292, 10.72), (0.540, 0.330, 10.72), (0.440, 0.352, 10.78),
        (0.365, 0.320, 10.98)], M["plate3"]))''')
# plate details darker
rep('M["metal"] = sr.mat.paint("x05_metal_warm", (0.14, 0.12, 0.10), rough=0.42, wear=0.3)',
    'M["metal"] = sr.mat.paint("x05_metal_warm", (0.085, 0.072, 0.058), rough=0.45, wear=0.35)')
rep('''    objs.append(screen_bar("pod_wire_a", (0.292, 0.244, 11.55), (0.418, 0.148, 11.45),
                           2.2, 0.02, M["metal"]))
    objs.append(screen_bar("pod_wire_b", (0.324, 0.118, 11.65), (0.408, 0.290, 11.15),
                           2.0, 0.02, M["metal"]))''',
'''    objs.append(screen_bar("pod_wire_a", (0.292, 0.244, 11.55), (0.418, 0.148, 11.45),
                           1.5, 0.02, M["metal"]))
    objs.append(screen_bar("pod_wire_b", (0.324, 0.118, 11.65), (0.408, 0.290, 11.15),
                           1.4, 0.02, M["metal"]))''')

# ================= fire: orange body stronger, hot cores, wider at the bottom =================
rep('(1.0, 0.30, 0.06), 1.6, seed=2.1, streak=8.0)', '(1.0, 0.28, 0.05), 2.3, seed=2.1, streak=8.0)')
rep('(1.0, 0.72, 0.44), 3.4, seed=4.4, streak=11.0)', '(1.0, 0.66, 0.34), 2.6, seed=4.4, streak=11.0)')
rep('(1.0, 0.30, 0.06), 1.5, seed=6.7, streak=8.5)', '(1.0, 0.28, 0.05), 2.1, seed=6.7, streak=8.5)')
rep('(1.0, 0.72, 0.44), 3.2, seed=8.2, streak=11.0)', '(1.0, 0.66, 0.34), 2.4, seed=8.2, streak=11.0)')
# far column exits further right
rep('(0.565 * W, 1.06 * H), (0.415 * W, 1.06 * H)],\n                           [10.85',
    '(0.598 * W, 1.06 * H), (0.438 * W, 1.06 * H)],\n                           [10.85')
rep('(0.505 * W, 1.06 * H), (0.452 * W, 1.06 * H)],\n                           [10.75',
    '(0.540 * W, 1.06 * H), (0.470 * W, 1.06 * H)],\n                           [10.75')
# fill sheets a touch wider
rep('(0.600 * W, 1.06 * H), (0.360 * W, 1.06 * H)],', '(0.625 * W, 1.06 * H), (0.352 * W, 1.06 * H)],')
rep('(1.0, 0.30, 0.06), 0.5, 11.3, 6.0)', '(1.0, 0.28, 0.05), 0.55, 11.3, 6.0)')
# merge wall: warmer and wider
rep('(0.655 * W, 1.06 * H), (0.272 * W, 1.06 * H)],', '(0.668 * W, 1.06 * H), (0.262 * W, 1.06 * H)],')
rep('(1.0, 0.44, 0.14), 0.0, seed=14.6, streak=9.0)',
    '(1.0, 0.50, 0.18), 0.0, seed=14.6, streak=9.0)')
rep('(1.0, 0.74, 0.48), 0.0, seed=16.2, streak=12.0)',
    '(1.0, 0.80, 0.56), 0.0, seed=16.2, streak=12.0)')
# plumes: less white
rep('("far", Mw, FLAME_DIR_FAR, 0.44, FLAME_LEN + 1.0, 3.6),',
    '("far", Mw, FLAME_DIR_FAR, 0.46, FLAME_LEN + 1.0, 3.0),')
rep('("near", Mn, FLAME_DIR_NEAR, 0.40, FLAME_LEN, 3.2),',
    '("near", Mn, FLAME_DIR_NEAR, 0.42, FLAME_LEN, 2.7),')

# ================= cloud cards: border-safe envelope, fewer, darker =================
rep('''    sx = nt.nodes.new("ShaderNodeMath"); sx.operation = 'DIVIDE'; sx.location = (-560, 260)
    sx.inputs[1].default_value = soft[0]
    nt.links.new(dx.outputs[0], sx.inputs[0])
    sy = nt.nodes.new("ShaderNodeMath"); sy.operation = 'DIVIDE'; sy.location = (-560, 100)
    sy.inputs[1].default_value = soft[1]
    nt.links.new(dy.outputs[0], sy.inputs[0])''',
'''    sx = nt.nodes.new("ShaderNodeMath"); sx.operation = 'DIVIDE'; sx.location = (-560, 260)
    sx.inputs[1].default_value = soft[0]
    nt.links.new(dx.outputs[0], sx.inputs[0])
    sy = nt.nodes.new("ShaderNodeMath"); sy.operation = 'DIVIDE'; sy.location = (-560, 100)
    sy.inputs[1].default_value = soft[1]
    nt.links.new(dy.outputs[0], sy.inputs[0])''')
rep('''    env.color_ramp.elements[0].position = 0.10
    env.color_ramp.elements[0].color = (1, 1, 1, 1)
    env.color_ramp.elements[1].position = 1.0
    env.color_ramp.elements[1].color = (0, 0, 0, 1)''',
'''    env.color_ramp.elements[0].position = 0.06
    env.color_ramp.elements[0].color = (1, 1, 1, 1)
    env.color_ramp.elements[1].position = 0.92
    env.color_ramp.elements[1].color = (0, 0, 0, 1)''')
rep('c("cl_sky_r", (0.66 * Wp, -0.05 * Hp, 1.04 * Wp, 0.34 * Hp), 42.0,\n      (0.50, 0.54, 0.52), 0.45, 2.6, 1.0, (0.62, 0.62))',
    'c("cl_sky_r", (0.72 * Wp, -0.04 * Hp, 1.02 * Wp, 0.30 * Hp), 42.0,\n      (0.46, 0.52, 0.50), 0.30, 2.8, 1.0, (0.5, 0.5))')
rep('c("cl_sky_r2", (0.78 * Wp, 0.05 * Hp, 1.02 * Wp, 0.30 * Hp), 44.0,\n      (0.62, 0.66, 0.63), 0.35, 3.4, 2.0, (0.40, 0.30))',
    'c("cl_sky_r2", (0.84 * Wp, 0.02 * Hp, 1.01 * Wp, 0.24 * Hp), 44.0,\n      (0.58, 0.63, 0.60), 0.28, 3.6, 2.0, (0.38, 0.30))')
rep('c("cl_right_mid", (0.68 * Wp, 0.16 * Hp, 1.03 * Wp, 0.64 * Hp), 26.0,\n      (0.60, 0.60, 0.57), 0.72, 2.0, 3.0, (0.62, 0.55), warm=(0.55, 0.47, 0.38))',
    'c("cl_right_mid", (0.70 * Wp, 0.20 * Hp, 1.02 * Wp, 0.62 * Hp), 26.0,\n      (0.55, 0.55, 0.52), 0.62, 2.2, 3.0, (0.5, 0.5), warm=(0.50, 0.43, 0.35))')
rep('c("cl_right_mid2", (0.72 * Wp, 0.30 * Hp, 1.02 * Wp, 0.78 * Hp), 20.0,\n      (0.68, 0.66, 0.61), 0.60, 2.6, 4.0, (0.55, 0.50), warm=(0.62, 0.52, 0.40))',
    'c("cl_right_mid2", (0.74 * Wp, 0.34 * Hp, 1.01 * Wp, 0.76 * Hp), 20.0,\n      (0.62, 0.60, 0.55), 0.50, 2.8, 4.0, (0.48, 0.48), warm=(0.56, 0.47, 0.36))')
rep('c("cl_right_low", (0.72 * Wp, 0.52 * Hp, 1.02 * Wp, 1.04 * Hp), 14.0,\n      (0.42, 0.37, 0.31), 0.78, 2.3, 5.0, (0.6, 0.5), warm=(0.50, 0.38, 0.27))',
    'c("cl_right_low", (0.74 * Wp, 0.54 * Hp, 1.02 * Wp, 1.02 * Hp), 14.0,\n      (0.40, 0.35, 0.29), 0.70, 2.4, 5.0, (0.5, 0.5), warm=(0.48, 0.36, 0.25))')
rep('c("cl_right_low2", (0.64 * Wp, 0.66 * Hp, 0.94 * Wp, 1.06 * Hp), 11.0,\n      (0.36, 0.31, 0.26), 0.72, 2.8, 6.0, (0.6, 0.5))',
    'c("cl_right_low2", (0.66 * Wp, 0.70 * Hp, 0.94 * Wp, 1.04 * Hp), 11.0,\n      (0.34, 0.29, 0.24), 0.65, 2.8, 6.0, (0.5, 0.5))')
rep('c("cl_left_mid", (-0.04 * Wp, 0.24 * Hp, 0.34 * Wp, 0.78 * Hp), 12.0,\n      (0.26, 0.22, 0.18), 0.62, 2.0, 7.0, (0.6, 0.55), warm=(0.30, 0.22, 0.14))',
    'c("cl_left_mid", (-0.02 * Wp, 0.28 * Hp, 0.30 * Wp, 0.76 * Hp), 12.0,\n      (0.22, 0.18, 0.15), 0.55, 2.2, 7.0, (0.5, 0.5), warm=(0.28, 0.20, 0.12))')
rep('c("cl_left_low", (-0.02 * Wp, 0.62 * Hp, 0.42 * Wp, 1.04 * Hp), 8.0,\n      (0.24, 0.20, 0.16), 0.76, 2.4, 8.0, (0.6, 0.5), warm=(0.28, 0.20, 0.12))',
    'c("cl_left_low", (-0.01 * Wp, 0.66 * Hp, 0.36 * Wp, 1.02 * Hp), 8.0,\n      (0.22, 0.18, 0.14), 0.70, 2.5, 8.0, (0.5, 0.5), warm=(0.26, 0.18, 0.10))')
rep('c("cl_fire_base", (0.22 * Wp, 0.62 * Hp, 0.72 * Wp, 1.04 * Hp), 9.5,\n      (0.75, 0.40, 0.18), 0.35, 2.2, 9.0, (0.6, 0.5), warm=(0.55, 0.26, 0.10))',
    'c("cl_fire_base", (0.24 * Wp, 0.66 * Hp, 0.68 * Wp, 1.02 * Hp), 9.5,\n      (0.70, 0.38, 0.17), 0.28, 2.4, 9.0, (0.5, 0.5), warm=(0.52, 0.24, 0.09))')
rep('c("cl_fire_side", (0.55 * Wp, 0.30 * Hp, 0.90 * Wp, 0.85 * Hp), 15.0,\n      (0.66, 0.50, 0.36), 0.35, 2.5, 10.0, (0.55, 0.5))',
    'c("cl_fire_side", (0.56 * Wp, 0.34 * Hp, 0.88 * Wp, 0.84 * Hp), 15.0,\n      (0.60, 0.46, 0.33), 0.26, 2.6, 10.0, (0.5, 0.5))')

open(p, 'w', encoding='utf-8').write(s)
print('done')
