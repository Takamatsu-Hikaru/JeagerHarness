"""LINES.json loading + drawing helpers shared by tools/anchors.py and tools/lines_draw.py."""
import json
import os

import cv2

from _common import ROOT, die

KIND_COL = {  # BGR
    "silhouette": (0, 220, 255), "fold": (255, 190, 0), "seam": (0, 140, 255),
    "step": (255, 0, 255), "paint": (0, 220, 0),
}
OTHER = (230, 230, 230)


def load(shot):
    p = os.path.join(ROOT, "shots", shot, "LINES.json")
    if not os.path.isfile(p):
        die(f"{p} not found (see DESIGN.md section 14 for the format)")
    try:
        d = json.load(open(p, encoding="utf-8"))
    except json.JSONDecodeError as e:
        die(f"{p} is not valid JSON: {e}")
    fr = d.get("frames")
    if not isinstance(fr, dict) or not fr:
        die(f"{p}: needs a non-empty 'frames' object keyed by frame number")
    out = {}
    for k, v in fr.items():
        try:
            f = int(k)
        except ValueError:
            die(f"{p}: frame key {k!r} is not a number")
        anchors = v.get("anchors", {}) or {}
        lines = v.get("lines", {}) or {}
        for n, xy in anchors.items():
            if not (isinstance(xy, (list, tuple)) and len(xy) == 2):
                die(f"{p}: frame {k} anchor {n!r} must be [x, y], got {xy!r}")
        for n, ln in lines.items():
            pts = ln.get("pts") if isinstance(ln, dict) else None
            if not pts or any(len(q) != 2 for q in pts):
                die(f"{p}: frame {k} line {n!r} needs 'pts': [[x,y], ...]")
        out[f] = {"anchors": anchors, "lines": lines}
    return d, out


def text(img, s, org, col, scale=0.42):
    x, y = int(org[0]), int(org[1])
    (tw, th), bl = cv2.getTextSize(s, cv2.FONT_HERSHEY_SIMPLEX, scale, 1)
    x = max(0, min(x, img.shape[1] - tw - 2))
    y = max(th + 2, min(y, img.shape[0] - bl - 2))
    cv2.rectangle(img, (x - 2, y - th - 2), (x + tw + 2, y + bl + 1), (0, 0, 0), -1)
    cv2.putText(img, s, (x, y), cv2.FONT_HERSHEY_SIMPLEX, scale, col, 1, cv2.LINE_AA)


def draw_lines(img, lines, single_col=None, names=True):
    for n, ln in lines.items():
        col = single_col or KIND_COL.get(str(ln.get("kind", "")).lower(), OTHER)
        pts = [(int(round(x)), int(round(y))) for x, y in ln["pts"]]
        for a, b in zip(pts[:-1], pts[1:]):
            cv2.line(img, a, b, col, 2, cv2.LINE_AA)
        if len(pts) == 1:
            cv2.circle(img, pts[0], 3, col, -1)
        if names:
            text(img, n, (pts[0][0] + 4, pts[0][1] - 4), col, 0.38)


def legend(img):
    y = 16
    for k, c in list(KIND_COL.items()) + [("other", OTHER)]:
        cv2.line(img, (img.shape[1] - 130, y - 4), (img.shape[1] - 105, y - 4), c, 2)
        text(img, k, (img.shape[1] - 100, y), c, 0.4)
        y += 16
