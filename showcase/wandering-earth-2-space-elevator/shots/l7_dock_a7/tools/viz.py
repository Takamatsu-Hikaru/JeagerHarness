"""Look-and-fix helpers for l7 (reference vs render). Writes into the scratch dir given by --out.
  pair  <quality> <f,f,..> <out.jpg> [width]   ref | ours side by side, one row per frame
  ov    <quality> <f,f,..> <out.jpg>           red = ref, cyan = ours (grey overlay)
  vs    <quality> <f> <out.jpg> [x0,y0,x1,y1]  ref above ours, full res crop
  grid  <f> <out.jpg> [x0,y0,x1,y1] [scale]    reference frame with a labelled pixel grid
  stats <quality> <f,f,..>                     luminance percentiles + lit/dark colour means
"""
import sys
import cv2
import numpy as np

ROOT = "D:/Craft/projects/shot-replica/shots/l7_dock_a7"


def ref(f):
    return cv2.imread(f"{ROOT}/ref/{f:04d}.jpg")


def ours(q, f):
    o = cv2.imread(f"{ROOT}/out/{q}/{f:04d}.png")
    return None if o is None else cv2.resize(o, (1280, 564))


def pair(q, fs, out, W=640):
    H = int(W * 564 / 1280)
    rows = []
    for f in fs:
        r = cv2.resize(ref(f), (W, H))
        o = ours(q, f)
        o = cv2.resize(o, (W, H)) if o is not None else np.zeros_like(r)
        cv2.putText(r, f"ref {f}", (6, 18), 0, 0.55, (0, 255, 255), 1)
        cv2.putText(o, f"ours {f}", (6, 18), 0, 0.55, (0, 255, 255), 1)
        rows.append(np.hstack([r, np.full((H, 4, 3), 255, np.uint8), o]))
    cv2.imwrite(out, np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 88])


def ov(q, fs, out):
    ims = []
    for f in fs:
        ga = cv2.cvtColor(ref(f), cv2.COLOR_BGR2GRAY)
        gb = cv2.cvtColor(ours(q, f), cv2.COLOR_BGR2GRAY)
        o = np.dstack([gb, gb, ga])
        cv2.putText(o, f"{f} red=ref cyan=ours", (8, 20), 0, 0.6, (255, 255, 255), 1)
        ims.append(o)
    cv2.imwrite(out, np.vstack(ims), [cv2.IMWRITE_JPEG_QUALITY, 85])


def vs(q, f, out, crop=(0, 0, 1280, 564)):
    x0, y0, x1, y1 = crop
    a = ref(f)[y0:y1, x0:x1]
    b = ours(q, f)[y0:y1, x0:x1]
    cv2.imwrite(out, np.vstack([a, np.full((4, a.shape[1], 3), 255, np.uint8), b]), [cv2.IMWRITE_JPEG_QUALITY, 90])


def grid(f, out, crop=(0, 0, 1280, 564), sc=1.0):
    x0, y0, x1, y1 = crop
    c = cv2.resize(ref(f)[y0:y1, x0:x1], None, fx=sc, fy=sc, interpolation=cv2.INTER_CUBIC)
    step = 20 if sc >= 2 else 40
    for x in range((x0 // step + 1) * step, x1, step):
        X = int((x - x0) * sc)
        cv2.line(c, (X, 0), (X, c.shape[0]), (0, 200, 255) if x % 100 == 0 else (0, 90, 120), 1)
        if x % 100 == 0:
            cv2.putText(c, str(x), (X + 2, 12), 0, 0.4, (0, 255, 255), 1)
    for y in range((y0 // step + 1) * step, y1, step):
        Y = int((y - y0) * sc)
        cv2.line(c, (0, Y), (c.shape[1], Y), (0, 200, 255) if y % 100 == 0 else (0, 90, 120), 1)
        if y % 100 == 0:
            cv2.putText(c, str(y), (2, Y - 2), 0, 0.4, (0, 255, 255), 1)
    cv2.imwrite(out, c, [cv2.IMWRITE_JPEG_QUALITY, 90])


def stats(q, fs):
    print("frame   ref: mean p50 p90 p99 |  ours: mean p50 p90 p99 | ref lit/dark BGR | ours lit/dark BGR")
    for f in fs:
        a, b = ref(f)[:470], ours(q, f)[:470]

        def st(x):
            g = cv2.cvtColor(x, cv2.COLOR_BGR2GRAY).astype(float)
            p = np.percentile(g, [50, 90, 99])
            lit = x[g >= p[1]].mean(0)
            dark = x[g <= p[0]].mean(0)
            return g.mean(), p, lit, dark
        ra, rp, rl, rd = st(a)
        oa, op, ol, od = st(b)
        print(f"{f}  {ra:5.1f} {rp[0]:4.0f} {rp[1]:4.0f} {rp[2]:4.0f} | {oa:5.1f} {op[0]:4.0f} {op[1]:4.0f} {op[2]:4.0f} | "
              f"{rl.round(0)} {rd.round(0)} | {ol.round(0)} {od.round(0)}")


if __name__ == "__main__":
    c, a = sys.argv[1], sys.argv[2:]
    fl = lambda s: [int(x) for x in s.split(",")]
    tl = lambda s: tuple(int(x) for x in s.split(","))
    if c == "pair":
        pair(a[0], fl(a[1]), a[2], int(a[3]) if len(a) > 3 else 640)
    elif c == "ov":
        ov(a[0], fl(a[1]), a[2])
    elif c == "vs":
        vs(a[0], int(a[1]), a[2], tl(a[3]) if len(a) > 3 else (0, 0, 1280, 564))
    elif c == "grid":
        grid(int(a[0]), a[1], tl(a[2]) if len(a) > 2 else (0, 0, 1280, 564), float(a[3]) if len(a) > 3 else 1.0)
    elif c == "stats":
        stats(a[0], fl(a[1]))
