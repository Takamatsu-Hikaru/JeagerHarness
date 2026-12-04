"""Local compare sheet (used until tools/compare.py exists).
usage: python compare_local.py <frames comma> [quality]"""
import sys, os
from PIL import Image, ImageDraw
HERE=os.path.dirname(os.path.abspath(__file__))
frames=[int(x) for x in (sys.argv[1] if len(sys.argv)>1 else '587').split(',')]
quality=sys.argv[2] if len(sys.argv)>2 else 'preview'
rows=[]
for f in frames:
    ref=Image.open(os.path.join(HERE,'ref',f'{f:04d}.jpg')).convert('RGB')
    p=os.path.join(HERE,'out',quality,f'{f:04d}.png')
    if not os.path.exists(p):
        print('missing',p); continue
    ren=Image.open(p).convert('RGB').resize(ref.size, Image.LANCZOS)
    lab=Image.new('RGB',(ref.width, 24),(10,10,10))
    ImageDraw.Draw(lab).text((6,5),f'{f:04d}  reference (top) / render (bottom)', fill=(230,230,230))
    rows.append((ref,lab,ren))
W=rows[0][0].width; H=sum(r[0].height+r[1].height+r[2].height+6 for r in rows)
sheet=Image.new('RGB',(W,H),(0,0,0)); y=0
for ref,lab,ren in rows:
    sheet.paste(ref,(0,y)); y+=ref.height
    sheet.paste(lab,(0,y)); y+=lab.height
    sheet.paste(ren,(0,y)); y+=ren.height+6
out=os.path.join(HERE,'cmp',f'cmp_local_{quality}.jpg')
os.makedirs(os.path.dirname(out),exist_ok=True)
sheet.save(out, quality=88)
print(out, sheet.size)
