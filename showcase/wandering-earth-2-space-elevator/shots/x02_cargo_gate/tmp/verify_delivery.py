"""Package the before/after sheet and a 30 fps timing review of the sampled previews."""
from pathlib import Path
import cv2
import numpy as np

shot=Path(__file__).resolve().parents[1]
cmp=shot/'cmp'
frames=(54,66,76,86,94,104,114,122)
scene_stamp=(shot/'scene.blend').stat().st_mtime
for f in frames:
    path=shot/'out/final'/f'{f:04}.png'
    im=cv2.imread(str(path))
    assert im.shape==(564,1280,3) and im.std()>10 and path.stat().st_mtime>=scene_stamp, f
before=cv2.imread(str(cmp/'cmp_final_check.jpg'))
if not (cmp/'cmp_final_r1.jpg').exists():
    (cmp/'cmp_final_r1.jpg').write_bytes((cmp/'cmp_final_check.jpg').read_bytes())
before=cv2.imread(str(cmp/'cmp_final_r1.jpg'))
rows=[]
for i,f in enumerate((54,94,122)):
    ref=before[:282,i*644:i*644+640]
    old=before[282:564,i*644:i*644+640]
    candidate=cv2.resize(cv2.imread(str(shot/'out/final'/f'{f:04}.png')),(640,282),interpolation=cv2.INTER_AREA)
    label=np.zeros((29,1920,3),np.uint8)+22
    for j,text in enumerate((f'{f:04}   Reference','Round 1','Round 2')):
        cv2.putText(label,text,(j*640+9,20),cv2.FONT_HERSHEY_SIMPLEX,.53,(238,238,238),1,cv2.LINE_AA)
    rows.extend([label,np.hstack((ref,old,candidate))])
assert cv2.imwrite(str(cmp/'cmp_r2_changes.jpg'),np.vstack(rows),[cv2.IMWRITE_JPEG_QUALITY,91])
# Both halves use the same source-frame index. Hold six-frame intervals for .2 s.
movie=cmp/'motion_r2_sampled.mp4'
writer=cv2.VideoWriter(str(movie),cv2.VideoWriter_fourcc(*'mp4v'),30,(1280,282))
assert writer.isOpened()
for f in list(range(54,121,6))+[122]:
    a=cv2.resize(cv2.imread(str(shot/'ref'/f'{f:04}.jpg')),(640,282),interpolation=cv2.INTER_AREA)
    sub='preview' if f<122 else 'final'
    path=shot/'out'/sub/f'{f:04}.png'
    assert path.stat().st_mtime>=scene_stamp
    b=cv2.resize(cv2.imread(str(path)),(640,282),interpolation=cv2.INTER_AREA)
    for _ in range(min(6,122-f) if f<122 else 1):
        writer.write(np.hstack((a,b)))
writer.release()
cap=cv2.VideoCapture(str(movie))
assert int(cap.get(cv2.CAP_PROP_FRAME_COUNT))==69
cap.release()
print('Verified 8 final renders, 12 previews, full-duration sampled playback and before/after sheet.')
