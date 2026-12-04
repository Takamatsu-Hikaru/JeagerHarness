import sys, json, os
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy, sr
HERE=r"D:\Craft\projects\shot-replica\shots\l4_car01"
base=json.load(open(HERE+r"\align\fit_side.json"))
variants={
 'A': dict(dz=-20, s=base['scale']),
 'B': dict(dz=-20, s=0.90),
 'C': dict(dz=0, s=1.0),
 'D': dict(dz=-35, s=0.85),
}
for name,v in variants.items():
    sc=sr.scene.reset("l4_car01"); sr.scene.quality("preview")
    t=list(base['t']); t[2]+=v['dz']
    root=sr.asset.load("car", loc=tuple(t), rot=tuple(base['euler_b']), scale=v['s'])
    cam=sr.cam.make("cam",lens=52.45)
    keys=sr.cam.load_keys(HERE+r"\sfm\keys_0.json"); sr.cam.set_keys(cam,keys)
    sr.look.space(sc,sun_rot_deg=(40,0,-40),key=5)
    od=HERE+rf"\align\var{name}"; os.makedirs(od,exist_ok=True)
    for f in (2222,2250,2285,2300):
        sc.frame_set(f); sc.render.filepath=od+rf"\{f:04d}.png"; bpy.ops.render.render(write_still=True)
print("done")
