"""Layout check: project every 'anchor:<name>' empty in shots/<shot>/scene.blend through the scene
camera at every frame traced in shots/<shot>/LINES.json, compare with the traced anchor pixels.
usage: .venv/Scripts/python tools/anchors.py <shot> [--frames a,b] [--threshold 25]
Prints (anchor, frame, ref px, ours px, error px) and PASS/FAIL per anchor (every frame <= threshold).
Writes shots/<shot>/cmp/anchors_<frame>.jpg: reference frame, traced lines + reference anchors in
yellow, our projected anchors in cyan, red error segments between them."""
import argparse
import json
import os
import sys

import cv2

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import ROOT, TMP, parse_frames, ensure_ref, bl_run, die  # noqa: E402
import _lines  # noqa: E402

YEL, CYAN, RED = (0, 230, 255), (255, 230, 0), (60, 60, 255)

ap = argparse.ArgumentParser()
ap.add_argument("shot")
ap.add_argument("--frames")
ap.add_argument("--threshold", type=float, default=25.0)
a = ap.parse_args()
doc, fr = _lines.load(a.shot)
frames = sorted(fr)
if a.frames:
    want = set(parse_frames(a.frames))
    frames = [f for f in frames if f in want]
    if not frames:
        die("none of --frames are traced in LINES.json")
blend = os.path.join(ROOT, "shots", a.shot, "scene.blend")
if not os.path.isfile(blend):
    die(f"{blend} not found - run: bash tools/bl.sh shots/{a.shot}/build.py")
tmpj = os.path.join(TMP, f"anchors_{a.shot}_{os.getpid()}.json")
script = os.path.join(ROOT, "tools", "_bl_anchors.py")
env_blend = blend
import subprocess  # noqa: E402
bash = r"C:\Program Files\Git\bin\bash.exe" if os.path.isfile(r"C:\Program Files\Git\bin\bash.exe") else "bash"
r = subprocess.run([bash, os.path.join(ROOT, "tools", "bl.sh").replace("\\", "/"), "--blend", blend.replace("\\", "/"),
                    script.replace("\\", "/"), "--", "--frames", ",".join(map(str, frames)), "--out", tmpj],
                   capture_output=True, cwd=ROOT)
out = (r.stdout or b"").decode("utf-8", "replace") + (r.stderr or b"").decode("utf-8", "replace")
for line in out.splitlines():
    if line.startswith(("[sr]", "[lock]", "[bl]")):
        print(line)
if r.returncode != 0 or not os.path.isfile(tmpj):
    print("\n".join([l for l in out.splitlines() if l.strip()][-25:]), file=sys.stderr)
    die(f"Blender failed (exit {r.returncode})")
ours = json.load(open(tmpj))["anchors"]
os.remove(tmpj)

rows, worst = [], {}
refs = ensure_ref(a.shot, frames)
cdir = os.path.join(ROOT, "shots", a.shot, "cmp")
os.makedirs(cdir, exist_ok=True)
print(f"{'anchor':32s} {'frame':>5s} {'ref px':>14s} {'ours px':>14s} {'err px':>7s}")
for f, rp in zip(frames, refs):
    img = cv2.imread(rp)
    if img.shape[:2] != (564, 1280):
        img = cv2.resize(img, (1280, 564))
    img = (img * 0.7).astype("uint8")
    _lines.draw_lines(img, fr[f]["lines"], single_col=YEL, names=False)
    for n, (rx, ry) in sorted(fr[f]["anchors"].items()):
        rpt = (int(round(rx)), int(round(ry)))
        cv2.circle(img, rpt, 6, YEL, 2, cv2.LINE_AA)
        o = ours.get(n, {}).get(str(f))
        if o is None:
            err, os_ = float("inf"), "MISSING"
        elif o[2] <= 0:
            err, os_ = float("inf"), "BEHIND CAM"
        else:
            err = ((o[0] - rx) ** 2 + (o[1] - ry) ** 2) ** 0.5
            os_ = f"({o[0]:.0f},{o[1]:.0f})"
            opt = (int(round(o[0])), int(round(o[1])))
            cv2.line(img, rpt, opt, RED, 1, cv2.LINE_AA)
            cv2.circle(img, opt, 5, CYAN, 2, cv2.LINE_AA)
        worst[n] = max(worst.get(n, 0.0), err)
        col = (0, 255, 0) if err <= a.threshold else RED
        _lines.text(img, f"{n} {err:.0f}px" if err != float('inf') else f"{n} {os_}", (rpt[0] + 8, rpt[1] - 6), col, 0.4)
        print(f"{n:32s} {f:5d} {f'({rx:.0f},{ry:.0f})':>14s} {os_:>14s} {err:7.1f}")
    _lines.text(img, f"{a.shot} {f:04d}   yellow = reference (LINES.json)   cyan = ours (anchor empties)   red = error",
                (8, 18), (255, 255, 255), 0.5)
    p = os.path.join(cdir, f"anchors_{f:04d}.jpg")
    cv2.imwrite(p, img, [cv2.IMWRITE_JPEG_QUALITY, 90])
    print(f"[anchors] wrote {p}")
extra = sorted(set(ours) - {n for f in frames for n in fr[f]["anchors"]})
if extra:
    print(f"[anchors] note: scene anchors not traced in LINES.json: {', '.join(extra)}")
print("")
npass = 0
for n in sorted(worst):
    ok = worst[n] <= a.threshold
    npass += ok
    print(f"{'PASS' if ok else 'FAIL'}  {n:32s} worst {worst[n]:.1f} px")
print(f"[anchors] layout {'PASS' if npass == len(worst) else 'FAIL'}: {npass}/{len(worst)} anchors within {a.threshold:.0f} px")
