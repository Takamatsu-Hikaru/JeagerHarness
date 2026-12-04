import cv2, numpy as np, os
D="shots/n01_seat_lock/ref"
def sheet(frames, out, scale=0.5):
    ims=[]
    for f in frames:
        im=cv2.imread(os.path.join(D,f"{f:04d}.jpg"))
        im=cv2.resize(im,None,fx=scale,fy=scale)
        cv2.putText(im,str(f),(8,28),cv2.FONT_HERSHEY_SIMPLEX,0.9,(0,255,0),2)
        ims.append(im)
    rows=[np.hstack(ims[i:i+3]) for i in range(0,len(ims),3)]
    W=max(r.shape[1] for r in rows)
    rows=[cv2.copyMakeBorder(r,0,0,0,W-r.shape[1],cv2.BORDER_CONSTANT,value=(40,40,40)) for r in rows]
    cv2.imwrite(out,np.vstack(rows))
sheet([204,206,208,210,212,214,216,218,220], "shots/n01_seat_lock/analysis/sheet_early.jpg")
sheet([222,224,226,228,230,234,238,244,254], "shots/n01_seat_lock/analysis/sheet_late.jpg")
