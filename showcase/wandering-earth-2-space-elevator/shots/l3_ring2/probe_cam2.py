import sys, math
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy, sr
from mathutils import Vector, Matrix, Euler
sc = sr.scene.reset("l3_ring2")
FPX = 52.33 / 36.0 * 1280.0
loc=Vector((0,-1,30)); tgt=Vector((0,0,757)); px,py=652,118
w=(tgt-loc).normalized()
d=Vector(((px-640.0)/FPX, -(py-282.0)/FPX, -1.0)).normalized()
q=w.rotation_difference(d)
Rc=q.inverted().to_matrix()
print("Rc det",Rc.determinant())
cam=sr.cam.make("cam",lens=52.33); cam.location=loc
cam.rotation_mode='QUATERNION'; cam.rotation_quaternion=Rc.to_quaternion()
bpy.context.view_layer.update()
print("direct proj", sr.proj.project(cam,1,tgt))
# euler conversion check
e=Rc.to_euler('XYZ')
R2=Euler((e.x,e.y,e.z),'XYZ').to_matrix()
print("euler err", (R2-Rc).norm if hasattr(R2,'norm') else '')
print("euler", [math.degrees(a) for a in e], "q", q)
cam.rotation_quaternion=Euler((e.x,e.y,e.z),'XYZ').to_quaternion()
bpy.context.view_layer.update()
print("euler proj", sr.proj.project(cam,1,tgt))
# set_keys with rot
cam2=sr.cam.make("cam2",lens=52.33)
sr.cam.set_keys(cam2,[{"f":1,"loc":tuple(loc),"rot":tuple(math.degrees(a) for a in e)}])
sc.camera=cam2; sc.frame_set(1); bpy.context.view_layer.update()
print("key proj", sr.proj.project(cam2,1,tgt))
print("cam2 rot", tuple(round(v,3) for v in cam2.rotation_quaternion), "cam rot", tuple(round(v,3) for v in cam.rotation_quaternion))
