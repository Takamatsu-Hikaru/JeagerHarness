import cv2, numpy as np, os
D="shots/n01_seat_lock/ref"
print("frame  sharp_all sharp_housing sharp_left sharp_bg")
for f in range(204,255):
    im=cv2.imread(os.path.join(D,f"{f:04d}.jpg"))
    g=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY).astype(np.float32)
    h,w=g.shape
    def sh(x0,x1,y0,y1):
        c=g[int(y0*h):int(y1*h), int(x0*w):int(x1*w)]
        return cv2.Laplacian(c,cv2.CV_32F).var()
    print(f"{f:4d} {sh(.05,.95,.05,.95):9.2f} {sh(.6,.95,.05,.85):9.2f} {sh(.28,.55,.05,.85):9.2f} {sh(.4,.62,.2,.7):9.2f}")
