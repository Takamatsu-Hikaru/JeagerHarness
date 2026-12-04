"""Evaluate the saved jib and its actual tip through the shutter at frame 266."""
import sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import sr
import math

scene=sr.scene.reset("x03_platform",255,293)
root=sr.asset.load("x03_harbor")
jib=next(o for o in root.children_recursive if o.name.startswith("offshore crane luffing pivot"))
tip=next(o for o in jib.children if o.name.startswith("anchor:harbor.crane"))
curve=next(c for c in jib.animation_data.action.fcurves
           if c.data_path=="rotation_euler" and c.array_index==1)
assert len(curve.keyframe_points)==39
assert all(k.interpolation=='LINEAR' for k in curve.keyframe_points)
keys=[math.degrees(k.co.y) for k in curve.keyframe_points]
steps=[abs(a-b) for a,b in zip(keys,keys[1:])]
assert max(steps)<2, max(steps)
highest_angle_step=highest_tip_step=0
previous=None
for tick in range(38*16+1):
    frame=255+tick//16
    sub=tick%16/16
    scene.frame_set(frame,subframe=sub)
    pos=tip.matrix_world.translation
    pixel=(640+989.908*pos.x/pos.y,282-989.908*pos.z/pos.y)
    angle=math.degrees(jib.rotation_euler.y)
    if previous:
        highest_angle_step=max(highest_angle_step,abs(angle-previous[0]))
        highest_tip_step=max(highest_tip_step,math.dist(pixel,previous[1]))
    previous=(angle,pixel)
assert highest_angle_step<.125 and highest_tip_step<.4
print("39 saved rotation keys; max whole-frame change %.5f deg, max 1/16-frame %.5f deg, max projected tip step %.4f px"%(max(steps),highest_angle_step,highest_tip_step))
print("frames 265,266,267:",keys[10:13])
