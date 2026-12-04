"""World-space carriage and closed planar heel linkage. Rotations are around the transverse pin axes."""
import json
import math
from pathlib import Path
import bpy
from mathutils import Vector
import sr

MECH=json.loads((Path(__file__).parent/"MECH.json").read_text())
PITCH=MECH["pitch_m"]
DEPTH=MECH["depth_m"]
W=MECH["rest_wrist_px"]

def world_wrist(travel):
    scale=1+MECH["perspective_scale_per_pixel"]*travel
    d=DEPTH/scale
    u=W[0]+MECH["rail_dx_per_pixel"]*travel
    v=W[1]+travel
    return Vector(((u-640)*PITCH/scale,d,(282-v)*PITCH/scale))

def target(name,parent,loc):
    o=bpy.data.objects.new(name,None)
    bpy.context.scene.collection.objects.link(o)
    o.parent=parent
    o.location=loc
    o.empty_display_size=.025
    return o

def aim(group,other):
    constraint=group.constraints.new("DAMPED_TRACK")
    constraint.target=other
    constraint.track_axis='TRACK_X'

def smooth(o):
    for fc in sr.util.fcurves_of(o):
        for key in fc.keyframe_points:
            key.interpolation="BEZIER"
            key.handle_left_type=key.handle_right_type="AUTO_CLAMPED"
        fc.update()

def assemble():
    root=sr.asset.load("x04_gripper","Docking gripper",loc=world_wrist(0))
    groups={o["joint"]:o for o in root.children_recursive if "joint" in o}
    g=groups
    wrist=target("anchor:wrist",g["drawbar"],(0,0,0))
    upper=target("anchor:upper",g["rocker"],g["guide"].location)
    eye=target("anchor:eye",g["drawbar"],g["rod"].location)
    heel=target("anchor:heel",g["heel"],g["chord"].location)
    sock=Vector(((711-W[0])*PITCH,0,(W[1]-342)*PITCH))
    # Anchor on the visible near guide roller, at its front-face centre.
    d=23*PITCH
    sock=Vector((sock.x+(711-640)*d*PITCH/DEPTH,d,sock.z+(282-342)*d*PITCH/DEPTH))
    target("anchor:socket",g["socket"],sock)
    far=target("Cylinder trunnion axis",g["rocker"],g["barrel"].location)
    aim(g["rod"],far)
    aim(g["barrel"],eye)
    aim(g["chord"],eye)
    # The fork shoe bottoms on the fixed crosspin. Its short guided stroke takes
    # up the measured carriage overshoot and keeps the fork captive in the socket.
    shoe=g["fork"]
    shoe.location.z=-.010
    bearing=shoe.constraints.new("LIMIT_LOCATION")
    bearing.name="Crosspin bearing stop"
    bearing.owner_space='WORLD'
    bearing.use_min_z=True
    bearing.min_z=world_wrist(0).z-.005
    bpy.context.view_layer.update()
    a=(g["pickup"].matrix_world.translation-heel.matrix_world.translation).length
    b=(g["pickup"].matrix_world.translation-eye.matrix_world.translation).length
    # Cosine rule locates the pickup even at subframes. The short return yoke
    # swivels about the eye, and the strap remains a rigid fixed-length link.
    drv=g["tie"].driver_add("rotation_euler",1).driver
    var=drv.variables.new()
    var.name="span"; var.type='LOC_DIFF'
    var.targets[0].id=heel
    var.targets[1].id=eye
    offset=math.atan2(-g["pickup"].location.z,g["pickup"].location.x)
    drv.expression=f"acos(max(-1,min(1,(span*span+{a*a-b*b:.10f})/({2*a:.10f}*span))))-({offset:.10f})"
    aim(g["yoke"],g["pickup"])
    for f,pose in MECH["poses"].items():
        for node,pin in (("rocker","upper"),("drawbar","eye"),("heel","heel")):
            delta=pose["angles_deg"][pin]-MECH["poses"]["330"]["angles_deg"][pin]
            g[node].rotation_euler[1]=math.radians(delta)
            g[node].keyframe_insert("rotation_euler",index=1,frame=int(f))
    for name in ("rocker","drawbar","heel"):
        smooth(g[name])
    flex=next(o for o in root.children_recursive if o.type=='CURVE' and o.data.shape_keys)
    raised=flex.data.shape_keys.key_blocks["Raised head"]
    for f,y in MECH["carriage_timing"].items():
        g["travel"].location=world_wrist(y-W[1])-root.location
        g["travel"].keyframe_insert("location",frame=int(f))
    smooth(g["travel"])
    driver=raised.driver_add("value").driver
    v=driver.variables.new()
    v.name="lift"; v.type='TRANSFORMS'
    v.targets[0].id=g["travel"]; v.targets[0].transform_type='LOC_Z'; v.targets[0].transform_space='LOCAL_SPACE'
    driver.expression=f"min(1,max(0,lift/{(world_wrist(-170)-root.location).z:.8f}))"
    # The key first drops over the pin, then advances axially once the carriage settles.
    for f,px in [(294,17),(315,17),(318,17),(323,12),(330,0),(335,3),(340,11),(341,11)]:
        g["shuttle"].location.x=px*PITCH
        g["shuttle"].keyframe_insert("location",index=0,frame=f)
    smooth(g["shuttle"])
    axis=Vector((1,0,.13)).normalized()
    for i in range(4):
        leaf=g["lock"+str(i)]
        rest=leaf.location.copy()
        for f,opening,roll in [(294,1,-18),(311,1,-18),(319,.88,-17),(324,.48,-13),
                               (330,0,-7),(334,0,7),(339,0,51),(341,0,53)]:
            leaf.location=rest-axis*(i*17.8*opening*PITCH)
            leaf.rotation_euler[0]=math.radians(roll)
            leaf.keyframe_insert("location",frame=f)
            leaf.keyframe_insert("rotation_euler",index=0,frame=f)
        smooth(leaf)
    root["heel_to_pickup_m"]=a
    root["eye_to_pickup_m"]=b
    return root

