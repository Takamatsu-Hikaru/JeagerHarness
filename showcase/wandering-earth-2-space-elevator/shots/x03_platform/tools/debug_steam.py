import bpy, sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr
sc = bpy.context.scene
sc.frame_set(270)
cam = sc.camera
for o in bpy.data.objects:
    if o.name.startswith("steam"):
        p = o.matrix_world.translation
        px, py, d = sr.proj.project(cam, 270, p)
        print(o.name, "loc", tuple(round(v,1) for v in p), "screen", round(px), round(py), "depth", round(d),
              "dims", tuple(round(v,1) for v in o.dimensions))
# render with only steam and camera
for o in bpy.data.objects:
    if o.type == 'MESH' and not o.name.startswith("steam"):
        o.hide_render = True
sr.scene.quality("preview"); sc.render.resolution_percentage = 100
sc.render.filepath = r"D:\Craft\projects\shot-replica\shots\x03_platform\out\debug\steam.png"
bpy.ops.render.render(write_still=True)
