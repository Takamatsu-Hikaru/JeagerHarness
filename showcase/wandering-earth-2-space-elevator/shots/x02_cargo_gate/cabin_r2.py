"""Metric relief on the +Y cabin face, laid out on the frame-94 reference."""
import math
import random

import bpy
import sr
from mathutils import Vector


def build(cam):
    view, projection = sr.proj._cam_at(cam, 94)
    origin = view.inverted().translation
    rng = random.Random(94)
    # Each depth is an actual stepped face or fitting, in metres in car coordinates.
    base_y = 16.20
    materials = [
        sr.mat.paint("window-band service silver", (.24,.261,.226), rough=.48,wear=.62),
        sr.mat.paint("hatch edge anodized", (.19,.211,.180),rough=.47,wear=.58),
        sr.mat.paint("window rubber", (.021,.028,.027),rough=.7,wear=.35),
        sr.mat.paint("window mineral glass", (.011,.022,.026),rough=.19,wear=.15),
        sr.mat.paint("cabin skin mid", (.255,.284,.256),rough=.49,wear=.75),
        sr.mat.paint("hatch label ink", (.062,.071,.062),rough=.7,wear=.45),
        sr.mat.paint("cabin door shadow paint", (.093,.115,.108),rough=.53,wear=.60),
        sr.mat.paint("access door parchment", (.33,.36,.268),rough=.58,wear=.58),
        sr.mat.paint("base window lip", (.025,.033,.032),rough=.64,wear=.69),
        sr.mat.paint("corner fastener", (.48,.49,.405),rough=.37,wear=.56),
    ]
    def world(x,y,depth):
        through=sr.proj._unproject_with(view,projection,(x,y),30)
        return origin+(through-origin)*((depth-origin.y)/(through.y-origin.y))
    verts,faces,indices=[],[],[]
    def poly(points,depth,mat):
        k=len(verts)
        verts.extend(world(x,y,depth) for x,y in points)
        faces.append(tuple(range(k+len(points)-1,k-1,-1)))
        indices.append(mat)
    def rect(x,y,w,h,depth,mat):
        poly([(x,y),(x+w,y),(x+w,y+h),(x,y+h)],depth,mat)
    def contour(rectangle,radius):
        x,y,w,h=rectangle
        result=[]
        for a,b,alpha in [(x+w-radius,y+radius,-90),(x+w-radius,y+h-radius,0),
                            (x+radius,y+h-radius,90),(x+radius,y+radius,180)]:
            for j in range(7):
                t=math.radians(alpha+j*15)
                result.append((a+radius*math.cos(t),b+radius*math.sin(t)))
        return result
    def relief(bounds,radii,levels,ids):
        x,y,w,h=bounds
        paths=[]
        for (inset,depth),radius in zip(levels,radii):
            paths.append([world(a,b,depth) for a,b in contour(
                (x+inset,y+inset,w-2*inset,h-2*inset),radius)])
        n=len(paths[0])
        for a,b,mat in zip(paths,paths[1:],ids):
            k=len(verts)
            verts.extend(a+b)
            for j in range(n):
                z=(j+1)%n
                faces.append((k+j,k+z,k+n+z,k+n+j))
                indices.append(mat)
        k=len(verts)
        verts.extend(paths[-1])
        faces.append(tuple(range(k+n-1,k-1,-1)))
        indices.append(ids[-1])
    def microtext(text,height,px,py,depth,mat):
        sr.geo.label(text,height,loc=world(px,py,depth),rot=(90,0,180),
                     font=r"C:\Windows\Fonts\bahnschrift.ttf",mat=materials[mat],extrude=.0007)

    # Flush covers across the two mirrored window groups plus shorter end covers.
    for a,b,kind in [(170,317,4),(379,439,0),(440,504,0),(505,592,0),
                      (668,753,0),(754,817,0),(818,880,0),(949,1094,4)]:
        rect(a,149,b-a,80,base_y,kind)
        for y in (151,154,216,221,226):
            rect(a+2,y,b-a-4,.48,base_y+.016,1)
        for x in [a+3,b-4]:
            for y in [153,165,202,224]:
                rect(x,y,1.2,1.8,base_y+.04,5)
        for i in range(105):
            xx,yy=rng.uniform(a+4,b-5),rng.uniform(155,224)
            rect(xx,yy,rng.uniform(.25,3.8),rng.uniform(.19,.65),base_y+.025,1)
    # Each cover has its own small safety legends and stamped corner brackets.
    for x in [415,457,498,539,719,762,803,844,230,1035]:
        end=x in (230,1035)
        w,h=(45,31) if end else (23,30)
        relief((x-w/2,190-h/2,w,h),[6,5,4,3.8],
               [(0,16.25),(1.25,16.31),(2.15,16.29),(3.0,16.24)],[9,1,2,3])
        rect(x-w*.43,207,w*.69,.65,16.242,5)
        if not end:
            rect(x-w*.44,209,w*.35,.45,16.242,5)
    for a,b in [(397,554),(704,858)]:
        for x in [a,b-7]:
            for y in [164,215]:
                rect(x,y,7,1.15,16.247,5)
                rect(x if x==a else x+5.9,y if y==164 else y-4,1.1,5,16.247,5)
    for x in [351,913,630]:
        middle=x==630
        width=66 if middle else 60
        top=155
        height=78 if middle else 86
        relief((x-width/2,top,width,height),[6,5,4.2,3,2.6],
               [(0,16.21),(1.3,16.29),(2.5,16.36),(4,16.36),(5,16.30)],
               [2,9 if middle else 1,1,2,7 if middle else 6])
        py=178 if middle else 182.5
        relief((x-10,py-10,20,20),[9.8,9.3,8.9],
               [(0,16.305),(.6,16.35),(1,16.32)],[1,9,3])
        microtext("SYSTEM ACCESS" if middle else "PRESSURE PORT",.087,x,py+19,16.345,5)
        microtext("AUTHORIZED PERSONNEL ONLY",.049,x,py+23,16.345,5)
        for dx in (-36,32):
            if not middle:
                for y in [162,199]:
                    rect(x+dx,y,4.7,7.1,16.32,2)
    # Raised lower skirt, and recessed seams at both ends of the central group.
    poly([(380,229),(882,229),(875,260),(386,260)],16.18,8)
    for y in (232,235,251):
        rect(386,y,489,.52,16.19,1)
    mesh=bpy.data.meshes.new("cabin window service panels")
    mesh.from_pydata(verts,[],faces)
    mesh.update()
    obj=bpy.data.objects.new("Cabin face, pressure glazing and access panels",mesh)
    bpy.context.scene.collection.objects.link(obj)
    for m in materials: mesh.materials.append(m)
    mesh.polygons.foreach_set("material_index",indices)
