"""Cast the four forgings in the pin planes of the x04 hydraulic head."""
import math

import bpy
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt


def outline(ctx, name):
    points = [tuple(p) for p in ctx.lines[name]["pts"]]
    return points[:-1] if points[0] == points[-1] else points


def rounded(points, radius):
    """Roll just the corners while preserving the straight forged flanks."""
    result = []
    points = [Vector(p) for p in points]
    for i, vertex in enumerate(points):
        prev = points[i - 1] - vertex
        nxt = points[(i + 1) % len(points)] - vertex
        cut = min(radius, prev.length * .36, nxt.length * .36)
        a = vertex + prev.normalized() * cut
        b = vertex + nxt.normalized() * cut
        for t in (0, .33, .67, 1):
            point = (1 - t) ** 2 * a + 2 * t * (1 - t) * vertex + t * t * b
            result.append(tuple(point))
    return result


def build_rocker(ctx):
    cheek = rounded(outline(ctx, "rocker.cheek"), 6)
    ctx.plate("rocker", "Upper fork • near cheek", cheek, 11, 53, ctx.mat["paint"], bevel=3.2)
    ctx.plate("rocker", "Upper fork • far cheek", cheek, 107, 136, ctx.mat["shadow"], bevel=3)
    bridge = [(726,269),(755,245),(810,254),(813,292),(777,337),(747,347),(724,329)]
    ctx.plate("rocker", "Upper fork • connecting web", rounded(bridge, 8), 45, 118,
              ctx.mat["shadow"], bevel=4)
    guide = outline(ctx, "rocker.rail")
    # Finish the two top edges beyond the film crop throughout the rebound.
    guide = [(x + 105, y - 170) if y < 0 else (x, y) for x, y in guide]
    build_rounded_guide(ctx, guide)


def build_rounded_guide(ctx, guide):
    """Cross sections across the traced rail. Its high crown turns away on both flanks."""
    ys = sorted(set(y for _, y in guide))
    cuts = [ys[0]+.05] + ys[1:-1] + [ys[-1]-.05]
    section = [(-1,100),(-.98,76),(-.89,52),(-.71,34),(-.43,23),
               (-.10,20),(.25,24),(.53,37),(.78,54),(.94,77),
               (1,99),(.94,135),(.68,157),(-.63,157),(-.91,139)]
    verts = []
    for y in cuts:
        xs = [a[0]+(b[0]-a[0])*(y-a[1])/(b[1]-a[1])
              for a,b in zip(guide,guide[1:]+guide[:1])
              if min(a[1],b[1]) <= y < max(a[1],b[1])]
        # A vertex on the upper boundary contributes to its rising edge only.
        lo, hi = min(xs), max(xs)
        centre, radius = (lo+hi)*.5, (hi-lo)*.5
        verts.extend(ctx.point("guide",centre+radius*t,y,d) for t,d in section)
    n = len(section)
    faces = [tuple(range(n)),tuple(reversed(range(len(verts)-n,len(verts))))]
    for i in range(len(cuts)-1):
        for j in range(n):
            k = (j+1)%n
            faces.append((i*n+j,i*n+k,(i+1)*n+k,(i+1)*n+j))
    obj = mesh_object(ctx,"guide","Upper carriage • crowned guide",verts,faces,
                      [ctx.mat["shadow"]],[0]*len(faces))
    orient_mesh(obj)
    for face in list(obj.data.polygons)[2:]:
        face.use_smooth = True


def build_drawbar(ctx):
    cheek = rounded(outline(ctx, "drawbar.cheek"), 8)
    facing = rounded(outline(ctx, "drawbar.facing"), 5)
    ctx.plate("drawbar", "Dogbone • forged body", cheek, 9, 41, ctx.mat["paint"], bevel=3.2)
    # The underside of the forging slopes below the eye. Its lower step is visible
    # even on axis, whereas a straight extrusion hides its sidewall from this camera.
    drafted_facing(ctx, "drawbar", "Dogbone • stepped facing", facing,
                   upper=-1, lower=-4, bed=13, drop=7)
    # A rolled crescent catches light above the eye and dies under its heel.
    eye = outline(ctx, "pins.eye")
    cx, cy = (max(u for u,v in eye)+min(u for u,v in eye))*.5, (max(v for u,v in eye)+min(v for u,v in eye))*.5
    arc = []
    for radius, angles in [(1,range(148,390,4)),(.88,range(388,147,-4))]:
        arc.extend((cx+50*radius*math.cos(math.radians(a)),
                    cy+52*radius*math.sin(math.radians(a))) for a in angles)
    drafted_facing(ctx,"drawbar","Dogbone • eye shoulder",arc,upper=1,
                   lower=4,bed=12,drop=2)


def drafted_facing(ctx,group,name,profile,upper,lower,bed,drop):
    verts = []
    xs, ys = zip(*profile)
    lo, hi = min(ys), max(ys)
    for dx, dy, front in [(1,drop,False),(0,0,True)]:
        for x, y in profile:
            slope = (y-lo)/(hi-lo)
            d = upper + (lower-upper)*slope if front else bed
            verts.append(ctx.point(group,x+dx,y+dy,d))
    n=len(profile)
    faces=[tuple(range(n)),tuple(reversed(range(n,2*n)))]
    shade=[0,0]
    for i in range(n):
        j=(i+1)%n
        faces.append((i,j,j+n,i+n))
        # Use the shaded casting finish on the steep wall under the facing.
        shade.append(1 if profile[j][0] < profile[i][0] else 0)
    obj=mesh_object(ctx,group,name,verts,faces,[ctx.mat["paint"],ctx.mat["shadow"]],shade)
    orient_mesh(obj)
    bevel=obj.modifiers.new("Rolled shoulder","BEVEL")
    bevel.width=.005
    bevel.segments=3
    bevel.harden_normals=True
    obj.modifiers.new("Casting face normals","WEIGHTED_NORMAL")


def build_heel(ctx):
    palm = rounded(outline(ctx, "heel.cast"), 8)
    facing = rounded(outline(ctx, "heel.pad"), 9)
    ctx.plate("heel", "Heel • recessed casting", palm, 32, 87, ctx.mat["shadow"], bevel=4)
    ctx.plate("heel", "Heel • curved outer pad", facing, 22, 41, ctx.mat["paint"], bevel=3.5)
    ctx.plate("heel", "Heel • rear jaw web",rounded([(737,361),(810,318),(920,274),
              (944,274),(935,299),(886,344),(824,438),(792,487),(752,461),
              (729,432)],7),67,98,ctx.mat["iron"],bevel=4)


def inside(p, loop):
    x, y = p
    hit = False
    for a, b in zip(loop, loop[1:] + loop[:1]):
        if (a[1] > y) != (b[1] > y):
            hit ^= x < a[0] + (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1])
    return hit


def mesh_object(ctx, group, name, verts, faces, materials, face_materials):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    ctx.groups[group].users_collection[0].objects.link(obj)
    obj.parent = ctx.groups[group]
    for material in materials:
        mesh.materials.append(material)
    for face, index in zip(mesh.polygons, face_materials):
        face.material_index = index
    return obj


def orient_mesh(obj):
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(obj.data)
    bm.free()


def build_tie(ctx):
    strap = outline(ctx, "tie.strap")
    # At the open side of the relief the rolled rim hides the silhouette of the
    # strap itself. Continue that edge around the slot before joining the shank.
    i = strap.index((967, 292))
    j = strap.index((913, 345))
    strap[i:j+1] = [(967,292),(974,301),(972,314),(951,335),(927,353),(913,357)]
    outer = rounded(strap, 6)
    window = rounded(outline(ctx, "tie.slot"), 4)
    coords = outer + window
    boundaries = [list(range(len(outer))), list(range(len(outer), len(coords)))]
    edges = [(a,b) for ids in boundaries for a,b in zip(ids, ids[1:]+ids[:1])]
    flat, _, triangles, _, _, _ = delaunay_2d_cdt([Vector(p) for p in coords], edges, [], 0, 1.e-6)
    lookup = {i: min(range(len(flat)), key=lambda j: (flat[j] - Vector(p)).length_squared)
              for i, p in enumerate(coords)}
    count = len(flat)
    verts = [ctx.point("tie", p.x, p.y, depth) for depth in (15, 55) for p in flat]
    faces, materials = [], []
    for tri in triangles:
        mid = sum((flat[i] for i in tri), Vector((0, 0))) / len(tri)
        if inside(mid, outer) and not inside(mid, window):
            faces.extend([tuple(reversed(tri)), tuple(i + count for i in tri)])
            materials.extend([0, 0])
    for index, loop in enumerate(boundaries):
        # A dark inner wall runs through both faces; the view from behind sees
        # the same opening as the view from the hero camera.
        for a, b in zip(loop, loop[1:] + loop[:1]):
            ia, ib = lookup[a], lookup[b]
            faces.append((ia, ib, ib+count, ia+count))
            materials.append(index)
    obj = mesh_object(ctx, "tie", "Return strap • bored relief", verts, faces,
                      [ctx.mat["steel"], ctx.mat["iron"]], materials)
    orient_mesh(obj)
    bevel = obj.modifiers.new("Rolled casting edges", "BEVEL")
    bevel.width = .0045
    bevel.segments = 3
    bevel.limit_method = 'ANGLE'
    obj.modifiers.new("Cast flank normals", "WEIGHTED_NORMAL")
    centre = Vector((940,320))
    well = [tuple(centre+(Vector(p)-centre)*1.12) for p in window]
    ctx.plate("tie","Return strap • blind well bottom",well,53,58,
              ctx.mat["iron"],bevel=1.3)


def pin_face(ctx, group, tag, front, shoulder, pattern):
    points = outline(ctx, "pins." + tag)
    xs, ys = zip(*points)
    cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    rx, ry = (max(xs) - min(xs)) / 2, (max(ys) - min(ys)) / 2
    sectors = 64
    verts, faces, channels = [], [], []
    # Turn a single contoured annulus, then fit a separate cap below the lip.
    shell = [(1.12,shoulder), (1.12,front+4), (1.10,front+2),
             (1.02,front), (.92,front-.4), (.86,front+.9), (.84,front+3.4)]
    for k, (radius, depth) in enumerate(shell):
        for j in range(sectors):
            angle = 2 * math.pi * j / sectors
            verts.append(ctx.point(group, cx+rx*radius*math.cos(angle),
                                   cy+ry*radius*math.sin(angle), depth))
            if k:
                a = (k-1)*sectors+j
                b = (k-1)*sectors+(j+1)%sectors
                faces.append((b, a, a+sectors, b+sectors))
                channels.append(pattern[min(k-1, len(pattern)-1)])
    obj = mesh_object(ctx, group, tag.title()+" • turned pin land", verts, faces,
                      [ctx.mat["shadow"],ctx.mat["steel"],ctx.mat["iron"],ctx.mat["paint"]], channels)
    for f in obj.data.polygons:
        f.use_smooth = True
    disc = [(cx+rx*.85*math.cos(j*2*math.pi/sectors), cy+ry*.85*math.sin(j*2*math.pi/sectors))
            for j in range(sectors)]
    material = {"upper":"paint","heel":"iron","wrist":"paint","eye":"pin"}[tag]
    ctx.plate(group, tag.title()+" • inset pin face", disc, front+2.5, shoulder+3,
              ctx.mat[material], bevel=.9)
    if tag == "wrist":
        ctx.cyl(group, "Wrist • centre plug", (cx,cy,front+1.9),(cx,cy,front+4.5),
                rx*.39, ctx.mat["pin"], bevel=.6)
    ctx.cyl(group, tag.title()+" • through pin", (cx,cy,shoulder+1),(cx,cy,131),
            rx*.82,ctx.mat["iron"],bevel=1.6)


def build_pins(ctx):
    pin_face(ctx, "rocker", "upper", 4.5, 16, [0,3,3,1,2,0])
    pin_face(ctx, "drawbar", "wrist", -8, 7, [0,2,2,2,0,2])
    pin_face(ctx, "drawbar", "eye", -3.4, 12, [0,0,3,1,1,2])
    pin_face(ctx, "tie", "heel", 11, 22, [0,0,0,0,2,0])


def build_castings(ctx):
    build_rocker(ctx)
    build_drawbar(ctx)
    build_heel(ctx)
    build_tie(ctx)
    build_pins(ctx)
