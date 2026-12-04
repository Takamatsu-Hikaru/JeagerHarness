"""Feature correspondences on supplied video, diagnostic only (not ground truth).

The fixed shell and moving locomotive get separate robust image transforms.
The projective fixed point estimates a visible pivot; inspect inliers before use.
"""
from pathlib import Path
import cv2,numpy as np,json,sys

root=Path(sys.argv[1]);a=cv2.imread(str(root/'frame_041.png'));b=cv2.imread(str(root/'frame_001.png'))
sift=cv2.SIFT_create(nfeatures=6000,contrastThreshold=.015)
ka,da=sift.detectAndCompute(a,None);kb,db=sift.detectAndCompute(b,None)
report={};Hs={}
for name,rect,rectb in [('moving',(430,140,1040,490),(650,140,1040,720)),('fixed',(470,0,1279,160),(470,0,1279,170))]:
    def inside(p,r):return r[0]<p[0]<r[2] and r[1]<p[1]<r[3]
    ia=[i for i,k in enumerate(ka) if inside(k.pt,rect)];ib=[i for i,k in enumerate(kb) if inside(k.pt,rectb)]
    raw=cv2.BFMatcher().knnMatch(da[ia],db[ib],k=2)
    mm=[cv2.DMatch(ia[m.queryIdx],ib[m.trainIdx],m.distance) for m,n in raw if m.distance<.86*n.distance]
    p=np.float32([ka[m.queryIdx].pt for m in mm]);q=np.float32([kb[m.trainIdx].pt for m in mm])
    H,mask=cv2.findHomography(p,q,cv2.RANSAC,4.)
    if H is None:raise RuntimeError(name+' insufficient matches')
    mask=mask.ravel().astype(bool);Hs[name]=H
    report[name]={'inliers':int(mask.sum()),'H':H.tolist(),'source':p[mask].tolist(),'target':q[mask].tolist()}
    affine,am=cv2.estimateAffinePartial2D(p,q,method=cv2.RANSAC,ransacReprojThreshold=7)
    if affine is not None:
        report[name]['similarity']=affine.tolist();report[name]['similarity_inliers']=int(am.sum())
    canvas=cv2.drawMatches(a,ka,b,kb,[m for m,ok in zip(mm,mask) if ok],None,flags=2)
    cv2.imwrite(str(root/(name+'-matches.png')),canvas)
relative=np.linalg.inv(Hs['fixed'])@Hs['moving']
values,vectors=np.linalg.eig(relative)
candidates=[]
for j in range(3):
    v=vectors[:,j]
    if abs(v[2])>1e-5 and np.max(np.abs(v.imag))<.001:
        candidates.append((v[:2]/v[2]).real.tolist())
report['fixed_point_candidates_source_px']=candidates
if all('similarity' in report[n] for n in ('fixed','moving')):
    F=np.vstack([report['fixed']['similarity'],[0,0,1]]);M=np.vstack([report['moving']['similarity'],[0,0,1]])
    R=np.linalg.inv(F)@M
    report['similarity_pivot_source_px']=np.linalg.solve(np.eye(2)-R[:2,:2],R[:2,2]).tolist()
(root/'feature-tracking.json').write_text(json.dumps(report,indent=2),encoding='utf8')
print(json.dumps(report,indent=2))
