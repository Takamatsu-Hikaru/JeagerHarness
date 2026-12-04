"""Ring-mounted separation flashes. Distances are in each SfM model's units."""
import math

import bpy
from mathutils import Vector

import sr
from assets.ring.fire import dim_pockets, fire_front
from assets.ring.parts import RADIUS


# Recovered from fire_bounds.json and the two dense SfM solves. Constrain the
# ignition to a point on the outer flange. Fit translation of the hot gas and
# its expansion jointly against the centroid and angular extent of the fire.
# The coefficients are in the local scaffold basis (before the two solves are
# aligned). The second blast is a single combustion event all the way to l3.
BURSTS = (
    dict(name='Passing ring separation flame', ring='pass', seed=31,
         birth=1845, end=1990, facing=1900,
         mount=(-.76742, .64114, .02736),
         drift=(.60191, 2.49713, -.13306),
         expansion=(-.78540, -3.68836, 3.54777),
         curl=(.40702, 1.04174, -.76480),
         radii=((1845,.002),(1853,.17),(1862,.45975),(1870,.44475),
                (1886,.59477),(1899,.69596),(1908,.93602),(1911,1.14765),
                (1913,1.64178),(1914,2.07352),(1916,3.0),(1919,4.0)),
         visibility=((1845,0),(1854,1),(1912,1),(1916,.55),(1919,0))),
    dict(name='Far ring ignition', ring='star', seed=73,
         birth=1896, end=2022, facing=1979,
         mount=(.81703, .57659, -.05545),
         drift=(3.67020, -2.53792, -2.52323),
         expansion=(-2.82656, 3.08840, 2.25425),
         curl=(.31871, -.15110, -2.26082),
         radii=((1896,.002),(1917,.06),(1924,.19697),(1936,.44253),
                (1948,.66352),(1956,.77455),(1963,.99496),(1970,1.28743),
                (1975,1.64163),(1979,2.11218)),
         visibility=((1915,0),(1922,1))),
)


def _mount(name, ring, position):
    obj = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = ring
    obj.location = Vector(position) * RADIUS
    obj.rotation_mode = 'QUATERNION'
    obj.rotation_quaternion = ring.rotation_quaternion.inverted()
    obj.scale = (1 / ring.scale.x,) * 3
    return obj


def _fire_cap(front):
    """Give the high-frequency flame front depth inside the surrounding volume."""
    old = front.data
    verts, faces, uv = [], [], []
    cells, extent = 16, 2.6
    for row in range(cells + 1):
        for col in range(cells + 1):
            u, v = col/cells, row/cells
            x, y = (2*u-1)*extent, (2*v-1)*extent
            height = .15 + .38*math.exp(-1.7*(x*x + y*y))
            verts.append((x, y, height))
            uv.append((u, v))
            if row and col:
                j = row*(cells+1) + col
                faces.append((j-cells-2, j-cells-1, j, j-1))
    mesh = bpy.data.meshes.new(front.name + ' curved combustion surface')
    mesh.from_pydata(verts, [], faces)
    coords = mesh.uv_layers.new()
    for loop in mesh.loops:
        coords.data[loop.index].uv = uv[loop.vertex_index]
    mesh.materials.append(old.materials[0])
    front.data = mesh
    bpy.data.meshes.remove(old)


def _fade_socket(tree, socket, values):
    old = socket.links[0].from_socket
    node = tree.nodes.new('ShaderNodeMath')
    node.operation = 'MULTIPLY'
    for frame, value in values:
        node.inputs[1].default_value = value
        node.inputs[1].keyframe_insert('default_value', frame=frame)
    tree.links.new(old, node.inputs[0])
    tree.links.new(node.outputs[0], socket)


def add_world_fire(cam, rings, shot):
    scene = bpy.context.scene
    for b in BURSTS:
        scene.frame_set(b['facing'])
        mount = _mount(b['name']+' | fixed igniter', rings[b['ring']], b['mount'])
        cloud = bpy.data.objects.new(b['name']+' | hot gas', None)
        scene.collection.objects.link(cloud)
        cloud.parent = mount
        bpy.context.view_layer.update()
        cloud.rotation_mode = 'QUATERNION'
        cloud.rotation_quaternion = (mount.matrix_world.to_quaternion().inverted() @
                                     cam.matrix_world.to_quaternion())
        event = sr.fx.explosion(b['name'], (0,0,0), b['birth'],
                                b['end']-b['birth'], .33, b['seed'])
        event.parent = cloud
        dim_pockets(event)
        for part in event.children_recursive:
            if part.type == 'LIGHT':
                part.data.use_shadow = False
            if part.type != 'MESH' or 'pocket' not in part.name:
                continue
            tree = part.data.materials[0].node_tree
            volume = next(n for n in tree.nodes if n.type == 'PRINCIPLED_VOLUME')
            for field, coefficient in [('Density',.92), ('Emission Strength',1.25)]:
                socket = volume.inputs[field]
                prev = socket.links[0].from_socket
                mult = tree.nodes.new('ShaderNodeMath')
                mult.operation = 'MULTIPLY'
                driver = mult.inputs[1].driver_add('default_value').driver
                var = driver.variables.new()
                var.name, var.type = 'growth','SINGLE_PROP'
                var.targets[0].id = event
                var.targets[0].data_path = 'scale[0]'
                driver.expression = f'{coefficient}/max(.035,growth)'
                tree.links.new(prev, mult.inputs[0])
                tree.links.new(mult.outputs[0], socket)
                _fade_socket(tree, socket, b['visibility'])
        front = fire_front(b['name']+' flame front', cloud, seed=b['seed'])
        _fire_cap(front)
        mat = front.data.materials[0]
        mat.surface_render_method = 'DITHERED'
        mat.use_transparent_shadow = False
        output = next(n for n in mat.node_tree.nodes if n.type == 'OUTPUT_MATERIAL')
        opacity = output.inputs['Surface'].links[0].from_node.inputs[0]
        _fade_socket(mat.node_tree, opacity, b['visibility'])
        for frame, radius in b['radii']:
            age = (frame-b['birth'])/(b['end']-b['birth'])
            phase = min(.98, max(.48, age*1.65+.17))
            cloud.location = (Vector(b['drift'])*((frame-b['birth'])/60) +
                              Vector(b['expansion'])*radius + Vector(b['curl'])*radius**2)
            cloud.keyframe_insert('location', frame=frame)
            front.scale = (radius,) * 3
            front.keyframe_insert('scale', frame=frame)
            event.scale = (radius/.33/phase*1.80,) * 3
            event.keyframe_insert('scale', frame=frame)
