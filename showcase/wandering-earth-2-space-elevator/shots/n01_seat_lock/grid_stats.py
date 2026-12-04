import cv2, numpy as np
f=254
ref=cv2.imread(f"shots/n01_seat_lock/ref/{f:04d}.jpg").astype(np.float32)
ren=cv2.imread(f"shots/n01_seat_lock/out/preview/{f:04d}.png")
ren=cv2.resize(ren,(ref.shape[1],ref.shape[0]),interpolation=cv2.INTER_CUBIC).astype(np.float32)
def L(im): return 0.114*im[:,:,0]+0.587*im[:,:,1]+0.299*im[:,:,2]
lr,ln=L(ref),L(ren); h,w=lr.shape
print("grid 4x8: ref / render (delta)")
for gy in range(4):
    row=[]
    for gx in range(8):
        x0,x1=int(gx*w/8),int((gx+1)*w/8); y0,y1=int(gy*h/4),int((gy+1)*h/4)
        a=lr[y0:y1,x0:x1].mean(); b=ln[y0:y1,x0:x1].mean()
        row.append(f"{a:5.1f}/{b:5.1f}")
    print(f"y{gy}: "+"  ".join(row))
