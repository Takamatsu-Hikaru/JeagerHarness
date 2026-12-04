"""Compare the same native film and render pixels at each front pod."""
from pathlib import Path
import argparse
from PIL import Image, ImageDraw, ImageFont

CAR = Path(__file__).resolve().parents[1]
SHOT = CAR.parents[1] / "shots/x03_platform"

ROWS = [(255,"Left",240,320), (255,"Right",711,320),
        (293,"Left",240,320), (293,"Right",739,320)]
W, H = 223, 244


def crop(path, x, y):
    with Image.open(path) as source:
        if source.size != (1280, 564):
            raise ValueError(f"Expected a final-size source at {path}")
        return source.convert("RGB").crop((x,y,x+W,y+H))


def sheet(out, labels, stacks):
    width, height = W*2, H*2
    gutter, margin, header = 6, 12, 32
    text = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 21)
    board = Image.new("RGB",(margin*2+3*width+2*gutter,header+len(ROWS)*(height+header)+margin),(24,27,28))
    draw = ImageDraw.Draw(board)
    for j, label in enumerate(labels):
        draw.text((margin+j*(width+gutter),3),label,font=text,fill="white")
    for i,((f,side,_,_),row) in enumerate(zip(ROWS,stacks)):
        y = header+i*(height+header)
        for j,im in enumerate(row):
            board.paste(im.resize((width,height),Image.Resampling.LANCZOS),(margin+j*(width+gutter),y))
        draw.text((margin,y+height+2),f"{f:04}   {side} front",font=text,fill=(191,201,200))
    board.save(out,quality=94,subsampling=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture-from", type=Path, help="Initialize the before atlas from a directory of archived NNNN.png frames.")
    parser.add_argument("--out",type=Path,default=CAR/"preview/pod_top_r1.jpg")
    args=parser.parse_args()
    before_path=CAR/"ref_crops/pod_top_x03_r2.png"
    if args.capture_from:
        if before_path.exists():
            raise FileExistsError(before_path)
        before=Image.new("RGB",(W,H*len(ROWS)))
        for i,(f,_,x,y) in enumerate(ROWS):
            before.paste(crop(args.capture_from/f"{f:04}.png",x,y),(0,i*H))
        before.save(before_path)
    before=Image.open(before_path)
    stacks=[]
    for i,(f,_,x,y) in enumerate(ROWS):
        stacks.append((crop(SHOT/f"ref/{f:04}.jpg",x,y),
                       before.crop((0,i*H,W,(i+1)*H)),
                       crop(SHOT/f"out/final/{f:04}.png",x,y)))
    sheet(args.out,["Film","Before  /  x03 round 2","After  /  shared pod assembly"],stacks)


if __name__=="__main__":
    main()


