import sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy
bpy.ops.wm.open_mainfile(filepath=r"D:\Craft\projects\shot-replica\shots\l4_car01\scene.blend")
sc=bpy.context.scene
for f in (2130,2227,2229,2250,2262,2264):
    sc.frame_set(f)
    g=bpy.data.objects.get("glare"); gl=bpy.data.objects.get("glare_light")
    print("f",f,"glare hide",g.hide_render,"vis",g.visible_get(),"loc",[round(v,1) for v in g.location],
          "light hide",gl.hide_render,"energy",gl.data.energy)
