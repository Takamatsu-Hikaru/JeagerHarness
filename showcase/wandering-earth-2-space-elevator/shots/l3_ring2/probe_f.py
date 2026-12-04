import sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy, sr
sc=bpy.context.scene; cam=sc.camera
for f in (1980,1983,1988,1995,2010,2030,2042,2050):
    sc.frame_set(f); bpy.context.view_layer.update()
    for nm,pos in (("gateA",(0,0,0)),("flash",(10,-6,-6)),("gateB",(0,0,720))):
        p=sr.proj.project(cam,f,pos)
        print(f,nm,tuple(round(v) for v in p), end="  ")
    print("cam",tuple(round(v,1) for v in cam.matrix_world.translation))
# flash cards visible?
for o in sc.objects:
    if o.name.startswith("flash_card"):
        print(o.name,"hide",o.hide_render,"scale",tuple(round(v,1) for v in o.scale),"proj",tuple(round(v) for v in sr.proj.project(cam,1983,o.matrix_world.translation)[:2]))
