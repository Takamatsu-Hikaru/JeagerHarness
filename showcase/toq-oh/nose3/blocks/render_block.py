import bpy, math, sys
from mathutils import Vector
stl, out, x0, x1, H = sys.argv[sys.argv.index("--")+1:]
x0, x1, H = float(x0), float(x1), float(H)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.stl_import(filepath=stl)
ob = bpy.context.selected_objects[0]
m = bpy.data.materials.new("clay"); m.use_nodes = True
m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.5, .5, .5, 1)
m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = .45
ob.data.materials.append(m)
for p in ob.data.polygons: p.use_smooth = False
sc = bpy.context.scene; sc.render.engine = "CYCLES"; sc.cycles.samples = 24
sc.world = bpy.data.worlds.new("w"); sc.world.use_nodes = True
sc.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0
def lamp(loc, power, size):
    l = bpy.data.lights.new("l", "AREA"); l.energy = power; l.size = size
    o = bpy.data.objects.new("l", l); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector((10, 0, 20)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
lamp((-40, -90, 110), 60000, 60); lamp((60, -60, 30), 25000, 50); lamp((10, 80, 90), 20000, 50)
cam = bpy.data.cameras.new("c"); cam.type = "ORTHO"; co = bpy.data.objects.new("c", cam); sc.collection.objects.link(co); sc.camera = co
def shot(name, loc, rot, scale, rx, ry):
    co.location = loc; co.rotation_euler = rot; cam.ortho_scale = scale
    sc.render.resolution_x = rx; sc.render.resolution_y = ry
    sc.render.filepath = out + name; bpy.ops.render.render(write_still=True)
w = x1 - x0
shot("_side.png", ((x0 + x1) / 2, -150, H / 2), (math.pi / 2, 0, 0), H, int(1000 * w / H), 1000)
shot("_front.png", (x1 + 150, 0, H / 2), (math.pi / 2, 0, math.pi / 2), H*1.15, 1000, 1000)
shot("_34.png", (x1 + 70, -90, H + 60), (math.radians(58), 0, math.radians(38)), 75, 1000, 1000)
