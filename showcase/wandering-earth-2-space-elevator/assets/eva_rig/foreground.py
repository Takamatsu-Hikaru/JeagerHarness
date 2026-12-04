import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica"); import sr
import json, math
from pathlib import Path
import bpy, numpy as np
from mathutils import Vector, Matrix, Quaternion
HERE=Path(__file__).resolve().parent
SHOT=HERE.parents[1]/'shots/l5_eva'
sys.path.insert(0,str(SHOT/'tools'))
from solve_space import Camera
from subject_marks import BENDS
from crew import crew
CASE_H=12.
BODY_H=48.
FRAMES=range(2310,2475)
def empty(name,loc=(0,0,0),parent=None):
    o=bpy.data.objects.new(name,None);bpy.context.scene.collection.objects.link(o)
    o.empty_display_size=.18;o.parent=parent;o.location=loc;return o
def animate(root,poses):
    root.rotation_mode='QUATERNION'
    prev=None
    for f,p in zip(FRAMES,poses):
        q=Quaternion((p[6],*p[3:6]))
        if prev:q.make_compatible(prev)
        prev=q.copy()
        root.location=p[:3];root.rotation_quaternion=q
        root.keyframe_insert('location',frame=f,group='Carrier path')
        root.keyframe_insert('rotation_quaternion',frame=f,group='Carrier path')
    for fc in root.animation_data.action.fcurves:
        for k in fc.keyframe_points:k.interpolation='CONSTANT' if k.co.x==2355 else 'LINEAR'
def cargo_case(name,h):
    b=sr.kit._B(); m=sr.kit.mats()
    face=sr.mat.paint('EVA locker warm ceramic',(.65,.665,.61),rough=.43,wear=.32)
    base=sr.mat.paint('locker structural grey',(.32,.34,.30),rough=.52,wear=.4)
    b.box((1.99*h,.94*h,.96*h),m=base,bevel=.052*h)
    # Each individual lid sits forward of the dark structural shell. Its metal pocket
    # is sunk between bevelled inner cheeks with a raised transverse handle.
    cup_w,cup_h=json.loads((SHOT/'tools/detail_dimensions.json').read_text())['cup_width_height']
    def door(origin,angle,width=1):
        basis=Matrix.Rotation(angle,3,'Z');o=Vector(origin)
        def tile(size,at,mat,bev=0):
            b.box(tuple(np.array(size)*h),o+basis@Vector(np.array(at)*h),basis,mat,bev*h)
        w=width
        tile((w-.016,.07,.96),(0,0,0),face,.046)
        tile((cup_w,.020,cup_h),(0,-.044,.034),m['ink'],.027)
        tile((.252,.025,.258),(0,-.059,.034),m['dark'],.017)
        tile((.201,.040,.048),(0,-.073,.095),m['truss'],.011)
        for s in [-1,1]:
            tile((.049,.038,.32),(s*(cup_w*.55),-.050,.035),base,.010)
            for z in [-.34,.347]:
                tile((.182,.019,.062),(s*.325,-.049,z),m['dark'],.005)
                tile((.078,.025,.026),(s*.325,-.061,z),base,.003)
            tile((.10,.068,.084),(s*.318,-.014,-.433),base,.010)
        tile((.056,.013,.113),(.349,-.045,.048),base,.003)
    for side in (-1,1):
        ang=0 if side<0 else math.pi
        for x in [-.50,.50]:door((h*x,side*.478*h,0),ang)
        door((side*.974*h,0,0),side*math.pi/2,.954)
    geo=b.finish(name)
    label=sr.geo.label("UEG   /  042",.056*h,(-.92*h,-.528*h,.194*h),(90,0,0),m['ink'],extrude=.002)
    return sr.geo.join([geo,label],name)
from strap_geometry import tether
def build_subjects(block=False):
    poses=json.loads((SHOT/'tools/subject_poses.json').read_text())
    cam=Camera()
    suits={}
    for j,tag in enumerate(['near','follow','distant']):
        root=empty('Sled path | '+tag);suits[tag]=root
        if block:
            m=sr.mat.paint('suit block',(.65,.66,.63))
            for lr in [-1,1]:
                o=sr.geo.cyl('boot and leg',.091*BODY_H,.49*BODY_H,loc=(lr*.109*BODY_H,0,.245*BODY_H),verts=12,mat=m);o.parent=root
            o=sr.geo.box('pressure torso',(.32*BODY_H,.20*BODY_H,.36*BODY_H),(0,0,.66*BODY_H),bevel=2,mat=m);o.parent=root
            o=sr.geo.box('helmet',(.21*BODY_H,)*3,(0,0,.895*BODY_H),bevel=2.5,mat=m);o.parent=root
        else:
            for o in crew('Operator '+tag,(0,0,0),(0,0,1),(0,-1,0),BODY_H,j):o.parent=root
        for n,z in [('sole',0),('crown',BODY_H)]:
            if tag!='distant':empty('anchor:suit_'+tag+'.'+n,(0,0,z),root)
        animate(root,poses['suit_'+tag])
    if not block:
        from release_arm import build_release_arm
        build_release_arm(suits['near'],poses,cam)
    for tag in ('near','far'):
        root=empty('Cargo trajectory | '+tag)
        if block:obj=sr.geo.box(tag+' cargo',(24,12,12),bevel=.6,mat=sr.mat.hull_white())
        else:obj=cargo_case('Paired lockers | '+tag,CASE_H)
        obj.parent=root
        for n,sgn in [('ridge',1),('toe',-1)]:empty('anchor:locker_'+tag+'.'+n,(CASE_H,-.5*CASE_H,sgn*.5*CASE_H),root)
        animate(root,poses['case_'+tag])
        if not block:tether('Return loop | '+tag,tag,root,poses,cam)
    if not block:
        from small_cases import following_cases
        following_cases(suits,poses,cam,cargo_case,animate)
