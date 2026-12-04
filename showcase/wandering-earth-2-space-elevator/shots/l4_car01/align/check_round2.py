"""Compare the shot boundaries and play the inspected six-frame samples at source timing."""
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageDraw

SHOT=Path(__file__).resolve().parents[1]
SHOTS=SHOT.parent
W,H=640,282
SAMPLES=list(range(2130,2310,6))
LIT_REGIONS={
    2170:{"Collar flutes":(485,333,606,455), "Clear space":(678,105,802,190)},
    2245:{"Shadowed left pod":(30,240,100,420), "Far roof reflection":(760,334,910,385)},
    2300:{"Left pod":(382,85,442,156), "Window band":(680,65,855,99),
          "Keel":(702,247,890,329), "Clear space":(82,99,178,185),"Defocused point":(1065,222,1079,236)},
}

def frame(shot,f,kind,q='final'):
    path = shot/'ref'/f'{f}.jpg' if kind=='ref' else shot/'out'/q/f'{f}.png'
    img=cv2.imread(str(path))
    if img is None:
        raise FileNotFoundError(path)
    return img

def small(img):
    return cv2.resize(img,(W,H),interpolation=cv2.INTER_AREA)

def stitch():
    frames=[('l3_ring2',2129),('l4_car01',2130),('l4_car01',2309),('l5_eva',2310)]
    s=Image.new('RGB',(len(frames)*W,2*H+22))
    draw=ImageDraw.Draw(s)
    for i,(shot,f) in enumerate(frames):
        for j,kind in enumerate(('ref','render')):
            im=small(frame(SHOTS/shot,f,kind))
            s.paste(Image.fromarray(im[:,:,::-1]),(W*i,H*j))
        draw.text((W*i+5,2*H+4),f'{shot} {f}     reference above / final below')
    s.save(SHOT/'cmp'/'stitches_r2.jpg',quality=91)

def motion():
    path=SHOT/'cmp'/'motion_r2.mp4'
    w=cv2.VideoWriter(str(path),cv2.VideoWriter_fourcc(*'mp4v'),30,(W*2,H+24))
    if not w.isOpened():
        raise RuntimeError(path)
    for f in SAMPLES:
        images=[small(frame(SHOT,f,t,'preview')) for t in ('ref','render')]
        tile=np.zeros((H+24,W*2,3),np.uint8)
        tile[:H]=np.hstack(images)
        cv2.putText(tile,f'{f}   reference', (10,H+17),cv2.FONT_HERSHEY_SIMPLEX,.47,(200,200,200),1)
        cv2.putText(tile,'round 2   /   sampled every six frames', (W+10,H+17),cv2.FONT_HERSHEY_SIMPLEX,.47,(200,200,200),1)
        for _ in range(6): w.write(tile)
    w.release()
    clip=cv2.VideoCapture(str(path))
    count=int(clip.get(cv2.CAP_PROP_FRAME_COUNT))
    if count != 180: raise RuntimeError(f'Unexpected sample movie duration: {count}')
    clip.release()

def region_report():
    rows=['# Final sample region means','','RGB in the delivered 1280 × 564 files. Rectangles are x0, y0, x1, y1.','',
          '| Frame | Region | Rectangle | Reference RGB | Render RGB |','|---:|---|---|---|---|']
    for f,regions in LIT_REGIONS.items():
        pair=[frame(SHOT,f,t)[:,:,::-1] for t in ('ref','render')]
        for region,(x,y,X,Y) in regions.items():
            means=[im[y:Y,x:X].mean((0,1)).round().astype(int).tolist() for im in pair]
            rows.append(f'| {f} | {region} | {x}, {y}, {X}, {Y} | {means[0]} | {means[1]} |')
    (SHOT/'cmp'/'region_means_r2.md').write_text('\n'.join(rows)+'\n',encoding='utf8')

if __name__=='__main__':
    stitch()
    motion()
    region_report()
