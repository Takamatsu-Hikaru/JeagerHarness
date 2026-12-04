"""Probe: project candidate ring geometry through the SfM camera (analysis only)."""
import sys, math
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy, sr

sc = sr.scene.reset("l3_ring2")
keys = sr.cam.load_keys(r"D:\Craft\projects\shot-replica\shots\l3_ring2\sfm\keys_0.json")
cam = sr.cam.make("probe", lens=keys[0].get("lens", 52.33))
sr.cam.set_keys(cam, keys)
sc.camera = cam

cands = {
    "upper_c(0,0,4)_r60": ((0, 0, 4), 60.0, "Z"),
    "upper_c(0,0,4)_r38": ((0, 0, 4), 38.0, "Z"),
    "lower_c(27,-19,-40)_r38": ((27, -19, -40), 38.0, "Z"),
    "lower_c(27,-19,-40)_r60": ((27, -19, -40), 60.0, "Z"),
}

def circle_pts(c, r, n=24, plane="Z"):
    out = []
    for i in range(n):
        a = 2 * math.pi * i / n
        if plane == "Z":
            out.append((c[0] + r * math.cos(a), c[1] + r * math.sin(a), c[2]))
        elif plane == "X":
            out.append((c[0], c[1] + r * math.cos(a), c[2] + r * math.sin(a)))
        else:
            out.append((c[0] + r * math.cos(a), c[1], c[2] + r * math.sin(a)))
    return out

for f in (1988, 2000, 2010, 2020, 2030, 2040, 2050, 2060, 2070, 2080, 2090, 2100, 2110, 2114):
    sc.frame_set(f)
    out = [f"f{f}"]
    cx, cy, _ = sr.proj.project(cam, f, (0, 0, 0))
    out.append(f"origin=({cx:.0f},{cy:.0f})")
    for name, (c, r, plane) in cands.items():
        ps = [sr.proj.project(cam, f, p) for p in circle_pts(c, r, 16, plane)]
        xs = [p[0] for p in ps if p[2] > 0]; ys = [p[1] for p in ps if p[2] > 0]
        if xs:
            out.append(f"{name}: x[{min(xs):.0f},{max(xs):.0f}] y[{min(ys):.0f},{max(ys):.0f}]")
        else:
            out.append(f"{name}: behind")
    print(" | ".join(out))
