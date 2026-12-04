"""Debug: render the SFM landmark cloud as emissive spheres over the scene at chosen frames."""
import sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy
import sr
from tools.sfm_scaffold import load

sc = bpy.context.scene
# the cloud object is in collection sfm_scaffold (hide_render True)
cloud = None
for ob in bpy.data.objects:
    if ob.type == 'MESH' and 'landmarks' in ob.name:
        cloud = ob
        break
print("[dbg] cloud", cloud.name if cloud else None, len(cloud.data.vertices) if cloud else 0)
if cloud:
    mat = bpy.data.materials.new("lm")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    em = nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (0.1, 1.0, 0.5, 1)
    mat.node_tree.links.new(em.outputs[0], nodes["Material Output"].inputs["Surface"])
    import bmesh
    bm = bmesh.new()
    for i, v in enumerate(cloud.data.vertices):
        if i % 3:
            continue
        co = cloud.matrix_world @ v.co
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.9,
                                   matrix=__import__("mathutils").Matrix.Translation(co))
    me = bpy.data.meshes.new("landmark_balls")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("landmark_balls", me)
    sc.collection.objects.link(ob)
    me.materials.append(mat)
    print("[dbg] balls verts", len(me.vertices))

frames = [int(a) for a in sys.argv[sys.argv.index("--") + 1:]] if "--" in sys.argv else [2535]
out = r"D:\Craft\projects\shot-replica\shots\l6_cargo\out\debug"
import os
os.makedirs(out, exist_ok=True)
sc.render.resolution_percentage = 50
sc.eevee.taa_render_samples = 8
for f in frames:
    sc.frame_set(f)
    sc.render.filepath = os.path.join(out, f"lm_{f}.png")
    bpy.ops.render.render(write_still=True)
    print("[dbg] wrote", sc.render.filepath)
