"""Assemble the final videos from rendered shots.
usage: .venv/Scripts/python tools/assemble.py [--quality final|preview] [--keep-timeline]
                                             [--shots a,b] [--extra shot:f0:f1 ...]
For every shot in shots.json (in timeline order) whose out/<quality>/ holds EVERY frame f0..f1:
  build/final/ours.mp4          our frames only (shots in order; with --keep-timeline the full
                                 0..3321 timeline with black frames where shots are missing)
  build/final/side_by_side.mp4  reference on top, ours below, frame number burnt in small
h264, 30 fps. --extra adds shots not in shots.json (e.g. --extra _selftest:660:670) for testing.
Outputs get a suffix _preview when --quality preview."""
import argparse
import os
import subprocess
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import ROOT, REF_MP4, shots, die  # noqa: E402

W, H = 1280, 564


def complete(shot, f0, f1, q):
    d = os.path.join(ROOT, "shots", shot, "out", q)
    missing = [f for f in range(f0, f1 + 1) if not os.path.isfile(os.path.join(d, f"{f:04d}.png"))]
    return missing


class _CvEncoder:
    """Fallback when no ffmpeg executable is available: OpenCV's bundled encoder (mp4v)."""
    def __init__(self, path, w, h):
        self.w = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"mp4v"), 30, (w, h))
        if not self.w.isOpened():
            die(f"OpenCV could not open a video writer for {path}")
        self.stdin = self
        self._h, self._w = h, w

    def write(self, b):
        self.w.write(np.frombuffer(b, np.uint8).reshape(self._h, self._w, 3))

    def close(self):
        self.w.release()

    def wait(self):
        return 0


def encoder(path, w, h):
    import shutil
    ff = shutil.which("ffmpeg")
    if not ff:
        print("[asm] no ffmpeg on PATH - encoding with OpenCV mp4v (larger files, no audio)")
        return _CvEncoder(path, w, h)
    cmd = [ff, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}",
           "-r", "30", "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
           "-pix_fmt", "yuv420p", "-movflags", "+faststart", path]
    return subprocess.Popen(cmd, stdin=subprocess.PIPE)


class RefReader:
    """Sequential reader of ref/source.mp4 by absolute frame index."""
    def __init__(self):
        self.cap = cv2.VideoCapture(REF_MP4)
        self.n = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
        self.pos = 0
        self.last = None

    def get(self, f):
        if f < self.pos - 1 or f > self.pos + 300:
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, f)
            self.pos = f
        while self.pos <= f:
            ok, fr = self.cap.read()
            if not ok:
                return np.zeros((H, W, 3), np.uint8)
            self.last = fr
            self.pos += 1
        return cv2.resize(self.last, (W, H)) if self.last.shape[:2] != (H, W) else self.last


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quality", default="final", choices=["final", "preview", "final_graded", "preview_graded"])
    ap.add_argument("--keep-timeline", action="store_true")
    ap.add_argument("--shots", help="comma list: only these shots")
    ap.add_argument("--extra", action="append", default=[], help="shot:f0:f1 not in shots.json")
    a = ap.parse_args()
    table = [(k, int(v["f0"]), int(v["f1"])) for k, v in shots().items()]
    for e in a.extra:
        try:
            s, f0, f1 = e.split(":")
            table.append((s, int(f0), int(f1)))
        except ValueError:
            die(f"--extra must be shot:f0:f1, got {e}")
    table.sort(key=lambda t: t[1])
    if a.shots:
        want = set(a.shots.split(","))
        table = [t for t in table if t[0] in want]
    use = []
    for s, f0, f1 in table:
        miss = complete(s, f0, f1, a.quality)
        if miss:
            print(f"[asm] skip {s:16s} {f0}..{f1}: {len(miss)} of {f1 - f0 + 1} frames missing in out/{a.quality}")
        else:
            print(f"[asm] use  {s:16s} {f0}..{f1}")
            use.append((s, f0, f1))
    if not use:
        die(f"no shot has a complete out/{a.quality} frame set - nothing to assemble")
    if a.keep_timeline:
        nref = RefReader().n
        frames = [(f, next((s for s, f0, f1 in use if f0 <= f <= f1), None)) for f in range(nref)]
    else:
        frames = [(f, s) for s, f0, f1 in use for f in range(f0, f1 + 1)]
    odir = os.path.join(ROOT, "build", "final")
    os.makedirs(odir, exist_ok=True)
    suf = {"final": "", "preview": "_preview", "final_graded": "_graded", "preview_graded": "_preview_graded"}[a.quality]
    p_ours, p_sbs = os.path.join(odir, f"ours{suf}.mp4"), os.path.join(odir, f"side_by_side{suf}.mp4")
    e1, e2 = encoder(p_ours, W, H), encoder(p_sbs, W, 2 * H)
    ref = RefReader()
    black = np.zeros((H, W, 3), np.uint8)
    for f, s in frames:
        if s is None:
            ours = black
        else:
            im = cv2.imread(os.path.join(ROOT, "shots", s, "out", a.quality, f"{f:04d}.png"))
            ours = black if im is None else (cv2.resize(im, (W, H), interpolation=cv2.INTER_CUBIC)
                                             if im.shape[:2] != (H, W) else im)
        e1.stdin.write(ours.tobytes())
        sbs = np.vstack([ref.get(f), ours])
        lab = f"{f:04d} {s or '-'}"
        cv2.putText(sbs, lab, (8, H + 18), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 3, cv2.LINE_AA)
        cv2.putText(sbs, lab, (8, H + 18), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
        e2.stdin.write(sbs.tobytes())
    for e in (e1, e2):
        e.stdin.close()
        if e.wait() != 0:
            die("ffmpeg encode failed")
    print(f"[asm] {len(frames)} frames ({len(frames) / 30:.1f} s) -> {p_ours}")
    print(f"[asm] side by side -> {p_sbs}")


if __name__ == "__main__":
    main()
