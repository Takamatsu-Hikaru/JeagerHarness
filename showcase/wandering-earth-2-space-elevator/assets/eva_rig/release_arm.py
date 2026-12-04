import sys;sys.path.insert(0,r"D:\Craft\projects\shot-replica");import sr
import bpy, numpy as np
from mathutils import Vector,Matrix,Quaternion
from sr.kit import _B
# Observed elbow bearing, wrist bearing, outer finger tip, and opening after the spindle leaves.
# Cropped entry is driven by the shoulder socket until the lower arm becomes visible.
REACH={
 2374:((691,33),(667,70),(651,94),.13),2380:((707,73),(679,115),(645,133),.12),
 2390:((666,141),(645,180),(622,197),.13),2400:((611,201),(603,246),(564,285),.15),
 2410:((581,223),(583,271),(549,302),.16),2416:((531,253),(530,268),(516,250),.20),
 2420:((414,309),(427,278),(462,236),.25),2424:((268,349),(352,300),(433,218),.30),
 2427:((181,397),(289,336),(373,269),.52),2430:((83,446),(183,390),(289,322),.94),
 2433:((-31,519),(61,474),(163,406),1.0),2436:((-254,603),(-148,567),(-48,491),1.0)}
def assembly():
    chrome=sr.mat.paint('EVA manipulator | polished alloy',(.44,.47,.46),rough=.23,wear=.21)
    coal=sr.mat.metal_dark('EVA manipulator | gunmetal',.29)
    cast=sr.mat.paint('EVA manipulator | casting',(.24,.27,.24),rough=.41,wear=.4)
    grip=sr.mat.paint('EVA manipulator | elastomer',(.043,.053,.046),rough=.71)
    def link(name,lower=False):
        b=_B()
        for s in (-1,1):
            points=[(s*.086,0,.06),(s*.102,-.035,.22),(s*.092,-.038,.74),(s*.045,.0,.98)]
            for a,c in zip(points,points[1:]):b.bar(a,c,.064,.082,m=chrome if lower else cast)
            b.tube((s*.067,.074,.11),(s*.067,.074,.58),.043,coal,16)
            b.tube((s*.067,.074,.55),(s*.049,.038,.88),.022,chrome,16)
        for z,r in [(0,.116),(.94,.085)]:
            b.tube((-.144,0,z),(.144,0,z),r,cast,24)
            b.tube((-.150,0,z),(-.146,0,z),r*.63,chrome,20)
            b.tube((.144,0,z),(.15,0,z),r*.52,coal,12)
        return b.finish(name)
    def jaw():
        b=_B()
        b.box((.20,.16,.19),(0,0,.05),m=cast,bevel=.037)
        for i,side in enumerate([-.12,.12]):
            p=(side,.015,.05);q=(side*1.58,-.015,.43);r=(side*1.24,-.028,.78);t=(side*.60,-.01,.96)
            for a,e,w in [(p,q,.083),(q,r,.069),(r,t,.047)]:
                b.bar(a,e,w,.065,m=chrome)
            for a in (p,q,r):
                x,y,z=a;b.tube((x,y-.046,z),(x,y+.044,z),.059,coal,16)
                b.tube((x,y-.048,z),(x,y-.046,z),.035,chrome,16)
        return b.finish('Release manipulator | cupped gripper')
    return [link('Release manipulator | turntable links'),link('Release manipulator | hydraulic wrist',True),jaw()]
def build_release_arm(root,poses,cam):
    objs=assembly(); keys=sorted(REACH); data=np.array([np.r_[*REACH[f][:3],REACH[f][3]] for f in keys])
    prev=[None]*3;scale=48/1.90
    for f in range(2310,2475):
        p=poses['suit_near'][f-2310];q=Quaternion((p[6],*p[3:6]));c=Vector(p[:3])
        C,Q=cam.pose(f)
        def local(v):return c+q@(Vector(v)*scale)
        shoulder=local((.585,.075,1.76))
        home=[local(v) for v in ((.74,-.32,1.58),(.54,-.49,1.27),(.49,-.52,1.16))]
        obs=np.array([np.interp(f,keys,col) for col in data.T])
        mix=np.clip((f-2370)/7,0,1)*np.clip((2440-f)/4,0,1)
        ps=[shoulder]
        d=cam.project(f,shoulder)[2]
        for i,v in enumerate(home):
            depth=max(1,d-[4.0,9.2,11.3][i])
            goal=Vector(cam.unproject(f,obs[2*i:2*i+2],depth))
            ps.append(v.lerp(goal,mix))
        for i,(obj,a,b) in enumerate(zip(objs,ps,ps[1:])):
            axis=(b-a).normalized()
            right=axis.cross(Vector(Q[:,2])).normalized();back=axis.cross(right)
            rot=Matrix((right,back,axis)).transposed().to_quaternion()
            if prev[i]:rot.make_compatible(prev[i])
            prev[i]=rot.copy()
            obj.rotation_mode='QUATERNION';obj.rotation_quaternion=rot
            obj.location=a;obj.scale=(scale*(1+obs[6]*.69) if i==2 else scale,scale,(b-a).length)
            for prop in ('location','rotation_quaternion','scale'):obj.keyframe_insert(prop,frame=f)
    for obj in objs:
        for fc in obj.animation_data.action.fcurves:
            for pt in fc.keyframe_points:pt.interpolation='CONSTANT' if int(pt.co.x)==2355 else 'LINEAR'
