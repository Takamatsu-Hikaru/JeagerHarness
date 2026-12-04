"""Frame-zero construction plane in solved world coordinates."""
import sys
from pathlib import Path
import json
import math
import bpy
from mathutils import Vector
import sr

HERE=Path(__file__).resolve().parent

class Layout:
    def __init__(self,cam):
        self.cam=cam
        bpy.context.scene.frame_set(0)
        self.origin=cam.matrix_world.translation.copy()
        self.rotation=cam.matrix_world.to_quaternion()
        self.focal=cam.data.lens*1280/36
        self.forward=self.rotation@Vector((0,0,-1))
        self.up=self.rotation@Vector((0,1,0))
        self.right=self.rotation@Vector((1,0,0))
        self.lines=json.loads((HERE/'LINES.json').read_text())['frames']['0']
        self.depths=json.loads((HERE/'depths.json').read_text())
        self.used={}
    def trace(self,key,depth=None):
        d=self.depths[key]['depth'] if depth is None else depth
        pts=self.lines['lines'][key]['pts']
        self.used[key]=d
        return pts,d
    def p(self,x,y,d):
        return self.origin+self.rotation@Vector(((x-640)*d/self.focal,(282-y)*d/self.focal,-d))
    def plate(self,name,uv,d,thick,mat,bevel=0):
        front=[self.p(x,y,d) for x,y in uv]
        # Ensure front winding has a normal towards the lens.
        area=sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(uv,uv[1:]+uv[:1]))
        if area>0: front.reverse()
        n=len(front)
        back=[p+self.forward*thick for p in front]
        faces=[tuple(range(n)),tuple(reversed(range(n,2*n)))]+[(i,i+n,(i+1)%n+n,(i+1)%n) for i in range(n)]
        mid=sum(front,Vector())/n
        m=bpy.data.meshes.new(name); m.from_pydata([p-mid for p in front+back],[],faces); m.update()
        obj=bpy.data.objects.new(name,m); bpy.context.collection.objects.link(obj); obj.location=mid
        m.materials.append(mat)
        if bevel:
            bev=obj.modifiers.new('Worn edges','BEVEL'); bev.width=bevel; bev.segments=2
        return obj
    def rect(self,name,x0,y0,x1,y1,d,mat,t=.045):
        return self.plate(name,[(x0,y0),(x1,y0),(x1,y1),(x0,y1)],d,t,mat)
    def apron(self,name,coords,mat,offset=0):
        depths=[98.96+(510-y)*.011+offset+max(0,min((840-x)/70,1))*1.20 for x,y in coords]
        return sr.proj.quad_at(name,self.cam,0,coords,depths,mat)
    def pipe(self,name,a,b,d,r,mat,d1=None):
        return sr.geo.tube(name,self.p(*a,d),self.p(*b,d if d1 is None else d1),r*d/self.focal,verts=16,mat=mat)
    def strap(self,name,a,b,d,width,mat,thick=.06):
        u=Vector((b[0]-a[0],b[1]-a[1])).normalized()
        n=Vector((-u.y,u.x))*width/2
        a,b=Vector(a),Vector(b)
        return self.plate(name,[a+n,b+n,b-n,a-n],d,thick,mat,.009)
    def facepin(self,name,x,y,d,r,mat):
        return sr.geo.tube(name,self.p(x,y,d+.07),self.p(x,y,d),r*d/self.focal,verts=24,mat=mat)
    def label(self,text,x,y,d,height,mat):
        o=sr.geo.label(text,height*d/self.focal,self.p(x,y,d),mat=mat,extrude=.0006)
        o.rotation_mode='QUATERNION'; o.rotation_quaternion=self.rotation
        return o
    def anchors(self,keys=None):
        for name,(x,y) in self.lines['anchors'].items():
            key=name.rsplit('.',1)[0]
            if key in self.used and (keys is None or key in keys):
                sr.proj.anchor(name,self.p(x,y,self.used[key]))
