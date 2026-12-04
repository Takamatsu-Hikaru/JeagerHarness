"""Measure the Earth limb in the film and fit a world-space sphere to camera rays.

Usage: .venv/Scripts/python shots/l10_ark_reveal/solve_earth.py
Distances are relative to the 2 km Ark model. Scanline windows select exposed arcs
between the foreground station and the title. Independent frames are not fitted.
"""
import json
from pathlib import Path

import cv2
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation


HERE = Path(__file__).resolve().parent
KEYS = json.loads((HERE / 'sfm/keys_0.json').read_text())
K = np.array([k['f'] for k in KEYS])
HUB = np.array((-9.159, 3.539, -1.380))
POS = (np.array([k['loc'] for k in KEYS]) - HUB)*46.4
QUAT = Rotation.from_euler('xyz',[k['rot'] for k in KEYS],degrees=True).as_quat()
FOCAL = KEYS[0]['lens'] * 1280/36
ORIGIN = POS[-1]
FIT = (3110, 3140, 3160, 3200, 3240, 3300)
HOLD = (3120, 3150, 3180, 3220, 3260, 3280)
def camera(f):
    i = max(0, min(len(K)-2, np.searchsorted(K, f)-1))
    w = (f-K[i])/(K[i+1]-K[i])
    qa, qb = QUAT[i:i+2]
    qb = qb if qa@qb > 0 else -qb
    return (1-w)*POS[i]+w*POS[i+1], Rotation.from_quat((1-w)*qa+w*qb)


def sphere_cone(p, f):
    # Direction, radius and inverse distance are well-conditioned even for a
    # planet so far away that the camera path supplies almost no parallax.
    c,_ = camera(f)
    v = np.r_[p[:2],-1.] - (c-ORIGIN)*p[3]/1000
    return v/np.linalg.norm(v), np.arcsin(p[2]/np.linalg.norm(v))


def pixel_rays(px, f):
    _, rot = camera(f)
    dirs = np.c_[(px[:,0]-640)/FOCAL, (282-px[:,1])/FOCAL, -np.ones(len(px))]
    dirs /= np.linalg.norm(dirs,axis=1)[:,None]
    return rot.apply(dirs)


def tangent_error(p, f, xy):
    axis, a = sphere_cone(p, f)
    return FOCAL*(np.arccos(np.clip(pixel_rays(xy,f)@axis,-1,1))-a)


# Each pair is a scanline y and the hand-located edge x in the reference.
# Only search this small window to refine the maximum blue/green limb gradient.
LEFT = {
  3110: [(525,239),(540,232),(550,227)],
  3120: [(400,279),(405,276),(534,212),(544,209)],
  3140: [(300,269),(320,258),(340,246),(360,236),(380,228)],
  3150: [(245,285),(263,272),(280,262),(300,251),(385,216),(401,211)],
  3160: [(170,324),(190,306),(209,287),(235,269),(304,232),(333,220),(352,213)],
  3180: [(131,305),(172,272),(226,238),(249,225),(270,219),(295,210)],
  3200: [(171,260),(190,250),(213,239),(240,227)],
}
RIGHT = {
  3200: [(260,978),(283,986),(307,993)],
  3220: [(120,945),(145,960),(169,973),(194,982),(219,990),(246,999),(270,1004),
         (294,1006),(319,1008),(351,1009),(385,1007),(411,1003),(480,981)],
  3240: [(90,947),(115,966),(140,980),(165,991),(190,999),(215,1007),(240,1013),
         (265,1017),(290,1020),(315,1021),(340,1021),(365,1018),(390,1015),(415,1008)],
  3260: [(100,977),(125,992),(150,1004),(175,1016),(200,1023),(225,1029),
         (250,1033),(275,1035),(300,1037),(325,1035),(350,1033),(375,1028),
         (400,1022),(425,1013),(450,1001),(480,987)],
  3280: [(115,1007),(140,1017),(165,1026),(190,1033),(215,1038),(240,1042),
         (265,1044),(290,1044),(315,1043),(340,1040),(365,1037),(390,1031),(415,1023)],
  3300: [(156,1024),(181,1033),(206,1039),(231,1043),(256,1045),(281,1045),
         (306,1045),(331,1042),(356,1039),(381,1034),(406,1026),(431,1017)],
}


def measure(frame):
    im = cv2.imread(str(HERE/'ref'/f'{frame}.jpg'))
    blue = cv2.GaussianBlur(im[:,:,:2].mean(2).astype('f'),(0,0),1.4)
    result = []
    for table, sign in ((LEFT,1),(RIGHT,-1)):
        for y, approx in table.get(frame, ()):
            x = np.arange(approx-15, approx+16)
            row = blue[y-1:y+2].mean(0)
            gradient = sign*(row[x+2]-row[x-2])
            best = x[np.argmax(gradient)]
            result.append((best,y))
    return np.array(result)


def run():
    traces = {f:measure(f) for f in sorted(FIT+HOLD)}
    def error(p):
        return np.concatenate([tangent_error(p,f,traces[f]) for f in FIT])
    p0 = np.array((-.002,.003,.217,.000035))
    free = least_squares(error,p0,loss='soft_l1',bounds=([-.1,-.1,.18,-.03],[.1,.1,.24,.06]))
    print('unconstrained inverse range per km',free.x[-1])
    # Distance and physical radius are weakly constrained at this baseline.
    # Keep the positive best-fit range in Ark metres; angular errors are the
    # relevant independent check for this photographed globe.
    p = free.x
    dist = 1000/p[3]
    centre = ORIGIN+np.r_[p[:2],-1.]*dist
    print('fixed centre (m)',centre,'radius (m)',dist*p[2])
    for f,xy in traces.items():
        e = tangent_error(p,f,xy)
        print(f,'fit' if f in FIT else 'held out','samples',len(xy),
              'median | max px',np.round([np.median(np.abs(e)),max(abs(e))],2))
    return centre,traces


if __name__ == '__main__':
    run()
