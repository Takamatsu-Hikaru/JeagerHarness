"""Reconstruct and animate the EVA carriers in the model-0 camera coordinates."""
from pathlib import Path
import json, cv2
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.spatial.transform import Rotation, Slerp
from solve_space import Camera,SHOT
from subject_marks import CASES,SUITS,BENDS,TRACE_FRAMES
from feature_details import BAND,SOCKET,GRIP
CAM=Camera()
FRAMES=np.arange(2310,2475)
CORNERS=np.float64([[-1,-.5,.5],[1,-.5,.5],[1,.5,.5],[-1,-.5,-.5],[1,-.5,-.5],[1,.5,-.5]])
CASE_H=12.
BODY_H=48.
def curve(keys,values,f):
    return PchipInterpolator(keys,values,axis=0)(np.clip(f,keys[0],keys[-1]))
def anim(d):
    ks=sorted(d);return curve(ks,[d[k] for k in ks],FRAMES)
def unit(v):return v/np.linalg.norm(v)
def publish(obj,path):path.write_text(json.dumps(obj,indent=1),encoding='utf8')
def pack(T,R):
    return [*[round(float(a),6) for a in T],*[round(float(a),8) for a in Rotation.from_matrix(R).as_quat()]]
def case_motion(d):
    ks=sorted(d);rot=[]; eyes=[]
    for f in ks:
        # Iterative square-box fit on both visible faces. Side doors share a real centre seam.
        _,r,t=cv2.solvePnP(CORNERS*CASE_H,np.float64(d[f]),CAM.K,None,flags=cv2.SOLVEPNP_ITERATIVE)
        R=cv2.Rodrigues(r)[0]
        if t[2,0]<0:
            _,r,t=cv2.solvePnP(CORNERS*CASE_H,np.float64(d[f]),CAM.K,None,flags=cv2.SOLVEPNP_SQPNP)
            R=cv2.Rodrigues(r)[0]
        rot.append(R);eyes.append(t.ravel())
    R=Slerp(ks,Rotation.from_matrix(rot))(np.clip(FRAMES,ks[0],ks[-1])).as_matrix()
    T=curve(ks,eyes,FRAMES)
    return [pack(c+q@t,q@r) for f,t,r in zip(FRAMES,T,R) for c,q in [CAM.pose(f)]]
def suit_motion(name,d):
    ks=sorted(d); h=np.array(d[ks[0]][0])
    uv=curve(ks,[np.r_[d[f][0],d[f][1],d[f][2]] for f in ks],FRAMES)
    poses=[]
    for f,(x,y,hx,hy,yaw) in zip(FRAMES,uv):
        C,Q=CAM.pose(f)
        # The subject solve changes orientation at 2355. The visible soles establish
        # a continuous below-to-side viewing angle independently of that gauge.
        if name=='near': uz=np.interp(f,[2310,2340,2366,2380,2400,2424],[.75,.75,.64,.47,.38,.17])
        else: uz=np.interp(f,[2310,2390,2430,2452,2474],[.34,.34,.40,.32,.14])
        u_cam=np.array([0.,-np.sqrt(1-uz*uz),uz])
        slope=(hy-282)/CAM.focal
        df=BODY_H*(u_cam[1]-slope*u_cam[2])/((hy-y)/CAM.focal)
        # The silhouette has both a backwards lean and perspective convergence.
        # Solve the rays of the sole and crown exactly, then normalize their physical separation.
        if name=='near' and f<2376:
            df=np.interp(f,[2310,2340,2366,2376],[150.,147.,138.,127.])
            base=CAM.unproject(f,(x,y),df)
            target=Q@u_cam
            target=unit(target+.035*Q[:,0])
            head=base+BODY_H*target
            hx,hy=CAM.project(f,head)[:2]
            u_cam=Q.T@target
        if name!='near' and f<2376:
            df=max(df,390.)
            head=CAM.unproject(f,(x,y),df)+BODY_H*(Q@u_cam);hx,hy=CAM.project(f,head)[:2]
        base=CAM.unproject(f,(x,y),df)
        head=CAM.unproject(f,(hx,hy),df+BODY_H*u_cam[2])
        factor=BODY_H/np.linalg.norm(head-base);base=C+(base-C)*factor
        up=unit(head-C-(base-C)/factor)
        front=unit(C-base);front=unit(front-up*up.dot(front))
        front=Rotation.from_rotvec(np.radians(yaw)*up).apply(front)
        back=-front;right=np.cross(back,up);poses.append(pack(base,np.stack([right,back,up],axis=1)))
    return poses
def row(p):
    return [int(round(float(x))) for x in p]
def mark_frames():
    rail=json.loads((SHOT/'rail_lines.json').read_text(encoding='utf8'))
    records=rail['frames']
    for f in TRACE_FRAMES:
        rec=records.setdefault(str(f),{'anchors':{},'lines':{}})
        a,lines=rec['anchors'],rec['lines']
        def line(n,k,p):lines[n]={'kind':k,'pts':[row(v) for v in p]}
        for n,data in CASES.items():
            if f not in data:continue
            ul,ut,ur,ll,lt,lr=np.array(data[f])
            pref='locker_'+n
            if min(ut[1],lt[1])>564:continue
            for tag,pt in [('ridge',ut),('toe',lt)]:
                if 0<=pt[0]<1280 and 0<=pt[1]<564:a[pref+'.'+tag]=row(pt)
            pts=[pt for pt in [ul,ut,ur,lr,lt,ll,ul] if pt[1]>=0]
            line(pref+'.shell','silhouette',pts)
            line(pref+'.endcap','fold',[ut,lt])
            line(pref+'.door_joint','seam',[(ul+ut)/2,(ll+lt)/2])
            if f in BENDS[n]:
                line(pref+'.strap','silhouette',[ll,BENDS[n][f]])
        for n in ('near','follow'):
            if n=='near' and not 2340<=f<=2400 or n=='follow' and not 2430<=f:continue
            ks=sorted(SUITS[n]); i=f-2310
            v=curve(ks,[np.r_[SUITS[n][k][0],SUITS[n][k][1]] for k in ks],f)
            boot,crown=v[:2],v[2:]
            a['suit_'+n+'.sole']=row(boot)
            if crown[1]>=0:a['suit_'+n+'.crown']=row(crown)
            if f in BAND:line('suit_'+n+'.thigh_id','paint',BAND[f])
        if f in GRIP:line('manipulator.release','fold',GRIP[f])
        if f==2380:line('locker_near.pull_cup','step',SOCKET)
    rail.setdefault('parts',{}).update({'lockers':'Two-door case, paired hinges and socket insets. End seam sets the box orientation and separates the single access plate. Strap follows the outer return arc.','suits':'Crown and boot datum set the standing body axis and rig scale. Operator faces the camera below the rail, then turns side-on.'})
    rail.setdefault('ratios',[]).extend(['Each double door spans two approximately square panels.','In frame 2380, the visible near case spans 260 pixels, roughly 0.20 of the frame.'])
    publish(rail,SHOT/'LINES.json')
if __name__=='__main__':
    poses={'case_'+k:case_motion(v) for k,v in CASES.items()}
    poses.update({'suit_'+k:suit_motion(k,v) for k,v in SUITS.items()})
    publish(poses,SHOT/'tools/subject_poses.json');mark_frames()
    # Measure each marked stripe on the visible thigh plane of its reconstructed rider.
    heights=[]
    for f,pts in BAND.items():
        n='near' if f<=2400 else 'follow'
        pose=np.array(poses['suit_'+n][f-2310]);r=Rotation.from_quat(pose[3:]).as_matrix()
        cam_c,_=CAM.pose(f);uv=np.mean(pts,axis=0);ray=CAM.unproject(f,uv,1)-cam_c
        plane=pose[:3]-r[:,1]*BODY_H*.055
        if abs(ray@r[:,1])<.28:continue
        world=cam_c+ray*((plane-cam_c)@r[:,1])/(ray@r[:,1])
        heights.append(float((world-pose[:3])@r[:,2]/BODY_H))
    corners=np.float32(CASES['near'][2380])[[0,1,4,3]]
    H=cv2.getPerspectiveTransform(corners,np.float32([[0,1],[2,1],[2,0],[0,0]]))
    cut=cv2.perspectiveTransform(np.float32(SOCKET)[None],H)[0]
    publish({'band_height':float(np.median(heights)),'cup_width_height':np.ptp(cut,axis=0).tolist()},SHOT/'tools/detail_dimensions.json')