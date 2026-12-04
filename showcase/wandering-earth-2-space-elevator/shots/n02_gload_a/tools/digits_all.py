import sys
from PIL import Image, ImageDraw, ImageEnhance
shot, fa, fb = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
x0,y0,x1,y1 = 575,152,800,248
sc=4
for part in range(2):
    frames = list(range(fa, fb+1))[part*22:(part+1)*22]
    if not frames: continue
    w,h = (x1-x0)*sc, (y1-y0)*sc
    sheet = Image.new("RGB",(w+80,(h+6)*len(frames)),(20,20,20))
    d=ImageDraw.Draw(sheet)
    for i,f in enumerate(frames):
        im=Image.open(f"shots/{shot}/ref/{f:04d}.jpg").convert("RGB")
        c=im.crop((x0,y0,x1,y1)).resize((w,h),Image.LANCZOS)
        c=ImageEnhance.Contrast(c).enhance(1.4)
        sheet.paste(c,(80,i*(h+6)))
        d.text((6,i*(h+6)+h//2),str(f),fill=(255,255,0))
    out=f"shots/{shot}/ref/digits_all_{part}.png"
    sheet.save(out); print(out, sheet.size)
