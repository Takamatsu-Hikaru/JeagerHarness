"""Measure sRGB dark-field levels and the upper quartile of the traced metal
neighbourhoods in matching samples. Width allows for residual contour error."""
import json
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT=Path(__file__).resolve().parents[2]


def sample(shot,quality):
    folder=ROOT/"shots"/shot
    doc=json.loads((folder/"LINES.json").read_text())
    values={}
    for f,entry in doc["frames"].items():
        ref=cv2.imread(str(folder/"ref"/f"{f}.jpg"))
        path=folder/"out"/quality/f"{f}.png"
        if not path.exists():
            continue
        actual=cv2.resize(cv2.imread(str(path)),(1280,564))
        both=np.array([ref[:,:,::-1],actual[:,:,::-1]])
        mask=np.zeros((564,1280),np.uint8)
        lines=[l for name,l in entry["lines"].items() if not name.startswith("fire")]
        if not lines:
            continue
        for line in lines:
            p=np.array(line["pts"],dtype=np.int32)
            cv2.polylines(mask,[p],False,1,19,cv2.LINE_AA)
        # Report order is reference RGB, render RGB. Trim broadcast graphics.
        mask[480:]=0
        region=both[:,mask.astype(bool)]
        if not region.size:
            continue
        values[f]={
            "shadow_p15_rgb":np.percentile(both[:,:480].reshape(2,-1,3),15,axis=1).astype(int).tolist(),
            "line_neighbourhood_p75_rgb":np.percentile(region,75,axis=1).astype(int).tolist(),
            "line_neighbourhood_p95_rgb":np.percentile(region,95,axis=1).astype(int).tolist()}
    (folder/"cmp"/f"grade_{quality}_r2.json").write_text(json.dumps(values,indent=1))
    for f,row in values.items():
        print(shot,f,*row.values())


if __name__=="__main__":
    for shot in ("l2_ring_sep","l3_ring2"):
        sample(shot,sys.argv[1])
