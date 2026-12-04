p = 'shots/x05_ignition/build.py'
s = open(p, encoding='utf-8').read()


def rep(a, b, n=1):
    global s
    if a not in s:
        print('MISS:', a[:110])
        return
    s = s.replace(a, b, n)


# ---------- bell: cream lip band (annulus), white throat inside, radial petal seams ----------
rep('''    # cream lip ring and the dark gap inside it

    objs.append(_ring_at(f"noz_lipgap_{nm}", R * 0.86, R * 0.055, M0 - axis * 0.01, axis, M["bell"], 48))
    # hot throat dish (radial white-hot), then a hotter small core
    objs.append(_disc_at(f"noz_throat_{nm}", R * 0.90, M0 - axis * 0.060, axis,
                         M["throat_grad"], 48))
    objs.append(_disc_at(f"noz_core_{nm}", R * 0.42, M0 - axis * 0.075, axis, M["hot_core"], 40))
    # scalloped cream bell lip: one smooth wavy ring (reads as the merged petals)
    pts = []
    nseg = 96
    for i in range(nseg):
        a = 2 * math.pi * i / nseg
        wave = 1.0 + 0.022 * math.cos(9 * a + 0.4)
        radial = e1 * math.cos(a) + e2 * math.sin(a)
        pts.append(M0 + radial * (R * 1.03 * wave) - axis * 0.035)
    objs.append(curve_tube(f"noz_lipwave_{nm}", pts, R * 0.055, M["rim"], cyclic=True, res=4))
''',
'''    # cream lip band between the throat and the outer mouth edge, with radial petal seams
    nseg = 36
    ring_a, ring_b = R * 0.66, R * 1.00
    front = M0 - axis * 0.055
    verts = []
    for i in range(nseg):
        a = 2 * math.pi * i / nseg
        wave = 1.0 + 0.030 * math.cos(9 * a + 0.4)
        rad = e1 * math.cos(a) + e2 * math.sin(a)
        verts.append(front + rad * (ring_a * 1.01))
        verts.append(front + rad * (ring_b * wave))
    faces = []
    for i in range(nseg):
        j = (i + 1) % nseg
        faces.append((2 * i, 2 * i + 1, 2 * j + 1, 2 * j))
    me = bpy.data.meshes.new(f"noz_lipband_{nm}")
    c = sum(verts, Vector()) / len(verts)
    me.from_pydata([tuple(v - c) for v in verts], [], faces)
    me.validate(); me.update()
    me.materials.append(M["rim2"])
    ob = bpy.data.objects.new(f"noz_lipband_{nm}", me)
    ob.location = c
    bpy.context.collection.objects.link(ob)
    objs.append(ob)
    # dark petal seams on the band
    for i in range(9):
        a = 2 * math.pi * i / 9 + 0.35
        rad = e1 * math.cos(a) + e2 * math.sin(a)
        objs.append(_tube_obj(f"noz_seam_{nm}_{i}", front + rad * (ring_b * 1.02),
                              front + rad * (ring_a * 0.96), R * 0.022, M["soot"], 6))
    # outer rim rail
    pts = []
    for i in range(96):
        a = 2 * math.pi * i / 96
        wave = 1.0 + 0.030 * math.cos(9 * a + 0.4)
        rad = e1 * math.cos(a) + e2 * math.sin(a)
        pts.append(front + rad * (R * 1.00 * wave))
    objs.append(curve_tube(f"noz_lipwave_{nm}", pts, R * 0.045, M["rim"], cyclic=True, res=4))
    # hot throat dish inside the lip band, then a hotter small core
    objs.append(_disc_at(f"noz_throat_{nm}", R * 0.70, M0 - axis * 0.070, axis,
                         M["throat_grad"], 48))
    objs.append(_disc_at(f"noz_core_{nm}", R * 0.34, M0 - axis * 0.085, axis, M["hot_core"], 40))
''')

# fix the missed ramp colours (format check)
rep('''    ramp.color_ramp.elements[0].color = (1.0, 0.96, 0.86, 1)
    ramp.color_ramp.elements[1].color = (1.0, 0.38, 0.08, 1)
    ramp.color_ramp.elements.new(0.55).color = (1.0, 0.78, 0.45, 1)''',
'''    ramp.color_ramp.elements[0].color = (1.0, 0.98, 0.92, 1)
    ramp.color_ramp.elements[1].color = (1.0, 0.36, 0.07, 1)
    ramp.color_ramp.elements.new(0.45).color = (1.0, 0.90, 0.70, 1)
    ramp.color_ramp.elements.new(0.75).color = (1.0, 0.62, 0.25, 1)''')

open(p, 'w', encoding='utf-8').write(s)
print('done')
