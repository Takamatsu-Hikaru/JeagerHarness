import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy, sr, json
cam=bpy.context.scene.camera
pts={'pxpy':(11.4,12.8,13.95),'pxny':(11.4,-12.8,13.95),'nxny':(-11.4,-12.8,13.95),'nxpy':(-11.4,12.8,13.95),
     'padc':(0,0,13.95),'fanC':(-40,-13.6,13.5),'sleeveA':(27.2,10.8,20.55)}
out={}
for fr in (829,870,930):
    out[fr]={k:[round(v,1) for v in sr.proj.project(cam,fr,P)[:2]] for k,P in pts.items()}
print('PROJ',json.dumps(out))
