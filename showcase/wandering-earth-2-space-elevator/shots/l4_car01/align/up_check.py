import sys, json
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy, sr, numpy as np
for m in (0,1):
    sc=sr.scene.reset("l4_car01")
    cam=sr.cam.make("cam", lens=52.45)
    keys=sr.cam.load_keys(rf"D:\Craft\projects\shot-replica\shots\l4_car01\sfm\keys_{m}.json")
    sr.cam.set_keys(cam, keys)
    ups=[]; right=[]; fwd=[]
    for f in [k['f'] for k in keys]:
        sc.frame_set(f); bpy.context.view_layer.update()
        M=cam.matrix_world
        right.append(np.array(M.col[0][:3])); ups.append(np.array(M.col[1][:3])); fwd.append(np.array(M.col[2][:3]))
    ups=np.array(ups); fwd=np.array(fwd)
    print('model',m,'up mean',ups.mean(0).round(3),'norm',round(float(np.linalg.norm(ups.mean(0))),3),'std',ups.std(0).round(3))
    print('   up.fwd', (ups*fwd).sum(1).mean().round(3))
    # car centroid
    def read_points(path):
        with open(path,'rb') as s:
            h=[]
            for line in s:
                h.append(line.decode('ascii').strip())
                if h[-1]=='end_header': break
            n=int(h[2].split()[-1])
            return np.fromfile(s,dtype=[("xyz","<f4",(3,)),("rgb","u1",(3,))])["xyz"].astype(float)
    p=read_points(rf"D:\Craft\projects\shot-replica\shots\l4_car01\sfm\points_{m}.ply"); c=p.mean(0)
    for f in ([2285,2300,2222] if m==0 else [2170,2192]):
        k=min(keys,key=lambda q:abs(q['f']-f)); f=k['f']
        # camera world loc at frame
        sc.frame_set(f); bpy.context.view_layer.update()
        loc=np.array(cam.matrix_world.translation)
        print('   frame',f,'cam-carcentroid units',round(float(np.linalg.norm(loc-c)),1))
