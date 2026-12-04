import sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy, sr
HERE=r"D:\Craft\projects\shot-replica\shots\l4_car01"
sc=sr.scene.reset("l4_car01")
cam=sr.cam.make("cam",lens=52.45)
sr.cam.set_keys(cam, sr.cam.load_keys(HERE+r"\cameras.json"))
for f in (2130,2150,2170,2191,2199,2200):
    sc.frame_set(f)
    print(f, sr.proj.project(cam,f,(0,0,0)))
