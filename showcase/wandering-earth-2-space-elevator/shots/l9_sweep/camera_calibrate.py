"""Register the l9 SfM path to deck landmarks, then match the l10 cut pose."""
from pathlib import Path
import json

import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation as Rot

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
def read(path):
    return json.loads(path.read_text())

RAW = read(HERE/'sfm/keys_0.json')
OBL = read(ROOT/'assets/ark_disc/preview/oblique_camera.json')
REVEAL = read(ROOT/'shots/l10_ark_reveal/sfm/keys_0.json')[0]
REVEAL_POS = (np.array(REVEAL['loc']) - [-9.159,3.539,-1.380])*46.4
REVEAL_ROT = Rot.from_euler('xyz', REVEAL['rot'], degrees=True)
PX_CENTER = np.array([640,282])
FRAMES = np.array([k['f'] for k in RAW])
RAW_ROT = Rot.from_euler('xyz', [k['rot'] for k in RAW], degrees=True)
LOC = np.array([k['loc'] for k in RAW])
# Metres per SfM unit, measured from moving tracks of the three fork feet.
SCALE = 19.8
def base(f):
    i=np.clip(np.searchsorted(FRAMES,f,side='right')-1,0,len(FRAMES)-2)
    t=(f-FRAMES[i])/(FRAMES[i+1]-FRAMES[i])
    return LOC[i]*(1-t)+LOC[i+1]*t, RAW_ROT[i]*Rot.from_rotvec((RAW_ROT[i].inv()*RAW_ROT[i+1]).as_rotvec()*t)
X0,Q0 = base(3040)
AXIS = Rot.from_euler('xyz',OBL['rot'],degrees=True)*Q0.inv()
def pose(f,s):
    loc,q=base(f)
    return np.array(OBL['loc'])+s*AXIS.apply(loc-X0), AXIS*q, RAW[0]['lens']
def proj(c,q,lens,world):
    v=q.inv().apply(np.asarray(world)-c)
    return v[...,:2]/v[...,2,None]*[-1280*lens/36,1280*lens/36]+PX_CENTER
def cut_pose(f):
    p,q,lens=pose(f,SCALE)
    t=np.clip((f-3058)/31,0,1)
    t=t*t*(3-2*t)
    p1,q1,_=pose(3089,SCALE)
    return (p+(REVEAL_POS-p1)*t,
            Rot.from_rotvec((REVEAL_ROT*q1.inv()).as_rotvec()*t)*q,
            lens+(REVEAL['lens']-lens)*t)
def adjusted(f,c):
    p,q,l=cut_pose(min(f,3089))
    return p,q*Rot.from_rotvec(c[:3]),l*np.exp(c[3])
def main():
    traces=read(HERE/'camera_tracks.json')
    points=read(HERE/'camera_anchors.json')
    times=[2993,3001,3011,3021,3031,3040,3050,3060,3069,3077,3083,3089]
    corr=[]
    for f in times:
        def residual(c):
            errs=[proj(*adjusted(f,c),points[n])-track[str(f)] for n,track in traces.items() if str(f) in track and n in points]
            return np.r_[np.ravel(errs),c*np.array([330,330,330,155])]
        corr.append(np.zeros(4) if f==3089 else least_squares(residual,np.zeros(4)).x)
    # The opening whip precedes the first reconstruction key. Register the
    # extrapolated view to the observed bright fascia corner, with a smooth
    # handoff to the well-tracked frames by 2993.
    opening=read(HERE/'LINES.json')['frames']['2985']['anchors']['fascia.inner_corner']
    def opening_error(tilt):
        p,q,l=adjusted(2985,corr[0])
        return proj(p,q*Rot.from_rotvec([*tilt,0]),l,points['fascia.inner_corner'])-opening
    whip=least_squares(opening_error,[0,0]).x
    keys=[]
    for f in range(2984,3091):
        c=[np.interp(f,times,v) for v in np.array(corr).T]
        p,q,lens=adjusted(f,c)
        if f<2993:
            t=np.clip((2993-f)/8,0,1)
            q=q*Rot.from_rotvec([*(whip*t*t*(3-2*t)),0])
        keys.append(dict(f=f,loc=p.tolist(),rot=q.as_euler('xyz',degrees=True).tolist(),lens=lens,interp='LINEAR'))
    # The reveal owns 3090. Reserve one further sweep step for the cut:
    # the film rolls 1.75 degrees between 3089 and 3090. The old registration
    # reached the reveal pose at 3089 and held it for an extra exposure.
    previous, last = keys[-3], keys[-2]
    retreat = np.subtract(previous['loc'],last['loc'])
    back_rot = (Rot.from_euler('xyz',previous['rot'],degrees=True) *
                Rot.from_euler('xyz',last['rot'],degrees=True).inv()).as_rotvec()
    for key in keys:
        if 3081 < key['f'] <= 3089:
            t = (key['f']-3081)/8
            weight = t*t*(3-2*t)
            key['loc'] = (np.asarray(key['loc'])+weight*retreat).tolist()
            orientation = Rot.from_euler('xyz',key['rot'],degrees=True)
            key['rot'] = (Rot.from_rotvec(weight*back_rot)*orientation).as_euler('xyz',degrees=True).tolist()
    (HERE/'camera_keys.json').write_text(json.dumps(keys,indent=1))
if __name__=='__main__':
    main()

