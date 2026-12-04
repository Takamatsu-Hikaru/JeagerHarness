import sys, os
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy, sr, cv2, numpy as np
sc=bpy.context.scene; cam=sc.camera
os.chdir(r"D:\Craft\projects\shot-replica")
for fr in (829,870,930):
    p=f"shots/x07_topdown/out/preview/{fr:04d}.png"
    im=cv2.imread(p); im=cv2.resize(im,(1280,564),interpolation=cv2.INTER_CUBIC)
    pts={'pxpy':(11.4,12.8,13.95),'pxny':(11.4,-12.8,13.95),'nxny':(-11.4,-12.8,13.95),'nxpy':(-11.4,12.8,13.95)}
    for k,P in pts.items():
        u,v,d=sr.proj.project(cam,fr,P)
        cv2.circle(im,(int(u),int(v)),10,(0,0,255),-1)
        cv2.putText(im,k,(int(u)+12,int(v)+5),cv2.FONT_HERSHEY_SIMPLEX,0.6,(0,0,255),2)
    cv2.imwrite(f"shots/x07_topdown/tools/proj_{fr}.png",im)
print('done')
