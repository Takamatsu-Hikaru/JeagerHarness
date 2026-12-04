"""Solve the 34 intermediate camera poses and measure the nine dock construction edges.
Run from the project venv after extracting the shot references.
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

SHOT = Path(__file__).resolve().parent
sys.path.insert(0, str(SHOT.parents[1]))
from tools.sfm_scaffold import _read_points

FOCAL = 30.6 * 1280 / 36
K = np.array([[FOCAL, 0, 640], [0, FOCAL, 282], [0, 0, 1.]])
FLIP = np.diag([1., -1., -1.])
FRAMES = [54, 66, 80, 94, 106, 116, 122]
LOC = np.array([-1.051, 51.273, 2.590])
ROT = Rotation.from_euler('xyz', [91.768, -.179, 181.158], degrees=True).as_matrix()
# Frame-94 points sit on construction edges. Each small image region follows that
# particular part (the moving overhead bridges cannot be tracked on the hull).
EDGES = {
    'left_bridge.roof': ('silhouette', [(52,128),(155,141)], (24,125,155,212)),
    'left_bridge.sill': ('fold', [(52,201),(155,213)], (24,125,155,212)),
    'left_wall.coping': ('step', [(111,351),(226,346)], (75,335,319,359)),
    'right_bridge.roof': ('silhouette', [(1092,143),(1228,116)], (1090,115,1257,210)),
    'right_bridge.sill': ('fold', [(1092,215),(1228,197)], (1090,115,1257,210)),
    'right_cage.roof': ('silhouette', [(948,257),(1019,254)], (944,251,1016,317)),
    'right_cage.sill': ('fold', [(944,316),(1015,332)], (944,251,1016,331)),
    'right_wall.coping': ('step', [(1016,342),(1140,348)], (1017,262,1144,346)),
    'cargo.header': ('step', [(382,260),(881,260)], (384,151,880,258)),
}

def read(f):
    return cv2.imread(str(SHOT/'ref'/f'{f:04d}.jpg'), 0)

def write(name, d):
    (SHOT/name).write_text(json.dumps(d, indent=2), encoding='utf-8')

def track(im, target, uv):
    p = np.asarray(uv, np.float32).reshape(-1,1,2)
    kwargs = dict(winSize=(19,19),maxLevel=3,criteria=(3,40,.01))
    t, ok, _ = cv2.calcOpticalFlowPyrLK(im,target,p,None,**kwargs)
    b, ok2, _ = cv2.calcOpticalFlowPyrLK(target,im,t,None,**kwargs)
    good = ok.ravel().astype(bool) & ok2.ravel().astype(bool) & (np.linalg.norm((b-p)[:,0],axis=1)<.6)
    return t[:,0],good

def view(key):
    Q = Rotation.from_euler('xyz',key['rot'],degrees=True).as_matrix()
    R = FLIP @ Q.T
    return R,-R@key['loc']

def project(R,t,pts):
    c = np.atleast_2d(pts)@R.T+t
    return c[:,:2]/c[:,2:]*FOCAL + [640,282]

def camera():
    pts = _read_points(SHOT/'sfm/points_0.ply')['xyz'].astype(float)
    sparse = {k['f']:k for k in json.loads((SHOT/'sfm/keys_0.json').read_text())}
    dense = dict(sparse)
    stats = []
    for f in range(55,122,2):
        obs,ids=[],[]
        for source in (f-1,f+1):
            R,t = view(sparse[source])
            uv=project(R,t,pts)
            # The cloud is unlabeled: visible stationary features only. Source pixels
            # are predicted with their existing subpixel SfM residual.
            inside=(uv[:,0]>20)&(uv[:,0]<1260)&(uv[:,1]>15)&(uv[:,1]<367)
            static=(((uv[:,0]>170)&(uv[:,0]<1068)&(uv[:,1]<254)) |
                    ((uv[:,0]>931)&(uv[:,1]>242)) |
                    ((uv[:,0]<298)&(uv[:,1]>244)))
            ii=np.flatnonzero(inside & static)
            dst,ok=track(read(source),read(f),uv[ii])
            obs.extend(dst[ok]); ids.extend(ii[ok])
        ids=np.asarray(ids); obs=np.asarray(obs,dtype=float)
        R,t=view(sparse[f-1]); rv=cv2.Rodrigues(R)[0]
        ok,rv,t,inl=cv2.solvePnPRansac(pts[ids],obs,K,None,rv.copy(),t.reshape(3,1).copy(),True,iterationsCount=100,reprojectionError=1.5,flags=cv2.SOLVEPNP_ITERATIVE)
        if not ok or inl is None or len(inl)<20:
            raise RuntimeError(f'PnP failed for {f}')
        ii=inl.ravel()
        rv,t=cv2.solvePnPRefineLM(pts[ids[ii]],obs[ii],K,None,rv,t)
        R=cv2.Rodrigues(rv)[0]; t=t.ravel()
        Q=R.T@FLIP
        err=np.linalg.norm(project(R,t,pts[ids[ii]])-obs[ii],axis=1)
        stats.append((f,len(ii),np.mean(err)))
        dense[f]=dict(f=f,loc=(-R.T@t).tolist(),rot=Rotation.from_matrix(Q).as_euler('xyz',degrees=True).tolist(),lens=30.6,interp='LINEAR')
    # Register the camera AND cloud with one similarity. The hull's observed median
    # depth maps to the existing car window distance at frame 94.
    S,T=view(sparse[94]); uv=project(S,T,pts)
    hull=(uv[:,0]>180)&(uv[:,0]<1080)&(uv[:,1]>60)&(uv[:,1]<240)
    scale=35.79/np.median((pts@S.T+T)[hull,2])
    align=ROT@(S.T@FLIP).T
    shift=LOC-scale*align@np.asarray(sparse[94]['loc'])
    keys=[]
    for f,k in sorted(dense.items()):
        Q=Rotation.from_euler('xyz',k['rot'],degrees=True).as_matrix()
        keys.append(dict(f=f,loc=(scale*align@k['loc']+shift).tolist(),rot=Rotation.from_matrix(align@Q).as_euler('xyz',degrees=True).tolist(),lens=30.6,interp='LINEAR'))
    print('extra PnP keys',len(stats),'min inliers',min(i[1] for i in stats),'mean error range',min(i[2] for i in stats),max(i[2] for i in stats))
    write('cam_dense.json',dict(scale=scale,rot=Rotation.from_matrix(align).as_euler('xyz',degrees=True).tolist(),loc=shift.tolist(),keys=keys,pnp=[dict(f=f,inliers=n,mean_px=e) for f,n,e in stats]))
    return {k['f']:k for k in keys}

def trace(keys):
    ref=read(94)
    frames={f:{'anchors':{},'lines':{}} for f in FRAMES}
    world={'anchors':{},'lines':{},'motion':{}}
    for name,(kind,points,bounds) in EDGES.items():
        x,y,r,b=bounds
        mask=np.zeros_like(ref);mask[y:b,x:r]=255
        corners=cv2.goodFeaturesToTrack(ref,300,.006,3,mask=mask)[:,0]
        for f in FRAMES:
            if f==94:
                uv=np.array(points,float)
            else:
                dst=corners.copy()
                ok=np.ones(len(corners),dtype=bool)
                stride=-2 if f<94 else 2
                for current in range(94,f,stride):
                    q, valid=track(read(current),read(current+stride),dst)
                    ok &= valid
                    dst=q
                if name=='right_wall.coping':
                    dst,ok=track(ref,read(f),corners)
                src=corners[ok]; dst=dst[ok]
                # A long line can span appreciable depth: fit a separate local
                # affine for each endpoint, using the nearest good feature corners.
                uv=[]
                for p in points:
                    near=np.argsort(np.linalg.norm(src-p,axis=1))[:35]
                    A,inliers=cv2.estimateAffine2D(src[near],dst[near],method=cv2.RANSAC,ransacReprojThreshold=.8)
                    if A is None:
                        raise RuntimeError((name,f,p))
                    uv.append(A@[*p,1])
            # Correct the crossing reflections on the left pane by reading the
            # structural mullion itself; the farther end is its end cap.
            if name.startswith('left_bridge.'):
                roof = [[82,136,177,147],[74,133,169,145],[62,131,162,143],[52,128,155,141],[43,125,150,138],[36,123,145,136],[32,122,143,136]]
                sill = [[82,202,177,215],[74,202,169,215],[62,201,162,214],[52,201,155,213],[43,200,150,212],[36,199,145,212],[32,199,143,212]]
                uv=np.array((roof if name.endswith('roof') else sill)[FRAMES.index(f)]).reshape(2,2)
            coords=np.round(uv,2).tolist()
            frames[f]['lines'][name]=dict(kind=kind,pts=coords)
            for i,v in enumerate(coords):
                frames[f]['anchors'][f'{name}.{i}']=v
        for i,p in enumerate(points):
            ident=f'{name}.{i}'; refuv={f:frames[f]['anchors'][ident] for f in FRAMES}
            R,t=view(keys[94]); ray=R.T@np.linalg.solve(K,[*p,1.])
            def residual(d):
                pos=LOC+ray*d[0]
                return np.concatenate([project(*view(keys[f]),pos)[0]-u for f,u in refuv.items()])
            fit=least_squares(residual,[32],bounds=([4],[150]),loss='soft_l1')
            # Bridge motion and parallax are degenerate over this short dolly.
            # Set the radial range of each moving face from adjacent dock structure.
            depth=fit.x[0]
            if name=='left_wall.coping':
                depth=min(depth,34.)
            if name.startswith('left_bridge.'):
                depth=[23.,26.0][i]
            elif name.startswith('right_bridge.'):
                depth=[25.5,22.3][i]
            pos=LOC+depth*ray
            world['anchors'][ident]=pos.round(5).tolist()
            world['lines'].setdefault(name,[]).append(pos.round(5).tolist())
            print(ident,round(depth,2),'unconstrained depth',round(fit.x[0],2))
    for assembly in ('left_bridge','right_bridge'):
        names=[n for n in world['anchors'] if n.startswith(assembly+'.')]
        xyz=np.array([world['anchors'][n] for n in names])
        world['motion'][assembly]={}
        for f in FRAMES:
            R,t=view(keys[f]); obs=np.array([frames[f]['anchors'][n] for n in names])
            def screen_delta(d):
                return (project(R,t,xyz+d)-obs).ravel()
            motion=least_squares(screen_delta,[0,0,0],loss='soft_l1')
            world['motion'][assembly][str(f)]=motion.x.round(6).tolist()
            print(assembly,f,'translation',motion.x.round(3),'residual',round(max(np.linalg.norm(motion.fun.reshape(-1,2),axis=1)),2))
    write('triangulated.json',world)
    write('LINES.json',{'shot':'x02_cargo_gate','frames':frames,'parts':{
        'left_bridge':'Telescoping glazed bridge, roof break and sill',
        'right_bridge':'Glazed loading bridge, deep sill and tapered projected roof',
        'left_wall':'Steel walkway nosing, side return visible',
        'right_cage':'Curved safety rails around the near return of the balcony',
        'right_wall':'Bright nosing of raised walkway above dock wall',
        'cargo':'Upper lintel below the hull window band'},'ratios':['At frame 94 cargo lintel spans 499/1280 of picture width.', 'Right cage return projects 71/1280 wide.']})

if __name__=='__main__':
    trace(camera())



