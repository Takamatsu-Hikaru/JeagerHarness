"""Camera-facing mechanical and insulation detail for the traced cargo module."""
import math
import random

from mathutils import Vector, noise

import sr


def surface(name, base, roughness, metal=0, scale=1.0, bump=0.018, specular=.5):
    """Shape-independent tarnish with an object-space scale in module units."""
    mat, nt = sr.mat._start(name, "cm_surface")
    if nt is None:
        return mat
    node = sr.mat._new(nt, "ShaderNodeBsdfPrincipled", (460, 0))
    coords = sr.mat._coords(nt).outputs["Object"]
    grain = sr.mat._noise(nt, coords, scale, 4, .63, (-650, 200))
    contrast = sr.mat._ramp(nt, grain.outputs["Fac"], .29, .68, (-420, 210))
    color = sr.mat._mixc(nt, contrast, tuple(v * .50 for v in base), base, loc=(-100, 180))
    nt.links.new(color, node.inputs["Base Color"])
    rough = sr.mat._math(nt, "MULTIPLY", contrast, .25)
    nt.links.new(sr.mat._math(nt, "ADD", rough, roughness), node.inputs["Roughness"])
    node.inputs["Metallic"].default_value = metal
    node.inputs["Specular IOR Level"].default_value = specular
    micro = sr.mat._noise(nt, coords, scale * 9, 2, .6, (-350, -220))
    normal = sr.mat._new(nt, "ShaderNodeBump", (170, -180), Strength=.32, Distance=bump)
    nt.links.new(micro.outputs["Fac"], normal.inputs["Height"])
    nt.links.new(normal.outputs[0], node.inputs["Normal"])
    sr.mat._output(nt, node.outputs[0])
    return mat


def bounced_side(material, direction, strength):
    """Soft local reflection off station equipment, strongest along the facing side."""
    nt = material.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    normal = nt.nodes.new("ShaderNodeNewGeometry").outputs["Normal"]
    convert = nt.nodes.new("ShaderNodeVectorTransform")
    convert.vector_type = "NORMAL"
    convert.convert_from = "WORLD"
    convert.convert_to = "OBJECT"
    nt.links.new(normal, convert.inputs["Vector"])
    dot = sr.mat._vmath(nt, "DOT_PRODUCT", convert.outputs[0], direction)
    facing = sr.mat._math(nt, "MAXIMUM", dot, 0)
    level = sr.mat._math(nt, "POWER", facing, 1.5)
    level = sr.mat._math(nt, "ADD", level, .14)
    nt.links.new(bsdf.inputs["Base Color"].links[0].from_socket, bsdf.inputs["Emission Color"])
    nt.links.new(sr.mat._math(nt, "MULTIPLY", level, strength), bsdf.inputs["Emission Strength"])


def matte_lids(builder, material, threshold):
    """Give weatherproof upper surfaces a separate, low-reflectance cap finish."""
    mi = builder.mi(material)
    builder.bm.normal_update()
    for face in builder.bm.faces:
        if face.normal.z > .75 and face.calc_center_median().z > threshold:
            face.material_index = mi


def fabric_face(builder, material, columns, rows, position):
    """A continuous stitched textile skin, with outward normals from the given u,v axes."""
    mi = builder.mi(material)
    prev = []
    for j in range(rows + 1):
        line = [builder.bm.verts.new(position(i / columns, j / rows)) for i in range(columns + 1)]
        if j:
            for i in range(columns):
                face = builder.bm.faces.new([prev[i], prev[i + 1], line[i + 1], line[i]])
                face.material_index = mi
        prev = line


def end_blanket(b, M, L, bounds):
    y0, y1, z0, z1, dx = bounds
    x = L.X_END + 1.6 + dx + .045
    w, h = y1 - y0, z1 - z0

    def profile(u, v):
        y, z = y0 + u * w, z0 + v * h
        noise_a = noise.noise_vector(Vector((1, y * .42, z * .42)))
        fold_u = y / 4.9 + .13 * math.sin(z * .42 + y * .28) + .065 * noise_a.x
        fold_v = z / 6.1 + .11 * math.sin(y * .45 + z * .32) + .07 * noise_a.y
        # Broad lobes with meandering needle channels. Short converging ridges lead into each eyelet.
        loft = (.40 * abs(math.sin(math.pi * fold_u)) ** .55 *
                abs(math.sin(math.pi * fold_v)) ** .46)
        loft += .08 * noise_a.z + .048 * math.sin(y * 1.1 + z * 2.1 + 1.8 * noise_a.y)
        for py, pz, rad in L.END["ports"]:
            r = math.hypot(y - py, z - pz)
            ang = math.atan2(z - pz, y - py)
            if r < 3.0:
                loft += math.exp(-r / 1.2) * (.23 * math.cos(ang * 4 + r) - .16)
        taper = min(1, min(u, 1 - u) * w * 2, min(v, 1 - v) * h * 2)
        return x + .02 + max(0, loft) * taper, y, z

    fabric_face(b, M["blanket"], round(w * 5), round(h * 5), profile)


def end_fittings(b, M, L):
    x = L.X_END + 2.52
    for y, z, radius in L.END["ports"]:
        b.box((.10, 2.0, .65), (x - .08, y + .44, z), m=M["strap"], bevel=.03)
        b.cyl(radius * .98, .10, (x + .035, y, z), r=(0,90,0), m=M["worn"], verts=24)
        b.cyl(radius * .43, .12, (x + .08, y, z), r=(0,90,0), m=M["ink"], verts=18)
        b.box((.14, .32, .47), (x + .02, y + 1.05, z), m=M["yellow"], bevel=.03)
    # The raised outer chord casts a line of shade over the top edge of the insulation.
    for y in range(-20, 6, 2):
        b.bar((x + .08, y, .15), (x + .08, y + 1.1, 1.1), .12, .15, m=M["deck"])
        b.bar((x + .08, y + 1.1, 1.1), (x + .08, y + 2, .15), .12, .15, m=M["deck"])
    b.bar((x, -21, 1.10), (x, 6.5, 1.10), .42, .45, m=M["deck"])
    for y in (-20.9, -10.1, 6.45):
        for s in (0, .18):
            route = [(x + .03, y + s, .9), (x + .18, y + s, -.6),
                     (x + .20, y + s, -5.3), (x + .19, y - .60 + s, -6.0),
                     (x + .18, y - .60 + s, -15.5)]
            for p, q in zip(route, route[1:]):
                b.tube(p, q, .075, m=M["machine"])
        for z in (-1.2, -4.2, -8.2, -11.0):
            b.box((.18, .6, .14), (x + .18, y if z > -6 else y - .60, z), m=M["worn"])
    for y,z in ((-4,-6.4), (1.8,-11.), (-15.,-8.)):
        b.box((.09, 2.6, .42), (x + .01, y, z), m=M["strap"])
        for j in range(5):
            b.box((.03, .08 + j % 2 * .13, .085), (x + .075, y - .98 + .28 * j, z), m=M["ink"])
    # Interrupted diagonal braces lead into the side gallery at the right edge at 2499.
    for y0, y1 in ((8.0,14.2), (14.2, 20.6)):
        b.bar((x - 1, y0, -9.3), (x - 1, y1, -.65), .37, .52, m=M["side"])
        b.bar((x - 1, y0, -9.3), (x - 1, y1, -9.3), .36, .40, m=M["frame"])


def gallery_equipment(b, M, L):
    rr = random.Random(83)
    for bay in range(21):
        x = L.X_SIDE_END - (bay + .5) * L.POST_STEP
        y = L.Y_SIDE - .04
        z = L.Z_LEDGE1 + 2.6
        if bay % 5 in (0, 3):
            for od in (-1.4, 1.4):
                b.cyl(.82, 3.0, (x + od, y - 1.16, z + 1.0), m=M["can"], verts=16)
                for off in (-1.10, .44):
                    b.cyl(.88, .17, (x + od, y - 1.16, z + 1 + off), m=M["worn"], verts=16)
                b.cyl(.36, .50, (x + od, y - 1.16, z + 2.72), m=M["machine"], verts=12)
        elif bay % 5 in (1, 4):
            b.box((7.5, .7, 2.9), (x + .5, y, z + .7), m=M["deck"], bevel=.13)
            for j in range(10):
                b.box((.20, .24, 2.45), (x - 2.62 + j * .68, y + .46, z + .7), m=M["worn"])
        for j in range(2):
            origin = (x - 6 + .15*j, y, z + 1.2 + .22*j)
            bend = (x - 4.1 + .15*j, y + .26, z + 1.2 + .22*j)
            outlet = (x - 3 + .15*j, y + .26, z - .77 + .22*j)
            b.tube(origin, bend, .092, m=M["can"])
            b.tube(bend, outlet, .092, m=M["can"])
        # Thin catches and stencils belong to the ledge, high enough to catch a grazing highlight.
        for j in range(3):
            px = x - 5.5 + j * 4.6 + rr.uniform(-.4,.4)
            b.box((.36,.40,.8), (px,y + 1.24,L.Z_LEDGE1 -.45), m=M["worn"])
            b.box((.45,.12,.16), (px,y + 1.50,L.Z_LEDGE1 -.57), m=M["strap"])

def service_racks(b, M, L):
    """Pump and terminal racks behind the opening gantry, visible down its length."""
    y = L.Y_NEAR + 4.4
    z = L.Z_LEDGE1 + .82
    for i, x in enumerate((46.5, 36.5, 22.8, 8.5, -7.4, -23.8, -55.8, -88.0)):
        b.box((8.4, 3.1, .64), (x, y+1, z), m=M["chassis"], bevel=.13)
        # Isolator posts and high, narrow control pedestal, its front to +X.
        b.box((2.5, 2.35, 6.1), (x+2.28,y,z+3.23), m=M["chassis"],bevel=.21)
        b.box((.19, 2.0, 1.05), (x+3.62,y,z+5.49), m=M["pump"],bevel=.09)
        for h in (1.28, 1.82, 2.36, 2.90):
            b.box((.18,1.5,.19), (x+3.66,y,z+h),m=M["pump"])
        # Compressor crosshead, hose couplings and flange bolts on the exposed +Y plate.
        for dx, dz in ((-1.7, 2.32), (.23, 1.72)):
            b.cyl(.82, 2.2, (x+dx,y+1.3,z+dz),r=(90,0,0),m=M["pump"],verts=16)
            b.cyl(.92, .22, (x+dx,y+2.46,z+dz),r=(90,0,0),m=M["chassis"],verts=16)
            b.cyl(.39, .29, (x+dx,y+2.68,z+dz),r=(90,0,0),m=M["can"],verts=12)
            for j in range(4):
                angle = (j+.5)*math.pi/2
                b.cyl(.085,.12,(x+dx+.72*math.cos(angle),y+2.63,z+dz+.72*math.sin(angle)),
                      r=(90,0,0),m=M["can"],verts=6)
        for k in (0,1):
            a = (x-2.8+.32*k,y+.42,z+2.1)
            elbow = (a[0],a[1],z+4.4+.38*k)
            c = (x+2.35,elbow[1],elbow[2])
            b.tube(a,elbow,.17,m=M["pump"],verts=8)
            b.tube(elbow,c,.17,m=M["pump"],verts=8)
        if i % 2 == 0:
            # Narrow backing panel directly behind the valves, between diagonals.
            b.box((6.25,.26,3.20), (x-.54,y-1.50,z+3.8), m=M["chassis"],bevel=.13)


def roof_cover(b, M, cx, cy, cw, ch, thickness, material, rr):
    # Pinched corners, convex centre and lifted trailing lip. Edge faces descend to the deck.
    phase = rr.uniform(0, math.tau)
    lift = rr.uniform(.02, .26)
    columns, rows = 6, 7
    def profile(u,v):
        edge = min(u, 1-u, v, 1-v)
        arch = math.sin(min(1.0, edge/.18)*math.pi*.5)
        taper = 1 - .045 * math.cos(math.tau * v)
        x = cx + (u - .5) * (cw - .075) * taper
        y = cy + (v - .5) * (ch - .09)
        wave = math.sin(phase + 5*u + 8*v) * .037
        z = .045 + (.40*thickness + wave) * arch + .45*lift * u ** 4 * math.sin(math.pi*v)
        return (x,y,z)
    fabric_face(b, material, columns, rows, profile)


def chamfered_tier(b, size, centre, cut, mat):
    """A rectangle cut back at the four corners; the eave has vertical mitred ends."""
    sx, sy, sz = size
    x, y, z = centre
    hx, hy = sx/2, sy/2
    loop = [(-hx+cut,-hy), (hx-cut,-hy), (hx,-hy+cut), (hx,hy-cut),
            (hx-cut,hy), (-hx+cut,hy), (-hx,hy-cut), (-hx,-hy+cut)]
    layers = [[b.bm.verts.new((x+a, y+c, z+dz)) for a,c in loop] for dz in (-sz/2,sz/2)]
    mi = b.mi(mat)
    b.bm.faces.new(layers[0][::-1]).material_index = mi
    b.bm.faces.new(layers[1]).material_index = mi
    for i in range(len(loop)):
        j = (i+1) % len(loop)
        b.bm.faces.new([layers[0][i],layers[0][j],layers[1][j],layers[1][i]]).material_index = mi


def tower_equipment(b, M, size, centre):
    sx, sy, sz = size
    cx, cy, cz = centre
    chamfered_tier(b, (sx,sy,sz*.135), (cx,cy,cz+sz*.425), 2.3, M["tower"])
    chamfered_tier(b, (sx*.96,sy*.96,sz*.035), (cx,cy,cz+sz*.345), 2.1, M["deck"])
    chamfered_tier(b, (sx*.88,sy*.86,sz*.045), (cx,cy,cz+sz*.51), 1.9, M["tower"])
    chamfered_tier(b, (sx*.69,sy*.69,sz*.085), (cx,cy,cz-sz*.43), 1.4, M["side"])
    rr = random.Random(64)
    for axis in (0,1):
        for sign in (-1,1):
            def v(u,d,z):
                if axis == 0:
                    return (cx + sign * d, cy + u, cz + z)
                return (cx + u, cy + sign * d, cz + z)
            def dim(width,depth,height):
                return (depth,width,height) if axis == 0 else (width,depth,height)
            # Around the deep cap, alternating service apertures and chamfered lid clips.
            for i in range(5):
                u = -7.8 + 3.5*i
                b.box(dim(rr.uniform(.8,1.75),.18,.8),v(u,sx*.502,sz*.42),m=M["recess"])
                b.box(dim(1.08,.35,.23), v(u+.22,sx*.506,sz*.39),m=M["worn"])
            # Asymmetric strips leave one continuous upright alongside the stacked exchange units.
            for k in range(3):
                z = -sz*.22 + k * sz*.128
                b.box(dim(7.8,2.0,2.16),v(-1.4,sx*.33,z),m=M["tower"],bevel=.32)
                b.box(dim(7.15,2.1,.28),v(-1.45,sx*.34,z-.97),m=M["worn"])
            for u in (3.6,4.7):
                b.tube(v(u,sx*.32,-sz*.30),v(u,sx*.32,sz*.315),.34,m=M["machine"],verts=10)
                for offset in (-.2,.08,.28):
                    b.box(dim(1.05,.85,.26),v(u,sx*.328,sz*offset),m=M["worn"])
            for k in range(5):
                u = -5.2 + k*2.2
                b.cyl(.43,.34,v(u,sx*.345,-sz*.43),
                      r=(0,90,0) if axis == 0 else (90,0,0),m=M["machine"],verts=12)


def drum_sleeves(b,M,D):
    x,y,r,z0,z1 = (D[key] for key in ("x","y","r","z0","z1"))
    for low,high in ((z0+5,10),(26,57),(65,z1-3)):
        b.cyl(r*1.009,high-low,(x,y,(low+high)/2),m=M["can"],verts=80)
        for h in (low+.45,high-.45):
            b.cyl(r*1.021,.65,(x,y,h),m=M["worn"],verts=80)
    for i in range(6):
        a = math.tau * (i + .3) / 6
        cu,su = math.cos(a), math.sin(a)
        def around(rad,side,z):
            return (x+cu*rad-su*side,y+su*rad+cu*side,z)
        b.box((1.7,6.4,8.3),around(r+1.2,0,z1-4.6),r=(0,0,math.degrees(a)),m=M["can"],bevel=.4)
        for offset in (-2.4,2.4):
            b.tube(around(r+2,offset,z1-4.2),around(r+7.5,offset,z1-46),.31,m=M["worn"])
            b.tube(around(r+7.5,offset,z1-46),around(r+11,offset,z1-74),.22,m=M["worn"])
        b.cyl(1.0,2.0,around(r+3.4,1.2,z1-2.5),m=M["dull_gold"],verts=12)
    b.cyl(r*.95,.50,(x,y,z1+1.07),m=M["recess"],verts=80)
    b.cyl(r*.58,.63,(x,y,z1+1.65),m=M["dull_gold"],verts=64)
    for i in range(12):
        a = math.tau*i/12
        b.cyl(.48,.44,(x+.82*r*math.cos(a),y+.82*r*math.sin(a),z1+1.54),m=M["worn"],verts=8)

def deck_pad(b, M, x, y, z, sx, sy, height, seed):
    """A shallow jacket that curls around its rectangular equipment case."""
    rr = random.Random(seed)
    phase = rr.random() * math.tau
    def textile(u,v):
        edge = min(u*sx,(1-u)*sx,v*sy,(1-v)*sy)
        roll = math.sin(min(1, edge/.70) * math.pi/2)
        fold = .12*math.cos(phase + 12*v + 2.4*math.sin(4*u))
        fold += .065 * math.cos(13*u + 7*v + phase)
        tie = sum(.13 * math.exp(-((v-s+.017*math.sin(7*u))/.023)**2) for s in (.26,.73))
        return (x+sx*(u-.5), y+sy*(v-.5), z + (.1 + .90*roll)*height + roll*(fold - tie))
    fabric_face(b,M["pad"],16,14,textile)
    for yy in (-.36,.36):
        b.box((.48,.28,.21),(x+.5*sx,y+sy*yy,z+height*.18),m=M["worn"])
    b.box((sx*.24,sy*.19,.06),(x+sx*.20,y-sy*.30,z+height+.12),m=M["strap"])


def superstructure_fittings(b, M, L):
    for unit in L.SS["cyls"]:
        x, y, radius, top = unit["x"],unit["y"],unit["r"],unit["z1"]
        for facing in (0,math.pi*.62,math.pi):
            dx,dy = math.cos(facing),math.sin(facing)
            start=(x+(radius+.1)*dx,y+(radius+.1)*dy,.5)
            elbow=(start[0]+.26*dx,start[1]+.26*dy,top*.72)
            b.tube(start,elbow,.105,m=M["worn"],verts=8)
            b.tube(elbow,(x+radius*.77*dx,y+radius*.77*dy,top+.22),.105,m=M["worn"])
        b.cyl(radius*.58,.09,(x+.03,y,top+.035),m=M["can"],verts=32)
    # Ends of equipment drawers, fasteners and short mantled pipes on the raised tray.
    for y in (-19.0,-15.3,-10.6,-5.2,.7):
        x = 51.3
        b.box((1.55,2.1,.64),(x,y,1.57),m=M["deck"],bevel=.10)
        b.box((.09,1.55,.30),(x+.81,y,1.54),m=M["worn"])
        for s in (-.52,.52):
            b.cyl(.084,.10,(x+.88,y+s,1.54),r=(0,90,0),m=M["machine"],verts=8)
        b.tube((x-1.5,y-.7,1.10),(x-1.5,y+.55,1.45),.10,m=M["can"])

