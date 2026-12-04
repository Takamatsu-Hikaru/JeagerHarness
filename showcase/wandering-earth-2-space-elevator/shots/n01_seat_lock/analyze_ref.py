import cv2, numpy as np, os
D = "shots/n01_seat_lock/ref"
# crop LED areas and emblems around left/right housings for frames 230-245, upscaled
for f in range(228,246):
    im = cv2.imread(os.path.join(D, f"{f:04d}.jpg"))
    h,w = im.shape[:2]
    # left LED region approx x .24-.42, y .48-.80 ; right x .72-.88 y .48-.72
    a = im[int(.46*h):int(.82*h), int(.22*w):int(.44*w)]
    b = im[int(.44*h):int(.76*h), int(.70*w):int(.90*w)]
    a = cv2.resize(a, None, fx=4, fy=4, interpolation=cv2.INTER_NEAREST)
    b = cv2.resize(b, None, fx=4, fy=4, interpolation=cv2.INTER_NEAREST)
    cv2.putText(a, str(f), (10,40), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0,255,0), 2)
    H=max(a.shape[0],b.shape[0])
    a=cv2.copyMakeBorder(a,0,H-a.shape[0],0,0,cv2.BORDER_CONSTANT,value=(0,0,0))
    b=cv2.copyMakeBorder(b,0,H-b.shape[0],0,0,cv2.BORDER_CONSTANT,value=(0,0,0))
    sheet = np.hstack([a, np.full((H,20,3),255,np.uint8), b])
    os.makedirs("shots/n01_seat_lock/analysis", exist_ok=True)
    cv2.imwrite(f"shots/n01_seat_lock/analysis/led_{f:04d}.jpg", sheet)
# per-frame luminance stats + red excess in LED regions
print("frame meanL  ledLx  ledRx  redL  redR")
for f in range(204,255):
    im = cv2.imread(os.path.join(D, f"{f:04d}.jpg")).astype(np.float32)
    L = (0.114*im[:,:,0]+0.587*im[:,:,1]+0.299*im[:,:,2])
    h,w = L.shape
    lreg = im[int(.50*h):int(.72*h), int(.26*w):int(.40*w)]
    rreg = im[int(.50*h):int(.68*h), int(.74*w):int(.86*w)]
    # BGR: red channel = :,:,2
    print(f"{f:4d} {L.mean():7.2f} {lreg[:,:,2].mean():7.1f} {rreg[:,:,2].mean():7.1f}  {lreg[:,:,2].mean()-lreg[:,:,1].mean():6.1f} {rreg[:,:,2].mean()-rreg[:,:,1].mean():6.1f}")
