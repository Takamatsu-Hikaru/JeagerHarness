"""Make a reference-over-render contact sheet spanning both shot directories."""
import argparse
from pathlib import Path
from PIL import Image, ImageDraw

BASE=Path(__file__).resolve().parents[2]
ap=argparse.ArgumentParser()
ap.add_argument('--frames',default=','.join(map(str,range(2470,2480))))
ap.add_argument('--name',default='stitch_r4.jpg')
ap.add_argument('--quality',default='final')
args=ap.parse_args()
fs=list(map(int,args.frames.split(',')))
width,height=480,212
cols=min(5,len(fs))
sheet=Image.new('RGB',(cols*width,((len(fs)+cols-1)//cols)*(height*2+24)),(20,23,25))
d=ImageDraw.Draw(sheet)
for idx,f in enumerate(fs):
    shot='l5_eva' if f<2475 else 'l6_cargo'
    p=BASE/shot
    x,y=idx%cols*width,idx//cols*(height*2+24)
    for j,path in enumerate([p/'ref'/f'{f}.jpg',p/'out'/args.quality/f'{f}.png']):
        with Image.open(path) as im:
            sheet.paste(im.resize((width,height),Image.Resampling.LANCZOS),(x,y+24+j*height))
    d.text((x+5,y+5),f'{shot}  {f}    film / render',fill=(225,226,221))
sheet.save(BASE/'l6_cargo'/'cmp'/args.name,quality=93)

