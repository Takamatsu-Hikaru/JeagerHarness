import sys, os
from PIL import Image, ImageDraw
HERE=os.path.dirname(os.path.abspath(__file__))
frames=[int(x) for x in sys.argv[1].split(',')]
d=sys.argv[2] if len(sys.argv)>2 else 'full'
rows=[]
for f in frames:
    ref=Image.open(os.path.join(HERE,'ref',f'{f:04d}.jpg')).convert('RGB')
    ren=Image.open(os.path.join(HERE,'out',d,f'{f:04d}.png')).convert('RGB')
    lab=Image.new('RGB',(1280,20),(8,8,8)); dr=ImageDraw.Draw(lab)
    dr.text((6,4),f'{f:04d} REF',fill=(240,240,240)); dr.text((646,4),f'{f:04d} RENDER',fill=(240,240,240))
    rows.append((ref,ren,lab))
H=sum(r[0].height*2+r[2].height+6 for r in rows)
sheet=Image.new('RGB',(1280,H),(0,0,0)); y=0
for ref,ren,lab in rows:
    sheet.paste(ref,(0,y)); y+=564
    sheet.paste(ren,(0,y)); y+=564
    sheet.paste(lab,(0,y)); y+=26
out=os.path.join(HERE,'cmp',f'cmpfull_{d}_{frames[0]}.jpg'); sheet.save(out,quality=90)
print(out,sheet.size)
