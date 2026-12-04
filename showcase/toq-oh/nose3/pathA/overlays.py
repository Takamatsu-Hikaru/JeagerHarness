"""Render dimensionless grid/trace sheets. Run with the project Python."""
from collections import defaultdict
import numpy as np
from scipy.interpolate import make_interp_spline
from PIL import Image, ImageDraw, ImageFont
from trace_views import crop, DEST, MARKS

TYPES = {"seam":([1,7,13,16],"#ff6b76"),"step":([2,3,4,5,6,11,17,18,25],"#27ebef"),
         "fold":([8,14],"#ffd959"),"part":([9,12,21,22,24],"#a3ff75"),
         "opening":([10,19,20,23],"#ec8aff"),"paint":([15],"#85adff")}
NAMES = dict(enumerate("centre seam|visor well|upper step|lower step|brow|lamp ledge|tip joint|hood chine|lenses|cheek slot|centre nick|roller|back edge|shoulder|stripe|sill joint|doors|windows|pivot|front bore|crown|chin|fork opening|skids|ribbed block".split("|"),1))

def main():
    out = DEST/"analysis/overlays"
    out.mkdir(parents=True,exist_ok=True)
    for name, marks in MARKS.items():
        im = crop(name)
        base = Image.new("RGB",(im.width*2,im.height+108),(26,30,33))
        base.paste(im,(0,0)); base.paste(im,(im.width,0))
        pen = ImageDraw.Draw(base,"RGBA")
        for x in range(0,im.width,40):
            pen.line((x,0,x,im.height),fill=(255,255,255,80))
        for y in range(0,im.height,40):
            pen.line((0,y,im.width,y),fill=(255,255,255,80))
        used = defaultdict(list)
        for line in marks.strip().splitlines():
            ident,kind,*coords=line.split()
            k=int(ident); color=next(c for ids,c in TYPES.values() if k in ids)
            pts=np.array([tuple(map(float,p.split(","))) for p in coords])
            pts[:,0]+=im.width
            if kind=="E":
                pen.ellipse(tuple(pts.flatten()),outline=color,width=2)
            else:
                if kind=="C":
                    t=np.r_[0,np.cumsum(np.linalg.norm(np.diff(pts,axis=0),axis=1))]
                    pts=make_interp_spline(t,pts,k=min(2,len(t)-1))(np.linspace(0,t[-1],80))
                pen.line(list(map(tuple,pts)),fill=color,width=2)
            used[k].append(pts[len(pts)//2])
        occupied=[]
        for i,(k,positions) in enumerate(sorted(used.items())):
            x,y=positions[0]; x=int(x); y=int(y)
            label=(x+5,y-13)
            while any(abs(label[0]-a)<20 and abs(label[1]-b)<13 for a,b in occupied):
                label=(label[0]+10,label[1]+13)
            occupied.append(label)
            color=next(c for ids,c in TYPES.values() if k in ids)
            pen.text(label,str(k),fill=color,stroke_width=2,stroke_fill="black")
            col=i%4; row=i//4
            pen.text((8+col*base.width//4,im.height+32+17*row),f"{k:02}  {NAMES[k]}",fill=color)
        pen.text((8,im.height+8),f"bg_{name}    /    proportion grid     +     interpreted mould edges",fill="white")
        base.save(out/f"bg_{name}.jpg",quality=93)
if __name__=="__main__":
    main()
