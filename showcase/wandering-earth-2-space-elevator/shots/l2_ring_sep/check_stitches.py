"""Review the three cuts using existing renders, plus a 5 fps sampled motion
comparison of the two passages. Never render or modify either neighbour."""
from pathlib import Path
import argparse
import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "shots/l2_ring_sep/cmp"
PAIRS = [
    (("l1_pullout", 1757), ("l2_ring_sep", 1758)),
    (("l2_ring_sep", 1979), ("l3_ring2", 1980)),
    (("l3_ring2", 2129), ("l4_car01", 2130)),
]


def still(shot, f, kind):
    p = ROOT / "shots" / shot
    quality = ""
    if kind == "ref":
        path = p/"ref"/f"{f:04}.jpg"
    else:
        quality = "final" if (p/"out/final"/f"{f:04}.png").exists() else "preview"
        path = p/"out"/quality/f"{f:04}.png"
        neighbor = ROOT/"shots/l3_ring2/cmp/neighbor_l4"/f"{f:04}.png"
        if shot == "l4_car01" and quality == "preview" and neighbor.exists():
            path,quality=neighbor,"final"
    im = cv2.imread(str(path))
    if im is None:
        raise FileNotFoundError(path)
    return cv2.resize(im,(640,282),interpolation=cv2.INTER_AREA), quality


def label(a, s):
    bar = np.full((23,a.shape[1],3),25,np.uint8)
    cv2.putText(bar,s,(8,16),cv2.FONT_HERSHEY_SIMPLEX,.44,(228,228,228),1,cv2.LINE_AA)
    return np.vstack([bar,a])


def seams():
    cells=[]
    for pair in PAIRS:
        group=[]
        for shot,f in pair:
            a,_ = still(shot,f,"ref")
            b,q = still(shot,f,"render")
            group.append(np.hstack([label(a,f"{f}   reference"),label(b,f"{shot}   {q}")]))
        cells.append(np.vstack(group))
    cv2.imwrite(str(OUT / "stitches_r2.jpg"),np.vstack(cells),[cv2.IMWRITE_JPEG_QUALITY,92])


def motion():
    writer = cv2.VideoWriter(str(OUT/"motion_r2.mp4"),cv2.VideoWriter_fourcc(*"mp4v"),5,(1280,304))
    if not writer.isOpened():
        raise RuntimeError("Cannot open comparison video")
    samples = []
    for shot,first,last in (("l2_ring_sep",1758,1979),("l3_ring2",1980,2129)):
        for f in range(first,last+1,6):
            p = ROOT/"shots"/shot/"out/preview"/f"{f:04}.png"
            if not p.exists():
                raise FileNotFoundError(p)
            samples.append((shot,f,p))
    try:
        for shot,f,p in samples:
            ref,_ = still(shot,f,"ref")
            image = cv2.resize(cv2.imread(str(p)),(640,282),interpolation=cv2.INTER_AREA)
            frame = np.hstack([label(ref,f"Reference  {f}"),label(image,f"{shot}  |  one frame in six")])
            writer.write(frame[:304])
    finally:
        writer.release()
    cap=cv2.VideoCapture(str(OUT/"motion_r2.mp4"))
    assert int(cap.get(cv2.CAP_PROP_FRAME_COUNT))==len(samples)
    cap.release()
    print(f"{len(samples)} sampled frames at 5 fps")


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--motion",action="store_true")
    args=parser.parse_args()
    seams()
    if args.motion:
        motion()
