"""l6_cargo — round 4: cargo transfer area long take, frames 2475-2609.

Camera = the solved SfM path (sfm/keys_0.json, 68 keys every 2 frames, 0.73 px mean error), unchanged.
Structures = asset `cargo_module` (assets/cargo_module), built in the module-local frame of
sfm/frame.json and parented to the rig `l6_world` that carries that frame into the solve.
Foreground pieces the camera passes (worker, arm, cargo cube, UEG car, end hull) are placed from
traced/triangulated lines (LINES.md). Tethers are vertical in WORLD (the solve's +Z), not in the rig.

    bash tools/bl.sh shots/l6_cargo/build.py
"""
import json
import math
import os
import random
import sys

sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import sr  # noqa: E402
from tools.sfm_scaffold import load as sfm_load  # noqa: E402

HERE = r"D:\Craft\projects\shot-replica\shots\l6_cargo"
sys.path.insert(0, os.path.join(HERE, "tools"))
sys.path.insert(0, r"D:\Craft\projects\shot-replica\assets\cargo_module")
import layout as L  # noqa: E402

# ----------------------------------------------------------------------------- parameters
SHOT = "l6_cargo"
SUN_SHINE_LOCAL = (-0.45, 0.65, -0.62)   # light travels toward -X +Y, down: roof + (+X) faces lit, near side in shade
KEY, FILL, RIM = 5.0, 0.06, 0.08
EXPOSURE = -0.55
GLOW, VIGNETTE, GRAIN = 0.32, 0.32, 0.02
FOCUS_PT = (-20.0, 10.0, -8.0)            # focus on the module middle (local) unless a key below overrides
FSTOP = 9.0
OPEN_FOCUS = (62.0, 0.0, 0.0)             # between the worker and the end face: arm (7 u) soft, background sharp
N_TETHERS = 120

sc = sr.scene.reset(SHOT)
M = sr.kit.mats()

FR = json.loads(open(os.path.join(HERE, "sfm", "frame.json"), encoding="utf-8").read())
C0 = Vector(FR["origin"])
AX, AY, AZ = (Vector(FR[k]).normalized() for k in ("x_axis", "y_axis", "z_axis"))
RIGM = Matrix(((AX.x, AY.x, AZ.x, C0.x), (AX.y, AY.y, AZ.y, C0.y), (AX.z, AY.z, AZ.z, C0.z), (0, 0, 0, 1)))
RIG = bpy.data.objects.new("l6_world", None)
sc.collection.objects.link(RIG)
RIG.matrix_world = RIGM


def at(ob):
    ob.parent = RIG
    ob.matrix_parent_inverse = Matrix.Identity(4)
    return ob


def W(p):
    """module-local -> world"""
    return RIGM @ Vector(p)


def vis_range(objs, f0, f1):
    """visible (render) only for frames f0..f1"""
    for ob in objs:
        for f, h in ((sc.frame_start, f0 > sc.frame_start), (f0, False), (f1 + 1, True)):
            if f < sc.frame_start:
                continue
            ob.hide_render = h
            ob.keyframe_insert("hide_render", frame=f)
            ob.hide_viewport = h
            ob.keyframe_insert("hide_viewport", frame=f)
        for fc in ob.animation_data.action.fcurves:
            if fc.data_path.startswith("hide_"):
                for kp in fc.keyframe_points:
                    kp.interpolation = 'CONSTANT'


# ----------------------------------------------------------------------------- structures
root = sr.asset.load("cargo_module")
at(root)

cam, _cloud = sfm_load(SHOT, model=0)


# ----------------------------------------------------------------------------- tethers (world-vertical)
def build_tethers():
    """Vertical tethers: thick braided cables + thin lines, scattered around the module but never on the
    camera path. Positions in the horizontal plane of the module frame, axis = world Z."""
    keys = json.loads(open(os.path.join(HERE, "sfm", "keys_0.json"), encoding="utf-8").read())
    path = [(RIGM.inverted() @ Vector(k["loc"])) for k in keys]
    rr = random.Random(77)
    from tether_skin import material, set_pitch
    cab = material("l6 stranded steel",(.028,.036,.04),(.43,.49,.53))
    cab_dark = material("l6 oxide strands",(.012,.018,.022),(.17,.21,.24))
    clamp = sr.mat.paint("l6_clamp", (0.30, 0.32, 0.32), rough=0.4, wear=0.5)
    up = Vector((0, 0, 1))
    n = 0
    tries = 0
    objs = []
    while n < N_TETHERS and tries < 5000:
        tries += 1
        lx = rr.uniform(-650, 300)
        ly = rr.uniform(-450, 60) if rr.random() < 0.75 else rr.uniform(60, 520)   # mostly behind the module (-Y)
        if ly > 60 and -420 < lx < 80:
            continue          # in front of the module only beyond its +X end (2560-2575 left foreground)
        # keep the box of the module clear and stay off the camera path
        if L.X_FAR - 30 < lx < L.X_END + 25 and L.Y_FAR - 30 < ly < L.Y_SIDE + 30:
            continue
        if min((lx - p.x) ** 2 + (ly - p.y) ** 2 for p in path) < 70.0 ** 2:
            continue
        thick = rr.random() < 0.5
        r = rr.uniform(2.5, 7.0) if thick else rr.uniform(0.4, 1.4)
        base = W((lx, ly, 0.0))
        r *= 1.17
        o = sr.geo.cyl(f"tether{n}", r, 2400.0, loc=tuple(base), verts=24 if thick else 10,
                       mat=cab if rr.random() < 0.6 else cab_dark)
        set_pitch(o,r,2400)
        objs.append(o)
        if thick:
            # braid: a few helical-ish strands = thin offset cylinders + clamp collars
            for k in range(3):
                a = 2 * math.pi * k / 3 + rr.uniform(0, 1)
                off = Vector((math.cos(a), math.sin(a), 0)) * r * 0.8
                strand=sr.geo.cyl(f"tether{n}_s{k}", r * 0.24, 2400.0, loc=tuple(base + off), verts=8, mat=cab)
                set_pitch(strand,r,2400)
                objs.append(strand)
        for kk in range(rr.randint(0, 3)):
            z = rr.uniform(-250, 350)
            objs.append(sr.geo.cyl(f"tether{n}_c{kk}", r * 1.5, r * 2.2, loc=tuple(base + up * z), verts=10, mat=clamp))
        n += 1
    j = sr.geo.join(objs, "tethers")
    j.visible_shadow = False     # the film's roof shows no tether shadows
    return j


# ----------------------------------------------------------------------------- floating pods (small cargo on lines)
def build_pods():
    rr = random.Random(91)
    objs = []
    for (p, s) in L_PODS:
        objs.append(at(sr.kit.cargo_cube((s, s, s * 1.1), seed=rr.randint(0, 99), name="pod", loc=p)))
    return objs


L_PODS = [((-40.0, 60.0, 30.0), 3.0), ((-110.0, 120.0, 40.0), 3.5), ((25.0, 70.0, 45.0), 2.5),
          ((-60.0, 150.0, 70.0), 3.0), ((-160.0, 60.0, 20.0), 3.0), ((60.0, 40.0, 30.0), 2.5)]


# ----------------------------------------------------------------------------- lighting
def sun_rot_for(d_local):
    d = (AX * d_local[0] + AY * d_local[1] + AZ * d_local[2]).normalized()
    q = d.to_track_quat('-Z', 'Y')
    return tuple(math.degrees(v) for v in q.to_euler('XYZ'))


def lighting():
    sr.look.space(sc, sun_rot_deg=sun_rot_for(SUN_SHINE_LOCAL), key=KEY, fill=FILL, rim=RIM,
                  glow=GLOW, vignette=VIGNETTE, grain=GRAIN, exposure=EXPOSURE, grade_strength=1.0)


# ----------------------------------------------------------------------------- camera extras
def camera_dof():
    cam.data.dof.use_dof = True
    cam.data.dof.aperture_fstop = FSTOP
    # focus distance = distance to the module middle, keyed every 4 frames
    for f in range(sc.frame_start, sc.frame_end + 1, 4):
        sc.frame_set(f)
        tgt = OPEN_FOCUS if f <= 2483 else FOCUS_PT
        d = (cam.matrix_world.translation - W(tgt)).length
        cam.data.dof.focus_distance = d
        cam.data.dof.keyframe_insert("focus_distance", frame=f)
        cam.data.dof.aperture_fstop = (0.48 if f <= 2483 else .75 if f <= 2507
                                      else .34 if f <= 2531 else FSTOP)
        cam.data.dof.keyframe_insert("aperture_fstop", frame=f)


def child(name):
    for o in root.children:
        if o.name.split(".")[0] == name:
            return o
    raise RuntimeError("[l6] asset object missing: " + name)


# cargo cube passing close at 2556-2600: traced screen centre + size-derived depth per key frame
CUBE_TRACK = [(2550, (1450, 700), 7.0), (2552, (1180, 600), 8.0), (2554, (700, 330), 10.0), (2556, (450, 370), 12.0), (2559, (150, 400), 14.5), (2560, (130, 375), 16.0),
              (2565, (85, 371), 28.0), (2571, (80, 371), 42.0), (2577, (118, 341), 75.0), (2583, (158, 300), 120.0),
              (2590, (195, 265), 165.0), (2595, (238, 245), 200.0), (2609, (300, 215), 280.0)]


# UEG car: traced screen centre per frame; depth = 22-unit body width / traced pixel width
UEG_TRACK = [(2563, (1300, -170), 70.0), (2567, (1060, -50), 70.0), (2571, (660, 220), 85.0), (2575, (480, 320), 100.0),
             (2577, (408, 321), 113.0), (2583, (305, 280), 280.0), (2590, (300, 261), 347.0), (2595, (296, 250), 430.0),
             (2600, (305, 232), 480.0), (2609, (330, 205), 560.0)]


def animate_track(o, ks):
    import camlib as CL
    for f in range(ks[0][0], ks[-1][0] + 1):
        i = max(j for j in range(len(ks)) if ks[j][0] <= f)
        a, b = ks[i], ks[min(i + 1, len(ks) - 1)]
        t = 0.0 if b[0] == a[0] else (f - a[0]) / (b[0] - a[0])
        px = (a[1][0] + (b[1][0] - a[1][0]) * t, a[1][1] + (b[1][1] - a[1][1]) * t)
        d = a[2] * (b[2] / a[2]) ** t
        o.location = tuple(CL.unproject(f, px, d))
        o.keyframe_insert("location", frame=f)
    vis_range([o], ks[0][0], ks[-1][0])


def animate_ueg():
    o = child("cm_ueg_car")
    lab = [c for c in root.children if c.name.startswith("Text") or c.name.startswith("label")]
    for l_ in lab:
        l_.parent = o
        l_.matrix_parent_inverse = Matrix.Identity(4)
    animate_track(o, UEG_TRACK)
    for l_ in lab:
        vis_range([l_], UEG_TRACK[0][0], UEG_TRACK[-1][0])


def animate_cube():
    import camlib as CL
    o = child("cm_cargo_cube")
    o.rotation_mode = 'XYZ'
    ks = CUBE_TRACK
    for f in range(ks[0][0], ks[-1][0] + 1):
        i = max(j for j in range(len(ks)) if ks[j][0] <= f)
        a, b = ks[i], ks[min(i + 1, len(ks) - 1)]
        t = 0.0 if b[0] == a[0] else (f - a[0]) / (b[0] - a[0])
        px = (a[1][0] + (b[1][0] - a[1][0]) * t, a[1][1] + (b[1][1] - a[1][1]) * t)
        d = a[2] * (b[2] / a[2]) ** t
        p = CL.unproject(f, px, d)
        o.location = tuple(p)
        o.keyframe_insert("location", frame=f)
        o.rotation_euler = (math.radians(14 + 0.25 * (f - 2554)), math.radians(28), math.radians(-35 - 0.6 * (f - 2554)))
        o.keyframe_insert("rotation_euler", frame=f)
    vis_range([o], ks[0][0], ks[-1][0])
    # the film's cube reads white on its camera-facing faces although they are on the shade side:
    # its own material gets a faint self-glow (picture first)
    wm = sr.mat.hull_white("l6_cube_white", wear=0.5, panel=1.5)
    bs = next(n for n in wm.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    bs.inputs["Emission Color"].default_value = (0.62, 0.66, 0.68, 1.0)
    bs.inputs["Emission Strength"].default_value = 0.065
    for sl in o.material_slots:
        if sl.material and sl.material.name.startswith("cm_white"):
            sl.material = wm


# ----------------------------------------------------------------------------- opening close pass (2475-2505)
sys.path.insert(0, HERE)
from stitch_set import l6_open
OPEN_OBJS = l6_open(sc, cam)
from transfer_hardware import gallery, reflections
gallery(RIG)

# ----------------------------------------------------------------------------- end hull + blade (2598-2609, stitch to l7)
# Traced top edge of the dark hull (frame px, left point, right point) and the lower edge of the pale blade.
HULL_EDGE = [(2597, (640, 760), (1280, 620)), (2600, (470, 560), (1280, 300)), (2602, (330, 430), (1280, 210)),
             (2604, (230, 330), (1280, 140)), (2606, (210, 345), (1280, 145)), (2607, (200, 352), (1280, 150)),
             (2608, (175, 330), (1280, 185)), (2609, (150, 300), (1280, 220))]
BLADE_EDGE = [(2606, (1300, -40), (1400, 60)), (2607, (1000, -10), (1290, 40)), (2608, (420, -5), (1290, 260)),
              (2609, (330, -5), (1290, 345))]
HULL_D = 30.0      # camera-space depth of the hull card (units)
FPX = 31.04 / 36.0 * 1280.0


def _cam_xy(px, py, d):
    return ((px - 640.0) / FPX * d, -(py - 282.0) / FPX * d)


def _edge_keys(obj, keys, d):
    """Key obj (child of the camera) so its local +X axis edge (y=0) passes through the two traced points."""
    obj.rotation_mode = 'XYZ'
    for f, a, b in keys:
        ax, ay = _cam_xy(a[0], a[1], d)
        bx, by = _cam_xy(b[0], b[1], d)
        ang = math.atan2(by - ay, bx - ax)
        obj.location = (ax, ay, -d)
        obj.rotation_euler = (0.0, 0.0, ang)
        obj.keyframe_insert("location", frame=f)
        obj.keyframe_insert("rotation_euler", frame=f)
    for fc in obj.animation_data.action.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = 'LINEAR'


def build_end_hull():
    rig = bpy.data.objects.new("end_hull_rig", None)
    sc.collection.objects.link(rig)
    rig.parent = cam
    rig.matrix_parent_inverse = Matrix.Identity(4)
    b = sr.kit._B()
    hull = sr.mat.hull_grey("l6_endhull", value=0.09, wear=0.8)
    top = sr.mat.hull_grey("l6_endhull_top", value=0.11, wear=0.9)
    lit = sr.mat.emit("l6_endhull_win", (0.9, 0.5, 0.16), 0.3)
    rr = random.Random(9)
    L_, H_ = 140.0, 60.0        # card extent in camera units at depth HULL_D (frame is ~42 x 18.5)
    # body: slab hanging below the edge (local -Y), thin top face tilted toward the camera
    b.box((L_, H_, 1.0), (L_ / 2, -H_ / 2, 0.0), m=hull)
    b.box((L_, 1.2, 0.8), (L_ / 2, -0.6, 0.5), r=(-35, 0, 0), m=top)
    for k in range(40):                # panel breakup on the face
        w, h = rr.uniform(1.0, 5.0), rr.uniform(0.6, 3.0)
        b.box((w, h, 0.2), (rr.uniform(1, L_ - 3), -rr.uniform(1.5, 14.0), 0.55), m=rr.choice((hull, top)))
    # orange lit window strip low on the face near the left end (2609 (130-500, 420-470))
    for k in range(5):
        b.box((2.6, 0.45, 0.1), (1.5 + k * 2.9, -4.3, 0.62), m=lit)
    o = b.finish("end_hull")
    o.parent = rig
    _edge_keys(rig, HULL_EDGE, HULL_D)
    # pale soft blade: a big bright plate very close to the lens (motion blur + DOF make it soft)
    rig2 = bpy.data.objects.new("end_blade_rig", None)
    sc.collection.objects.link(rig2)
    rig2.parent = cam
    rig2.matrix_parent_inverse = Matrix.Identity(4)
    b2 = sr.kit._B()
    pale = sr.mat.emit("l6_blade", (0.42, 0.47, 0.50), 0.3)
    b2.box((60.0, 40.0, 0.5), (30.0, 20.0, 0.0), m=pale)
    o2 = b2.finish("end_blade")
    o2.parent = rig2
    _edge_keys(rig2, BLADE_EDGE, 6.0)
    o2.visible_shadow = False
    o.visible_shadow = False
    vis_range([o], 2596, sc.frame_end)
    vis_range([o2], 2606, sc.frame_end)
    return [o, o2]


def opening_exposure():
    nt = sc.node_tree
    ex = next(n for n in nt.nodes if n.name == "exposure")
    for f, v in ((2475, -.85), (2481,-1.05), (2495, -1.85), (2505, -1.7), (2520, -1.25), (2535, EXPOSURE)):
        ex.inputs["Exposure"].default_value = v
        ex.inputs["Exposure"].keyframe_insert("default_value", frame=f)

animate_cube()
from transfer_hardware import locker_doors
vis_range([locker_doors(child("cm_cargo_cube"),L.CUBE["s"])],CUBE_TRACK[0][0],CUBE_TRACK[-1][0])
animate_ueg()
from return_line import make as rig_return_line
rig_return_line(RIG,child("cm_cargo_cube"),child("cm_ueg_car"))
build_tethers()
build_pods()
camera_dof()
build_end_hull()
lighting()
reflections(RIG)
from stitch_set import handoff_lights
from atmosphere_r4 import build_atmosphere
handoff_lights(sc,cam)
build_atmosphere(sc,cam,RIG)
opening_exposure()
try:
    sr.fx.stars(sc, 0.5, 23)
except Exception as e:  # stars are cosmetic
    print("[l6] stars skipped:", e)

# ----------------------------------------------------------------------------- anchors (LINES.json)
def anchors():
    pts = {"tank_big.top": (L.TANK_BIG["x"], L.TANK_BIG["y"], L.TANK_BIG["z1"]),
           "mast.top": (L.MAST["x"], L.MAST["y"], L.MAST["z1"]),
           "morevfx.label": (52.6, 1.7, -2.8), "end.port_a": (L.X_END + L.END["port_x"], -2.9, -4.7),
           "module.end_top_near": (L.X_END, L.Y_NEAR, 0.0), "drum.top_c": (L.DRUM["x"], L.DRUM["y"], L.DRUM["z1"]),
           "roof.hatch_start": (L.ROOF_SPECIAL[0][0], L.Y_NEAR - 0.5, 0.9)}
    for nm, x in zip(("roof.rib_p9", "roof.rib_m2", "roof.rib_m13", "roof.rib_m24"), L.RIBS):
        pts[nm] = (x, L.Y_NEAR - 0.5, 0.9)
    bpy.context.view_layer.update()
    for nm, p in pts.items():
        sr.proj.anchor(nm, tuple(W(p)), parent=RIG)
    sr.proj.anchor("cube.centre", child("cm_cargo_cube"))
    sr.proj.anchor("ueg.centre", child("cm_ueg_car"))
    sr.proj.anchor("hull.edge_left", bpy.data.objects["end_hull_rig"])
    # Use the physical crown of the shared moving suit. The old 2475 helmet
    # annotation lands on its upper sleeve; keep that residual visible to review.
    sc.frame_set(2475)
    suit=next(o for o in OPEN_OBJS if o.name.startswith("Operator follow | operator"))
    crown=max(suit.data.vertices,key=lambda v:v.co.z).co.copy()
    sr.proj.anchor("worker.helmet",tuple(suit.matrix_world@crown),parent=suit)


anchors()
sr.scene.quality("preview")
sr.scene.save(os.path.join(HERE, "scene.blend"))
print("[l6] built scene (r4)")
