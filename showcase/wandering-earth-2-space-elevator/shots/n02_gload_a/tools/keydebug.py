import sys, os
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
sys.path.insert(0, r"D:\Craft\projects\shot-replica\shots\n02_gload_a")
import gload_scene as G
tr = G._load_track(r"D:\Craft\projects\shot-replica\shots\n02_gload_a\cmp\tile_track.json")
print("track len", len(tr), "first", tr[:4])
base = tr[0]
dist = 1.22; f_px = 40/36*1280
for f, x, y in tr[:4]:
    dx = x - base[1]; dy = y - base[2]
    print(f, "dxdy", round(dx,2), round(dy,2),
          "look", (round(0 - dx*dist/f_px,6), 0.0, round(-0.011 + dy*dist/f_px,6)))
