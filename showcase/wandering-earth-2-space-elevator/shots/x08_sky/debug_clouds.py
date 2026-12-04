import sys, os, math
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy
from bpy_extras.object_utils import world_to_camera_view
sc = bpy.context.scene
sc.frame_set(1069)
cam = sc.camera
print("CAM", cam.location[:], cam.rotation_quaternion[:])
n = 0
for o in sc.objects:
    if o.name.startswith("cloud_"):
        co = world_to_camera_view(sc, cam, o.matrix_world.translation)
        if n < 40:
            print(o.name, "pos(%.0f,%.0f,%.0f)" % tuple(o.matrix_world.translation), "ndc(%.2f,%.2f,%.2f)" % (co.x, co.y, co.z), "dim", tuple(round(v) for v in o.dimensions))
        n += 1
print("clouds", n)
# force cloud materials opaque magenta
for m in bpy.data.materials:
    if m.name.startswith("cloud_"):
        nt = m.node_tree
        ms = next((nd for nd in nt.nodes if nd.type == 'MIX_SHADER'), None)
        if ms:
            for l in list(nt.links):
                if l.to_node == ms and l.to_socket.name == 'Fac':
                    nt.links.remove(l)
            ms.inputs['Fac'].default_value = 1.0
        em = next((nd for nd in nt.nodes if nd.type == 'EMISSION'), None)
        if em:
            em.inputs['Color'].default_value = (1, 0, 1, 1)
            em.inputs['Strength'].default_value = 2.0
sc.render.filepath = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "debug_clouds.png")
sc.render.resolution_percentage = 50
bpy.ops.render.render(write_still=True)
