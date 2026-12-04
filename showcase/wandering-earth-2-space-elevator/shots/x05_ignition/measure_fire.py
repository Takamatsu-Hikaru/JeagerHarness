"""Measure x05 on display-referred, 1280x564 images at the release grade."""
import argparse
import json
from pathlib import Path
import sys

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from grade_match import apply_luts, luts_of


def samples(source, frames):
    if source == "film":
        cap = cv2.VideoCapture(str(ROOT / "ref/source.mp4"))
        last = None
        try:
            for f in frames:
                if last != f - 1:
                    cap.set(cv2.CAP_PROP_POS_FRAMES, f)
                ok, im = cap.read()
                if not ok:
                    raise OSError(f"Could not decode film frame {f}")
                yield im
                last = f
        finally:
            cap.release()
    else:
        grade = luts_of(json.loads((HERE / "grade.json").read_text()))
        for f in frames:
            im = cv2.imread(str(HERE / "out/final" / f"{f:04d}.png"))
            if im is None:
                raise OSError(f"Could not read final frame {f}")
            yield apply_luts(im, grade)


def measure(source, frames):
    changes, texture = [], []
    prev = None
    last = None
    for f, im in zip(frames, samples(source, frames)):
        h,w = im.shape[:2]
        assert (w,h) == (1280,564)
        box = im[int(.12*h):int(.80*h),int(.30*w):int(.62*w)]
        gray = cv2.cvtColor(box, cv2.COLOR_BGR2GRAY).astype(np.float32)
        texture.append(np.abs(cv2.Laplacian(gray,cv2.CV_32F)).mean())
        if last == f - 1:
            changes.append(np.abs(gray-prev).mean())
        prev, last = gray, f
    return np.mean(changes), np.mean(texture)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--frames", type=int, nargs="+", default=list(range(600,660)))
    args = ap.parse_args()
    for source in ("film","render"):
        flicker, fine = measure(source,sorted(set(args.frames)))
        print(f"{source}: flicker {flicker:.3f}, fine texture {fine:.3f}")
