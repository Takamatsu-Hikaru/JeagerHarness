import cv2, numpy as np, os
S=r"D:\Craft\projects\shot-replica\shots\n01_seat_lock"
im=cv2.imread(S+r"\ref\0254.jpg")
im=cv2.resize(im,(2560,1128),interpolation=cv2.INTER_CUBIC)
for i in range(0,101,2):
    x=int(i/100*2560); y=int(i/100*1128)
    col=(0,90,0) if i%10 else (0,220,0)
    cv2.line(im,(x,0),(x,1127),col,1)
    cv2.line(im,(0,y),(2559,y),col,1)
for i in range(0,101,10):
    for (x,y,tx,ty) in ((int(i/100*2560),24,int(i/100*2560)+4,20),(4,int(i/100*1128),6,int(i/100*1128)-4)):
        cv2.putText(im,f"{i/100:.2f}",(tx,ty),cv2.FONT_HERSHEY_SIMPLEX,0.55,(0,255,0),1,cv2.LINE_AA)
cv2.imwrite(S+r"\analysis\r3_grid_ref254.png", im[:, 1200:2560])
cv2.imwrite(S+r"\analysis\r3_grid_ref254_L.png", im[:, 0:1360])
cv2.imwrite(S+r"\analysis\r3_grid_ref254_M.png", im[:, 620:1980])
print("ok")
