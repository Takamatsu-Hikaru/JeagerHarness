"""Rebuild the reveal comparison plates and 5 fps reference/render review film."""
from pathlib import Path
import subprocess
import sys

import cv2 as cv
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CHECKS = [
    [3090,3096,3102,3108,3114,3115,3116,3120,3126,3132,3138,3144],
    [3150,3156,3162,3168,3174,3180,3186,3192,3198,3200,3204],
    [3210,3216,3222,3228,3234,3240,3246,3252,3258,3264],
    [3270,3276,3282,3288,3294,3300,3306,3312,3318,3321],
]


def read(path):
    im = cv.imread(str(HERE / path))
    if im is None:
        raise FileNotFoundError(path)
    return im


def tile(path, label):
    im = cv.resize(read(path), (640,282), interpolation=cv.INTER_AREA)
    cv.putText(im,label,(9,20),cv.FONT_HERSHEY_SIMPLEX,.54,(230,230,230),1,cv.LINE_AA)
    return im


def compare(frames, name, quality='preview'):
    subprocess.run([sys.executable, str(ROOT/'tools/compare.py'), HERE.name,
                    '--quality',quality,'--frames',','.join(map(str,frames)),'--out',name],
                    check=True,stdout=subprocess.DEVNULL)


def make_evidence():
    for n, group in enumerate(CHECKS,1):
        compare(group, f'cmp_preview_{n}')
    compare([3090,3180,3300], 'cmp_final_check','final')
    compare([3114,3115,3116,3180,3300], 'cmp_polar_earth_title')
    compare([3114,3115,3116,3180,3200], 'cmp_title_and_collar')
    compare(range(3090,3097), 'cmp_incoming_handoff')
    triples=[]
    for f in [3090,3180,3300]:
        triples.append(np.hstack([tile(f'ref/{f}.jpg',f'{f} Reference'),
                                  tile(f'cmp/g04_before/{f}.png','Before'),
                                  tile(f'out/final/{f}.png','Polished')]))
    cv.imwrite(str(HERE/'cmp/g04_reference_before_after.jpg'),np.vstack(triples))
    onset=[]
    for f in [3114,3115,3116,3300]:
        ref=read(f'ref/{f}.jpg')
        ren=cv.resize(read(f'out/preview/{f}.png'),(1280,564))
        onset.append(np.hstack([im[420:502,:348] for im in [ref,ren]]))
    cv.imwrite(str(HERE/'cmp/title_timing.jpg'),np.vstack(onset))
    hubs=[]
    for f in [3180,3300]:
        hubs.append(np.hstack([cv.resize(read(path)[250:405,550:740],(380,310))
                              for path in [f'ref/{f}.jpg',f'out/final/{f}.png']]))
    cv.imwrite(str(HERE/'cmp/g04_hub_samples.jpg'),np.vstack(hubs))
    movie=HERE/'cmp/pullback_5fps.mp4'
    out=cv.VideoWriter(str(movie),cv.VideoWriter_fourcc(*'mp4v'),5,(1280,282))
    frames=list(range(3090,3322,6))+[3321]
    for f in frames:
        out.write(np.hstack([tile(f'ref/{f}.jpg',f'Ref {f}'),tile(f'out/preview/{f}.png',f'Render {f}')]))
    out.release()
    vid=cv.VideoCapture(str(movie))
    count=0
    while vid.read()[0]:
        count+=1
    vid.release()
    if count!=len(frames):
        raise RuntimeError(f'Only {count} movie frames could be read')


if __name__=='__main__':
    make_evidence()
