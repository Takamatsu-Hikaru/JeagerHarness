"""Track solved landmarks into the 26 missing frames. Triangulate independent rigid feature traces."""
import json
import sys
from pathlib import Path
import cv2
import numpy as np
from scipy.spatial.transform import Rotation

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from tools.sfm_scaffold import _read_points

KEYS = {k['f']: k for k in json.loads((HERE/'sfm/keys_0.json').read_text())}
FOCAL = KEYS[0]['lens'] * 1280 / 36
K = np.array([[FOCAL, 0, 640], [0, FOCAL, 282], [0, 0, 1]])
FLIP = np.diag([1,-1,-1])
XYZ = _read_points(HERE/'sfm/points_0.ply')['xyz'].astype(float)
IM = [cv2.imread(str(HERE/f'ref/{f:04d}.jpg'),0) for f in range(54)]
FRAMES = (0,10,20,30,38,46,53)

def pose(key):
    return FLIP @ Rotation.from_euler('xyz',key['rot'],degrees=True).as_matrix().T, np.array(key['loc'])

def project(points, key):
    r,c = pose(key)
    v = (points-c) @ r.T
    return v[:,:2] / v[:,2:] * FOCAL + [640,282], v[:,2]

def track(a,b,points):
    p = np.float32(points).reshape(-1,1,2)
    args = dict(winSize=(23,23),maxLevel=3)
    q,s,_ = cv2.calcOpticalFlowPyrLK(IM[a], IM[b],p,None,**args)
    back,t,_ = cv2.calcOpticalFlowPyrLK(IM[b],IM[a],q,None,**args)
    ok = (s[:,0]>0)&(t[:,0]>0)&(np.linalg.norm((p-back)[:,0],axis=1)<.8)
    return q[:,0],ok

def dense():
    cams = KEYS.copy()
    errors = []
    for f in range(1,53,2):
        xx,yy=[],[]
        for near in (f-1,f+1):
            uv,d = project(XYZ,KEYS[near])
            mask = (uv[:,0]>15)&(uv[:,0]<1265)&(uv[:,1]>10)&(uv[:,1]<490)&(d>0)
            mask &= ~((uv[:,0]<235)&(uv[:,1]<75))
            q,ok = track(near,f,uv[mask])
            xx.extend(XYZ[mask][ok]); yy.extend(q[ok])
        xx,yy = np.array(xx),np.array(yy)
        r,c = pose(KEYS[f-1])
        ok,v,t,idx = cv2.solvePnPRansac(xx,yy,K,None,cv2.Rodrigues(r)[0],(-r@c).reshape(3,1),True,
                                         iterationsCount=120,reprojectionError=1.25)
        if not ok or len(idx)<100:
            raise ValueError(f'PnP insufficient for {f}')
        ids=idx.ravel()
        v,t=cv2.solvePnPRefineLM(xx[ids],yy[ids],K,None,v,t)
        r=cv2.Rodrigues(v)[0]
        cams[f]=dict(f=f,loc=(-r.T@t).ravel().tolist(),rot=Rotation.from_matrix(r.T@FLIP).as_euler('xyz',degrees=True).tolist(),
                     lens=KEYS[0]['lens'],interp='LINEAR')
        uv,_=project(xx[ids],cams[f])
        errors.append(np.linalg.norm(uv-yy[ids],axis=1).mean())
    (HERE/'cam_dense.json').write_text(json.dumps([cams[f] for f in range(54)],indent=1))
    print('PnP',len(errors),'poses, worst mean residual',max(errors))
    return cams

# Vertices describe boundaries on the original image. Some continue above or beyond the crop.
# Each entry has one visible mechanical meaning; no generic contour-fitting mesh.
FEATURES = {
 'pylon.shell': ('silhouette', [(479,-14),(552,-14),(580,307),(523,300),(520,289),(497,289),(480,276),(452,75)]),
 'pylon.edge': ('fold',[(514,-4),(537,133),(552,276)]),
 'pylon.cover': ('step',[(554,-7),(625,12),(636,131),(574,139)]),
 'pylon.web': ('fold',[(461,74),(533,113),(472,132),(485,248),(546,126)]),
 'boom.ram_near': ('fold',[(604,106),(728,302)]),
 'boom.ram_far': ('fold',[(646,102),(778,309)]),
 'boom.link': ('silhouette',[(686,284),(781,309),(796,325),(779,354),(736,407),(713,428),(682,403),(710,364)]),
 'boom.yoke': ('silhouette',[(715,427),(746,393),(782,387),(798,494),(783,511),(721,493)]),
 'tower.leg': ('silhouette',[(80,62),(100,481)]),
 'roof.strut': ('silhouette',[(352,67),(471,179)]),
 'hull.plate': ('seam',[(283,113),(418,112),(419,158),(285,160)]),
 'bridge.roof': ('step',[(738,141),(1258,139)]),
 'bridge.sill': ('step',[(741,217),(1259,221)]),
 'lamp.head': ('silhouette',[(808,124),(879,122)]),
 'apron.rail': ('fold',[(279,548),(581,407)]),
 'apron.splash': ('step',[(578,389),(665,352),(664,475),(578,525)]),
 'locker.door': ('step',[(905,371),(956,371),(954,456),(902,457)]),
}
# Local tracking around the vertices also handles textureless planes and edges outside the frame.
def observations(points):
    pts=np.float32(points)
    corners=cv2.goodFeaturesToTrack(IM[0],3500,.006,4)
    seed=corners[:,0]
    keep=~(((seed[:,0]<235)&(seed[:,1]<75)) | ((seed[:,0]>472)&(seed[:,0]<819)&(seed[:,1]>497)))
    seed=seed[keep]; live=seed.copy(); valid=np.ones(len(seed),bool)
    result={0:pts.copy()}
    for f in range(1,54):
        live,ok=track(f-1,f,live)
        valid &= ok
        if f not in FRAMES: continue
        observed=[]
        for p in pts:
            dist=np.linalg.norm(seed-p,axis=1)
            ids=np.argsort(np.where(valid,dist,np.inf))[:12]
            disp=live[ids]-seed[ids]
            observed.append(p+np.median(disp,axis=0))
        result[f]=np.array(observed)
    return result

def main():
    cams=dense()
    groups={}; pts=[]
    for name,(_,arr) in FEATURES.items():
        groups[name]=list(range(len(pts),len(pts)+len(arr))); pts.extend(arr)
    obs=observations(pts)
    r0,c0=pose(cams[0]); uv,d=project(XYZ,cams[0])
    layout={}; frames={str(f):dict(anchors={},lines={}) for f in FRAMES}
    for name,(kind,arr) in FEATURES.items():
        ids=groups[name]; fitted=[]
        for i in ids:
            # Solve depth on the frame-zero ray by multi-view linear triangulation.
            ray=r0.T@np.linalg.solve(K,[*pts[i],1.])
            aa=[]; bb=[]
            for f in FRAMES[1:]:
                r,c=pose(cams[f]); x,y=(obs[f][i]-[640,282])/FOCAL
                A=r[:2]-np.array([[x],[y]])*r[2]
                aa.extend(A@ray); bb.extend(A@(c-c0))
            depth=np.dot(aa,bb)/np.dot(aa,aa)
            fitted.append(round(float(depth),3))
        dep=float(np.median(fitted))
        local=d[np.argsort(np.linalg.norm(uv-np.mean(arr,axis=0),axis=1))[:15]]
        layout[name]={'depth':round(dep,3),'ray_depths':fitted,'cloud_depth':round(float(np.median(local)),3)}
        for f in FRAMES:
            pp=obs[f][ids].round(2).tolist()
            frames[str(f)]['lines'][name]=dict(kind=kind,pts=pp)
            # Interior endpoints, measured on the actual feature, available at every traced frame.
            for j,point in enumerate(arr):
                if 13<point[0]<1258 and 65<point[1]<510 and j in (0,len(arr)-1):
                    frames[str(f)]['anchors'][name+'.'+str(j)]=pp[j]
        print(name,layout[name])
    (HERE/'depths.json').write_text(json.dumps(layout,indent=1))
    parts={
        'pylon':{'shape':'webbed casting with access plate','notes':'Cover steps forward of the vertical fold.'},
        'boom':{'shape':'paired rams above fork and elbow','notes':'Rod eyes overlap the ochre cover.'},
        'tower':{'shape':'narrow open lattice','notes':'Platform rails occlude the base.'},
        'roof':{'shape':'manifold and structural tie','notes':'Tie slopes down towards the pylon.'},
        'hull':{'shape':'corrugated ivory wall','notes':'Panel seam encloses the SEV-02 stencil.'},
        'bridge':{'shape':'glazed span and sliding nose','notes':'Slides behind fixed lamp.'},
        'lamp':{'shape':'paired heads on one mast'},'apron':{'shape':'diagonal fenced pit edge and parapet'},
        'locker':{'shape':'inset rolling shutter and ramp'}}
    ratios=['Ram separation at the heads is about 0.18 of a ram length.',
            'Glazed band height is about 0.14 of the image height.',
            'The open tower face is about 0.025 of the image width.']
    (HERE/'LINES.json').write_text(json.dumps(dict(shot='x01_gantry',frames=frames,parts=parts,ratios=ratios),indent=1))

if __name__=='__main__':
    main()
