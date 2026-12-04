"""Continuity acceptance check for one shot (DESIGN §16). Run from the project root:

    .venv/Scripts/python tools/continuity_check.py <shot> [--quality preview|final]

Needs EVERY frame of the shot rendered in shots/<shot>/out/<quality>/ (preview is fine: it is fast).
Writes shots/<shot>/continuity.txt and prints it. Four checks, each PASS/FAIL:

 1. picture jumps  - a frame-to-frame change in OUR render that stands out from our own neighbouring frames
                     (> 2.5x their median) while the film's change at that frame does not stand out.
 2. camera         - read back from scene.blend: no single-frame turn/move > 3x the median of its neighbours,
                     no CONSTANT (step) keys on the camera or its parents.
 3. camera-pinned  - objects parented to the camera. Allowed only for lens effects whose name contains one of
                     LENS_WORDS. Everything solid must live in world space.
 4. popping        - objects whose hide_render / hide_viewport is keyed to switch inside the shot (not at the first
                     or last frame). Things must enter the frame or fade, not pop.
Also printed (no pass/fail): agreement of our global screen motion with the film's (optical flow), for context.
"""
import argparse, json, os, subprocess, sys, tempfile
import cv2
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BLENDER = r"C:\Program Files\Blender Foundation\Blender 4.5\blender.exe"
LENS_WORDS = ("lens", "flare", "glare", "optics", "vignette", "dust", "grain", "bloom", "airlight", "haze", "fog")
W, H = 320, 141

PROBE = r'''
import bpy, json, sys
import numpy as np
sc = bpy.context.scene; cam = sc.camera
chain = []; ob = cam
while ob: chain.append(ob); ob = ob.parent
names = {o.name for o in chain}
const = []
for o in chain:
    ad = o.animation_data
    if ad and ad.action:
        for fc in ad.action.fcurves:
            const += [int(k.co.x) for k in fc.keyframe_points if k.interpolation == 'CONSTANT']
pinned = sorted({o.name for o in sc.objects if o.parent and o.parent.name in names and o.name not in names
                 and o.type not in {'CAMERA'} and not o.name.endswith('_landmarks')})
pops = {}
for o in sc.objects:
    ad = o.animation_data
    if not (ad and ad.action): continue
    for fc in ad.action.fcurves:
        if fc.data_path in ('hide_render', 'hide_viewport'):
            vals = [(int(k.co.x), k.co.y) for k in fc.keyframe_points]
            for (f1, a), (f2, b) in zip(vals, vals[1:]):
                if a != b and sc.frame_start < f2 <= sc.frame_end - 1:
                    pops.setdefault(o.name, []).append(f2)
P, R = [], []
for f in range(sc.frame_start, sc.frame_end + 1):
    sc.frame_set(f); M = cam.matrix_world; P.append(list(M.translation)); R.append(list(M.to_quaternion()))
P = np.array(P); R = np.array(R)
for i in range(1, len(R)):
    if np.dot(R[i], R[i-1]) < 0: R[i] = -R[i]
v = np.linalg.norm(np.diff(P, axis=0), axis=1)
w = np.degrees(2*np.arccos(np.clip(np.abs((R[1:]*R[:-1]).sum(1)), -1, 1)))
json.dump({"f0": sc.frame_start, "f1": sc.frame_end, "const": sorted(set(const)), "pinned": pinned,
           "pops": pops, "v": v.tolist(), "w": w.tolist()}, open(sys.argv[sys.argv.index("--")+1], "w"))
'''


def neigh_spikes(x, k, add):
    out = []
    for i in range(len(x)):
        nb = np.r_[x[max(0, i-4):i], x[i+1:i+5]]
        if len(nb) and x[i] > k*np.median(nb) + add:
            out.append(i)
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("shot"); ap.add_argument("--quality", default="preview")
    a = ap.parse_args(); s = a.shot
    d = json.load(open(os.path.join(ROOT, "shots.json"), encoding="utf-8"))["shots"][s]
    f0, f1 = d["f0"], d["f1"]
    lines, fails = [f"continuity check  {s}  frames {f0}-{f1}  ({a.quality} renders)"], 0
    # ---- renders + film
    odir = os.path.join(ROOT, "shots", s, "out", a.quality)
    miss = [f for f in range(f0, f1+1) if not os.path.isfile(os.path.join(odir, f"{f:04d}.png"))]
    if miss:
        sys.exit(f"[continuity] {len(miss)} frames missing in out/{a.quality} (first {miss[:5]}): render the whole shot first")
    cap = cv2.VideoCapture(os.path.join(ROOT, "ref", "source.mp4")); cap.set(cv2.CAP_PROP_POS_FRAMES, f0)
    def g(im): return cv2.cvtColor(cv2.resize(im, (W, H), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)[:int(H*.82)]
    ref = [g(cap.read()[1]) for _ in range(f0, f1+1)]
    ours = [g(cv2.imread(os.path.join(odir, f"{f:04d}.png"))) for f in range(f0, f1+1)]
    do = np.array([np.abs(ours[i].astype(np.float32)-ours[i-1]).mean() for i in range(1, len(ours))])
    dr = np.array([np.abs(ref[i].astype(np.float32)-ref[i-1]).mean() for i in range(1, len(ref))])
    so, sr_ = set(neigh_spikes(do, 2.5, 1.0)), set(neigh_spikes(dr, 2.5, 1.0))
    jumps = [f0+1+i for i in sorted(so - sr_)]
    ok = not jumps; fails += not ok
    lines.append(f"[{'PASS' if ok else 'FAIL'}] 1 picture jumps: {jumps if jumps else 'none'}")
    # ---- camera / pinned / pops from the scene
    tmp = os.path.join(tempfile.gettempdir(), f"probe_{s}.json")
    py = os.path.join(tempfile.gettempdir(), "continuity_probe.py"); open(py, "w").write(PROBE)
    subprocess.run([BLENDER, "-b", os.path.join(ROOT, "shots", s, "scene.blend"), "--python", py, "--", tmp],
                   capture_output=True, text=True)
    p = json.load(open(tmp))
    w, v = np.array(p["w"]), np.array(p["v"])
    # rotation: > 3x neighbours + 1 deg; position: > 3x neighbours AND > 5x the shot's 90th-percentile step
    big_move = set(i for i in neigh_spikes(v, 3.0, 0.0) if v[i] > 5 * np.percentile(v, 90))
    cs = sorted(set(neigh_spikes(w, 3.0, 1.0)) | big_move)
    cam_bad = [f"{f0+i}->{f0+i+1} ({w[i]:.1f} deg)" for i in cs]
    ok = not cam_bad and not p["const"]; fails += not ok
    lines.append(f"[{'PASS' if ok else 'FAIL'}] 2 camera: single-frame jumps {cam_bad if cam_bad else 'none'}; "
                 f"step keys {p['const'] if p['const'] else 'none'}; median turn {np.median(w):.2f} deg/frame")
    bad_pin = [n for n in p["pinned"] if not any(k in n.lower() for k in LENS_WORDS)]
    ok = not bad_pin; fails += not ok
    lines.append(f"[{'PASS' if ok else 'FAIL'}] 3 camera-pinned solid objects ({len(bad_pin)}): {bad_pin[:15] if bad_pin else 'none'}")
    ok = not p["pops"]; fails += not ok
    pops = {k: v_ for k, v_ in list(p["pops"].items())[:15]}
    lines.append(f"[{'PASS' if ok else 'FAIL'}] 4 popping objects ({len(p['pops'])}): {pops if pops else 'none'}")
    # ---- context: global motion agreement (optical flow)
    agree = []
    for i in range(1, len(ours), 3):
        fr = cv2.calcOpticalFlowFarneback(ref[i-1], ref[i], None, .5, 3, 15, 3, 5, 1.2, 0).reshape(-1, 2)
        fo = cv2.calcOpticalFlowFarneback(ours[i-1], ours[i], None, .5, 3, 15, 3, 5, 1.2, 0).reshape(-1, 2)
        gr, go = np.median(fr, 0), np.median(fo, 0)
        if np.linalg.norm(gr) > .3:
            agree.append(float(gr @ go / (np.linalg.norm(gr)*np.linalg.norm(go) + 1e-6)))
    lines.append(f"[info] screen-motion direction agreement with the film: "
                 f"{np.mean(agree):.2f} over {len(agree)} moving samples" if agree else "[info] film nearly static")
    lines.append(f"RESULT: {'PASS' if fails == 0 else f'FAIL ({fails} of 4 checks)'}")
    txt = "\n".join(lines)
    open(os.path.join(ROOT, "shots", s, "continuity.txt"), "w", encoding="utf-8").write(txt + "\n")
    print(txt)


if __name__ == "__main__":
    main()
