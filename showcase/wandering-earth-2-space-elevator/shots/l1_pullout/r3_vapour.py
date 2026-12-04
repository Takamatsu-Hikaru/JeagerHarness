"""Car-relative slipstream and the foreground debris entering the right corner."""
import math
import random

import bpy
from mathutils import Vector

import sr
from sr.fx import _Graph


# The coordinate across a curtain is measured outwards from the car centreline.
# At the inlet the gas travels across the pod roof. Around the eave it turns down.
OUTER = dict(
    bounds=((31, 7, -34), (52, 25, 15)),
    path=[(0, 48.0), (.32, 46.7), (.66, 44.8), (.81, 44.1),
          (.89, 43.4), (.93, 42.2), (.96, 40.4), (.98, 37.4), (1, 34.0)],
    width=2.25, depth=5.0, density=.115, speed=10.8)
INNER = dict(
    bounds=((15, 14, -25), (30, 27, 13)),
    path=[(0, 18.1), (.42, 19.4), (.78, 21.3), (.89, 22.9),
          (.95, 24.4), (1, 27.0)],
    width=2.2, depth=3.1, density=.11, speed=8.2)
MASS_DEPTH = 72.0
MASS_TRACK = [(1754, 1067, -244), (1755, 1080, -183), (1756, 1104, -51),
              (1757, 1130, 24), (1758, 1144, 93)]


def curtain(name, side, profile, seed, key_visible):
    lo, hi = map(Vector, profile["bounds"])
    size, centre = hi - lo, (hi + lo) * .5
    box = sr.geo.box(name, size, loc=(side * centre.x, centre.y, centre.z))
    mat = bpy.data.materials.new(name)
    box.data.materials.append(mat)
    g = _Graph(mat)
    tex = g.node('ShaderNodeTexCoord')
    local = g.vec('MULTIPLY', tex.outputs['Object'], (side, 1, 1))
    xyz = g.components(local)
    z = g.components(tex.outputs['Generated'])['Z']
    # Encode the curved centreline as fractions of the curtain width.
    path = [(h, (x - lo.x) / size.x) for h, x in profile["path"]]
    mid = g.op('MULTIPLY', g.op('SUBTRACT', g.ramp(z, path, "Pod roof to wake"), .5), size.x)
    sample = g.vec('MULTIPLY', local, (.46, .21, .135))
    sample = g.drift(sample, (0, 0, profile["speed"] * .135 / 30))
    bend = g.noise(sample, .54, 3, .007, seed, .36)
    billow = g.noise(sample, 1.55, 4, .012, seed+9, .5)['Fac']
    transverse = g.op('ADD', g.op('SUBTRACT', xyz['X'], mid),
                      g.op('MULTIPLY', g.op('SUBTRACT', bend['Fac'], .5), 4.8))
    across = g.op('DIVIDE', g.op('ABSOLUTE', transverse), profile["width"])
    depth = g.op('DIVIDE', g.op('ABSOLUTE', xyz['Y']), profile["depth"])
    dist = g.op('ADD', g.op('MULTIPLY', across, across), g.op('MULTIPLY', depth, depth))
    envelope = g.ramp(dist, [(0, 1), (.26, .88), (.72, .34), (1, 0)], "Soft sheet edges")
    taper = g.ramp(z, [(0, 0), (.13, .10), (.4, .22), (.68, .63), (.91, 1),
                       (.973, .9), (1, 0)], "Narrowing wake")
    folds = g.ramp(billow, [(.28, .03), (.44, .20), (.55, .68), (.69, 1)], "Descending folds")
    density = g.op('MULTIPLY', profile["density"], g.op('MULTIPLY', folds, g.op('MULTIPLY', taper, envelope)))
    vol = g.node('ShaderNodeVolumePrincipled')
    vol.inputs["Density Attribute"].default_value = ''
    vol.inputs["Color Attribute"].default_value = ''
    vol.inputs['Color'].default_value = (.36, .39, .38, 1)
    vol.inputs['Anisotropy'].default_value = .12
    g.put(density, vol.inputs['Density'])
    # The low fill keeps the smoke visible against space while the sun and local
    # pod lights still determine which side of the sheet is lit.
    vol.inputs['Emission Color'].default_value = (.28, .31, .32, 1)
    g.put(g.op('MULTIPLY', density, .12), vol.inputs['Emission Strength'])
    g.put(vol.outputs[0], g.node('ShaderNodeOutputMaterial').inputs['Volume'])
    box.visible_shadow = False
    key_visible(box, 1681, 1758)


def mist_surface(name, rows, rgb, glow, opacity, seed):
    """A thin scattering layer resolves the wisps smaller than an EEVEE volume tile.

    The row direction follows the flow. The across-row coordinate feathers both edges.
    """
    count = len(rows)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([p for row in rows for p in row], [],
                     [(2*i, 2*i+1, 2*i+3, 2*i+2) for i in range(count-1)])
    mesh.shade_smooth()
    uv = mesh.uv_layers.new()
    for loop in mesh.loops:
        idx = loop.vertex_index
        uv.data[loop.index].uv = ((idx // 2)/(count-1), idx % 2)
    obj = sr.util.link(bpy.data.objects.new(name, mesh))
    mat = bpy.data.materials.new(name)
    mesh.materials.append(mat)
    g = _Graph(mat)
    coords = g.node('ShaderNodeTexCoord').outputs['UV']
    t, v, _ = g.components(coords)
    flow = g.drift(g.vec('MULTIPLY', coords, (3.0, 1.35, 1)), (-.027, 0, 0))
    billow = g.noise(flow, 2.15, 3.2, .008, seed, .37)['Fac']
    wiggle = g.op('MULTIPLY', g.op('SUBTRACT', billow, .5), .36)
    edge = g.op('ABSOLUTE', g.op('ADD', g.op('SUBTRACT', g.op('MULTIPLY', v, 2), 1), wiggle))
    feather = g.ramp(edge, [(0, 1), (.32, .94), (.64, .55), (.92, 0)], "Feathered sides")
    head = g.ramp(t, [(0, 0), (.17, .89), (.39, 1), (.70, .77), (.91, .21), (1, 0)], "Stream ends")
    breakup = g.ramp(billow, [(.27, .07), (.47, .43), (.59, .85), (.74, 1)], "Silver folds")
    alpha = g.op('MULTIPLY', opacity, g.op('MULTIPLY', breakup, g.op('MULTIPLY', feather, head)))
    diffuse = g.node('ShaderNodeBsdfDiffuse')
    diffuse.inputs['Color'].default_value = (*rgb, 1)
    light = g.node('ShaderNodeAddShader')
    g.put(diffuse.outputs[0], light.inputs[0])
    g.put(g.emission((*rgb, 1), glow), light.inputs[1])
    mix = g.node('ShaderNodeMixShader')
    g.put(alpha, mix.inputs[0])
    g.put(g.node('ShaderNodeBsdfTransparent').outputs[0], mix.inputs[1])
    g.put(light.outputs[0], mix.inputs[2])
    g.put(mix.outputs[0], g.node('ShaderNodeOutputMaterial').inputs['Surface'])
    mat.surface_render_method = 'BLENDED'
    obj.visible_shadow = False
    return obj


def corner_wisp(side, tag, seed, key_visible):
    rows = []
    for i in range(29):
        t = i / 28
        angle = 1.52*t
        x = 37.4 + 6.9*math.sin(angle) + 1.8*t*t
        z = 11.65 - 7.5*(1-math.cos(angle)) - 12*t*t*t
        # Upper edge of the sheet rolls outward over the chamfer; the lower edge
        # trails behind it. The tail is almost parallel to the pod's outside face.
        nx = 11.4*math.sin(angle) + 36*t*t
        nz = 10.49*math.cos(angle) + 3.6*t
        norm = math.hypot(nx, nz)
        nx, nz = nx/norm, nz/norm
        y = 16.4 + 1.2*math.sin(math.pi*t) - 3*t*t
        half_width = 1.55 + .46*math.sin(2*math.pi*t)
        rows.append([(side*(x+d*half_width*nx), y-.42*d, z+d*half_width*nz) for d in (-1,1)])
    arc = mist_surface("l1_eave_wisp_"+tag, rows, (.51, .55, .53), .49, .87, seed)
    key_visible(arc, 1681, 1758)


def shard(name, root, start, end, radius, mat, seed):
    """A fractured taper with broken facets seen through the leading dust."""
    rnd = random.Random(seed)
    delta = Vector(end) - Vector(start)
    axis = delta.normalized()
    side = axis.cross(Vector((0, 0, 1))).normalized()
    front = side.cross(axis)
    verts, faces = [], []
    sides = 6
    for t, width in ((0, .28), (.17, .81), (.54, 1), (.84, .64), (1, .13)):
        for i in range(sides):
            angle = 2 * math.pi * i / sides + rnd.uniform(-.19, .19)
            length = radius * width * rnd.uniform(.72, 1.16)
            p = Vector(start) + delta * (t + rnd.uniform(-.045, .045))
            verts.append(tuple(p + side * (math.cos(angle) * length) + front * (math.sin(angle) * .7 * length)))
    for j in range(4):
        for i in range(sides):
            a = sides * j + i
            b = sides * j + (i + 1) % sides
            faces.extend([(a, b, a+sides), (b, b+sides, a+sides)])
    faces.extend([tuple(reversed(range(sides))), tuple(range(4*sides, 5*sides))])
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.materials.append(mat)
    part = sr.util.link(bpy.data.objects.new(name, mesh))
    part.parent = root
    return part


def debris(cam, key_visible):
    root = sr.util.link(bpy.data.objects.new("l1_ragged_mass", None))
    root.parent = cam
    scene = bpy.context.scene
    original_frame = scene.frame_current
    for f, x, y in MASS_TRACK:
        scene.frame_set(f)
        root.location = cam.matrix_world.inverted() @ sr.proj.unproject(cam, f, (x, y), MASS_DEPTH)
        root.keyframe_insert("location", frame=f)
    scene.frame_set(original_frame)
    material = sr.mat.hull_grey("l1_broken_slag", value=.038, wear=.88)
    for i, (a, b, radius) in enumerate([
        ((-5.5, .1, -.3), (6.8, 2.1, 0), 1.28),
        ((-1.9, 2.4, .3), (1.15, -4.90, 0), .95),
        ((-2.2, .5, 0), (-.1, -4.3, .15), .64),
        ((.3, 1.0, 0), (2.1, -3.2, -.35), .49),
    ]):
        obj = shard(f"l1_slag_{i}", root, a, b, radius, material, 23 + i)
        key_visible(obj, 1755, 1758)
    for i, (pos, size, density) in enumerate([
        ((1.6, 1.2, -.2), (13, 4.9, 3.4), .59),
        ((-.65, -1.1, .3), (4.9, 8.5, 3.7), .45),
        ((-3.4, -.65, .05), (4.0, 5.7, 4.0), .18),
    ]):
        cloud = sr.fx.smoke_volume(f"l1_slag_dust_{i}", pos, size, density,
                                   rgb=(.12, .15, .15), ms=.13, seed=29+i, drift=(.7, -.5, .1))
        cloud.parent = root
        key_visible(cloud, 1755, 1758)
    # The camera saws through a fast, partially obscuring sheet of torn material.
    # Its foremost ragged wisps soften the individually modelled facets behind.
    for i, (a, b, width, rgb, alpha) in enumerate([
        ((-7.0, -.35), (8.1, 2.9), 1.95, (.128, .139, .15), .82),
        ((-2.3, 2.7), (1.45, -6.4), 1.70, (.145, .153, .154), .75),
        ((-.65, -.75), (1.8, -5.45), .53, (.41, .42, .40), .81),
    ]):
        begin, end = Vector(a), Vector(b)
        axis = (end-begin).normalized()
        cross = Vector((-axis.y, axis.x))*width
        rows = []
        for j in range(10):
            t = j/9
            p = begin.lerp(end, t)
            w = cross*(.75+.32*math.sin(t*math.pi))
            rows.append([(p.x+d*w.x, p.y+d*w.y, 2.35+i*.12) for d in (-1,1)])
        wisp = mist_surface(f"l1_slag_mist_{i}", rows, rgb, .39, alpha, 91+i)
        wisp.parent = root
        key_visible(wisp, 1755, 1758)


def build(cam, key_visible):
    for side, tag, seed in ((1, "A", 8), (-1, "B", 27)):
        curtain("l1_outer_veil_" + tag, side, OUTER, seed, key_visible)
        curtain("l1_neck_veil_" + tag, side, INNER, seed + 2, key_visible)
        corner_wisp(side, tag, seed + 19, key_visible)
    debris(cam, key_visible)
