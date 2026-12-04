"""l7_dock_a7 round 4 — Ark docking area A7 long take (2610-2804) on the densified SfM camera.

Run:  bash tools/bl.sh assets/dock_a7/build.py      (asset, once after asset edits)
      bash tools/bl.sh shots/l7_dock_a7/build.py
World = the l7 SfM model-0 frame (Z up; tower axis at x=17, y=3). Camera: cam_dense.json (one key per
frame, tools/densify_cam.py). Structures: asset dock_a7 (assets/dock_a7, PARTS.md). This file adds only
what is specific to this camera: the vertical cable forest placed through the 2740-2804 frames, the near
foreground pieces of 2610-2650, invisible shadow casters for the drum's soft shadow bands, anchors
(LINES.json), look and depth of field. All tunables at the top. No hand edits to the .blend.
"""
import json
import math
import os
import random
import sys

sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy
from mathutils import Vector

import sr
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import polish

SHOT = "l7_dock_a7"
HERE = os.path.dirname(os.path.abspath(__file__))
BLEND = os.path.join(HERE, "scene.blend")
CAM_JSON = os.path.join(HERE, "cam_dense.json")

# ----------------------------------------------------------------------------- tunables
A = Vector((17.0, 3.0, 0.0))
SUN_ROT = (55.0, 0.0, -75.0)       # light travels toward az ~15, down 35 deg (sun at az -165, el 35)
KEY = 8.1
FILL = 0.018
RIM = 0.024
GLOW = 0.35
VIGNETTE = 0.30
GRAIN = 0.015
EXPOSURE = 0.25
SIDE_DIR = (-0.42, -0.72, -0.55)  # second, weaker sun from az ~60 (lights the deck side at 2610-2670)
SIDE_STRENGTH = 0.065
LIFT = (1.0, 1.02, 1.012)
# compositor exposure keys (stops): the film darkens as the camera climbs into the cable forest
EXPOSURE_KEYS = [(2610, -.55), (2614, -.18), (2630,.08), (2665, 0.12), (2690, .32), (2728, .02), (2760, .08), (2784, -0.12), (2804, -0.3)]
# depth of field: (frame, focus distance, f-stop) keys; the film is soft in the near field early on
# (scene units are ~metres on a 39 mm lens, so film-like softness needs f-stops well below 1)
DOF_KEYS = [(2610, 3.8, 1.55), (2615, 3.4, 1.65), (2630, 18.0, .46), (2650, 38.0, .32), (2670, 47.0, .48), (2690, 45.0, 0.3),
            (2705, 60.0, 2.0), (2730, 90.0, 6.0), (2760, 115.0, 8.0), (2790, 170.0, 4.0), (2804, 200.0, 4.0)]
# cable forest: (frame, x px, depth, radius, kind) placed through that frame's camera; vertical
CABLES_SEED = 8
USE_CASTERS = True
BANDS_Z = (18.0, 14.8, 10.8)          # soft shadow bands on the drum front (2740 y 55/103/158)
CASTER_DIST = 150.0
SUN_ANGLE = 1.2                       # deg; softens far shadows (the film's drum bands are soft)
CLEAR_R = 36.0                     # cables never cross in front of the drum (r < this) at 2722-2782


def load_cam():
    keys = json.load(open(CAM_JSON))
    lens = keys[0]["lens"]
    cam = sr.cam.make("cam", lens=lens, sensor=36.0)
    sr.cam.set_keys(cam, keys)
    cam.data.clip_start = 0.3
    cam.data.clip_end = 3000.0
    return cam


def set_dof(cam):
    d = cam.data
    d.dof.use_dof = True
    for f, dist, fs in DOF_KEYS:
        d.dof.focus_distance = dist
        d.dof.aperture_fstop = fs
        d.dof.keyframe_insert("focus_distance", frame=f)
        d.dof.keyframe_insert("aperture_fstop", frame=f)


def vertical_cable(b, p, rad, z0, z1, m, verts=8):
    b.tube(Vector((p.x, p.y, z0)), Vector((p.x, p.y, z1)), rad, m, verts=verts)


def blocks_drum(p, keys, rad, frames=range(2722, 2785, 4), clear_r=CLEAR_R):
    """True if a vertical cable at p would pass in front of the drum/top (r < clear_r around the axis)
    seen from the camera at any of `frames` (the film keeps the drum clear there)."""
    q = Vector((p.x, p.y, 0.0))
    for f in frames:
        c = Vector((keys[f]["loc"][0], keys[f]["loc"][1], 0.0))
        to_axis = A - c
        dist_axis = to_axis.length
        to_q = q - c
        along = to_q.dot(to_axis.normalized())
        if along <= 0 or along > dist_axis:
            continue
        perp = (to_q - to_axis.normalized() * along).length
        if perp < (clear_r + rad) * along / dist_axis + rad:
            return True
    return False


def build_cable_forest(cam):
    """Vertical tether cables. Positions are given in screen space at a frame where the film shows them
    clearly (x px, depth along the view axis), converted to world through the shot camera."""
    m = sr.kit.mats()
    wire = sr.mat.paint("l7_wire_bright", (0.19, 0.21, 0.21), rough=0.49, wear=0.05)
    cab = polish.surface("A7 cable jacket", (.014,.021,.023), .46, .48)
    jacket = cab.node_tree.nodes.get("Principled BSDF")
    jacket.inputs["Alpha"].default_value = .83
    b = sr.kit._B()
    rnd = random.Random(CABLES_SEED)
    specs = []
    # 2804: thick dark cables near and mid, thin bright wires at the upper left
    for x, dep, rad in ((60, 120, 0.9), (150, 150, 0.6), (250, 70, 1.3), (300, 90, 0.8), (520, 85, 1.6),
                        (560, 110, 0.7), (690, 140, 0.5), (760, 160, 0.4), (905, 95, 1.2), (960, 75, 1.4),
                        (1010, 120, 0.6), (1080, 180, 0.5), (1180, 110, 0.8), (1240, 140, 0.6)):
        specs.append((2804, x, 282, dep, rad, "dark"))
    for x in (345, 380, 400, 420, 440, 455, 470, 485):
        specs.append((2804, x, 150, 200 + rnd.uniform(-20, 20), 0.06, "bright"))
    for i in range(70):
        specs.append((2804, rnd.uniform(0, 1280), 282, rnd.uniform(150, 420), rnd.uniform(0.12, 0.45), "dark"))
    # 2790: the big dark tube just left of the column centre
    specs.append((2790, 625, 282, 150, 4.2, "dark"))
    for x, dep, rad in ((40, 120, 0.8), (230, 110, 0.6), (880, 130, 0.9), (1000, 120, 1.0), (1150, 100, 0.9)):
        specs.append((2790, x, 282, dep, rad, "dark"))
    # 2740: dark verticals to the right of the frame
    for x, dep in ((1160, 190), (1210, 170), (1255, 160), (60, 150)):
        specs.append((2740, x, 120, dep, rnd.uniform(0.15, 0.3), "dark"))
    keys = {k["f"]: k for k in json.load(open(CAM_JSON))}
    for f, x, y, dep, rad, kind in specs:
        p = sr.proj.unproject(cam, f, (x, y), dep)
        if (Vector((p.x, p.y, 0)) - A).length < 34.0:     # never inside the drum / ring road
            continue
        if blocks_drum(p, keys, rad) or (rad > 1.0 and blocks_drum(p, keys, rad, frames=range(2686, 2722, 4))):
            continue
        rad *= .77 if kind == "dark" and f == 2804 else .94
        vertical_cable(b, p, rad, -80.0, 320.0, wire if kind == "bright" else cab,
                       verts=4 if kind == "bright" else 8)
        if kind == "dark" and rad > 0.5 and rnd.random() < 0.6:
            for k in range(rnd.randint(1, 3)):
                zc = rnd.uniform(0, 250)
                b.cyl(rad * 1.5, rad * 2.5, Vector((p.x, p.y, zc)), m=m["dark"], verts=8)
    return b.finish("cable_forest", angle=30)


def build_shadow_casters():
    """Invisible-to-camera bars that cast the soft horizontal/diagonal shadow bands across the drum
    (2728-2760). They stand in for far structures outside the frame."""
    m = sr.kit.mats()
    b = sr.kit._B()
    sun = sr.util.euler_deg(SUN_ROT).to_matrix() @ Vector((0, 0, -1))
    for z_on_drum in BANDS_Z:
        a = math.radians(-150.0)
        p = Vector((A.x + 24 * math.cos(a), A.y + 24 * math.sin(a), z_on_drum)) - sun * CASTER_DIST
        t = Vector((-math.sin(a), math.cos(a), 0))
        b.bar(p - t * 45.0, p + t * 45.0, 1.7, 1.7, m["dark"])
    o = b.finish("shadow_casters")
    o.visible_camera = False
    o.visible_glossy = False
    o.visible_diffuse = False
    return o


def asset_module():
    import importlib.util
    p = os.path.join(os.path.dirname(os.path.dirname(HERE)), "assets", "dock_a7", "build.py")
    spec = importlib.util.spec_from_file_location("dock_a7_build", p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def anchors3d(D):
    """World positions of the LINES.json anchors, taken from the asset's own builders/layout."""
    def on_side(i, q):
        p0, p1 = D.frame_corner(i), D.frame_corner(i + 1)
        d = Vector((p1.x - p0.x, p1.y - p0.y, 0))
        t = max(0.0, min(1.0, Vector((q[0] - p0.x, q[1] - p0.y, 0)).dot(d) / d.length_squared))
        return D.side_pts(i, t)
    return {
        "frame.c1": D.frame_corner(0), "frame.c2": D.frame_corner(1), "frame.c3": D.frame_corner(2),
        "frame.s5_mid": on_side(5, (-18.73, 17.73)), "frame.s0_mid": on_side(0, (-13.88, -15.54)),
        "frame.s1_mid": on_side(1, (19.65, -35.71)), "frame.s5_a": on_side(5, (-10.80, 29.82)),
        "frame.s0_c1end": on_side(0, (-24.72, 3.39)),
        "drum.red10": D.P(D.R_DRUM + 0.12, -173.0, 6.3), "drum.red60": D.P(D.R_DRUM + 0.12, -145.0, 6.0),
        "drum.arrowL": D.P(D.R_DRUM + 0.14, -158.0, 13.0), "drum.rim_front": D.P(D.R_DRUM + 0.12, -146.7, 2.2),
        "road.front": D.P(D.R_ROAD_OUT, -125.5, D.ROAD_Z), "armA.module_end": D.P(50.0, -92.0, D.ARM_Z - 3.5),
        "top.rim_front": D.P(27.9, -109.9, D.TOP_Z + 1.0), "outer.ring_L": D.P(D.OUTER_R, 125.9, D.OUTER_Z + 1.2),
        "canister.L": D.P(85.0, 149.0, 70.0), "canister.R_top": D.P(92.0, 28.0, 90.0),
        "deck.box_row": D.P(21.7, 132.0, -10.5, D.DECK_C), "deck.lip_k7": D.P(22.8, 99.0, -32.6, D.DECK_C),
    }


def main():
    sc = sr.scene.reset(SHOT)
    cam = load_cam()
    set_dof(cam)
    root = sr.asset.load("dock_a7")
    D = asset_module()
    metals = polish.surface_breakup(root,D)
    polish.opening(cam)
    polish.specks(cam)
    polish.passages(cam,D,metals)
    polish.quay_finish(cam)
    polish.rake_light(cam,root)
    for ob in root.children:
        if ob.type == 'MESH': polish.visibility(ob,2613,2810)
    forest = build_cable_forest(cam)
    polish.visibility(forest,2701,2830)
    objs = [forest, polish.dock_equipment(cam,D,metals)] + ([build_shadow_casters()] if USE_CASTERS else [])
    polish.visibility(objs[1],2615,2810)
    sr.geo.collection("l7_extra", objs)
    for n, p in anchors3d(asset_module()).items():
        sr.proj.anchor(n, tuple(p))
    sr.look.space(sc, sun_rot_deg=SUN_ROT, key=KEY, fill=FILL, rim=RIM, glow=GLOW,
                  vignette=VIGNETTE, grain=GRAIN, exposure=EXPOSURE)
    bpy.data.objects["look_sun"].data.angle = math.radians(SUN_ANGLE)
    ex = sc.node_tree.nodes.get("exposure")
    if ex is not None:
        for f, v in EXPOSURE_KEYS:
            ex.inputs["Exposure"].default_value = v
            ex.inputs["Exposure"].keyframe_insert("default_value", frame=f)
    side = bpy.data.lights.new("l7_side", 'SUN')
    for f,power in ((2610,.12),(2618,.67),(2630,.86),(2650,.61),(2674,.18),(2690,SIDE_STRENGTH)):
        side.energy=power
        side.keyframe_insert("energy",frame=f)
    side.color = (0.85, 0.97, 0.95)
    side.angle = math.radians(2.0)
    so = bpy.data.objects.new("l7_side", side)
    so.rotation_mode = 'QUATERNION'
    so.rotation_quaternion = Vector(SIDE_DIR).to_track_quat('-Z', 'Y')
    sc.collection.objects.link(so)
    cb = sc.node_tree.nodes.get("grade_neutral")
    if cb is not None:
        lf = cb.inputs["Color Lift"].default_value
        cb.inputs["Color Lift"].default_value = (lf[0] * LIFT[0], lf[1] * LIFT[1], lf[2] * LIFT[2], 1.0)
    polish.grade(sc)
    sc.frame_set(2740)
    sr.scene.save(BLEND)
    print("[l7] built")


if __name__ == "__main__":
    main()
