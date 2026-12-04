"""Compact exploded display on frame 1 for the eight-view library turntable."""
import math

import bpy
from mathutils import Matrix, Quaternion, Vector


def compose():
    scene = bpy.context.scene
    assemblies = [o for o in scene.objects if o.type=="MESH" and not o.parent]
    scene.frame_set(2804)
    before_shot = {o:(o.matrix_basis.copy(),o.hide_render) for o in assemblies}
    scene.frame_set(1)
    cable_index = 0
    slab_index = 0
    clamps = 0
    for ob in assemblies:
        name = ob.name
        original = ob.matrix_basis.copy()
        if abs(original.to_3x3().determinant()) < 1e-12:
            continue
        scale = original.to_scale()
        q = original.to_quaternion()
        if name.startswith(("Service rail","Tension cable","Foreground wrapped")):
            if ob.hide_render: continue
            angle=cable_index*2.39996
            radius=12.0+(cable_index%4)*2.8
            pos=(radius*math.cos(angle),radius*math.sin(angle),0)
            q=Quaternion((1,0,0),math.pi/2)
            scale=(max(.065,scale.x*.65),38,max(.065,scale.z*.65))
            cable_index+=1
        elif name.startswith(("Outer segmented","Inner transfer","Opening bearing","Stack of coupling")):
            q=Quaternion()
            if name.startswith("Outer"): pos,scale=(0,0,-25),(.044,)*3
            elif name.startswith("Inner"): pos,scale=(0,0,-15),(.034,)*3
            elif name.startswith("Opening"): pos,scale=(0,0,-34),(.039,)*3
            else: pos,scale=(0,0,1),(.026,)*3
        elif name.startswith("Cable guide"):
            turn=clamps*math.pi/2+.45
            pos=(16*math.cos(turn),16*math.sin(turn),-18+clamps*8)
            q=Quaternion((0,0,1),turn)
            scale=(.042,)*3
            clamps+=1
        else:
            # Sort the late bank into sleeve, column and roof levels. The
            # elements retain their modeled relief and reference orientation.
            z=27 if any(k in name.lower() for k in ("deck","fascia","bay","monitor")) else 15
            if name.startswith("Spine return"): z=2
            pos=Vector((((slab_index%4)-1.5)*6.4,8+(slab_index%3)*2.2,z+(slab_index%2)*4))
            bbox=[Vector(c) for c in ob.bound_box]
            middle=sum(bbox,Vector())/8
            extent=max((p-middle).length for p in bbox)
            magnitude=min(1.,13/max(.1,extent))
            scale=(magnitude,)*3
            pos-=q @ (middle*magnitude)
            slab_index+=1
        desired=Matrix.LocRotScale(Vector(pos),q,Vector(scale))
        # Key the local pose directly. Composing a scaled parent inverse with
        # a new rotation would introduce shear into the long cable sections.
        rotation = "rotation_quaternion" if ob.rotation_mode=="QUATERNION" else "rotation_euler"
        for frame,mat,hidden in [(2804,*before_shot[ob]),(1,desired,False)]:
            ob.matrix_basis=mat
            ob.hide_render=hidden
            for prop in ("location",rotation,"scale","hide_render"):
                ob.keyframe_insert(prop,frame=frame)
