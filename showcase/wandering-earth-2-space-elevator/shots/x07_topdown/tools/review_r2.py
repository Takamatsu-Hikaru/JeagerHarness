"""Merge the three construction surveys and measure the same image regions in each version."""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np

SHOT = Path(__file__).resolve().parents[1]
SAMPLES = [829, 841, 853, 865, 881, 899, 917, 930]
# Small interiors of the top surface, port side, window, open ocean and reflected sun.
REGIONS = {"pad": (451,222,485,253), "rim": (450,365,478,384),
           "side": (313,290,329,312), "glass": (606,338,625,350),
           "deep_water": (1140,250,1250,319), "glitter": (879,8,1010,44)}


def merge_lines():
    out = {"shot": "x07_topdown", "frames": {}, "parts": {}, "ratios": []}
    notes = ["# x07 top-down construction survey"]
    for layer in ("ground", "car", "fx"):
        part = json.loads((SHOT / (layer + "_lines.json")).read_text(encoding="utf-8-sig"))
        notes.append((SHOT / (layer + "_lines.md")).read_text(encoding="utf-8-sig"))
        out["parts"].update(part.get("parts", {}))
        out["ratios"].extend(part.get("ratios", []))
        for f, tr in part["frames"].items():
            target = out["frames"].setdefault(f, {"lines": {}, "anchors": {}})
            for field in target:
                if set(target[field]) & set(tr.get(field, {})):
                    raise ValueError(f"Overlapping names at {f} in {field}")
                target[field].update(tr.get(field, {}))
    (SHOT/"LINES.json").write_text(json.dumps(out,indent=1),encoding="utf-8")
    (SHOT/"LINES.md").write_text("\n\n".join(notes),encoding="utf-8")


def samples(q, frames):
    for f in frames:
        ref = cv2.imread(str(SHOT / "ref" / f"{f:04}.jpg"))
        ren = cv2.imread(str(SHOT / "out" / q / f"{f:04}.png"))
        if ren is None:
            raise FileNotFoundError(f)
        ren = cv2.resize(ren, (1280,564))
        vals = {}
        for n,(x,y,x1,y1) in REGIONS.items():
            if f < 899 and n in ("deep_water","glitter"):
                continue
            vals[n] = [np.median(im[y:y1,x:x1],axis=(0,1))[::-1].astype(int).tolist() for im in (ref,ren)]
        print(f, vals)


def motion():
    frames = [*range(829, 931, 6),930]
    dst = SHOT / "cmp" / "sampled_motion_r2.mp4"
    vid = cv2.VideoWriter(str(dst), cv2.VideoWriter_fourcc(*"mp4v"),30,(1280,308))
    if not vid.isOpened():
        raise OSError("Cannot create MP4")
    for i, f in enumerate(frames):
        images = [cv2.imread(str(SHOT/"ref"/f"{f:04}.jpg")),
                  cv2.imread(str(SHOT/"out/preview"/f"{f:04}.png"))]
        pair = np.hstack([cv2.resize(im,(640,282),interpolation=cv2.INTER_AREA) for im in images])
        pair = cv2.copyMakeBorder(pair,0,26,0,0,cv2.BORDER_CONSTANT)
        for x,label in ((8, "reference"), (648, "x07 round 2")):
            cv2.putText(pair, f"{label}   {f}    /   sampled every six frames", (x,301),
                        cv2.FONT_HERSHEY_SIMPLEX,.48,(235,235,235),1,cv2.LINE_AA)
        for _ in range(frames[i+1]-f if i+1<len(frames) else 1):
            vid.write(pair)
    vid.release()
    cap=cv2.VideoCapture(str(dst))
    assert cap.get(cv2.CAP_PROP_FRAME_COUNT)==102 and cap.read()[0], dst
    cap.release()


def before_after():
    old = cv2.imread(str(SHOT/"cmp/cmp_final_check.jpg"))
    rows=[]
    for f, col in [(853,0),(930,2)]:
        images = [cv2.imread(str(SHOT/"ref"/f"{f:04}.jpg")),
                  old[282:564,col*644:col*644+640],
                  cv2.imread(str(SHOT/"out/final"/f"{f:04}.png"))]
        row=np.hstack([cv2.resize(im,(640,282),interpolation=cv2.INTER_AREA) for im in images])
        row=cv2.copyMakeBorder(row,24,0,0,0,cv2.BORDER_CONSTANT)
        for j,lbl in enumerate(("reference","round 1","round 2")):
            cv2.putText(row,f"{f}   {lbl}",(j*640+7,18),cv2.FONT_HERSHEY_SIMPLEX,.48,(240,240,240),1,cv2.LINE_AA)
        rows.append(row)
    cv2.imwrite(str(SHOT/"cmp/before_after_r2.jpg"),np.vstack(rows))


if __name__ == "__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("mode",choices=["lines","regions","motion","before_after"])
    ap.add_argument("--frames",default=",".join(map(str,SAMPLES)))
    ap.add_argument("--quality",default="final")
    args=ap.parse_args()
    if args.mode=="lines": merge_lines()
    elif args.mode=="regions": samples(args.quality,[int(s) for s in args.frames.split(",")])
    elif args.mode=="motion": motion()
    else: before_after()
