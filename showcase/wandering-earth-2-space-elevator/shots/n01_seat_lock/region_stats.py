import cv2, numpy as np
f=254
ref=cv2.imread(f"shots/n01_seat_lock/ref/{f:04d}.jpg").astype(np.float32)
ren=cv2.imread(f"shots/n01_seat_lock/out/preview/{f:04d}.png")
ren=cv2.resize(ren,(ref.shape[1],ref.shape[0]),interpolation=cv2.INTER_CUBIC).astype(np.float32)
def L(im): return 0.114*im[:,:,0]+0.587*im[:,:,1]+0.299*im[:,:,2]
lr,ln=L(ref),L(ren)
h,w=lr.shape
regions={
 "right_block":(0.63,0.79,0.10,0.45),
 "right_arm":(0.76,0.90,0.45,0.70),
 "left_block":(0.38,0.53,0.10,0.45),
 "left_arm":(0.28,0.40,0.50,0.75),
 "strap":(0.00,0.14,0.10,0.90),
 "gap":(0.545,0.60,0.05,0.75),
 "lowerbg":(0.55,0.68,0.60,0.85),
 "far_right":(0.90,1.0,0.0,0.30),
 "top_center":(0.25,0.55,0.0,0.15),
}
for n,(x0,x1,y0,y1) in regions.items():
    a=lr[int(y0*h):int(y1*h),int(x0*w):int(x1*w)]
    b=ln[int(y0*h):int(y1*h),int(x0*w):int(x1*w)]
    print(f"{n:12s} ref {a.mean():6.1f}  render {b.mean():6.1f}")
