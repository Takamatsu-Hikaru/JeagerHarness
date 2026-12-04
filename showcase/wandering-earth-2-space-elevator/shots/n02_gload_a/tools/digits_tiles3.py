import sys
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter
shot, fa, fb = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
x0,y0,x1,y1 = 640,108,865,196
sc=3; cols=3; rows=4; per=cols*rows
frames=list(range(fa,fb+1))
tw,th=(x1-x0)*sc,(y1-y0)*sc
for part in range((len(frames)+per-1)//per):
    chunk=frames[part*per:(part+1)*per]
    sheet=Image.new("RGB",(cols*(tw+10)+60,rows*(th+22)+10),(15,15,15))
    d=ImageDraw.Draw(sheet)
    for i,f in enumerate(chunk):
        im=Image.open(f"shots/{shot}/ref/{f:04d}.jpg").convert("RGB")
        c=im.crop((x0,y0,x1,y1)).resize((tw,th),Image.LANCZOS)
        c=ImageEnhance.Contrast(c).enhance(1.5).filter(ImageFilter.UnsharpMask(2,150,3))
        cx,cy=(i%cols)*(tw+10)+60,(i//cols)*(th+22)+10
        sheet.paste(c,(cx,cy+16))
        d.text((cx+4,cy),f"{f}",fill=(255,255,0))
    out=f"shots/{shot}/ref/digits_t{part}.png"
    sheet.save(out); print(out, sheet.size)
