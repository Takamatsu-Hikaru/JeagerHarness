"""Make adjoining-frame sheets using full-quality renders from the saved scenes."""
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
SHOTS = HERE.parent
WIDTH, HEIGHT = 448, 197


def tile(f):
    shot = ("l6_cargo" if f<2610 else "l7_dock_a7" if f<2805 else
            "l8_spine" if f<2985 else "l9_sweep")
    root = SHOTS / shot
    png = (HERE/"out/stitch_l6" if f<2610 else root/"out/final")/f"{f}.png"
    jpg = root/"ref"/f"{f}.jpg"
    if jpg.is_file():
        ref = cv2.imread(str(jpg))
    else:
        video=cv2.VideoCapture(str(SHOTS.parent/"ref"/"source.mp4"))
        video.set(cv2.CAP_PROP_POS_FRAMES,f)
        ok,ref=video.read()
        video.release()
        if not ok: raise ValueError(f"Missing film frame {f}")
    ours = cv2.imread(str(png))
    if ref is None or ours is None or ref.shape != (564,1280,3) or ours.shape!=ref.shape:
        raise ValueError(f"Missing full-size source or render for {f}")
    p = np.zeros((2*HEIGHT+24,WIDTH,3),np.uint8)
    for row,img in enumerate((ref,ours)):
        p[row*HEIGHT:(row+1)*HEIGHT] = cv2.resize(img,(WIDTH,HEIGHT),interpolation=cv2.INTER_AREA)
        cv2.putText(p,("film","render")[row],(7,row*HEIGHT+17),cv2.FONT_HERSHEY_SIMPLEX,.45,(180,184,177),1,cv2.LINE_AA)
    cv2.putText(p,f"{f}    {shot}",(8,2*HEIGHT+17),cv2.FONT_HERSHEY_SIMPLEX,.48,(217,225,220),1,cv2.LINE_AA)
    return p


def sheet(start,end,cols):
    tiles=[tile(f) for f in range(start,end+1)]
    while len(tiles)%cols:tiles.append(np.zeros_like(tiles[0]))
    rows=[np.hstack(tiles[i:i+cols]) for i in range(0,len(tiles),cols)]
    target=HERE/"cmp"/f"stitch_{start}_{end}.jpg"
    if not cv2.imwrite(str(target),np.vstack(rows),[cv2.IMWRITE_JPEG_QUALITY,93]):
        raise OSError(target)
    print(target)


if __name__=="__main__":
    import sys
    groups={"incoming":(2606,2614,5),"spine":(2800,2809,5),"exit":(2984,2985,2)}
    for key in sys.argv[1:] or groups:
        sheet(*groups[key])
