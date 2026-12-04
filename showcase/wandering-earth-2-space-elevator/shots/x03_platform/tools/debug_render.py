import bpy, sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr
sc = bpy.context.scene
sr.scene.quality("preview")
sc.render.resolution_percentage = 100
sc.frame_set(270)
sc.render.filepath = r"D:\Craft\projects\shot-replica\shots\x03_platform\out\debug\full_270.png"
bpy.ops.render.render(write_still=True)
