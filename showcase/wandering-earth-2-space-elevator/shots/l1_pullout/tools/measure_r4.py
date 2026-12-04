"""Measure the two outer front nozzles in final image pixels and assemble the R4 evidence."""
from pathlib import Path
import sys

import cv2
import numpy as np

SHOT = Path(__file__).resolve().parents[1]
NEXT = SHOT.parent / "l2_ring_sep"
# Outer nozzle film trace (x, lip y, pod top y, half-width, dx/dy).
TRACE = {1733:(144,317,87,16,-.055), 1745:(189,267,77,13,-.064),
         1757:(241,240,87,11,-.073)}
MODEL = {1733:(140,318,88,17,-.057),1745:(187,267,83,14,-.068),
         1757:(238,240,86,11,-.076)}


RIGHT_TRACE = {1733:(1115,313,88,16,.062), 1745:(1021,257,65,13,.066),
               1757:(942,225,65,11,.070)}
RIGHT_MODEL = {1733:(1121,316,80,17,.060), 1745:(1027,257,72,14,.068),
               1757:(948,222,72,11,.075)}


def read(shot, frame, level):
    path = shot/('ref' if level=='film' else 'out/'+level)/f"{frame}.{'jpg' if level=='film' else 'png'}"
    img=cv2.imread(str(path))
    if img is None:
        raise FileNotFoundError(path)
    return cv2.resize(img,(1280,564),interpolation=cv2.INTER_LINEAR)


def profile(img, trace):
    x,lip,top,r,slope=trace
    height=lip-top
    rgb=img[:,:,::-1].astype(float)
    axis = []
    edge = []
    for y in range(lip,564):
        cx=round(x+(y-lip)*slope)
        stripe=rgb[y,cx-r:cx+r+1]
        axis.append(np.median(stripe[r-r//4:r+r//4+1],axis=0))
        edge.append(np.median(stripe[[round(.14*r),round(1.86*r)]],axis=0))
    axis = np.asarray(axis)
    edge = np.asarray(edge)
    # End of connected luminous body. Close only small gaps inside the dark pocket.
    warm=axis[:,0]>183
    warm=cv2.morphologyEx(warm.astype('uint8')[:,None],cv2.MORPH_CLOSE,np.ones((9,1),np.uint8))[:,0]
    off=np.where(warm[20:]==0)[0]
    length=20+int(off[0]) if len(off) else len(warm)
    def band(data,lo,hi):
        return np.median(data[round(lo*length):round(hi*length)],axis=0).round().astype(int).tolist()
    return dict(length=length,ratio=round(length/height,2), body=band(axis,.18,.88),
                lip=band(axis,.04,.16),peak=band(axis,.29,.48),pocket=band(axis,.54,.68),
                tip=band(axis,.76,.89),edge=band(edge,.18,.72),wake=band(axis,1.22,1.38))


def labelled(a,title):
    bar=np.zeros((24,a.shape[1],3),np.uint8)+24
    cv2.putText(bar,title,(8,17),cv2.FONT_HERSHEY_SIMPLEX,.48,(235,235,235),1,cv2.LINE_AA)
    return np.vstack([bar,a])


def main(level):
    rows=[]
    for side, source in [(side, source) for side in ('left','right') for source in ('film',level)]:
        cols=[]
        for frame in TRACE:
            im=read(SHOT,frame,source)
            film = source == 'film'
            traces = (TRACE if film else MODEL) if side=='left' else (RIGHT_TRACE if film else RIGHT_MODEL)
            stats = profile(im, traces[frame])
            cx,cy={1733:(1220,325),1745:(1120,295),1757:(1030,282)}[frame]
            lum=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY)
            stats['curtain_Y']=int(np.median(lum[cy-25:cy+26,cx-12:cx+13]))
            print(frame,side,source,stats)
            x,lip,*_=TRACE[frame]
            start = x-125 if side=='left' else RIGHT_TRACE[frame][0]-175
            start = min(1280-324,start)
            crop=im[max(0,lip-235):lip+242,start:start+324]
            cols.append(labelled(cv2.resize(crop,(324,477)),f'{frame}   {side} pod   {source}'))
        rows.append(np.hstack(cols))
    out=SHOT/'cmp'
    cv2.imwrite(str(out/f'fire_r4_{level}.jpg'), np.vstack(rows),[cv2.IMWRITE_JPEG_QUALITY,94])
    if level=='final':
        rows=[]
        for label,k1,k2 in [('Film','film','film'),('Render','final','final')]:
            rows.append(np.hstack([labelled(cv2.resize(read(shot,f,k),(800,352),interpolation=cv2.INTER_AREA),
                                            f'{label}   {f}   {shot.name}')
                                   for shot,f,k in [(SHOT,1757,k1),(NEXT,1758,k2)]]))
        cv2.imwrite(str(out/'stitch_1757_1758.jpg'),np.vstack(rows),[cv2.IMWRITE_JPEG_QUALITY,94])


if __name__=='__main__':
    main(sys.argv[1])
