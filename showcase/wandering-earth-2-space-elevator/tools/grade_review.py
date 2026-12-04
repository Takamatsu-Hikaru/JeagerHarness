"""Lead's global grade/light review: one representative frame per shot, reference vs ours.

For every shot in shots.json, takes up to 2 frames that exist in shots/<shot>/out/final (most recent renders),
measures luminance percentiles and the mean RGB of shadow / mid / highlight bands for reference and ours,
prints a table and writes build/review/grade_strip_<n>.jpg (rows: ref | ours | stats).
usage: .venv/Scripts/python tools/grade_review.py [--per-shot 2]
"""
import json, os, sys, glob, subprocess
import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
per = int(sys.argv[sys.argv.index("--per-shot") + 1]) if "--per-shot" in sys.argv else 2
shots = json.load(open("shots.json", encoding="utf-8"))["shots"]
os.makedirs("build/review", exist_ok=True)


def ref_frame(f):
    p = f"build/review/ref/{f:04d}.png"
    if not os.path.exists(p):
        os.makedirs("build/review/ref", exist_ok=True)
        import cv2
        cap = cv2.VideoCapture("ref/source.mp4")
        cap.set(cv2.CAP_PROP_POS_FRAMES, f)
        ok, img = cap.read(); cap.release()
        if not ok:
            raise RuntimeError(f"cannot read reference frame {f}")
        cv2.imwrite(p, img)
    return Image.open(p).convert("RGB")


def stats(im):
    a = np.asarray(im.resize((320, 141))).astype(np.float32)
    a = a[:int(a.shape[0] * 0.82)]          # drop the subtitle band
    y = 0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2]
    p5, p50, p95 = np.percentile(y, [5, 50, 95])
    out = {"p5": p5, "p50": p50, "p95": p95}
    for name, lo, hi in (("sh", 0, 25), ("mid", 40, 60), ("hi", 90, 100)):
        a_, b_ = np.percentile(y, [lo, hi])
        m = (y >= a_) & (y <= b_)
        out[name] = a[m].mean(axis=0) if m.any() else np.zeros(3)
    return out


rows, table = [], []
for sid, s in shots.items():
    files = sorted(glob.glob(f"shots/{sid}/out/final/*.png"), key=os.path.getmtime, reverse=True)
    frames = sorted({int(os.path.basename(f)[:4]) for f in files[:12]})
    if not frames:
        table.append(f"{sid:16s} NO FINAL RENDERS"); continue
    pick = [frames[len(frames) // 2]] if per == 1 else sorted({frames[len(frames) // 3], frames[(2 * len(frames)) // 3]})
    for f in pick:
        r, o = ref_frame(f), Image.open(f"shots/{sid}/out/final/{f:04d}.png").convert("RGB").resize((1280, 564))
        sr_, so = stats(r), stats(o)
        def c(v): return "%3d,%3d,%3d" % tuple(int(x) for x in v)
        line = (f"{sid:16s} {f:4d}  luma p5/p50/p95 ref {sr_['p5']:5.1f}/{sr_['p50']:5.1f}/{sr_['p95']:5.1f}  ours {so['p5']:5.1f}/{so['p50']:5.1f}/{so['p95']:5.1f}"
                f"  | shadow ref {c(sr_['sh'])} ours {c(so['sh'])} | mid ref {c(sr_['mid'])} ours {c(so['mid'])} | hi ref {c(sr_['hi'])} ours {c(so['hi'])}")
        table.append(line)
        rows.append((sid, f, r.resize((480, 211)), o.resize((480, 211)), sr_, so))

print("\n".join(table))
per_img = 8
for n in range(0, len(rows), per_img):
    chunk = rows[n:n + per_img]
    W, H = 480 * 2 + 300, 211
    im = Image.new("RGB", (W, H * len(chunk)), (18, 18, 18)); d = ImageDraw.Draw(im)
    for i, (sid, f, r, o, sr_, so) in enumerate(chunk):
        y = i * H
        im.paste(r, (0, y)); im.paste(o, (480, y))
        d.text((6, y + 4), f"REF {sid} {f}", fill=(255, 220, 0)); d.text((486, y + 4), "OURS", fill=(0, 220, 255))
        t = [f"p5/50/95 ref {sr_['p5']:.0f}/{sr_['p50']:.0f}/{sr_['p95']:.0f}", f"         ours {so['p5']:.0f}/{so['p50']:.0f}/{so['p95']:.0f}"]
        for k in ("sh", "mid", "hi"):
            t.append(f"{k:3s} ref {tuple(int(x) for x in sr_[k])}")
            t.append(f"    ours {tuple(int(x) for x in so[k])}")
        for j, line in enumerate(t):
            d.text((970, y + 6 + j * 22), line, fill=(230, 230, 230))
        # colour chips
        for j, k in enumerate(("sh", "mid", "hi")):
            d.rectangle([1200, y + 8 + j * 60, 1225, y + 30 + j * 60], fill=tuple(int(x) for x in sr_[k]))
            d.rectangle([1230, y + 8 + j * 60, 1255, y + 30 + j * 60], fill=tuple(int(x) for x in so[k]))
    p = f"build/review/grade_strip_{n // per_img}.jpg"; im.save(p, quality=85); print("wrote", p)
