"""Review the fixed handoffs and compare the previous and current renders at the same frames."""
import json
from pathlib import Path
import cv2
import numpy as np
from PIL import Image,ImageDraw

BASE=Path(__file__).resolve().parents[2]
L5,L6,L7=[BASE/s for s in ('l5_eva','l6_cargo','l7_dock_a7')]
EARLIER={
    L5:('cmp_final_check.jpg',[2310,2320,2340,2360,2380,2400,2424,2430,2452,2470,2472,2474]),
    L6:('cmp_r3.jpg',[2475,2499,2523,2547,2560,2577,2595,2609])
}
FINAL={L5:[2310,2340,2380,2424,2452,2465,2470,2471,2472,2473,2474],
       L6:[2475,2476,2477,2478,2479,2499,2523,2547,2560,2577,2595,2609]}

def read(p):
    with Image.open(p) as img:
        return img.convert('RGB')

def contact():
    fs=[2310,2424,2474,2475,2499,2523,2577,2595,2609]
    w,h=420,185
    im=Image.new('RGB',(3*w,3*(3*h+26)),(20,24,26));draw=ImageDraw.Draw(im)
    for i,f in enumerate(fs):
        shot=L5 if f<2475 else L6
        name,keys=EARLIER[shot]
        row,col=divmod(keys.index(f),4)
        src=read(shot/'cmp'/name)
        before=src.crop((col*644,row*590+282,col*644+640,row*590+564))
        x,y=(i%3)*w,(i//3)*(3*h+26)
        draw.text((x+4,y+5),f'{f}    reference / previous final / R4 final',fill='white')
        for j,img in enumerate([read(shot/'ref'/f'{f}.jpg'),before,read(shot/'out/final'/f'{f}.png')]):
            im.paste(img.resize((w,h),Image.Resampling.LANCZOS),(x,y+26+j*h))
    im.save(L6/'cmp/r4_before_after.jpg',quality=92)

def motion(directory,frames,suffix,box):
    ims=[cv2.imread(str(d/directory/f'{f}.{suffix}'),0) for d,f in zip((L5,L6),frames)]
    x,y,w,h=box
    mask=np.zeros_like(ims[0]);mask[y:y+h,x:x+w]=255
    p=cv2.goodFeaturesToTrack(ims[0],120,.012,4,mask=mask)
    args=dict(winSize=(35,35),maxLevel=4)
    q,ok,_=cv2.calcOpticalFlowPyrLK(*ims,p,None,**args)
    back,ok2,_=cv2.calcOpticalFlowPyrLK(ims[1],ims[0],q,None,**args)
    keep=(ok[:,0]>0)&(ok2[:,0]>0)&(np.linalg.norm((back-p)[:,0],axis=1)<1.0)
    d=(q-p)[keep,0]
    if not len(d): return {'accepted':0}
    return {'accepted':len(d),'median_xy':np.median(d,axis=0).round(1).tolist()}

def main():
    for shot,fs in FINAL.items():
        for f in fs:
            p=shot/'out/final'/f'{f}.png'
            assert read(p).size==(1280,564),p
            assert p.stat().st_mtime>=(shot/'scene.blend').stat().st_mtime,p
    contact()
    measurements={}
    for name,box in [('sled',(770,225,260,209)),('tank',(100,76,115,213)),('shield',(40,340,420,150))]:
        measurements[name]={k:motion(d,(2474,2475),ext,box) for k,d,ext in
                            [('film','ref','jpg'),('render','out/final','png')]}
    print(json.dumps(measurements))
    (L6/'cmp/stitch_motion_r4.json').write_text(json.dumps(measurements,indent=2))
    # Show the latest available L7 preview beside the approved-frame L6 output.
    im=Image.new('RGB',(1280,592),(17,20,22));draw=ImageDraw.Draw(im)
    for x,(shot,f,quality) in enumerate(((L6,2609,'final'),(L7,2610,'preview'))):
        draw.text((640*x+5,7),f'{shot.name}  {f}  {quality}',fill='white')
        for j,img in enumerate((shot/'ref'/f'{f}.jpg',shot/'out'/quality/f'{f}.png')):
            im.paste(read(img).resize((640,282),Image.Resampling.LANCZOS),(640*x,28+j*282))
    im.save(L6/'cmp/l7_handoff_r4.jpg',quality=92)

if __name__=='__main__': main()

