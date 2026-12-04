"""Build the full-speed preview comparison and check both editorial cuts."""
from pathlib import Path
import subprocess
import sys

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
CMP = HERE/"cmp"
START, END = 660, 746
SIZE = (640, 282)

def tile(frame, source):
    p = HERE/"ref"/f"{frame:04d}.jpg" if source else HERE/"out/preview"/f"{frame:04d}.png"
    im = cv2.imread(str(p))
    if im is None or im.std() < 3:
        raise ValueError(f"Missing or blank frame {p}")
    return cv2.resize(im,SIZE,interpolation=cv2.INTER_AREA)

def adjacent(frame):
    # Scene cuts on each side are reviewed from the source clip.
    cap = cv2.VideoCapture(str(HERE.parents[1]/"ref/source.mp4"))
    cap.set(cv2.CAP_PROP_POS_FRAMES,frame)
    ok, im=cap.read()
    cap.release()
    if not ok:
        raise ValueError(f"Cannot read source frame {frame}")
    return cv2.resize(im,SIZE,interpolation=cv2.INTER_AREA)

def label(image,text):
    out=cv2.copyMakeBorder(image,22,0,0,0,cv2.BORDER_CONSTANT)
    cv2.putText(out,text,(8,16),cv2.FONT_HERSHEY_SIMPLEX,.43,(232,235,233),1,cv2.LINE_AA)
    return out

def main():
    cmp_file = CMP/"motion_preview.mp4"
    writer=cv2.VideoWriter(str(cmp_file),cv2.VideoWriter_fourcc(*"mp4v"),30,(1280,304))
    if not writer.isOpened():
        raise IOError(cmp_file)
    try:
        for f in range(START,END+1):
            writer.write(np.hstack([label(tile(f,True),f"Film  {f}"),label(tile(f,False),f"Reconstruction  {f}")]))
    finally:
        writer.release()
    cap=cv2.VideoCapture(str(cmp_file))
    n=0
    while cap.grab():
        n+=1
    cap.release()
    if n != END-START+1:
        raise IOError(f"Comparison decodes {n} frames")
    # A neighbouring shot is shown when an actual preview is available.
    def neighbour(shot,f):
        for quality in ("final","preview"):
            path=HERE.parent/shot/"out"/quality/f"{f:04d}.png"
            if path.is_file():
                im=cv2.imread(str(path))
                if im is not None and im.std()>3:
                    return label(cv2.resize(im,SIZE),f"Neighbour reconstruction  {f}  ({quality})")
        return label(adjacent(f),f"Neighbour source  {f}")
    first, last = tile(START,False),tile(END,False)
    rows=[
        [label(adjacent(659),"Film  659"),label(tile(660,True),"Film  660")],
        [neighbour("x05_ignition",659),label(first,"Reconstruction  660")],
        [label(tile(746,True),"Film  746"),label(adjacent(747),"Film  747")],
        [label(last,"Reconstruction  746"),label(adjacent(747),"Film insert  747")],
        [label(tile(746,True),"Film  746"),label(adjacent(829),"Next in-scope film shot  829")],
        [label(last,"Reconstruction  746"),neighbour("x07_topdown",829)],
    ]
    cv2.imwrite(str(CMP/"cuts.jpg"),np.vstack([np.hstack(row) for row in rows]))
    print(f"{cmp_file.name}: decoded {n} frames at 30 fps")

def render_preview():
    root=HERE.parents[1]
    bash=Path("C:/Program Files/Git/bin/bash.exe")
    for start in range(START,END+1,12):
        end=min(END,start+11)
        subprocess.run([str(bash),"tools/render.sh",HERE.name,"--range",str(start),str(end),
                        "--quality","preview"],cwd=root,check=True)
    for frames,sheet in ((range(660,727,6),"cmp_preview_early"),([732,738,744,746],"cmp_preview_tilt")):
        subprocess.run([sys.executable,"-B","tools/compare.py",HERE.name,"--frames",
                        ",".join(map(str,frames)),"--quality","preview","--out",sheet],cwd=root,check=True)

if __name__=="__main__":
    if "--render" in sys.argv:
        render_preview()
    main()

