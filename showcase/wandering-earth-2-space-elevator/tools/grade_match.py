"""Per-shot grade match to the reference, applied to rendered PNGs (display space).

  fit   : .venv/Scripts/python tools/grade_match.py fit <shot> [--quality final] [--strength 0.8]
          Pools pixels of every rendered frame in shots/<shot>/out/<quality>/ and the same reference frames,
          and fits one monotone tone curve per channel (ours -> reference) through matched quantiles.
          Writes shots/<shot>/grade.json and shots/<shot>/cmp/grade_fit.jpg (ref | before | after).
  apply : .venv/Scripts/python tools/grade_match.py apply <shot> [--quality final]
          Applies grade.json to every PNG in out/<quality>/ -> out/<quality>_graded/ (originals untouched).
  all   : fit + apply for every shot in shots.json that has renders.

Why after rendering: the Blender compositor works in scene-linear space before the view transform, so a
curve measured on display images cannot be placed there exactly. Here it is exact and costs nothing.
The fit ignores the subtitle band (bottom 18%) and the watermark corner (top-left 12% x 10%) of the reference.
`strength` blends the fitted curve with identity (1.0 = full match) so content differences are not over-fitted.
"""
import argparse, glob, json, os, sys
import cv2
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QS = np.array([0.01, 0.05, 0.15, 0.3, 0.5, 0.7, 0.85, 0.95, 0.99])


def ref_frame(f, cache={}):
    p = os.path.join(ROOT, "build", "review", "ref", f"{f:04d}.png")
    if not os.path.exists(p):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        cap = cv2.VideoCapture(os.path.join(ROOT, "ref", "source.mp4"))
        cap.set(cv2.CAP_PROP_POS_FRAMES, f); ok, img = cap.read(); cap.release()
        if not ok:
            raise RuntimeError(f"cannot read reference frame {f}")
        cv2.imwrite(p, img)
    return cv2.imread(p)


def mask(h, w):
    m = np.ones((h, w), bool)
    m[int(h * 0.82):, :] = False
    m[:int(h * 0.10), :int(w * 0.12)] = False
    return m


def frames_of(shot, q):
    return sorted(int(os.path.basename(p)[:4]) for p in glob.glob(os.path.join(ROOT, "shots", shot, "out", q, "*.png")))


def lut_from_points(xs, ys):
    xs = np.concatenate([[0], xs, [255]]); ys = np.concatenate([[0], ys, [255]])
    ys = np.maximum.accumulate(ys)                   # monotone
    return np.clip(np.interp(np.arange(256), xs, ys), 0, 255).astype(np.uint8)


def fit(shot, q, strength, max_frames=24):
    fr = frames_of(shot, q)
    if not fr:
        print(f"[grade] {shot}: no renders in out/{q}"); return None
    if len(fr) > max_frames:
        fr = [fr[i] for i in np.linspace(0, len(fr) - 1, max_frames).astype(int)]
    ours_px, ref_px = [], []
    for f in fr:
        o = cv2.imread(os.path.join(ROOT, "shots", shot, "out", q, f"{f:04d}.png"))
        r = ref_frame(f)
        o = cv2.resize(o, (320, 141), interpolation=cv2.INTER_AREA)
        r = cv2.resize(r, (320, 141), interpolation=cv2.INTER_AREA)
        m = mask(141, 320)
        ours_px.append(o[m]); ref_px.append(r[m])
    O = np.concatenate(ours_px).astype(np.float32); R = np.concatenate(ref_px).astype(np.float32)
    curves = {}
    for c, name in enumerate("BGR"):
        xo = np.quantile(O[:, c], QS); yr = np.quantile(R[:, c], QS)
        # de-duplicate flat runs of x (e.g. many pure-black pixels)
        xs, ys = [], []
        for x, y in zip(xo, yr):
            if xs and x <= xs[-1] + 0.5:
                ys[-1] = max(ys[-1], y); continue
            xs.append(float(x)); ys.append(float(y))
        ys = [x + strength * (y - x) for x, y in zip(xs, ys)]
        curves[name] = [[round(x, 2), round(y, 2)] for x, y in zip(xs, ys)]
    g = {"shot": shot, "quality": q, "strength": strength, "frames": fr, "curves": curves}
    json.dump(g, open(os.path.join(ROOT, "shots", shot, "grade.json"), "w"), indent=1)
    # check sheet: 3 spread frames, ref | before | after
    luts = luts_of(g)
    rows = []
    for f in [fr[0], fr[len(fr) // 2], fr[-1]]:
        o = cv2.imread(os.path.join(ROOT, "shots", shot, "out", q, f"{f:04d}.png"))
        o = cv2.resize(o, (426, 188)); r = cv2.resize(ref_frame(f), (426, 188))
        rows.append(np.hstack([r, o, apply_luts(o, luts)]))
    os.makedirs(os.path.join(ROOT, "shots", shot, "cmp"), exist_ok=True)
    cv2.imwrite(os.path.join(ROOT, "shots", shot, "cmp", "grade_fit.jpg"), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 85])
    def med(a): return [int(np.median(a[:, c])) for c in (2, 1, 0)]
    after = np.stack([luts[c][O[:, c].astype(np.uint8)] for c in range(3)], 1)
    print(f"[grade] {shot:16s} frames={len(fr):2d} median RGB ref {med(R)} ours {med(O)} -> graded {med(after)}")
    return g


def luts_of(g):
    return [lut_from_points(np.array([p[0] for p in g["curves"][n]]), np.array([p[1] for p in g["curves"][n]])) for n in "BGR"]


def apply_luts(img, luts):
    return np.dstack([cv2.LUT(img[..., c], luts[c]) for c in range(3)])


def apply(shot, q):
    p = os.path.join(ROOT, "shots", shot, "grade.json")
    if not os.path.exists(p):
        print(f"[grade] {shot}: no grade.json, skipped"); return
    luts = luts_of(json.load(open(p)))
    src = os.path.join(ROOT, "shots", shot, "out", q); dst = src + "_graded"
    os.makedirs(dst, exist_ok=True)
    n = 0
    for f in sorted(glob.glob(os.path.join(src, "*.png"))):
        cv2.imwrite(os.path.join(dst, os.path.basename(f)), apply_luts(cv2.imread(f), luts)); n += 1
    print(f"[grade] {shot}: graded {n} frames -> out/{q}_graded")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["fit", "apply", "all"])
    ap.add_argument("shot", nargs="?")
    ap.add_argument("--quality", default="final")
    ap.add_argument("--strength", type=float, default=0.8)
    a = ap.parse_args()
    shots = [a.shot] if a.shot else list(json.load(open(os.path.join(ROOT, "shots.json")))["shots"])
    for s in shots:
        if a.cmd in ("fit", "all"):
            fit(s, a.quality, a.strength)
        if a.cmd in ("apply", "all"):
            apply(s, a.quality)


if __name__ == "__main__":
    main()
