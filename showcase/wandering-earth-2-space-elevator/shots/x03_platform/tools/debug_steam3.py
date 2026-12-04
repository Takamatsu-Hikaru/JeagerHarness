import bpy, sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr
sc = bpy.context.scene
sc.frame_set(270)
e = sc.eevee
for attr in ("use_volumetric_lights","volumetric_ray_depth","volumetric_samples","volumetric_tile_size","use_volumetric_shadows","volumetric_start","volumetric_end"):
    print("EEVEE", attr, getattr(e, attr, "n/a"))
# material check
o = bpy.data.objects.get("steam_R1")
m = o.data.materials[0]
out = [n for n in m.node_tree.nodes if n.type=='OUTPUT_MATERIAL'][0]
pv = [n for n in m.node_tree.nodes if n.type=='PRINCIPLED_VOLUME'][0]
print("VOL LINK", out.inputs['Volume'].is_linked, "density linked", pv.inputs['Density'].is_linked,
      "dens", pv.inputs['Density'].default_value, "emis", pv.inputs['Emission Strength'].default_value,
      "color", tuple(pv.inputs['Color'].default_value))
# add a plain test volume box in front of the camera
import bmesh
me = bpy.data.meshes.new("testvol"); bm = bmesh.new()
bmesh.ops.create_cube(bm, size=1.0)
bm.to_mesh(me); bm.free()
ob = bpy.data.objects.new("testvol", me); sc.collection.objects.link(ob)
ob.scale = (60,60,60); ob.location = (-88, 120, 60)
mat = bpy.data.materials.new("testvolmat"); mat.use_nodes = True
nt = mat.node_tree; nt.nodes.clear()
outn = nt.nodes.new("ShaderNodeOutputMaterial")
pvn = nt.nodes.new("ShaderNodeVolumePrincipled")
pvn.inputs["Density"].default_value = 1.0
pvn.inputs["Emission Strength"].default_value = 1.0
pvn.inputs["Color"].default_value = (1,0.2,0.2,1)
nt.links.new(pvn.outputs[0], outn.inputs["Volume"])
me.materials.append(mat)
sc.render.use_compositing = False
sc.render.filepath = r"D:\Craft\projects\shot-replica\shots\x03_platform\out\debug\steam3.png"
bpy.ops.render.render(write_still=True)
