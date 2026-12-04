"""Fixed-camera, depth-preserving boundary pulls with a protected central face.

Equivalent to tracing a reference in the viewport and using proportional
editing. Camera and annotation are frozen; these edits are checked in 3D too.
"""
from pathlib import Path
import json,math
import numpy as np

BASE=Path(__file__).parent
SPEC=json.loads((BASE/'face_patch_reference.json').read_text())
P=np.array(json.loads((BASE/'head_reference_projection.json').read_text())['projection_head_local_to_photo11'])
def project(p):
    q=P@np.array([*p,1.]);return q[:2]/q[2]
def at_depth(pixel,y):
    A=np.array([P[0]-pixel[0]*P[2],P[1]-pixel[1]*P[2]])
    x,z=np.linalg.solve(A[:,[0,2]],-A[:,1]*y-A[:,3]);return np.array([x,y,z])
def ease(t):
    t=max(0.,min(1.,t));return t*t*(3-2*t)
def x_at_y(curve,y):
    a=sorted(curve,key=lambda p:p[1]);return float(np.interp(y,[p[1] for p in a],[p[0] for p in a]))

def pull_face_boundary(face):
    n=193;rows=321;inner=SPEC['polylines']['silver_blue_inner_boundary']
    max_move=0.;changed=0;before=[v.co.copy() for v in face.data.vertices[:n*rows]]
    for j in range(rows):
        z=1.7+14.3*j/(rows-1);offsets=[]
        for i,curve in [(0,inner[:5]),(n-1,inner[8:])]:
            p=np.array(before[j*n+i]);q=project(p)
            desired=[x_at_y(curve,q[1]),q[1]]
            offsets.append((at_depth(desired,p[1])-p)*ease((q[1]-798)/24))
        for i in range(n):
            u=-1+2*i/(n-1);p=np.array(before[j*n+i])
            # Exact protection around nose and complete lip relief.
            protect=1-ease((abs(p[0])-3.8)/1.3) if 5.0<z<10.5 else 0.
            d=(offsets[0] if u<0 else offsets[1])*abs(u)**3*(1-protect)
            face.data.vertices[j*n+i].co=p+d
    # Pull the lower edge onto its own traced inner curve, fading to z=5.2.
    bottom=inner[4:9];x0=bottom[0][0];x1=bottom[-1][0];delta=[]
    for i in range(n):
        p=np.array(face.data.vertices[i].co);x=x0+(x1-x0)*i/(n-1)
        y=np.interp(x,[q[0] for q in bottom],[q[1] for q in bottom])
        delta.append(at_depth([x,y],p[1])-p)
    for j in range(rows):
        z=1.7+14.3*j/(rows-1);weight=1-ease((z-1.7)/3.5)
        for i in range(n):
            v=face.data.vertices[j*n+i];v.co=np.array(v.co)+delta[i]*weight
            dist=(v.co-before[j*n+i]).length;max_move=max(max_move,dist);changed+=dist>1e-7
    face['reference_boundary_pull']='photo11 manual silver-blue trace; x/z only; nose/lip and y depth protected'
    face['boundary_pull_max_mm']=max_move;face['boundary_pull_vertices']=changed

def pull_blue_outer(inner,outer,top_row,n):
    curve=SPEC['regions']['blue_chin']['polygon'][:15]
    bottom=SPEC['polylines']['blue_outer_bottom'][1:6]
    result=[]
    for k,(p,b) in enumerate(zip(inner,outer)):
        b=np.array(b);q=project(b)
        if top_row<=k<top_row+n:
            t=(k-top_row)/(n-1);x=bottom[0][0]+t*(bottom[-1][0]-bottom[0][0])
            y=np.interp(x,[v[0] for v in bottom],[v[1] for v in bottom]);target=[x,y]
            weight=1.
        else:
            side=curve[:7] if k<top_row else curve[8:]
            target=[x_at_y(side,q[1]),q[1]];weight=ease((q[1]-818)/24)
        result.append(tuple(b+(at_depth(target,b[1])-b)*weight))
    return result
