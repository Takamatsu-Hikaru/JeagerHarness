"""Fit a constant-size four-pod carriage and a smooth world trajectory to the film.
Run with the project venv. Rows contain the forward port pair and aft displacement
in reference pixels. Depth comes from the fixed pair baseline in the station scale.
"""
import json
import sys
from pathlib import Path
import numpy as np
from scipy.interpolate import CubicSpline
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

D = Path(__file__).resolve().parent
SPAN = 3.8   # scaffold units between port-pair centres; the second opening is 9.7 across
FP = 52.331654070113345 * 1280 / 36
# Left and right upper pair, then the vector to the lower pair. 2090 uses
# the last visible right lower port as well as the preceding complete silhouette.
TRACES = np.asarray([
 (2004,1450,493,1650,487,4,118),(2012,1159,466,1380,461,9,112),
 (2015,1074,462,1278,458,12,109),(2020,967,447,1178,449,9,108),
 (2025,890,458,1084,453,11,107),(2030,820,448,1010,445,13,107),
 (2035,757,443,940,440,12,109),(2040,701,429,876,426,9,113),
 (2045,649,408,810,398,3,114),(2050,603,380,746,355,15,112),
 (2055,562,344,704,329,13,102),(2060,522,294,649,277,17,91),
 (2065,495,257,612,235,14,83),(2070,467,209,576,185,13,76),
 (2075,445,158,541,134,17,70),(2080,419,100,510,76,18,64),
 (2085,405,54,491,26,16,60),(2090,399,-9,474,-39,14,56),
 (2095,387,-76,455,-108,16,49)])
# A physically smooth route across the camera's irregular translations and rolls.
KNOTS = np.array([2004,2014,2025,2035,2042,2049,2056,2063,2072,2081,2090,2095])
CAMERA_FILE = Path(sys.argv[1]) if len(sys.argv)>1 else D/'camera_fix.json'
CAM = {k['f']:k for k in json.loads(CAMERA_FILE.read_text())['camera']}
FRAMES = TRACES[:,0].astype(int)
def cameras(frames):
    return (np.array([CAM[f]['loc'] for f in frames]),
            Rotation.from_euler('xyz',[CAM[f]['rot'] for f in frames],degrees=True).as_matrix())

def orientation(frames):
    # The recalibrated camera aligns the global +Z with the line-fan VP.
    # A small twist in the guide cross-section accounts for port-pair roll.
    yaw = np.deg2rad(np.interp(frames,[2015,2042,2070,2095],[-5,-5,-11,-12]))
    return Rotation.from_euler('z',yaw[:,None]).as_matrix()

def project(centres, rot, frames, aspect):
    # Each corresponding pair of bells is a ray observation of one rigid baseline.
    corners = SPAN*np.array([[-.5,-aspect/2,0],[.5,-aspect/2,0],[-.5,aspect/2,0],[.5,aspect/2,0]])
    c,r = cameras(frames)
    points = centres[:,None,:] + corners @ rot.transpose(0,2,1)
    v = (points-c[:,None,:]) @ r
    return np.stack((640-FP*v[:,:,0]/v[:,:,2],282+FP*v[:,:,1]/v[:,:,2]),axis=-1)

upper = TRACES[:,1:5].reshape(-1,2,2)
obs = np.concatenate((upper,upper+TRACES[:,None,5:7]),axis=1)
centres = obs.mean(axis=1)
C,R = cameras(FRAMES)
measured_width = np.linalg.norm(upper[:,1]-upper[:,0],axis=-1)
rays = np.einsum('nij,nj->ni',R,np.c_[(centres[:,0]-640)/FP,(282-centres[:,1])/FP,-np.ones(len(centres))])
xyz = C+rays*(FP*SPAN/measured_width)[:,None]
seed = CubicSpline(FRAMES,xyz)(KNOTS)
# Upper/lower separation of the source projection increases through the approach.
# Use centres and X span for the route solve; the car has one fixed aspect.
def resid(p):
    centreline = CubicSpline(KNOTS,p.reshape(-1,3),bc_type='natural')
    pos = centreline(FRAMES)
    img = project(pos,orientation(FRAMES),FRAMES,.705)
    mid = img.mean(axis=1)-centres
    width = np.linalg.norm(img[:,1]-img[:,0],axis=1)-measured_width
    # Penalize lateral curvature between stations. Near-vertical travel is
    # preferred unless the four-port baselines require lateral displacement.
    samples=np.arange(2005,2095,2)
    accel=centreline(samples,2)
    return np.r_[mid.ravel(),width*.90,75*accel[:,:2].ravel(),12*accel[:,2]]

fit=least_squares(resid,seed.ravel(),loss='soft_l1',f_scale=7)
curve=CubicSpline(KNOTS,fit.x.reshape(-1,3),bc_type='natural')
frames=np.arange(1980,2130)
clipped=np.clip(frames,KNOTS[0],KNOTS[-1])
pos=curve(clipped)+curve(clipped,1)*(frames-clipped)[:,None]
rots=orientation(frames)
# Car origin is at the centre of the body; fitted landmarks lie on the common bell plane.
scales = SPAN / np.array([73.9,22.8/.705,73.9])
origins=pos+rots[:,:,2]*(5.70*scales[2])
quats=Rotation.from_matrix(rots).as_quat()[:,[3,0,1,2]]
doc={'scale':scales.tolist(),'keys':np.round(np.c_[frames,origins,quats],7).tolist()}
(D/'car_route.json').write_text(json.dumps(doc,separators=(',',':')))
for f in [2045,2060,2075,2090]:
 i=list(FRAMES).index(f);p=project(curve([f]),orientation([f]),[f],.705)[0]
 print(f,'centre',np.round(p.mean(axis=0),1),'centre err',round(np.linalg.norm(p.mean(axis=0)-centres[i]),1),'port err',np.round(np.linalg.norm(p-obs[i],axis=1),1))
