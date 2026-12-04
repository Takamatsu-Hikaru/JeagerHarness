import sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy
import bmesh
import os
from mathutils import Matrix, Vector
import sr

sc = bpy.context.scene
rig = bpy.data.objects["l6_world"]
mat = bpy.data.materials.new("pt")
mat.use_nodes = True
em = mat.node_tree.nodes.new("ShaderNodeEmission")
em.inputs["Color"].default_value = (1, 0.1, 0.1, 1)
em.inputs["Strength"].default_value = 20
mat.node_tree.links.new(em.outputs[0], mat.node_tree.nodes["Material Output"].inputs["Surface"])

bm = bmesh.new()
pts = [(0, 0, 0), (-100, 0, 0), (44, 0, 0), (0, 7, 0), (0, -21, 0), (0, 0, -31)]
for p in pts:
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=2.0, matrix=Matrix.Translation(p))
me = bpy.data.meshes.new("pts")
bm.to_mesh(me); bm.free()
ob = bpy.data.objects.new("pts", me)
sc.collection.objects.link(ob)
ob.parent = rig
ob.matrix_parent_inverse = Matrix.Identity(4)
me.materials.append(mat)

sc.frame_set(2535)
out = r"D:\Craft\projects\shot-replica\shots\l6_cargo\out\debug"
sc.render.resolution_percentage = 50
sc.eevee.taa_render_samples = 8
sc.render.filepath = os.path.join(out, "pts_2535.png")
bpy.ops.render.render(write_still=True)
for p in pts:
    w = rig.matrix_world @ Vector(p)
    print("[dbg] local", p, "world", [round(v, 1) for v in w])
print("[dbg] done")
