import cv2, numpy as np, os
D="shots/n01_seat_lock/ref"; O="shots/n01_seat_lock/analysis"
im=cv2.imread(os.path.join(D,"0250.jpg")); h,w=im.shape[:2]
def crop(name,x0,x1,y0,y1,scale=2.0):
    c=im[int(y0*h):int(y1*h), int(x0*w):int(x1*w)]
    c=cv2.resize(c,None,fx=scale,fy=scale,interpolation=cv2.INTER_CUBIC)
    # brighten for study
    c2=np.clip(c.astype(np.float32)*2.2,0,255).astype(np.uint8)
    cv2.imwrite(f"{O}/{name}.jpg", np.vstack([c,c2]))
crop("crop_lefthousing",.26,.56,0,1,2.0)
crop("crop_righthousing",.55,.95,0,1,2.0)
crop("crop_gap",.48,.63,0,1,3.0)
crop("crop_leftedge",0,.30,0,1,2.0)
# left emblem at 254
im2=cv2.imread(os.path.join(D,"0254.jpg"))
c=im2[int(.0*h):int(.30*h), int(.33*w):int(.53*w)]
c=cv2.resize(c,None,fx=6,fy=6,interpolation=cv2.INTER_NEAREST)
cv2.imwrite(f"{O}/crop_leftemblem254.jpg", c)
# right emblem at 254
c=im2[int(.0*h):int(.30*h), int(.60*w):int(.73*w)]
c=cv2.resize(c,None,fx=6,fy=6,interpolation=cv2.INTER_NEAREST)
cv2.imwrite(f"{O}/crop_rightemblem254.jpg", c)
print("ok")
