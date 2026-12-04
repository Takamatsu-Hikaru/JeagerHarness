import sys;sys.path.insert(0,r"D:\Craft\projects\shot-replica");import sr
import numpy as np,bpy
from mathutils import Vector,Quaternion
TRACK={
'A':[(2310,685,-480,41),(2354,748,-142,42),(2366,781,13,43),(2380,796,36,51),(2400,899,102,47),(2414,977,168,47),(2430,1084,236,54),(2440,1178,255,54),(2448,1284,271,63),(2454,1378,311,68)],
'B':[(2310,721,-450,40),(2354,785,-122,41),(2366,819,-21,40),(2380,850,65,48),(2400,957,138,53),(2414,1038,194,51),(2430,1166,240,68),(2440,1249,235,65),(2448,1359,244,69),(2454,1480,273,75)]}
def following_cases(suits,poses,cam,cargo_case,animate):
    for side,rows in TRACK.items():
        pts=np.array(rows);sgn=-1 if side=='A' else 1
        obj=cargo_case('Following rig, small case '+side,7.5)
        motion=[]
        for f in range(2310,2475):
            x,y,w=[np.interp(f,pts[:,0],col) for col in pts[:,1:].T]
            d=cam.focal*15.6/w;center=cam.unproject(f,(x,y),d)
            cp=poses['case_far'][min(f,2390)-2310]
            # Retain the two-door orientation in the image while the boxes swing under the sled.
            cnow,qnow=cam.pose(f);cs,qs=cam.pose(min(f,2390))
            from mathutils import Matrix
            r=(Matrix((qnow@qs.T).tolist()).to_quaternion()@Quaternion((cp[6],*cp[3:6]))@Quaternion((0,0,1),sgn*.31))
            motion.append([*center,r.x,r.y,r.z,r.w])
        animate(obj,motion)
        cv=bpy.data.curves.new('Small tie '+side,'CURVE');cv.dimensions='3D';cv.bevel_depth=.145;cv.bevel_resolution=1
        sp=cv.splines.new('BEZIER');sp.bezier_points.add(2)
        for bp,p in zip(sp.bezier_points,[(-sgn*6.7,1,.8),(-sgn*14,4,2.5),(-sgn*12,7,7.5)]):
            bp.co=p;bp.handle_left_type=bp.handle_right_type='AUTO'
        ob=bpy.data.objects.new(cv.name,cv);bpy.context.scene.collection.objects.link(ob);ob.parent=obj;cv.materials.append(sr.mat.paint('mini locker tie',(.33,.36,.32)))
