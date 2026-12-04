"""Reconstruct the L4 camera in the hero's local metres. Run with the project venv."""
import json
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from scipy.spatial.transform import Rotation

HERE = Path(__file__).resolve().parent
F = 52.45 * 1280 / 36
K = np.array([[F, 0, 640], [0, F, 282], [0, 0, 1.0]])
CV_AXES = np.diag([1., -1., -1.])
LK = dict(winSize=(21, 21), maxLevel=4, criteria=(3, 35, 0.015))
cv2.setNumThreads(2)
cv2.setRNGSeed(51)


def read(path):
    return json.loads((HERE / path).read_text())


def save(path, data):
    (HERE / path).write_text(json.dumps(data, indent=1) + "\n")


def unpack(key):
    return np.array(key['loc']), Rotation.from_euler('xyz', key['rot'], degrees=True).as_matrix()


def pack(f, pose):
    C, R = pose
    return dict(f=f, loc=C.round(7).tolist(), rot=Rotation.from_matrix(R).as_euler('xyz', degrees=True).round(7).tolist(),
                lens=52.45, interp='LINEAR')


def interp(a,b,w):
    c0,r0 = a
    c1,r1 = b
    r = Rotation.from_matrix(r0) * Rotation.from_rotvec(w * Rotation.from_matrix(r0.T @ r1).as_rotvec())
    return (1-w)*c0+w*c1, r.as_matrix()


def project(p, pose):
    C, R = pose
    xyz = (p-C) @ R @ CV_AXES
    return F*xyz[:,:2] / xyz[:,2:] + [640,282], xyz[:,2]


def cloud(model):
    with (HERE / f'sfm/points_{model}.ply').open('rb') as s:
        while s.readline().strip() != b'end_header':
            pass
        return np.fromfile(s, dtype=[('p','<f4',(3,)),('rgb','u1',(3,))])['p'].astype(float)


@lru_cache(maxsize=14)
def image(f):
    return cv2.imread(str(HERE/'ref'/f'{f}.jpg'),cv2.IMREAD_GRAYSCALE)


def visible(uv, depth):
    x,y = uv.T
    return (depth>0)&(x>8)&(x<1272)&(y>6)&(y<558)&~((x<250)&(y>515))


def flow(a,b,uv,initial=None):
    first = np.ascontiguousarray(uv, dtype='float32').reshape(-1,1,2)
    guess = None if initial is None else np.ascontiguousarray(initial,dtype='float32').reshape(-1,1,2)
    fwd,ok,_ = cv2.calcOpticalFlowPyrLK(image(a),image(b),first,guess,flags=0 if guess is None else cv2.OPTFLOW_USE_INITIAL_FLOW,**LK)
    back,ok2,_ = cv2.calcOpticalFlowPyrLK(image(b),image(a),fwd,first.copy(),flags=cv2.OPTFLOW_USE_INITIAL_FLOW,**LK)
    fwd=fwd[:,0]
    good = (ok[:,0]!=0)&(ok2[:,0]!=0)&(np.linalg.norm(back[:,0]-uv,axis=1)<0.8)&visible(fwd,np.ones(len(fwd)))
    return fwd,good


def validated_tracks(p, a,b, poses):
    u0,z0=project(p,poses[a]); u1,z1=project(p,poses[b])
    ids=np.flatnonzero(visible(u0,z0)&visible(u1,z1))
    if len(ids)<6:
        return ids[:0],u0[:0]
    tracked,good=flow(a,b,u0[ids],u1[ids])
    good &= np.linalg.norm(tracked-u1[ids],axis=1)<1.4
    ids=ids[good]
    return ids,u0[ids]


def pnp(p,ids,uv,guess):
    if len(ids)<8:
        return None
    C,R=guess
    rv = cv2.Rodrigues(CV_AXES@R.T)[0]
    tv = (-(CV_AXES@R.T)@C)[:,None]
    ok, rv,tv,inl=cv2.solvePnPRansac(p[ids],uv,K,None,rvec=rv.copy(),tvec=tv.copy(),useExtrinsicGuess=True,
                                      reprojectionError=1.7, iterationsCount=200,flags=cv2.SOLVEPNP_ITERATIVE)
    if not ok or inl is None or len(inl)<8:
        return None
    keep=inl.ravel()
    rv,tv=cv2.solvePnPRefineLM(p[ids[keep]],uv[keep],K,None,rv,tv)
    rw = cv2.Rodrigues(rv)[0]
    out=(-rw.T@tv.ravel(),rw.T@CV_AXES)
    err=np.linalg.norm(project(p[ids[keep]],out)[0]-uv[keep],axis=1)
    return out,keep,float(np.median(err))


def densify(model):
    original={k['f']:unpack(k) for k in read(f'sfm/keys_{model}.json')}
    poses=original.copy(); p=cloud(model); frames=sorted(original)
    log={f:{'source':'SfM'} for f in frames}
    for a,b in zip(frames,frames[1:]):
        for f in range(a+1,b):
            guess=interp(poses[a],poses[b],(f-a)/(b-a))
            ids=[]; obs=[]
            for src,other in [(a,b),(b,a)]:
                idx,u=validated_tracks(p,src,other,poses)
                if len(idx):
                    v,ok=flow(src,f,u,project(p[idx],guess)[0])
                    ids.extend(idx[ok]);obs.extend(v[ok])
            solve=pnp(p,np.array(ids),np.array(obs),guess)
            poses[f]=solve[0] if solve else guess
            log[f]={'source':'PnP', 'inliers':len(solve[1]),'median_px':round(solve[2],3)} if solve else {'source':'spherical interpolation'}
    # Crawl beyond the solved interval on persistent 3D tracks. No new synthetic correspondences
    # are introduced once tracking leaves the first SfM frame.
    for anchor,other,stop,step in ([(frames[0],frames[1],2183,-1)] if model==0 else
                                   [(frames[0],frames[1],2129,-1),(frames[-1],frames[-2],2199,1)]):
        ids,uv=validated_tracks(p,anchor,other,poses)
        prev=anchor
        for f in range(anchor+step,stop,step):
            if len(ids)<10:
                break
            guess=interp(poses[prev-step],poses[prev],2.0)
            dest,good=flow(prev,f,uv,project(p[ids],guess)[0])
            ids=ids[good]; uv=dest[good]
            sol=pnp(p,ids,uv,guess)
            if not sol:
                break
            new,keep,err=sol
            dist=np.linalg.norm(new[0]-poses[prev][0])
            angle=np.linalg.norm(Rotation.from_matrix(new[1].T@poses[prev][1]).as_rotvec())*180/np.pi
            if dist>23 or angle>12:
                break
            poses[f]=new
            log[f]={'source':'extended PnP','inliers':int(len(keep)), 'median_px':round(err,3)}
            ids=ids[keep]; uv=uv[keep]
            prev=f
    return poses,log


def transform(pose,s,r,t):
    C,R=pose
    return s*r@C+t,r@R


# The far collar and the close hero are independent SfM components. These four raised sleeve
# shoulders are present on the foreground roof as both models cross through frame.
# XYZ is recovered by backprojection at f2200 using the median depth of nearby same-sleeve
# landmarks. Missing shoulders are either behind the panel stack or outside the crop.
ROOF_RAYS = [[350,385,149], [1029,379,152], [298,451,110.2], [1172,441,112]]
ROOF_OBS = {2186:[[555,530],[1174,525],[656,528],None],2188:[[519,499],[1146,495],[596,504],None],
            2190:[[482,473],[1120,468],[551,491],None],2192:[[436,442],[1091,434],[482,472],None],
            2194:[None,[1074,421],None,[1253,455]],2196:[None,[1054,403],None,[1222,441]],
            2198:[None,[1040,389],None,[1197,442]]}


def join_components(A,B):
    from scipy.optimize import least_squares
    c0,r0=A[2200]
    roof=np.array([c0+r0@np.array([(x-640)/F*z,-(y-282)/F*z,-z]) for x,y,z in ROOF_RAYS])
    pivot=B[2192][0]
    def unpack_sim(arg):
        s=np.exp(arg[0])
        r=Rotation.from_rotvec(arg[1:4]).as_matrix()
        return s,r,arg[4:7]-s*r@pivot
    def residual(arg):
        params=unpack_sim(arg); errs=[]
        for f,uv in ROOF_OBS.items():
            if f not in B:continue
            pr,_=project(roof,transform(B[f],*params))
            for i,point in enumerate(uv):
                if point:errs.extend(pr[i]-point)
        errs.extend(200*arg[1:3])
        return errs
    res=least_squares(residual,[np.log(3),0,0,-.25,-32,-146,24],loss='soft_l1',f_scale=6,
                      bounds=([np.log(.5),-.15,-.15,-.85,-100,-220,-20],[np.log(12),.15,.15,.35,65,-100,75]),max_nfev=5000)
    s,r,t=unpack_sim(res.x)
    print('MODEL 1 registration:',round(s,3),Rotation.from_matrix(r).as_euler('xyz',degrees=True).round(2),t.round(2))
    save('align/model1_to_car_r2.json',dict(s=s,R=r.tolist(),t=t.tolist()))
    return s,r,t,roof

def cable_vp(f):
    # Long, near-vertical cable edges. Fit their common vanishing point with an angular
    # residual so that short and long projected rays have the same inlier threshold.
    contrast = cv2.LUT(image(f), np.uint8(255*(np.arange(256)/255)**.45))
    lines=cv2.createLineSegmentDetector(0).detect(contrast)[0].reshape(-1,4)
    a,b=lines[:,:2],lines[:,2:]
    d=b-a
    length=np.linalg.norm(d,axis=1)
    keep=(length>50)&(abs(d[:,1])>.77*length)
    a,b,length=a[keep],b[keep],length[keep]
    mid=(a+b)/2
    normals=np.c_[(a[:,1]-b[:,1])/length,(b[:,0]-a[:,0])/length]
    lines=np.c_[normals,-(normals*mid).sum(axis=1)]
    i,j=np.triu_indices(len(lines),1)
    intersections=np.cross(lines[i],lines[j])
    h=intersections[abs(intersections[:,2])>1e-3]
    p=h[:,:2]/h[:,2:]
    p=p[(p[:,1]<-150)&(p[:,1]>-15000)&(abs(p[:,0])<3000)]
    residual=abs(p@normals.T+lines[:,2])/np.linalg.norm(p[:,None,:]-mid,axis=2)
    scores=(np.exp(-.5*(residual/.004)**2)*length).sum(axis=1)
    return p[np.argmax(scores)]


def extend_opening(B):
    from scipy.interpolate import PchipInterpolator
    from scipy.optimize import least_squares
    raw=np.array([[-2.20,.72,2.02],[4.61,-.12,2.00]])
    start=min(B)
    xy0=project(raw,B[start])[0]
    refs={2130:[[405,389],[475,402]],2140:[[413,317],[493,328]],
          2150:[[424,268],[516,276]],start:xy0}
    sample=list(refs)
    smooth=PchipInterpolator(sample,np.array(list(refs.values())),axis=0)
    # Track the measured endpoints forwards and backwards, dropping an occluded endpoint
    # against the interpolation prior if either the FB or manual endpoint check disagrees.
    observations={f:smooth(f) for f in range(2130,start+1)}
    for lo,hi in zip(sample,sample[1:]):
        for marker in (0,1):
            estimates=[]
            for begin,end,step in [(lo,hi,1),(hi,lo,-1)]:
                track={begin:np.array(refs[begin][marker])}
                for f in range(begin+step,end+step,step):
                    uv=track[f-step][None,:]
                    v,ok=flow(f-step,f,uv,uv+(smooth(f)[marker]-smooth(f-step)[marker]))
                    if not ok[0] or np.linalg.norm(v[0]-smooth(f)[marker])>9:
                        break
                    track[f]=v[0]
                if end in track and np.linalg.norm(track[end]-refs[end][marker])<4:
                    err=np.array(refs[end][marker])-track[end]
                    estimates.append({f:v+(f-begin)/(end-begin)*err for f,v in track.items()})
            if estimates:
                for f in range(lo+1,hi):
                    observations[f][marker]=np.mean([e[f] for e in estimates],axis=0)
    first_c,first_r=B[start]
    vp0=cable_vp(start)
    up=first_r@np.array([(vp0[0]-640)/F,-(vp0[1]-282)/F,-1])
    rx0,ry0,rz0=Rotation.from_matrix(first_r).as_euler('xyz',degrees=True)
    previous=np.r_[first_c,rx0,ry0]
    for f in reversed(range(2130,start)):
        vp=cable_vp(f)
        yaw=rz0+(f-start)*.33
        def residual(arg):
            c=arg[:3]
            r=Rotation.from_euler('xyz',[*arg[3:],yaw],degrees=True).as_matrix()
            direction=r.T@up
            pred_vp=np.array([F*direction[0]/-direction[2]+640,F*direction[1]/direction[2]+282])
            pred,_=project(raw,(c,r))
            return np.r_[(pred-observations[f]).ravel(),.25*(pred_vp-vp)]
        res=least_squares(residual,previous,max_nfev=100)
        previous=res.x
        B[f]=(res.x[:3],Rotation.from_euler('xyz',[*res.x[3:],yaw],degrees=True).as_matrix())
    return {f:round(float(np.max(np.linalg.norm(project(raw,B[f])[0]-uv,axis=1))),2)
            for f,uv in observations.items()}


def overlap_camera(A,B,s,r,t,roof):
    from scipy.interpolate import PchipInterpolator
    from scipy.optimize import least_squares
    out={f:transform(pose,s,r,t) for f,pose in B.items() if f<=2181}
    samples={}
    errors={}
    # Two rows of sleeves constrain depth and elevation. Roll comes from the guide cables.
    # The intervening positions are continuous as the roof is occluded/re-exposed by the carrier.
    for f,uv in ROOF_OBS.items():
        back=2200-f
        c0,r0=A[2200]
        angles=Rotation.from_matrix(r0).as_euler('xyz',degrees=True)
        preferred_c=c0-back*np.array([2.0,.9,1.2])
        preferred_e=angles+back*np.array([.58,.0,-.77])
        prior=np.r_[preferred_c,preferred_e]
        keep=np.array([p is not None for p in uv])
        target=np.array([p for p in uv if p is not None])
        def error(arg):
            pose=(arg[:3],Rotation.from_euler('xyz',arg[3:],degrees=True).as_matrix())
            pr,_=project(roof[keep],pose)
            return np.r_[(pr-target).ravel(),(arg-prior)*[.7,.5,.5,3,9,3]]
        res=least_squares(error,prior,loss='soft_l1',f_scale=3)
        samples[f]=res.x
        errors[f]=round(float(np.median(np.linalg.norm(error(res.x)[:len(target)*2].reshape(-1,2),axis=1))),2)
    for f in (2180,2181,2200,2201):
        c,rot=out[f] if f<2186 else A[f]
        samples[f]=np.r_[c,Rotation.from_matrix(rot).as_euler('xyz',degrees=True)]
    # From 2182 to 2185 the near deck is still below frame. Fix its elevation to rise into
    # the bottom crop without a second, spurious entrance on the way to the measured 2186 pose.
    prior=samples[2186].copy()
    prior[:3]-=np.array([4,0,2])
    prior[3]+=2.8
    samples[2184]=prior
    frames=sorted(samples)
    curve=PchipInterpolator(frames,np.stack([samples[f] for f in frames]))
    for f in range(2182,2200):
        arg=curve(f)
        out[f]=(arg[:3],Rotation.from_euler('xyz',arg[3:],degrees=True).as_matrix())
    out.update(A)
    return out,errors


def final_path(A,B,s,r,t,roof,la,lb):
    opening=extend_opening(B)
    out,bridge=overlap_camera(A,B,s,r,t,roof)
    assert sorted(out)==list(range(2130,2310))
    save('cameras_r2.json',[pack(f,out[f]) for f in sorted(out)])
    motion=[]
    for f in range(2130,max(B)+1):
        if f<=2181:
            rf,tf=r,t
        else:
            c,rot=out[f]
            bc,br=B[f]
            rf=rot@br.T
            tf=c-s*rf@bc
        motion.append(dict(f=f,s=s,R=rf.round(9).tolist(),t=tf.round(7).tolist()))
    save('align/model1_motion_r2.json',motion)
    summary={}
    for name,log in [('hero',la),('collar',lb)]:
        solved=[q['median_px'] for q in log.values() if q['source']=='PnP']
        summary[name]=dict(sfm=sum(q['source']=='SfM' for q in log.values()),
                           interkey_pnp=len(solved),interkey_median_px=round(float(np.median(solved)),3),
                           interkey_worst_median_px=round(max(solved),3),
                           interpolated=[f for f,q in log.items() if q['source']=='spherical interpolation'])
    save('align/camera_metrics_r2.json',dict(components=summary,roof_bridge_median_px=bridge,
                                             opening_larger_sleeve_error_px=opening))
    print('camera coverage',len(out),'keys;',summary,'roof bridge median errors',bridge)
    print('opening max sleeve error',max(opening.values()))

if __name__=='__main__':
    hero,hero_log=densify(0)
    collar,collar_log=densify(1)
    fit=read('align/fit_plane.json')
    rotation=np.array(fit['R']).T
    scale=1/fit['scale']
    offset=-scale*rotation@fit['t']
    hero={f:transform(pose,scale,rotation,offset) for f,pose in hero.items()}
    for name,poses,log in [('hero',hero,hero_log),('collar',collar,collar_log)]:
        save(f'align/{name}_solve_r2.json',{'keys':[pack(f,poses[f]) for f in sorted(poses)],'quality':log})
    s,r,t,roof=join_components(hero,collar)
    final_path(hero,collar,s,r,t,roof,hero_log,collar_log)
