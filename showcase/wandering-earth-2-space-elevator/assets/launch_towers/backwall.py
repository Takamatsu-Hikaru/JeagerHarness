"""Receding launch apron and pipe heads visible through the deck jaws."""
import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica"); import sr
from math import radians
from mathutils import Euler, Vector
from pathlib import Path
import json
import random

FRAME = 732
DEPTH = 133
# Visually read top lip in the gap between the jaws, before the fast tilt clears it.
CREST = [(478,339),(533,314),(571,316),(594,307),(623,312),(648,315),
         (675,315),(699,311),(717,315),(751,311),(795,306),(834,307)]

def add_backwall():
    shot=Path(__file__).resolve().parents[2]/"shots/x06_liftoff"
    k=next(k for k in json.loads((shot/"sfm/dense_0.json").read_text()) if k["f"]==FRAME)
    rot=Euler([radians(i) for i in k["rot"]]).to_matrix()
    eye=Vector(k["loc"])
    def at(x,y,d=DEPTH):
        fl=k["lens"]*1280/36
        return eye+rot@Vector(((x-640)*d/fl,(282-y)*d/fl,-d))
    face=sr.mat.paint("LT.backwall concrete",(.13,.12,.099),wear=.51)
    trim=sr.mat.paint("LT.backwall ledges",(.19,.17,.14),wear=.48)
    dark=sr.mat.hull_grey("LT.rear roof vessels",.14)
    objs=[]
    rng=random.Random(20)
    for i,(p,q) in enumerate(zip(CREST,CREST[1:])):
        a,b=at(*p),at(*q)
        bottom=min(a.z,b.z)-31
        top=(a.z+b.z)/2
        loc=((a.x+b.x)/2,(a.y+b.y)/2+1.8,(top+bottom)/2)
        objs.append(sr.geo.box("Rear apron section", (b.x-a.x+.08,3.6,top-bottom),loc,mat=face))
        objs.append(sr.geo.tube("Rear parapet ledge",a,b,.14,verts=6,mat=trim))
        for j in range(3):
            v=a.lerp(b,(j+.5)/3)
            objs.append(sr.geo.box("Recessed apron shutter",(.35,.10,4.6),(v.x,v.y-.13,v.z-3.8),mat=dark))
    for x,y,h in [(528,312,11),(558,315,13),(584,309,17),(606,309,32),(619,310,24),
                  (649,314,15),(656,313,10),(687,313,6),(787,311,18),(804,307,14)]:
        a=at(x,y)
        b=at(x+rng.uniform(-2,2),y-h)
        radius=rng.uniform(.16,.41)
        objs.append(sr.geo.tube("Rear vent riser",a,b,radius,verts=8,mat=dark))
        objs.append(sr.geo.cyl("Riser hood",radius*1.46,.30,b,rot=(0,0,0),verts=8,mat=trim))
    return [sr.geo.join(objs,"Rear apron, shutters and vent stacks")]

