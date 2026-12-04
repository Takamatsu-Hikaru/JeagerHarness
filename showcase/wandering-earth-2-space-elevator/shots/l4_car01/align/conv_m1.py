import sys, json, math
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy
from mathutils import Euler, Matrix, Vector
HERE=r"D:\Craft\projects\shot-replica\shots\l4_car01"
cand=json.load(open(HERE+r"\align\candidates_m1.json"))[1]
s=cand["scale"]; R=Matrix(cand["R"]); t=Vector(cand["t"]); Rt=R.transposed()
keys=json.load(open(HERE+r"\sfm\keys_1.json"))
conv=[]
for k in keys:
    loc=Rt@(Vector(k["loc"])-t)/s
    Rc=Euler([math.radians(v) for v in k["rot"]],'XYZ').to_matrix()
    e=(Rt@Rc).to_euler('XYZ')
    conv.append({"f":k["f"],"loc":[loc.x,loc.y,loc.z],"rot":[math.degrees(a) for a in e],"lens":52.45,"interp":"LINEAR"})
json.dump(conv,open(HERE+r"\align\cam_m1_car.json","w"),indent=1)
for c in conv[::6]: print(c["f"],[round(v,1) for v in c["loc"]],[round(v,1) for v in c["rot"]])
print("last", conv[-1]["f"], [round(v,1) for v in conv[-1]["loc"]])
