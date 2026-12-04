"""Assemble fix-round sheets from this scene's rendered sample set."""
from pathlib import Path
import subprocess
import sys

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import grade_match

COMPARE = (1072,1088,1095,1108,1115,1128,1135,1146)
STRIP = tuple(range(1100,1147,6))
samples = sorted(set(COMPARE + STRIP))
for frame in samples:
    path = HERE / "out"/"final"/f"{frame:04}.png"
    assert path.stat().st_mtime > (HERE/"scene.blend").stat().st_mtime, path
    assert cv2.imread(str(path)).shape == (564,1280,3), path
# Older full-range frames are still in out/final. Fit the shot's standard
# display-space LUT only on the fresh batch; keep grade_match's fitter intact.
grade_match.frames_of = lambda shot, quality: samples
grade_match.ref_frame = lambda frame: cv2.imread(str(HERE/"ref"/f"{frame:04}.jpg"))
grade = grade_match.fit("x08_sky","final",strength=.8)
luts = grade_match.luts_of(grade)
for frame in samples:
    src = HERE / "out"/"final"/f"{frame:04}.png"
    dest = HERE / "out"/"final_graded"/src.name
    assert cv2.imwrite(str(dest),grade_match.apply_luts(cv2.imread(str(src)),luts))
subprocess.run([sys.executable,str(ROOT/"tools"/"compare.py"),"x08_sky","--frames",
                ",".join(map(str,COMPARE)),"--quality","final","--out","cmp_fix"],check=True)
subprocess.run([sys.executable,str(ROOT/"tools"/"ref_strip.py"),
                ";".join(f"x08_sky:{f}" for f in STRIP),str(HERE/"cmp"/"strip_fix.jpg")],check=True)
crops = []
for frame in (1072,1095,1115,1146):
    pair = []
    for folder,ext,label in (("ref","jpg","ref"),("out/final","png","x08")):
        image = cv2.imread(str(HERE/folder/f"{frame:04}.{ext}"))
        crop = image[200:384,554:778].copy()
        cv2.putText(crop,f"{label} {frame}",(4,15),0,.4,(35,220,240),1,cv2.LINE_AA)
        pair.append(crop)
    crops.append(np.vstack(pair))
cv2.imwrite(str(HERE/"cmp"/"pod_detail_fix.jpg"),np.hstack(crops))
