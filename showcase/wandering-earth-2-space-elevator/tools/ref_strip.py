"""Reference-vs-ours strip. usage: python tools/ref_strip.py "shot:frame;shot:frame;..." out.jpg  (top: film, bottom: ours, 4 per row)"""
import sys, cv2, numpy as np
ROOT="D:/Craft/projects/shot-replica"
cap=cv2.VideoCapture(f"{ROOT}/ref/source.mp4")
def ref(f):
    cap.set(cv2.CAP_PROP_POS_FRAMES,f); ok,im=cap.read(); return im
def ours(s,f):
    im=cv2.imread(f"{ROOT}/shots/{s}/out/final_graded/{f:04d}.png")
    return im if im is not None else cv2.imread(f"{ROOT}/shots/{s}/out/final/{f:04d}.png")
spec=sys.argv[1]; out=sys.argv[2]
cols=[]
for item in spec.split(";"):
    s,f=item.split(":"); f=int(f)
    a=cv2.resize(ref(f),(400,176)); b=cv2.resize(ours(s,f),(400,176))
    for im,t in ((a,f"ref {f}"),(b,f"ours {s} {f}")):
        cv2.putText(im,t,(5,16),cv2.FONT_HERSHEY_SIMPLEX,0.45,(0,255,255),1)
    cols.append(np.vstack([a,b]))
rows=[np.hstack(cols[i:i+4]) for i in range(0,len(cols),4)]
w=max(r.shape[1] for r in rows); rows=[np.pad(r,((0,4),(0,w-r.shape[1]),(0,0))) for r in rows]
cv2.imwrite(out,np.vstack(rows),[cv2.IMWRITE_JPEG_QUALITY,85]); print(out)
