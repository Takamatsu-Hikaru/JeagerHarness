"""Assemble the station-to-station moving comparison and full-resolution seam."""
from pathlib import Path
import cv2
import numpy as np

HERE=Path(__file__).resolve().parent
REVEAL=HERE.parent/'l10_ark_reveal'
CMP=HERE/'cmp'

def read(path):
    im=cv2.imread(str(path))
    if im is None:
        raise OSError(path)
    return im

def labelled(im,label):
    im=im.copy()
    cv2.putText(im,label,(12,24),cv2.FONT_HERSHEY_SIMPLEX,.62,(0,0,0),3,cv2.LINE_AA)
    cv2.putText(im,label,(12,24),cv2.FONT_HERSHEY_SIMPLEX,.62,(241,241,233),1,cv2.LINE_AA)
    return im

def pair(shot,f,quality):
    ref=read(shot/'ref'/f'{f}.jpg')
    ren=read(shot/'out'/quality/f'{f}.png')
    h,w=ren.shape[:2]
    return labelled(cv2.resize(ref,(w,h),interpolation=cv2.INTER_AREA),f'Film {f}'),labelled(ren,f'Blender {f}')

def main():
    film,ours=zip(pair(HERE,3089,'final'),pair(REVEAL,3090,'final'))
    seam=np.vstack((np.hstack(film),np.hstack(ours)))
    cv2.imwrite(str(CMP/'stitch_3089_3090.jpg'),seam)
    old=read(CMP/'cmp_before.jpg')
    rows=[]
    for i,f in enumerate([2985,2991,3005,3025,3040,3060,3080,3089]):
        a,b=pair(HERE,f,'preview')
        r,c=divmod(i,4)
        y,x=r*590+282,c*644
        baseline=labelled(old[y:y+282,x:x+640],f'Before {f}')
        rows.append(np.hstack((a,baseline,b)))
    cv2.imwrite(str(CMP/'sweep_revision.jpg'),np.vstack(rows))
    clip_path=CMP/'sweep_into_reveal.mp4'
    writer=cv2.VideoWriter(str(clip_path),cv2.VideoWriter_fourcc(*'mp4v'),30,(1280,282))
    if not writer.isOpened():
        raise RuntimeError('MP4 writer unavailable')
    try:
        for f in range(2985,3097):
            shot=HERE if f<3090 else REVEAL
            writer.write(np.hstack(pair(shot,f,'preview')))
    finally:
        writer.release()
    capture=cv2.VideoCapture(str(clip_path))
    count=0
    while capture.read()[0]:
        count+=1
    capture.release()
    assert count==112,count
    print('Decoded 112 consecutive comparison frames at 30 fps')
if __name__=='__main__':
    main()
