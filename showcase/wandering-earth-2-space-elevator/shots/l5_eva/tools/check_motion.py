"""Render and review the complete moving preview without scheduling a full final render."""
import os,subprocess,sys,cv2,numpy as np
from pathlib import Path
P=Path(__file__).resolve().parents[1]
ROOT=P.parents[1]
os.chdir(ROOT)
os.environ.update({k:str(P/'tools') for k in ('TEMP','TMP','TMPDIR')})
os.environ['PYTHONDONTWRITEBYTECODE']='1'
BASH='C:/Program Files/Git/bin/bash.exe'
PY=str(ROOT/'.venv/Scripts/python.exe')
fs=list(range(2310,2475))
if '--reuse' not in sys.argv:
    frames=fs
    if '--updated' in sys.argv:
        cutoff=(P/'scene.blend').stat().st_mtime
        frames=[f for f in fs if not (P/'out/preview'/f'{f}.png').exists() or (P/'out/preview'/f'{f}.png').stat().st_mtime<cutoff]
    for i in range(0,len(frames),12):
        run=frames[i:i+12]
        subprocess.run([BASH,'tools/render.sh','l5_eva','--frames',','.join(map(str,run)),'--quality','preview'],check=True)
samples=fs[::6]+[2474]
for i in range(0,len(samples),10):
    run=samples[i:i+10]
    subprocess.run([PY,'-B','tools/compare.py','l5_eva','--frames',','.join(map(str,run)),'--out',f'path_{i//10+1}'],check=True)
out=P/'cmp/motion_preview.mp4'
video=cv2.VideoWriter(str(out),cv2.VideoWriter_fourcc(*'mp4v'),30,(1280,282))
if not video.isOpened():raise RuntimeError(out)
def img(p):
    im=cv2.imread(str(p))
    if im is None:raise FileNotFoundError(p)
    return cv2.resize(im,(640,282),interpolation=cv2.INTER_AREA)
for f in fs:
    pair=np.hstack([img(P/'ref'/f'{f}.jpg'),img(P/'out/preview'/f'{f}.png')]);video.write(pair)
video.release()
cap=cv2.VideoCapture(str(out));assert int(cap.get(cv2.CAP_PROP_FRAME_COUNT))==len(fs);cap.release()
# Include the neighbor as it exists on disk at the time of the stitched review.
l6=P.parent/'l6_cargo'
cells=[]
for f in (2470,2472,2474,2475):
    dest=P if f<2475 else l6
    pair=np.vstack([img(dest/'ref'/f'{f}.jpg'),img(dest/'out/preview'/f'{f}.png')])
    cv2.putText(pair,f'{dest.name} {f}',(8,23),cv2.FONT_HERSHEY_SIMPLEX,.6,(15,160,235),2,cv2.LINE_AA)
    cells.append(pair)
cv2.imwrite(str(P/'cmp/stitch.jpg'),np.hstack(cells))
print('Verified 165 preview frames at 30 fps')