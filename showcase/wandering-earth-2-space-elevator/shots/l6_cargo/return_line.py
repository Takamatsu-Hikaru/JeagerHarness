"""Short unreeled service line from the passing crate to the stepped transfer tower."""
import bpy
import math
from mathutils import Vector
import sr
import camlib

def make(rig,cube,tower):
    curve=bpy.data.curves.new("Return line | paid-out span","CURVE")
    curve.dimensions='3D';curve.resolution_u=12
    curve.bevel_depth=.12;curve.bevel_resolution=2
    spline=curve.splines.new('POLY');spline.points.add(19)
    wire=bpy.data.objects.new(curve.name,curve);bpy.context.scene.collection.objects.link(wire)
    wire.parent=rig
    mat=sr.mat.paint("Crate | woven tie",(.26,.30,.30),rough=.38,wear=.4)
    curve.materials.append(mat)
    for f in range(2563,2601):
        bpy.context.scene.frame_set(f)
        a=Vector(cube.location);b=Vector(tower.location)+Vector((0,0,-7))
        uv,z=camlib.project(f,[a,b])
        width=abs(uv[1,0]-uv[0,0])
        for index,p in enumerate(spline.points):
            t=index/(len(spline.points)-1)
            dip=math.sin(math.pi*t)**.8
            xy=uv[0]*(1-t)+uv[1]*t
            xy[1]+=min(88,width*.35)*dip
            depth=1/((1-t)/z[0]+t/z[1])
            p.co=(*camlib.unproject(f,xy,depth),1)
            p.keyframe_insert("co",frame=f)
    for f,hide in [(2475,True),(2563,False),(2601,True)]:
        wire.hide_render=hide;wire.keyframe_insert("hide_render",frame=f)

