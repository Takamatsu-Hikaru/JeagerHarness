import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy, sr
cam=bpy.context.scene.camera
for n in ['steam_C','launch_smoke_l1','launch_smoke_r1','launch_smoke_c','sea_cloud_0']:
    o=bpy.data.objects.get(n)
    if not o: continue
    p=o.matrix_world.translation
    u,v,d=sr.proj.project(cam,870,tuple(p))
    print(n, 'proj %.0f,%.0f depth %.0f'%(u,v,d), 'in front' if d>0 else 'BEHIND')
