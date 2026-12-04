"""Recover rigid station dimensions from traced feature boundaries and the two registered SfM components."""
import json, sys
from pathlib import Path
from functools import lru_cache
import numpy as np, cv2
from scipy.spatial.transform import Rotation
from scipy.optimize import least_squares
from scipy.spatial import cKDTree
SHOT=Path(__file__).resolve().parent
ROOT=SHOT.parents[1]
sys.path.insert(0,str(ROOT))
from tools.sfm_scaffold import _read_points
cv2.setNumThreads(2)
K={}
for i in range(2):
    for k in json.loads((SHOT/'sfm'/f'dense_{i}.json').read_text()):
        f=k['f']; K[f]=(np.array(k['loc']),Rotation.from_euler('xyz',k['rot'],degrees=True).as_matrix()@np.diag([1,-1,-1]),k['lens']*1280/36)
@lru_cache(maxsize=60)
def gray(f):
    return cv2.imread(str(SHOT/'ref'/f'{f}.jpg'),0)
def project(f,x):
    c,r,fx=K[f]; q=(x-c)@r
    return q[:,:2]*fx/q[:,2,None]+[640,282]
def depth(f,x):
    c,r,fx=K[f]; return ((x-c)@r)[:,2]
def rays(f,p):
    c,r,fx=K[f]; d=np.c_[(np.array(p)-[640,282])/fx,np.ones(len(p))]@r.T
    return d/np.linalg.norm(d,axis=1)[:,None]
def track(f0,points,last):
    """Follow marked features in both directions and stop at a failed forward/backward match."""
    xy=np.float32(points).reshape(-1,1,2); history={f0:xy.reshape(-1,2).copy()}
    valid=np.ones(len(xy),bool)
    step=1 if last>f0 else -1
    for f in range(f0+step,last+step,step):
        args=dict(winSize=(19,19),maxLevel=3,criteria=(3,32,.015))
        nex,st,_=cv2.calcOpticalFlowPyrLK(gray(f-step),gray(f),xy,None,**args)
        back,st2,_=cv2.calcOpticalFlowPyrLK(gray(f),gray(f-step),nex,None,**args)
        valid&=(np.linalg.norm((back-xy).reshape(-1,2),axis=1)<1.5)&st.ravel().astype(bool)&st2.ravel().astype(bool)
        valid&=(nex[:,0,0]>5)&(nex[:,0,0]<1274)&(nex[:,0,1]>5)&(nex[:,0,1]<552)
        clean=nex.reshape(-1,2).copy(); clean[~valid]=np.nan; history[f]=clean; xy=nex
    return history
def reconstruct(f0,points,ends,cloud):
    tracks=track(f0,points,ends[0])|track(f0,points,ends[1]); pts=[]
    c0,_,_=K[f0]; dr=rays(f0,points)
    uv=project(f0,cloud); z=depth(f0,cloud); ok=z>1
    tree=cKDTree(uv[ok]); sid=np.flatnonzero(ok)
    for i,p in enumerate(points):
        ff=[f for f,xy in tracks.items() if np.isfinite(xy[i]).all()]
        dd=np.array([rays(f,[tracks[f][i]])[0] for f in ff]); cc=np.array([K[f][0] for f in ff])
        if len(ff)>=4:
            n=np.eye(3)-dd[:,:,None]*dd[:,None,:]; xx=np.linalg.lstsq(np.sum(n,axis=0),np.einsum('nij,nj->i',n,cc),rcond=None)[0]
        else: xx=np.array([np.nan]*3)
        dz,ids=tree.query(p,k=9); typical=np.median(depth(f0,cloud[sid[ids]]))
        if not np.isfinite(xx).all() or np.linalg.norm(xx-c0)<.45*typical or np.linalg.norm(xx-c0)>2.2*typical:
            xx=c0+dr[i]*typical/(dr[i]@K[f0][1][:,2])
        pts.append(xx)
    return np.array(pts),tracks
# Real marks: perimeter chords are the outer rail, the inner lip is a different depth/diameter.
MARKS={
 'pass':(1898,(1880,1914),{
 'outer':[(402,380),(432,286),(483,206),(549,142),(634,92),(713,71),(788,76),(851,95),(913,126),(969,184),(1006,244),(1029,327),(1030,420),(1010,514)],
 'inner':[(517,480),(531,329),(595,251),(680,207),(784,199),(865,250),(920,332),(933,420),(913,484)],
 'rib':[(945,428),(1007,425)]}),
 'star':(1940,(1928,1964),{
 'outer':[(628,180),(634,161),(651,145),(672,143),(694,151),(724,175),(741,204),(748,233),(733,260),(706,281),(681,288),(661,283),(644,264),(630,239)],
 'star_bridge':[(640,268),(735,242)],'hub':[(675,222),(685,214)]}),
 'cage':(1856,(1846,1865),{
 'bay_right':[(858,29),(983,48),(1092,184),(1080,304)],
 'bay_left':[(217,246),(240,178),(354,108),(385,117)],
 'arch':[(354,512),(405,371),(525,252),(681,201),(800,225),(921,300),(1004,420),(1033,544)],
 'inner_arch':[(448,346),(482,417),(542,478),(643,510),(760,485),(831,416),(851,347)]}),
}
def ell_fit(f,pts,world,outer):
    # Fit a projected unit circle. Two opposing 3-D plane seeds resolve the silhouette's
    # normal ambiguity using the multi-view recovered points, including the rim thickness.
    uv=np.array(pts); el=cv2.fitEllipse(np.float32(uv))
    (x,y),(a,b),angle=el
    z=np.median(depth(f,world)); c,rt,fx=K[f]
    center=c+rt@np.array([(x-640)*z/fx,(y-282)*z/fx,z])
    radius=z*max(a,b)/(2*fx); t=np.linspace(0,2*np.pi,220,endpoint=False); cir=np.c_[np.cos(t),np.sin(t),np.zeros(len(t))]
    axis=Rotation.from_rotvec(rt[:,2]*np.deg2rad(angle+90)).as_matrix()@rt
    def curve(v):
        return (Rotation.from_rotvec(v[3:6]).as_matrix()@cir.T).T * np.exp(v[6])+v[:3]
    def loss(v):
        xx=curve(v); projected=project(f,xx); dist=cKDTree(projected).query(uv)[0]
        worlddist=cKDTree(xx).query(world)[0]*fx/z
        return np.r_[dist,worlddist*.35]
    candidates=[]
    for flip in (-1,1):
        tilt=flip*np.arccos(min(a,b)/max(a,b))
        rot=axis@Rotation.from_rotvec([tilt,0,0]).as_matrix()
        v=np.r_[center,Rotation.from_matrix(rot).as_rotvec(),np.log(radius)]
        fit=least_squares(loss,v,loss='soft_l1',f_scale=3,max_nfev=180)
        candidates.append((np.mean(np.abs(loss(fit.x))),fit.x))
    error,v=min(candidates,key=lambda pair:pair[0])
    print('ellipse',f,el,'residual',error,'radius',np.exp(v[6]),'center',v[:3])
    return dict(center=v[:3].tolist(),rotation=Rotation.from_rotvec(v[3:6]).as_matrix().tolist(),radius=float(np.exp(v[6])))
def main():
    doc={'shot':'l2_ring_sep','frames':{},'parts':{},'ratios':[]}; geom={}
    for name,(f,ends,lines) in MARKS.items():
        points=sum(lines.values(),[]); ci=int(f>=1924); cloud=_read_points(SHOT/'sfm'/f'points_{ci}.ply')['xyz']
        xx,hist=reconstruct(f,points,ends,cloud)
        ref_frames={'pass':[1888,1898,1908],'cage':[1848,1856],'star':[1940,1958]}[name]
        start=0; structure={}
        for n,pp in lines.items():
            count=len(pp); world=xx[start:start+count]; structure[n]=world.tolist()
            for ff in ref_frames:
                entry=doc['frames'].setdefault(str(ff),{'anchors':{},'lines':{}})
                xy=hist[ff][start:start+count]
                keep=np.where(np.isfinite(xy).all(axis=1))[0]
                if len(keep)>=2:
                    entry['lines'][f'{name}.{n}']={'kind':'silhouette' if n in ('outer','arch') else 'fold','pts':np.rint(xy[keep]).astype(int).tolist()}
                idx={'outer':6,'rib':0,'bay_right':2,'bay_left':2,'star_bridge':0,'hub':1}.get(n)
                if idx is not None and idx in keep:
                    entry['anchors'][f'{name}.{n}.{idx}']=np.rint(xy[idx]).astype(int).tolist()
            start+=count
        if name!='cage': structure['ring']=ell_fit(f,lines['outer'],xx[:len(lines['outer'])],True)
        geom[name]=structure
    doc['parts']={'pass':{'shape':'deep concentric rail pair; thin diagonal gussets across open bays'},'star':{'shape':'tilted polygonal space truss; cross-bar below a small central fitting'},'cage':{'shape':'heavy nested hoops; raised angular docking collars on opposite sides'},'car':{'shape':'shared SEV-02; recessed twin outlets on corner pods'}}
    doc['ratios']=['1898 outer-to-inner clearance is ~0.16 of the projected radius near the right rail','1940 far ring width is ~0.096 of frame width','1856 each docking hood stands above the nearest curved chord by about one bay depth']
    # Visible opening markers are also shared with l1. Absence of a mark through shadows does not establish a new part.
    doc['frames']['1758']={'lines':{'car.pod_face':{'kind':'silhouette','pts':[[213,208],[207,113],[231,87],[306,98],[364,120]]},'car.pod_bay':{'kind':'step','pts':[[297,202],[301,137],[353,150]]}},'anchors':{'car.pod_A.n02':[264,116],'car.gate.emblem':[589,158],'car.pod_B.n02':[917,97]}}
    (SHOT/'LINES.json').write_text(json.dumps(doc,indent=1))
    (SHOT/'layout_r2.json').write_text(json.dumps(geom,indent=1))
if __name__=='__main__':main()
