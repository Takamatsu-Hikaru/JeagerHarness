import cv2, numpy as np, os
S=r"D:/Craft/projects/shot-replica/shots/n01_seat_lock"
for f in (214,224,230,237,244,250,254):
    row=[]
    for tag,p in (("ref",os.path.join(S,"ref","%04d.jpg"%f)),("ours",os.path.join(S,"out","final","%04d.png"%f))):
        im=cv2.imread(p)
        if im is None: row.append(f"{tag}: none"); continue
        g=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY)
        reg=g[int(.10*564):int(.16*564), int(.40*1280):int(.445*1280)]
        row.append(f"{tag} p50 {np.median(reg):.0f} p95 {np.percentile(reg,95):.0f} max {reg.max()}")
    print(f, " | ".join(row))
