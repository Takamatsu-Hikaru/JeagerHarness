"""Arrange the uncensored photo crop, monochrome render and coloured render at comparable size."""
import argparse
import os
from pathlib import Path
from tempfile import gettempdir
from PIL import Image, ImageChops, ImageDraw, ImageFont
from trace_views import crop,DEST

# Bounding rectangles delimit the visible nose, including the skids, in the reference crop.
LAYOUT={
    "front":("712",(33,41,409,571),(444,610)),
    "side":("n03",(39,25,630,319),(650,357)),
    "top":("m17",(30,53,349,566),(410,607)),
    "oblique":("700",(25,44,374,560),(434,608)),
}
def panel(im,extent,size):
    x,y,X,Y=extent;w,h=size
    scale=min((w-24)/(X-x),(h-24)/(Y-y))
    cx,cy=(x+X)/2,(y+Y)/2
    return im.transform(size,Image.Transform.AFFINE,
                        (1/scale,0,cx-w/(2*scale),0,1/scale,cy-h/(2*scale)),
                        Image.Resampling.BICUBIC)
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--render-dir",type=Path,default=Path(os.environ.get("N1C_RENDER_DIR",str(Path(gettempdir())/"n1c_render"))))
    parser.add_argument("--out",type=Path,default=DEST)
    args=parser.parse_args();args.out.mkdir(parents=True,exist_ok=True)
    only=[v for v in os.environ.get("N1C_VIEWS","").split(",") if v]
    for view,(ref,box,size) in LAYOUT.items():
        if only and view not in only:continue
        renders=[Image.open(args.render_dir/f"{view}_{mode}.png").convert("RGB") for mode in ("clay","colour")]
        extent=renders[0].convert("L").point(lambda v:255 if v>14 else 0).getbbox()
        if not extent:raise ValueError(f"Empty clay render: {view}")
        w,h=size;plate=Image.new("RGB",(3*w+4,h+40),(22,26,29))
        draw=ImageDraw.Draw(plate)
        for i,(im,b,label) in enumerate(zip([crop(ref),*renders],[box,extent,extent],
                                             ["PHOTO    /    bg_"+ref,"CLAY    /    relief","COLOUR    /    parts"])):
            x=i*(w+2);plate.paste(panel(im,b,size),(x,0))
            draw.text((x+12,h+12),label,fill=(234,235,229),font=ImageFont.truetype("arial.ttf",15))
        plate.save(args.out/f"compare_{view}.jpg",quality=94,subsampling=0)
if __name__=="__main__":main()
