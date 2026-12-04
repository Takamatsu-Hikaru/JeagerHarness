"""Densify the x03 SfM camera and reconstruct traced shot features in that coordinate system.

Run using .venv/Scripts/python shots/x03_platform/tools/solve_r2.py. The seed image is 0271.
No reference image is a scene texture. Optical flow supplies image measurements at the other poses.
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from scipy.spatial.transform import Rotation
from scipy.optimize import least_squares

SHOT = Path(__file__).resolve().parents[1]
ROOT = SHOT.parents[1]
sys.path.insert(0, str(ROOT))
from tools.sfm_scaffold import _read_points

KEYS = {k["f"]: k for k in json.loads((SHOT / "sfm/keys_0.json").read_text())}
F0, F1, REF = 255, 293, 271
FRAMES = range(F0, F1+1)
TRACED = [255, 261, 267, 271, 277, 285, 293]
FOCAL = KEYS[REF]["lens"] * 1280/36
K = np.array([[FOCAL,0,640],[0,FOCAL,282],[0,0,1.]])
REFLECT = np.diag([1.,-1.,-1.])
IM = {f: cv2.imread(str(SHOT / "ref" / f"{f:04}.jpg"),0) for f in FRAMES}
XYZ = np.asarray(_read_points(SHOT / "sfm/points_0.ply")["xyz"],dtype=np.float64)
LK = dict(winSize=(21,21),maxLevel=3,criteria=(3,40,.015))

# Coordinates of identifiable joints, corners and paint/structure boundaries on the source frame.
PIXELS = {
    "car.pad_fl":(484,391), "car.pad_fr":(669,400), "car.pad_bl":(545,348), "car.pad_br":(705,353),
    "car.sleeve_lf":(382,364),"car.sleeve_lb":(475,324),"car.sleeve_rf":(788,383),
    "car.pod_l":(265,446),"car.pod_r":(887,467),
    "arm_L.mount":(176,159),"arm_L.elbow":(408,292),"arm_L.claw":(412,321),
    "arm_R.mount":(1060,156),"arm_R.elbow":(838,300),"arm_R.claw":(843,335),
    "tower_L.emblem":(66,86),"tower_R.emblem":(1149,75),
    "tower_R.cabinet_left":(1129,143),"tower_R.cabinet_right":(1208,144),
    "harbor.crane":(512,127),"harbor.hook":(531,195),"harbor.dish":(683,90),"harbor.shoulder":(734,143),"H.fall_top":(530,148),
    "L.edge1":(171,27),"L.edge2":(180,124),"L.edge3":(185,320),"L.edge4":(188,410),
    "R.edge1":(1074,25),"R.edge2":(1063,144),"R.edge3":(1049,362),"R.edge4":(1045,436),
    "L.cab1":(18,145),"L.cab2":(93,145),
    "L.brace":(200,317),"R.brace":(1030,347),
    "L.hose0":(186,329),"L.hose1":(219,351),"L.hose2":(250,368),"L.hose3":(281,370),"L.hose4":(318,350),"L.hose5":(367,337),
    "R.hose0":(850,351),"R.hose1":(898,365),"R.hose2":(942,391),"R.hose3":(973,397),"R.hose4":(997,389),"R.hose5":(1044,361),
    "G.lf":(373,30), "G.lb":(467,30),"G.rf":(788,30),
    "L.stay":(243,31),"L.lug":(285,191),"R.stay":(986,26),"R.lug":(943,199)
}
LINES = {
    "car.pad_top":("fold","car.pad_fl car.pad_fr car.pad_br car.pad_bl car.pad_fl"),
    "tower_L.inner":("silhouette","L.edge1 L.edge2 L.edge3 L.edge4"),
    "tower_R.inner":("silhouette","R.edge1 R.edge2 R.edge3 R.edge4"),
    "tower_L.cabinet_base":("step","L.cab1 L.cab2"),
    "tower_R.cabinet_base":("step","tower_R.cabinet_left tower_R.cabinet_right"),
    "arm_L.upper":("fold","arm_L.mount arm_L.elbow arm_L.claw"),
    "arm_R.upper":("fold","arm_R.mount arm_R.elbow arm_R.claw"),
    "arm_L.lower":("silhouette","L.brace arm_L.claw"), "arm_R.lower":("silhouette","R.brace arm_R.claw"),
    "arm_L.hose":("silhouette","L.hose0 L.hose1 L.hose2 L.hose3 L.hose4 L.hose5"),
    "arm_R.hose":("silhouette","R.hose0 R.hose1 R.hose2 R.hose3 R.hose4 R.hose5"),
    "guide.lf":("silhouette","G.lf car.sleeve_lf"),"guide.lb":("silhouette","G.lb car.sleeve_lb"),
    "guide.rf":("silhouette","G.rf car.sleeve_rf"),
    "arm_L.stay":("silhouette","L.stay L.lug"),"arm_R.stay":("silhouette","R.stay R.lug"),
    "harbor.fall":("silhouette","H.fall_top harbor.hook")
}
ANCHORS = [n for n in PIXELS if n.startswith(("car.","arm_","tower_","harbor."))]
# The broad near fairing is a continuous wall with a U-shaped lip around
# the dark roof. The narrow pale bands are sunlit upward-facing ledges.
FAIRING = {
    "left_top":(429,392), "left_inner":(482,391), "notch_l":(488,431), "notch_r":(647,441),
    "right_inner":(681,400), "right_top":(727,403), "right_bottom":(690,476),
    "left_bottom":(439,461), "end_l":(403,435), "end_r":(750,443),
    "outer_l":(522,350), "outer_r":(728,354), "step_r":(716,390),
    "rearvent_r":(739,389), "face_r":(755,406),
}
PIXELS.update({"F."+k:v for k,v in FAIRING.items()})
LINES.update({
    "fairing.front_rim":("fold","F.left_top F.left_inner F.notch_l F.notch_r F.right_inner F.right_top"),
    "fairing.window_sill":("seam","F.end_l F.left_bottom F.right_bottom F.end_r"),
    "fairing.west_cap":("fold","F.left_top F.outer_l car.pad_bl F.left_inner"),
    "fairing.east_cap":("fold","F.right_inner car.pad_br F.outer_r F.step_r F.rearvent_r F.right_top"),
})

def write(name,obj):
    (SHOT/name).write_text(json.dumps(obj,indent=1,allow_nan=False),encoding="utf-8")

def cam(key):
    return REFLECT @ Rotation.from_euler("xyz",key["rot"],degrees=True).as_matrix().T, np.array(key["loc"])

def project(pose, xyz):
    R,C = pose
    q = (xyz-C) @ R.T
    return q[...,:2] / q[...,2:3] * FOCAL + [640,282]

def flow(a,b,points):
    p = np.asarray(points,np.float32).reshape(-1,1,2)
    q,s,_ = cv2.calcOpticalFlowPyrLK(IM[a],IM[b],p,None,**LK)
    rev,s2,_ = cv2.calcOpticalFlowPyrLK(IM[b],IM[a],q,None,**LK)
    valid = (s.ravel()==1)&(s2.ravel()==1)&(np.linalg.norm((rev-p)[:,0],axis=1)<1)
    return q[:,0],valid

def densify():
    poses = {f:cam(k) for f,k in KEYS.items()}
    keys = KEYS.copy()
    rows = []
    for f in sorted(set(FRAMES)-KEYS.keys()):
        a,b = f-1,f+1
        pa,pb = project(poses[a],XYZ),project(poses[b],XYZ)
        valid = (pa[:,0]>20)&(pa[:,0]<1260)&(pa[:,1]>15)&(pa[:,1]<500)&(np.linalg.norm(pa-pb,axis=1)<40)
        pts,pa,pb = XYZ[valid],pa[valid],pb[valid]
        qa,oka = flow(a,f,pa)
        qb,okb = flow(b,f,pb)
        keep = oka & okb & (np.linalg.norm(qa-qb,axis=1)<2.0)
        xyz, uv = pts[keep],(qa[keep]+qb[keep])*.5
        R = poses[a][0]
        C = (poses[a][1]+poses[b][1])*.5
        rv = cv2.Rodrigues(R)[0]
        ok,rv,t,idx = cv2.solvePnPRansac(xyz,uv,K,None,rv,-R@C[:,None],True,iterationsCount=240,reprojectionError=1.2,flags=cv2.SOLVEPNP_ITERATIVE)
        if not ok or len(idx)<80:
            raise ValueError(f"Unreliable PnP pose {f}")
        sel = idx.ravel()
        rv,t = cv2.solvePnPRefineLM(xyz[sel],uv[sel],K,None,rv,t)
        R = cv2.Rodrigues(rv)[0]
        C = -R.T @ t.ravel()
        poses[f] = R,C
        err = np.linalg.norm(project(poses[f],xyz[sel])-uv[sel],axis=1)
        rows.append([f,len(sel),float(np.mean(err)),float(np.quantile(err,.95))])
        keys[f] = dict(f=f,loc=C.tolist(),rot=Rotation.from_matrix(R.T @ REFLECT).as_euler("xyz",degrees=True).tolist(),lens=KEYS[a]["lens"],interp="LINEAR")
    write("cam_dense.json",[keys[f] for f in FRAMES])
    return poses,rows

def trace(poses):
    names = list(PIXELS)
    p0 = np.array(list(PIXELS.values()),np.float32)
    obs = {REF:p0}
    for direction in [-1,1]:
        for f in range(REF+direction, (F0-1 if direction<0 else F1+1), direction):
            prev = f-direction
            pts,status = flow(prev,f,obs[prev])
            direct,ds = flow(REF,f,p0)
            # Direct matches preserve the original feature across exposure changes. Incremental
            # tracks handle the large excursion of the moving arm where direct LK loses the joint.
            use = ds & (np.linalg.norm(pts-direct,axis=1)<5)
            pts[use] = direct[use]
            obs[f] = pts
    # Sparse LK slid along the polished left piston in its first half. The mounting
    # point is the wall-side junction, not the inner end of the bright piston.
    for name, corrections in {
        "arm_L.mount": {255:(-28,-13),261:(-18,-8),267:(-7,-3),271:(0,0)},
        "harbor.crane": {285:(0,0),293:(-10,0)},
        "harbor.shoulder": {255:(15,2),261:(0,0)}
    }.items():
        i=names.index(name)
        fs=list(corrections)
        delta=np.asarray(list(corrections.values()))
        for f in FRAMES:
            if fs[0]<=f<=fs[-1]:
                obs[f][i]+=[np.interp(f,fs,delta[:,j]) for j in range(2)]
    def unproject(f,uv,depth):
        R,C = poses[f]
        return C + R.T @ np.array([*(np.subtract(uv,[640,282])/FOCAL),1.])*depth
    pts3,depths,residuals = {},{},{}
    for i,n in enumerate(names):
        def residual(d):
            xyz = unproject(REF,PIXELS[n],float(d[0]))
            return np.concatenate([project(poses[f],xyz)-obs[f][i] for f in FRAMES])
        result = least_squares(residual,[100.],bounds=(5.,30000.),loss="soft_l1",f_scale=1.5)
        d = float(result.x[0])
        depths[n] = d
        pts3[n] = unproject(REF,PIXELS[n],d).tolist()
        residuals[n] = round(float(np.max(np.linalg.norm(result.fun.reshape(-1,2),axis=1))),2)
    # Image tangencies (smooth untextured cables or fog-obscured hose points) permit drift along
    # their long axis. Use a physical support depth and reproject the tangent from the solved pose.
    def setdepth(n,d):
        depths[n] = d
        pts3[n] = unproject(REF,PIXELS[n],d).tolist()
    for n,support in [("G.lf","car.sleeve_lf"),("G.lb","car.sleeve_lb"),("G.rf","car.sleeve_rf")]:
        # A cable's vertical extent projects farther down a tilted camera's -Z axis near its foot.
        # Keep the cable in the same vertical (depth) plane as its measured guide sleeve.
        R,_ = poses[REF]
        dz = np.asarray(unproject(REF,PIXELS[n],1))-poses[REF][1]
        df = np.asarray(pts3[support])-poses[REF][1]
        hori = dz[:2]
        setdepth(n,np.dot(df[:2],hori)/np.dot(hori,hori))
    groups={"towerL":"tower_L.emblem","towerR":"tower_R.emblem"}
    for n in names:
        if n.startswith(("L.edge","R.edge","L.cab")):
            support = groups["tower"+n[0]]
            # Smooth vertical contour has aperture ambiguity; preserve the reconstructed wall depth.
            if residuals[n]>4 or abs(depths[n]/depths[support]-1)>.35:
                setdepth(n,depths[support])
    # Moving joint depth is ambiguous with movement. The fixed mount gives its near-side depth;
    # retain that vertical working plane and animate the elbow and head from the source tracks.
    moving={}
    for side in ["L","R"]:
        mount = f"arm_{side}.mount"
        # At frame 271 the rail is on the inside face behind the emblem plate.
        setdepth(mount,depths[f"tower_{side}.emblem"]+ (6.0 if side=="L" else 11.0))
        for n in names:
            if n.startswith((f"arm_{side}.",f"{side}.hose",f"{side}.brace",f"{side}.stay",f"{side}.lug")):
                setdepth(n,depths[mount])
                i=names.index(n)
                moving[n]={}
                for f in FRAMES:
                    fixed=np.asarray(pts3[n])
                    dep=(poses[f][0]@(fixed-poses[f][1]))[2]
                    moving[n][str(f)]=np.round(unproject(f,obs[f][i],dep),5).tolist()
    # Boom and tackle move relative to the static dish. Use its well-conditioned range for
    # the crane and preserve the measured image trajectory of the nose and load.
    for n in ["harbor.crane","harbor.hook","H.fall_top"]:
        setdepth(n,1270.)
        i=names.index(n)
        moving[n]={}
        for f in FRAMES:
            dep=(poses[f][0] @ (np.asarray(pts3[n])-poses[f][1]))[2]
            moving[n][str(f)]=np.round(unproject(f,obs[f][i],dep),5).tolist()
    documents = {}
    for f in TRACED:
        points={n:np.round(obs[f][i].astype(float),1).tolist() for i,n in enumerate(names)}
        # Smooth cable interiors have no image feature along the wire; draw the observed centreline
        # at the corresponding height instead of treating arbitrary along-wire flow as a feature.
        for n in ["G.lf","G.lb","G.rf"]:
            points[n] = np.round(project(poses[f],np.array(pts3[n])),1).tolist()
        documents[str(f)]={"anchors":{n:points[n] for n in ANCHORS},
                            "lines":{n:{"kind":k,"pts":[points[s] for s in v.split()]} for n,(k,v) in LINES.items()}}
    parts={"car":"Dark raised roof pad, outer pod shoulders and sleeve bases; front face and top are distinct planes.",
           "tower":"Ribbed wall aperture and protruding cabinet sills.",
           "arm":"Pivoted diagonal hydraulic cylinder, horizontal stabilizer, slack hose, and suspension stay.",
           "guide":"Three individually resolved vertical guides at the four corner assemblies; fourth overlaps in this view.",
           "harbor":"Tower crane with a suspended hook, radar dish and high starboard wall."}
    write("LINES.json",{"shot":"x03_platform","frames":documents,"parts":parts,"ratios":["At 271 the dark roof pad top spans 221/1280 of the frame width."]})
    write("r2_geometry.json",{"frame":REF,"anchors":{n:pts3[n] for n in ANCHORS},"points":pts3,"depths":depths,
          "lines":{n:[pts3[s] for s in v.split()] for n,(_,v) in LINES.items()},"moving":moving,
          "static_trial_max_px":residuals,"pnp":rows})
    for n in ANCHORS:
        print(f"{n:24} depth {depths[n]:8.2f} static trial max {residuals[n]:6.2f}")

if __name__=="__main__":
    cv2.setRNGSeed(41)
    cams,rows=densify()
    print("PnP inliers and mean/p95 image error:",rows)
    trace(cams)
