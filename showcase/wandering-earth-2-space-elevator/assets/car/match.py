"""Matched-view renders of the car asset against film frames.
run: bash tools/bl.sh assets/car/match.py [-- 1700,1730,870,270]
Cameras: 1640-1757 from the SfM solve converted to the car frame (sfm/hull_keys_car.json);
870 and 270 from PnP fits (sfm/cam_<f>.json). Renders preview/render_<f>.png (1280x564)."""
import json, math, os, sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy
import sr

H = os.path.dirname(os.path.abspath(__file__))
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
frames = [int(x) for x in (argv[0].split(",") if argv else ["1700", "1730", "870", "270"])]
sc = sr.scene.reset("car_match", f0=0, f1=3321)
sr.scene.quality("preview")
sc.render.resolution_percentage = 100
sc.eevee.taa_render_samples = 24
sr.asset.load("car")
# neutral light: key sun from upper front-left (+X,+Y), soft fill from below/front, rim from behind
sr.light.sun("key", (50, 0, 150), 3.2, angle_deg=2.0)
sr.light.sun("fill", (115, 0, -20), 0.6, angle_deg=10.0)
sr.light.sun("rim", (40, 0, -30), 0.8, angle_deg=5.0)
sr.light.sun("top", (0, 0, 0), 1.0, angle_deg=5.0)
cam = sr.cam.make("cam", lens=50.0, sensor=36.0)
cam.data.clip_end = 5000
keys = json.load(open(os.path.join(H, "sfm", "hull_keys_car.json")))
sr.cam.set_keys(cam, keys)
for f in frames:
    p = os.path.join(H, "sfm", f"cam_{f}.json")
    if os.path.isfile(p):
        cam.animation_data_clear()
        cam.data.animation_data_clear()
        c = json.load(open(p))
        sr.cam.set_keys(cam, [{"f": f, "loc": c["loc"], "rot": c["rot"], "lens": c["lens"]}])
    else:
        sr.cam.set_keys(cam, keys)
    sc.frame_set(f)
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector
    print("[match] origin ->", tuple(round(v, 3) for v in world_to_camera_view(sc, cam, Vector((0, 0, 0)))))
    sc.render.filepath = os.path.join(H, "preview", f"render_{f:04d}.png")
    for attempt in range(3):          # EEVEE sometimes returns a black frame when GPU memory is short
        bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(sc.render.filepath, check_existing=False)
        px = im.pixels[:]
        mean = sum(px[i] for i in range(0, len(px), 4 * 97)) / max(1, len(range(0, len(px), 4 * 97)))
        bpy.data.images.remove(im)
        if mean > 0.004:
            break
        print("[match] black frame, retry", f, attempt)
    print("[match] rendered", f, tuple(round(v, 2) for v in cam.matrix_world.translation), round(cam.data.lens, 2))
