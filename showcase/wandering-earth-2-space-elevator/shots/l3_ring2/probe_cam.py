"""Verify an exact camera key solver: target pixel and image-up alignment."""
import sys, math
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy, sr
from mathutils import Vector, Matrix

sc = sr.scene.reset("l3_ring2")
FPX = 52.33 / 36.0 * 1280.0

def solve(loc, target, px, py, up_hint, roll=0.0):
    loc = Vector(loc); w = (Vector(target) - loc).normalized()
    d = Vector(((px - 640.0) / FPX, -(py - 282.0) / FPX, -1.0)).normalized()
    q = w.rotation_difference(d)
    Rc = q.inverted().to_matrix()
    upv = Vector(up_hint).normalized()
    desired = (upv - w * upv.dot(w))
    if desired.length < 1e-5:
        desired = Vector((0, 1, 0))
    desired.normalize()
    cur = Rc @ Vector((0, 1, 0))
    cur_p = (cur - w * cur.dot(w)).normalized()
    ang = math.atan2(w.dot(cur_p.cross(desired)), cur_p.dot(desired))
    Rc = Rc @ Matrix.Rotation(-ang, 3, 'Z')
    if roll:
        Rc = Rc @ Matrix.Rotation(math.radians(roll), 3, 'Z')
    return Rc.to_euler()

cam = sr.cam.make("cam", lens=52.33)
tests = [((0, -63, -365), (0, 0, 0), 686, 280, (0, 0, 1)),
         ((0, -1, 30), (0, 0, 757), 652, 118, (0, 1, 0)),
         ((0, 0, 630), (0, 0, 757), 632, 330, (0, 1, 0)),
         ((0, -19, -108), (0, 0, 0), 668, 600, (0, 0, 1))]
keys = []
for i, (loc, tgt, px, py, up) in enumerate(tests):
    e = solve(loc, tgt, px, py, up)
    keys.append({"f": 2000 + i, "loc": loc, "rot": tuple(math.degrees(a) for a in e),
                 "lens": 52.33})
sr.cam.set_keys(cam, keys)
for i, (loc, tgt, px, py, up) in enumerate(tests):
    f = 2000 + i
    sc.frame_set(f)
    bpy.context.view_layer.update()
    p = sr.proj.project(cam, f, tgt)
    R = cam.matrix_world.to_3x3()
    upw = (R @ Vector((0, 1, 0))).normalized()
    w = (Vector(tgt) - Vector(loc)).normalized()
    des = (Vector(up) - w * Vector(up).dot(w))
    if des.length > 1e-5:
        des.normalize()
        ang = math.degrees(math.acos(max(-1, min(1, upw.dot(des)))))
    else:
        ang = -1
    print(f, "proj", tuple(round(v, 1) for v in p), "want", (px, py), "up err deg", round(ang, 2))
