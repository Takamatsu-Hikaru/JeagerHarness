"""Crop the same relative window from the photo / clay / colour panels of compare_<view>.jpg and stack them, enlarged."""
import sys
from pathlib import Path
from PIL import Image
ROOT=Path(__file__).resolve().parents[2]; D=ROOT/"notes/nose3/N1C"
view,x0,x1,y0,y1=sys.argv[1],*map(float,sys.argv[2:6]); tag=sys.argv[6] if len(sys.argv)>6 else "zoom"
im=Image.open(D/f"compare_{view}.jpg"); W=(im.width-4)//3; H=im.height-40
rows=[]
for i in range(3):
    p=im.crop((i*(W+2)+int(x0*W),int(y0*H),i*(W+2)+int(x1*W),int(y1*H)))
    rows.append(p.resize((p.width*2,p.height*2),Image.LANCZOS))
out=Image.new("RGB",(rows[0].width,sum(r.height for r in rows)+8),(40,40,40)); y=0
for r in rows: out.paste(r,(0,y)); y+=r.height+4
out.save(D/f"{tag}_{view}.jpg",quality=92); print(D/f"{tag}_{view}.jpg")
