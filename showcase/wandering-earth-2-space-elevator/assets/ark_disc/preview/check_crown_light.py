import sys; sys.path.insert(0,r"D:\Craft\projects\shot-replica"); import sr
import bpy
from mathutils import Vector
from assets.ark_disc.build import polar
s=bpy.context.scene;s.frame_set(3060)
dg=bpy.context.evaluated_depsgraph_get()
sun=s.objects['look_sun']; d=sun.matrix_world.to_quaternion() @ Vector((0,0,1))
print("SUN",d)
for r,t,z in [(281,36,498),(275,50,501),(314,51,503),(240,-31,501),(285,0,505),(391,15,312)]:
 p=polar(r,36,z,t)
 res=s.ray_cast(dg,p,d)
 print(r,t,z,res[0],res[4].name if res[4] else '',res[1],res[2])
