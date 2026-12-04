"""Make the boundary cut sheet, sampled motion clip and regional grade readings."""
import json
from pathlib import Path

import cv2
import numpy as np

SHOT = Path(__file__).resolve().parents[1]
OUT = SHOT / "cmp"
FRAMES = [255,260,266,271,277,282,288,293]


def pair(folder, f):
    paths=[folder / f"ref/{f:04}.jpg", folder / f"out/final/{f:04}.png"]
    images=[cv2.imread(str(p)) for p in paths]
    if any(i is None or i.shape[:2] != (564,1280) for i in images):
        raise ValueError(f"Missing full-size image for {folder.name} {f}")
    return images


def tile(image):
    return cv2.resize(image,(640,282),interpolation=cv2.INTER_AREA)


def main():
    columns=[]
    for name,f in [("n01_seat_lock",254),("x03_platform",255),("x03_platform",293),("x04_clamp",294)]:
        ref,ren=pair(SHOT.parent/name,f)
        col=np.vstack([tile(ref),tile(ren)])
        cv2.putText(col,f"{name}  {f}",(12,24),cv2.FONT_HERSHEY_SIMPLEX,.6,(245,245,240),1,cv2.LINE_AA)
        columns.append(col)
    cv2.imwrite(str(OUT/"cuts_r2.jpg"),np.hstack(columns))

    # Hold adjacent samples for their actual source duration at the project frame rate.
    clip=cv2.VideoWriter(str(OUT/"motion_r2_sampled.mp4"),cv2.VideoWriter_fourcc(*"mp4v"),30,(1280,282))
    if not clip.isOpened():
        raise RuntimeError("Could not open the sampled motion output")
    for i,f in enumerate(FRAMES):
        ref,ren=pair(SHOT,f)
        joint=np.hstack([tile(ref),tile(ren)])
        for _ in range((FRAMES[i+1] if i+1<len(FRAMES) else 294)-f):
            clip.write(joint)
    clip.release()

    # Matching source coordinates for the central reading, away from labels or small joints.
    ref,ren=pair(SHOT,271)
    regions={"roof paint":(535,380), "near fairing":(460,425), "sunlit ledge":(600,431),
             "ship side":(701,198), "apron":(599,270), "open sky":(607,55),
             "outside right concrete":(1243,208), "left steam":(55,520),
             "right steam":(1230,525), "inner right bank":(919,445)}
    stats={}
    for name,(x,y) in regions.items():
        stats[name]=[np.round(a[y-4:y+5,x-4:x+5,::-1].mean(axis=(0,1)),1).tolist() for a in (ref,ren)]
    (OUT/"r2_regions.json").write_text(json.dumps({"frame":271,"values":"reference RGB, render RGB",
                                                   "regions":stats},indent=1))


if __name__=="__main__":
    main()
