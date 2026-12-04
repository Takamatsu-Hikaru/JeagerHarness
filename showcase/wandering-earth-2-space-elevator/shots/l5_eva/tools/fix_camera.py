"""Register both masked station reconstructions in model 0, then solve one camera path.

Run with the project venv, from any directory. The 3-D finder uses point-cloud
projections on common film frames for models 0/1. Models 1/2 have no common
frames, so SIFT re-identifies landmarks on the lamp truss across the occlusion.
"""
import json
from functools import lru_cache

import cv2
import numpy as np
from scipy.linalg import solve
from scipy.ndimage import gaussian_filter1d
from scipy.interpolate import CubicSpline
from scipy.optimize import least_squares
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation

from solve_space import Camera, SHOT, BLENDER_TO_CV
from densify_cam import gray, FLOW
from entry_marks import STRANDS

FIRST, LAST = 2310, 2474
FRAMES = np.arange(FIRST, LAST+1)
FULL, STATION, ENTRY = Camera(), Camera(1), Camera(2)


@lru_cache(maxsize=3)
def cloud(index):
    with (SHOT/'sfm'/f'points_{index}.ply').open('rb') as stream:
        while stream.readline().strip() != b'end_header':
            pass
        data = np.fromfile(stream,dtype=[('xyz','<f4',(3,)),('rgb','u1',(3,))])
    return data['xyz'], data['rgb'].astype(float)


def sim3(a,b):
    ac, bc = a.mean(axis=0), b.mean(axis=0)
    ca, cb = a-ac, b-bc
    u,singular,v = np.linalg.svd(cb.T @ ca)
    signs = [1,1,np.linalg.det(u @ v)]
    r = (u*signs) @ v
    s = (singular @ signs) / np.sum(ca*ca)
    return s,r,bc-s*r@ac


def visible(projected):
    u,v,d = projected.T
    return (d>0) & (u>3) & (u<1277) & (v>3) & (v<505)


def station_registration():
    p0,color0 = cloud(0)
    p1,color1 = cloud(1)
    pairs = []
    for f in [2412,2420,2430,2440,2448,2452]:
        a,b = FULL.project(f,p0), STATION.project(f,p1)
        ok = visible(a)
        d,j = cKDTree(a[ok,:2]).query(b[:,:2])
        near = np.flatnonzero(ok)[j]
        match = (d<1.35) & (b[:,2]>0) & (np.linalg.norm(color0[near]-color1,axis=1)<28)
        pairs.extend(zip(np.flatnonzero(match),near[match]))
    pairs = np.unique(pairs,axis=0)
    a,b = p1[pairs[:,0]],p0[pairs[:,1]]
    train = np.arange(len(a))%5!=0
    use = train.copy()
    for cutoff in [20,8,4,2,1,.75,.5]:
        s,r,t = sim3(a[use],b[use])
        error = np.linalg.norm(s*a @ r.T+t-b,axis=1)
        use = train & (error<cutoff)
    print('Station 1 -> 0:',len(pairs),'matches, held-out median 3D error',np.median(error[~train]))
    return s,r,t


def landmark_descriptors(camera,points,frame,sift):
    keys,descriptors = sift.detectAndCompute(gray(frame),None)
    xy = np.float32([k.pt for k in keys])
    p = camera.project(frame,points)
    ok = visible(p)
    d,i = cKDTree(p[ok,:2]).query(xy)
    take = d<2.5
    return xy[take], descriptors[take], np.flatnonzero(ok)[i[take]]


def entry_registration():
    sift = cv2.SIFT_create(contrastThreshold=.003,nOctaveLayers=4)
    early,late = [2338,2344,2348,2352],[2382,2386,2390,2394,2398,2402]
    p1,p2 = cloud(1)[0],cloud(2)[0]
    src = {f:landmark_descriptors(ENTRY,p2,f,sift) for f in early}
    dest = {f:landmark_descriptors(STATION,p1,f,sift) for f in late}
    pairs = []
    for l,(a,da,ia) in src.items():
        for h,(b,db,ib) in dest.items():
            for m,n in cv2.BFMatcher().knnMatch(da,db,k=2):
                if m.distance >= .83*n.distance:
                    continue
                # The two observations must lie on the same moving image of the deck.
                before = np.array([244+(l-2340)*16.2,152+(l-2340)*3.6])
                after = np.array([887+(h-2380)*14.6,240+(h-2380)*1.2])
                if np.linalg.norm(b[m.trainIdx]-after-.85*(a[m.queryIdx]-before))<60:
                    pairs.append((ia[m.queryIdx],ib[m.trainIdx]))
    pairs = np.unique(pairs,axis=0)
    a,b = p2[pairs[:,0]],p1[pairs[:,1]]
    train = np.arange(len(a))%5!=0
    rng = np.random.default_rng(17)
    best = -1
    for _ in range(2000):
        ix = rng.choice(np.flatnonzero(train),3,replace=False)
        s,r,t = sim3(a[ix],b[ix])
        error = np.linalg.norm(s*a@r.T+t-b,axis=1)
        inliers = train & (error<2)
        if inliers.sum()>best:
            best,keep = inliers.sum(),inliers
    for cutoff in (2,1.5,1):
        s,r,t = sim3(a[keep],b[keep])
        e = np.linalg.norm(s*a@r.T+t-b,axis=1)
        keep = train & (e<cutoff)
    print('Station 2 -> 1:',len(pairs),'matches, held-out median 3D error',np.median(e[~train]))
    return s,r,t


def smooth_centres(early):
    s,r,t = early
    count = len(FRAMES)
    weight = np.zeros(count)
    data = np.zeros((count,3))
    for f in ENTRY.frames:
        data[f-FIRST] = s*r@ENTRY.pose(f)[0]+t
        weight[f-FIRST] = 1/4
    for f in STATION.frames:
        data[f-FIRST] = STATION.pose(f)[0]
        weight[f-FIRST] = 1/.20
    # Constrain the last centre. The head before 2328 is the natural linear
    # extrapolation, governed by deck measurements after it enters the image.
    weight[-1] = 50
    curvature = np.diff(np.eye(count),n=2,axis=0)
    strength = np.where(FRAMES[1:-1] < 2376,1/.075,1/.19)
    regularizer = curvature.T @ ((strength[:,None]**2)*curvature)
    robust = np.ones(count)
    for _ in range(4):
        w = weight**2 * robust
        result = solve(np.diag(w)+regularizer, w[:,None]*data,assume_a='pos')
        error = np.linalg.norm(result-data,axis=1)*weight
        robust = 1/np.maximum(1,error/2)
    return result


def direction_basis(direction):
    forward = direction/np.linalg.norm(direction)
    right = np.cross([0,0,1],forward)
    right /= np.linalg.norm(right)
    return np.column_stack([right,np.cross(forward,right),forward])


def lock_landmark(old_c,old_q,new_c,landmark):
    # Preserve measured lamp image and projected vertical about that ray.
    return direction_basis(landmark-new_c) @ direction_basis(landmark-old_c).T @ old_q


def film_directions(f,seed,cam,cloud_index):
    points = cloud(cloud_index)[0]
    a=cam.project(seed,points)
    ok=visible(a)
    src=a[ok,:2].astype(np.float32)
    if len(src)<8:
        return None
    nxt,status,_=cv2.calcOpticalFlowPyrLK(gray(seed),gray(f),src,None,**FLOW)
    back,status_back,_=cv2.calcOpticalFlowPyrLK(gray(f),gray(seed),nxt,None,**FLOW)
    use=status.ravel().astype(bool)&status_back.ravel().astype(bool)&(np.linalg.norm(back-src,axis=1)<.55)
    return points[ok][use],nxt[use]


def correct_rotation(q,c,points,xy):
    # The initial rotation comes from a smoothed carrier pose. Refine it by
    # an SO(3) fit to ray directions. Occluded/unrelated flow is clipped.
    rays=np.column_stack([(xy-[640,282])/STATION.focal,np.ones(len(xy))])
    rays/=np.linalg.norm(rays,axis=1)[:,None]
    world=points-c
    world/=np.linalg.norm(world,axis=1)[:,None]
    for threshold in (.013,.006,.003):
        good=np.linalg.norm(rays @ q.T-world,axis=1)<threshold
        if good.sum()<9:
            break
        u,_,v=np.linalg.svd(world[good].T @ rays[good])
        q=(u*[1,1,np.linalg.det(u@v)])@v
    return q


def station_path(early):
    s,r,t=early
    centres=smooth_centres(early)
    entry_extension=Camera(1)
    extension=json.loads((SHOT/'rail_early_keys.json').read_text())
    entry_extension.keys.update({k['f']:k for k in extension})
    entry_extension.frames=np.array(sorted(entry_extension.keys))
    lamp=STATION.triangulate({2380:(887,240),2390:(1033,253),2400:(1177,263)})
    # Truss bearings give the roll even when the vertical enters edge-on. The
    # unobserved opening, and the period while the worker covers the truss,
    # inherit the roll continuously instead of switching survey frames.
    sampled_roll=[]
    for f in ENTRY.frames:
        c=centres[f-FIRST]
        co,qo=entry_extension.pose(f)
        ce,qe=ENTRY.pose(f)
        q0=lock_landmark(co,qo,c,lamp)
        q1=lock_landmark(s*r@ce+t,r@qe,c,lamp)
        ray=(lamp-c)/np.linalg.norm(lamp-c)
        sampled_roll.append(Rotation.from_matrix(q1@q0.T).as_rotvec()@ray)
    rolls=np.interp(FRAMES,ENTRY.frames,gaussian_filter1d(sampled_roll,1.3))
    u=np.clip((FRAMES-2352)/24,0,1)
    rolls*=1-u*u*(3-2*u)
    rotations=[]
    for f,c in zip(FRAMES,centres):
        co,qo=entry_extension.pose(f)
        if f<2376:
            q=lock_landmark(co,qo,c,lamp)
            ray=(lamp-c)/np.linalg.norm(lamp-c)
            q=Rotation.from_rotvec(rolls[f-FIRST]*ray).as_matrix()@q
        else:
            # Align an average ray around the observed station geometry after
            # smoothing the small noisy changes in the reconstructed centres.
            seen=visible(STATION.project(f,cloud(1)[0]))
            pivot=np.median(cloud(1)[0][seen],axis=0)
            q=lock_landmark(co,qo,c,pivot)
            if f not in STATION.keys:
                tracks=[film_directions(f,n,STATION,1) for n in (f-1,f+1)]
                tracks=[v for v in tracks if v is not None]
                if tracks:
                    points,xy=map(np.concatenate,zip(*tracks))
                    q=correct_rotation(q,c,points,xy)
        rotations.append(q)
    # Smooth on the rotation manifold and retain measured odd-frame variation.
    smoothed=[]
    for i,q in enumerate(rotations):
        offsets=np.arange(max(0,i-2),min(len(rotations),i+3))
        weights=np.exp(-.5*((offsets-i)/.83)**2)
        rv=Rotation.from_matrix(np.array([q.T@rotations[j] for j in offsets])).as_rotvec()
        smoothed.append(q@Rotation.from_rotvec(np.average(rv,axis=0,weights=weights)).as_matrix())
    # Keep the stitch camera's projected end frame and instantaneous heading.
    smoothed[-1]=rotations[-1]
    return adjust_entry(centres,np.array(smoothed),early,lamp,entry_extension)


def adjust_entry(positions,rotations,early,lamp,old_extension):
    count=2376-FIRST+1
    frames=FRAMES[:count]
    base_c=positions[:count].copy()
    base_q=rotations[:count].copy()
    knots=np.r_[np.arange(0,count-2,4),count-2,count-1]
    # Corrections taper into the measured late solve. Natural cubic controls
    # set per-frame motion without fitting individual jittery SfM centres.
    weights=CubicSpline(knots,np.eye(len(knots)),axis=0,bc_type='natural')(np.arange(count))[:,:-2]
    n=weights.shape[1]*6
    specs=STRANDS
    cable_i,cable_frame,cable_y,cable_x=[],[],[],[]
    for i,trace in enumerate(specs):
        for f,pair in trace.items():
            for y,x in zip((180,400),pair):
                cable_i.append(i); cable_frame.append(f-FIRST)
                cable_y.append(y); cable_x.append(x)
    cable_i,cable_frame,cable_y,cable_x=map(np.array,(cable_i,cable_frame,cable_y,cable_x))
    first_rays=np.array([[(np.array([x,y])-[640,282]).tolist()+[STATION.focal]
                    for y,x in zip((180,400),spec[FIRST])] for spec in specs])/STATION.focal
    se,re,te=early
    cloud2=cloud(2)[0]
    xyz=se*cloud2@re.T+te
    deck_f,deck_xyz,deck_xy=[],[],[]
    for f in ENTRY.frames:
        uv=ENTRY.project(f,cloud2)
        ids=np.flatnonzero(visible(uv))[::7]
        deck_f.extend([f-FIRST]*len(ids))
        deck_xyz.extend(xyz[ids])
        deck_xy.extend(uv[ids,:2])
    deck_f,deck_xyz,deck_xy=map(np.array,(deck_f,deck_xyz,deck_xy))
    lamp_frames=np.arange(2327,2361,2)-FIRST
    lamp_uv=np.array([old_extension.project(int(f+FIRST),lamp)[:2] for f in lamp_frames])
    def trial(params):
        motion=weights@params[:n].reshape(-1,6)
        c=base_c+motion[:,:3]
        q=base_q@Rotation.from_rotvec(np.deg2rad(motion[:,3:])).as_matrix()
        # Endpoints remain on the two measured launch-frame rays. Independent
        # depths let a slightly oblique cable point toward its vanishing point.
        z=130*np.exp(params[n:].reshape(len(specs),2))
        ends=c[0]+(first_rays*z[:,:,None])@q[0].T
        return c,q,ends,z,motion
    def project(x,c,q):
        eye=np.einsum('...i,...ij->...j',x-c,q)
        return STATION.focal*eye[...,:2]/eye[...,2:]+[640,282]
    def terms(params,report=False):
        c,q,ends,z,motion=trial(params)
        A=project(ends[cable_i,0],c[cable_frame],q[cable_frame])
        B=project(ends[cable_i,1],c[cable_frame],q[cable_frame])
        wires=A[:,0]+(cable_y-A[:,1])*(B[:,0]-A[:,0])/(B[:,1]-A[:,1])-cable_x
        deck=project(deck_xyz,c[deck_f],q[deck_f])-deck_xy
        lamps=project(lamp,c[lamp_frames],q[lamp_frames])-lamp_uv
        angular=Rotation.from_matrix(np.transpose(q[:-1],(0,2,1))@q[1:]).as_rotvec()
        if report:
            print('Cable |x| median/max',np.round([np.median(abs(wires)),max(abs(wires))],2),
                  '; truss projection median',round(np.median(np.linalg.norm(deck,axis=1)),2),
                  '; lamp median',round(np.median(np.linalg.norm(lamps,axis=1)),2))
        return np.r_[wires/1.25,deck.ravel()/5.,lamps.ravel()/2.8,
                     (np.diff(c,n=2,axis=0)/.14).ravel(),
                     (np.rad2deg(np.diff(angular,axis=0))/.18).ravel(),
                     (motion[:,:3]/7.).ravel(),(motion[:,3:]/5.).ravel(),
                     (np.log(z/130)/.60).ravel(),np.diff(np.log(z),axis=1).ravel()/.42]
    x=np.zeros(n+len(specs)*2)
    result=least_squares(terms,x,loss='soft_l1',f_scale=1.75,max_nfev=48,
                         xtol=2e-5,ftol=2e-5)
    terms(result.x,True)
    c,q,ends,_,_=trial(result.x)
    positions[:count]=c
    rotations[:count]=q
    return positions,rotations,ends


def entry_pan_residual(positions,rotations,wire):
    # Use two unsurveyed scan lines to recover short pans between the sparse
    # cable observations. The lamp is out of view during the largest entry shake.
    angles=[]
    for f in range(FIRST,2350):
        i=f-FIRST
        c,q=positions[i],rotations[i]
        xy=(wire-c)@q
        a,b=STATION.focal*xy[:,:2]/xy[:,2:]+[640,282]
        ray_offsets=[]
        for y in (221,352):
            predicted=a[0]+(y-a[1])*(b[0]-a[0])/(b[1]-a[1])
            ix=round(predicted)
            if ix<42 or ix>1237:
                continue
            profile=gray(f)[y-8:y+9,ix-39:ix+40].mean(axis=0)
            # The primary cable is the broad bright stripe. Isolate the crest
            # from the neighboring dim strands and fit its subpixel centre.
            cut=profile.min()+.70*np.ptp(profile)
            picks=np.flatnonzero(profile>=cut)
            if not len(picks) or np.ptp(profile)<18:
                continue
            clusters=np.split(picks,np.flatnonzero(np.diff(picks)>1)+1)
            segment=max(clusters,key=lambda g:np.sum(profile[g]-cut))
            observed=ix-39+np.average(segment,weights=profile[segment]-cut+.01)
            ray_offsets.append(np.arctan((predicted-640)/STATION.focal)-
                               np.arctan((observed-640)/STATION.focal))
        angles.append(np.median(ray_offsets) if ray_offsets else 0.)
    angles=gaussian_filter1d(angles,.60)
    for i,angle in enumerate(angles):
        mix=np.clip(min(i, len(angles)-1-i)/2,0,1)
        rotations[i]=rotations[i]@Rotation.from_rotvec([0,angle*mix,0]).as_matrix()


def describe(registration):
    s,r,t=registration
    return dict(scale=float(s),rotation=r.tolist(),translation=t.tolist())


def main():
    cv2.setNumThreads(3)
    station=station_registration()
    early=entry_registration()
    centres,rotations,ends=station_path(early)
    entry_pan_residual(centres,rotations,ends[0])
    s,r,t=station
    keys=[]
    for f,c,q in zip(FRAMES,centres,rotations):
        keys.append(dict(f=int(f),loc=(s*r@c+t).tolist(),
                         rot=Rotation.from_matrix(r@q@BLENDER_TO_CV).as_euler('xyz',degrees=True).tolist(),
                         lens=float(STATION.keys[2376]['lens']),interp='LINEAR'))
    se,re,te=early
    align={'station_to_world':describe(station),
           'entry_to_station':describe(early),
           'entry_to_world':describe((s*se,r@re,s*r@te+t)),
           'authored_depth_scale':s/2.65,
           'entry_strands_world':(s*ends@r.T+t).tolist()}
    for path,data in [('cam_fix.json',keys),('camera_alignment.json',align)]:
        (SHOT/path).write_text(json.dumps(data,indent=1),encoding='utf8')
    for i in [1,5,6,44,45,46,47,65,66,67,164]:
        delta=Rotation.from_matrix(rotations[i-1].T@rotations[i]).magnitude()*180/np.pi
        print(FIRST+i,round(delta,3),'degrees;',round(s*np.linalg.norm(centres[i]-centres[i-1]),3),'world units')


if __name__=='__main__':
    main()
