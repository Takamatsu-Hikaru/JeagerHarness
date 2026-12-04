import sys, json, math
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy
from mathutils import Euler, Matrix, Vector
import sr
HERE = r"D:\Craft\projects\shot-replica\shots\l4_car01"
out = {}
for m, candfile in ((0, "candidates.json"), (1, "candidates_m1.json")):
    cand = json.load(open(HERE + "/align/" + candfile))[1 if m==1 else 2]
    s = cand["scale"]; R = Matrix(cand["R"]); t = Vector(cand["t"])
    Rt = R.transposed()
    keys = json.load(open(HERE + f"/sfm/keys_{m}.json"))
    conv = []
    for k in keys:
        loc = k["loc"]
        # car coords: p_car = R^T (p_sfm - t) / s
        loc_car = Rt @ (Vector(loc) - t) / s
        Rc = Euler([math.radians(v) for v in k["rot"]], 'XYZ').to_matrix()
        Rcar = Rt @ Rc
        e = Rcar.to_euler('XYZ')
        conv.append({"f": k["f"], "loc": [round(v,4) for v in loc_car],
                     "rot": [round(math.degrees(a),4) for a in e],
                     "lens": k.get("lens", 52.45), "interp": k.get("interp","LINEAR")})
    out[m] = {"scale": s, "n": len(conv), "keys": conv}
    print("model", m, "scale", s, "cam dist range", 
          min((Vector(c['loc'])-Vector((0,0,0))).length for c in conv),
          max((Vector(c['loc'])-Vector((0,0,0))).length for c in conv))
json.dump(out, open(HERE + "/align/cam_keys_car.json", "w"), indent=1)
print("written")
