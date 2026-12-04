"""Guide carriages and telescoping links in the moving SfM component."""
import json
import math
from pathlib import Path
import bpy
import numpy as np
from mathutils import Euler, Vector
import sr

HERE = Path(__file__).resolve().parent

def _survey(records,keys,name,end):
    # Each end of a rigid link is the least-squares intersection of traced rays.
    directions=[]
    rhs=[]
    for f,row in records.items():
        x,y=row['lines'][name]['pts'][end]
        key=keys[int(f)]
        r=Euler([math.radians(v) for v in key['rot']]).to_matrix()
        fl=1280*key['lens']/36
        ray=np.asarray((r@Vector(((x-640)/fl,(282-y)/fl,-1))).normalized())
        plane=np.eye(3)-np.outer(ray,ray)
        directions.append(plane)
        rhs.append(plane@np.array(key['loc']))
    return Vector(np.linalg.lstsq(np.vstack(directions),np.hstack(rhs),rcond=None)[0])

def add_guides(car):
    motion=car.parent.parent
    records=json.loads((HERE/'guide_lines.json').read_text())['frames']
    keys={k['f']:k for k in json.loads((HERE/'sfm/dense_1.json').read_text())}
    frame=sr.mat.paint("Guide arm bronze grey",(.19,.136,.087),rough=.50,wear=.39)
    rear=sr.mat.paint("Guide slider iron",(.12,.13,.118),rough=.53)
    piston=sr.mat.paint("Guide piston amber steel",(.34,.26,.18),rough=.37)
    def tube(name,a,b,r,mat):
        obj=sr.geo.tube(name,a,b,r,verts=14,mat=mat)
        obj.parent=motion
        return obj
    for name in records["660"]["lines"]:
        p,q=[_survey(records,keys,name,i) for i in (0,1)]
        starboard="starboard" in name
        if starboard:
            p,q=q,p
        radius=.46 if "ram" in name else .27 if "tracking" in name else .26
        # p is the rail shoe, q is the clevis on the pod.
        tube(name+" shaft",p,q,radius*.67,piston)
        tube(name+" barrel",p.lerp(q,.13),p.lerp(q,.81),radius,frame)
        tube(name+" gland",p.lerp(q,.74),p.lerp(q,.81),radius*1.25,rear)
        for pt in (p,q):
            dy=Vector((0,.42,0))
            tube(name+" crosspin",pt-dy,pt+dy,radius*1.25,frame)
        shoe=sr.geo.box(name+" rail shoe",(radius*1.7,.84,2.2),p,bevel=.1,mat=rear)
        shoe.parent=motion
    # Taut guide ropes pass through cylindrical sleeves. Keep the
    # world vertical as the moving component rotates relative to the tower.
    base=sr.mat.paint("Guide cable oxide",(.20,.216,.193),rough=.35)
    pale=sr.mat.paint("Sunlit guide strands",(.57,.53,.38),rough=.29)
    for i,target in enumerate(o for o in car.children_recursive if o.name.startswith('guide_')):
        bpy.context.view_layer.update()
        obj=sr.geo.tube("Continuous guide "+target.name,(0,0,-156),(0,0,239),.075 if i%2 else .095,10,base if i%2 else pale)
        follow=bpy.data.objects.new("Sleeve-centred cable bearing",None)
        bpy.context.scene.collection.objects.link(follow)
        constraint=follow.constraints.new('COPY_LOCATION')
        constraint.target=target
        obj.parent=follow

