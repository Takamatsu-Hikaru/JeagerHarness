"""Car D shoulder carrier, shell clearances, and outer knee knuckles."""
from collections import defaultdict
from math import cos, radians, sin
from functools import lru_cache

import numpy as np
from pathlib import Path
import json

from cad.util import box, cyl_y, prism_xy, prism_xz
from cad_bg.body import pack
from cad_bg.params import JOINTS, INTERFACES, SIDE_SCALE, applied
from cad_bg.util import cyl_x_true, cyl_z_true


@lru_cache(None)
def shell_clearance():
    """Sweep the new shoulder profile around the fixed car D axle."""
    path=Path(__file__).resolve().parents[1]/'notes/blue_green/lines/shoulder_v3.json'
    data=json.loads(path.read_text(encoding='utf-8'))
    roof=data['ridge']
    tip=roof[-1][0]
    underside=[(s['x'],s['underside_z']) for s in reversed(data['stations'])]
    outline=np.array([*roof,*underside,roof[0]])
    pivot=np.array(CAP['pivot'])
    heights=np.arange(-9,95,.25)
    reach=np.full(len(heights),np.inf)
    for degrees in np.arange(0,90.01,1.5):
        t=radians(degrees)
        curve=(outline-pivot)@np.array([[cos(t),sin(t)],[-sin(t),cos(t)]])+pivot
        for p,q in zip(curve,curve[1:]):
            if abs(p[1]-q[1])<1e-7:
                continue
            zz=np.clip(heights,min(p[1],q[1]),max(p[1],q[1]))
            keep=abs(zz-heights)<.28
            xx=p[0]+(zz-p[1])*(q[0]-p[0])/(q[1]-p[1])
            reach[keep]=np.minimum(reach[keep],xx[keep]-.25)
    edge=list(zip(reach[np.isfinite(reach)],heights[np.isfinite(reach)]))
    return prism_xz([(tip+5,edge[0][1]),*edge,(tip+5,edge[-1][1])],-23,23)


def sector(x,y,r0,r1,a,b):
    count=max(2,int(abs(b-a)/2)+1)
    def point(r,t):return (x+r*cos(radians(t))/SIDE_SCALE,y+r*sin(radians(t)))
    angles=[a+(b-a)*i/count for i in range(count+1)]
    return [point(r1,t) for t in angles]+[point(r0,t) for t in reversed(angles)]


# ---------------------------------------------------------------- shoulder cap (S end)
# Read off bg_722 (leg mode: the folded nose stands OVER car D's roof, X 283..306) and the video frames
# combined_top_fold: the cap folds about a transverse axle inside car D, at the cross-head screw seen on the
# grey plate (290.5, 21.1).  The roof tongue is the arm that carries the nose; its rear half sinks into the car
# as the nose rises.  The nose then turns half a turn about its own long axis on a spindle of that arm.
CAP=INTERFACES['cap']
SX,SZ=CAP['pivot']
ROLL_Z=CAP['roll_z']


def cap_cavity():
    """Room inside car D for the arm: a half disc behind the axle, a box ahead of it, open at the end face."""
    r=CAP['swing_radius']
    half=CAP['cavity_half']
    rear=cyl_y(r,-half,half,SX,SZ) & box(SX-r-1,SX+.5,-half,half,7.2,36.2)
    front=box(283,308.2,-half,half,12,36.2)
    cavity = rear.fuse(front)
    # Retain the existing black slot floor beside the tongue. At every fold
    # angle the carrier stays within the tongue's Y extent. The wider pocket
    # is needed below the floor, where the axle enters the fixed bearings.
    from cad_bg.params import features
    slot = next(row for row in features('d') if row['id'] == 'd_top_tongue_slot')
    floor_z = slot['base'] + slot['h']
    floor_skin = .02  # lower face of the existing inset in build_car
    y0, y1 = CAP['tongue'][2:4]
    xmin,xmax = SX-r-1,308.2
    keep = [box(xmin,xmax,low,high,floor_z-floor_skin,36.2)
            for low,high in ((-half,y0),(y1,half))]
    return cavity.cut(*keep)


def cap_fixed():
    """What car D adds for the cap: the axle and the key that stops the nose turning in train pose."""
    a,b,c,d,e,f=CAP['lug']
    return {'d_cap_axle__pin':cyl_y(1.25,-CAP['cavity_half']-1,CAP['cavity_half']+1,SX,SZ),
            'd_cap_key__body':box(a,b,c,d,e,f)}


def shoulder_carrier():
    """s_core: tongue, web and hub on the axle, drop plate, spindle with collar."""
    from cad.util import rbox
    from build123d import Axis
    a,b,c,d,e,f=CAP['tongue']
    tongue=rbox(a,b,c,d,e,f,.9,Axis.X)
    hub=cyl_y(3.3,-3.2,3.2,SX,SZ)
    web=prism_xz([(SX-3,SZ+2.4),(SX+3,SZ+2.4),(300,e+.05),(284,e+.05)],-2.4,2.4)
    p0,p1,py,pz0=CAP['plate']
    plate=box(p0,p1,-py,py,pz0,e+.05)
    s0,s1=CAP['spindle']
    spindle=cyl_x_true(2.4,p1-.05,s1,0,ROLL_Z)
    collar=cyl_x_true(3.4,s1-1.4,s1,0,ROLL_Z)
    arm=tongue.fuse(web,hub,plate,spindle,collar).cut(cyl_y(1.4,-4,4,SX,SZ))

    return {'s_core__body':arm}


def cap_shell_cuts():
    """Bore, collar chamber and key notch machined into the solid nose."""
    s0,s1=CAP['spindle']
    a,b,c,d,e,f=CAP['lug']
    return [cyl_x_true(2.58,s0,s1-1.45,0,ROLL_Z),cyl_x_true(3.62,s1-1.5,s1+.35,0,ROLL_Z),
            box(a-.2,b+.4,c-.2,d+.2,e-3.0,f+.25)]


def knee_trim(car):
    x,y,_=JOINTS['leg_spread']['origin']
    radius=9
    # Leave independent fixed end bearings and a moving centre knuckle.
    tools=[cyl_z_true(radius+.16,1,35,x,y)]
    if car=='b':
        points=[(x,-23),(x-2.6,-23),(x,y),(x+2,y),(x+2,-23)]
        tools.append(prism_xy([(x+(u-x)/SIDE_SCALE,v) for u,v in points],0,52))
    return tools


def knee(moving):
    x,y,_=JOINTS['leg_spread']['origin']
    outer=9
    g=defaultdict(list)
    if moving:
        disk=cyl_z_true(outer,9.3,26.7,x,y)
        tang=box(x-12,x,y-3.1,y+3.1,9.3,26.7)
        key=prism_xy(sector(x,y,5.6,7,75,82),26.65,28.3)
        g['body'].append(disk.fuse(tang,key)-cyl_z_true(1.8,9,27,x,y))
    else:
        for lo,hi in [(3.4,9.15),(26.85,33.8)]:
            lug=cyl_z_true(outer,lo,hi,x,y).fuse(box(x,x+10,y-3.3,y+3.3,lo,hi))
            lug=lug.cut(cyl_z_true(1.69,lo-.1,hi+.1,x,y))
            if lo>20:lug=lug.cut(prism_xy(sector(x,y,5.5,7.1,75,94),26.8,28.5))
            g['body'].append(lug)
        g['pin'].extend([cyl_z_true(1.65,2.25,34.05,x,y),cyl_z_true(2.25,1.65,2.25,x,y),
                         cyl_z_true(2.25,34.05,34.55,x,y)])
        for lo,hi in [(2.2,3.4),(33.8,34.05)]:
            g['body'].append(cyl_z_true(5.25,lo,hi,x,y)-cyl_z_true(1.69,lo-.01,hi+.01,x,y))
        for i,plane in enumerate(('bottom','top')):
            applied('link_'+plane+'_lug','bearing flange',g['body'][-2+i])
            applied('link_'+plane+'_rivet','pin head',g['pin'][-2+i])
    return pack('knee_lower' if moving else 'knee_upper',g)

