import sys, json
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy, sr
HERE=r"D:\Craft\projects\shot-replica\shots\l4_car01"
d=json.load(open(HERE+r"\align\fit_up.json"))
sc=sr.scene.reset("l4_car01")
root=sr.asset.load("car", loc=tuple(d['t']), rot=tuple(d['euler_b']), scale=d['scale'])
cam=sr.cam.make("cam",lens=52.45)
keys=sr.cam.load_keys(HERE+r"\sfm\keys_0.json"); sr.cam.set_keys(cam,keys)
bpy.context.view_layer.update()
print("root", root.matrix_world)
for name in ["anchor:car.plate_sev.centre.001","anchor:car.pad.UEG.001","anchor:car.pod_A.n02.001"]:
    ob=bpy.data.objects.get(name)
    print(name, ob.matrix_world.translation if ob else None)
    if ob:
        print("  proj", sr.proj.project(cam, 2300, ob.matrix_world.translation))
        print("  proj2222", sr.proj.project(cam, 2222, ob.matrix_world.translation))
print("done")
