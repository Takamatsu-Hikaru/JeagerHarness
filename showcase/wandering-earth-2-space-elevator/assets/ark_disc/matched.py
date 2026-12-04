from pathlib import Path
import cv2
import numpy as np
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
def sheet(frame, before, after):
    shot='l9_sweep' if frame < 3090 else 'l10_ark_reveal'
    ref=ROOT/'shots'/shot/'ref'/f'{frame}.jpg'
    rows=[]
    for label, path in zip(('reference','before','candidate'),(ref,before,after)):
        im=cv2.imread(str(path))
        if im.shape[:2] == (282,640):
            im=cv2.resize(im,(1280,564),interpolation=cv2.INTER_LINEAR)
            label+=' (half-resolution preview)'
        assert im.shape[:2]==(564,1280)
        bar=np.full((28,1280,3),16,np.uint8)
        cv2.putText(bar,f'{frame}  |  {label}',(12,20),0,.54,(230,230,230),1,cv2.LINE_AA)
        rows.append(np.vstack([bar,im]))
    out=HERE/'preview'/f'matched_{frame}.jpg'
    cv2.imwrite(str(out),np.vstack(rows),[cv2.IMWRITE_JPEG_QUALITY,93])
if __name__=='__main__':
    import sys
    p=HERE/'preview'
    if '3040' in sys.argv: sheet(3040,p/'before_3040.png',p/'render_3040.png')
    for frame,quality in ((3060,'final'),(3080,'preview')):
        if str(frame) in sys.argv:
            sheet(frame,p/f'before_crown_{frame}.png',
                  ROOT/'shots/l9_sweep/out'/quality/f'{frame}.png')
    if '3300' in sys.argv:
        base=ROOT/'shots/l10_ark_reveal'
        sheet(3300,base/'cmp/g04_before/3300.png',base/'out/final/3300.png')
