import sys, os
from PIL import Image, ImageDraw
HERE=os.path.dirname(os.path.abspath(__file__))
frames=[int(x) for x in sys.argv[1].split(',')]
cols=int(sys.argv[2]) if len(sys.argv)>2 else 2
tw=int(sys.argv[3]) if len(sys.argv)>3 else 640
th=int(tw*564/1280)
rows=(len(frames)+cols-1)//cols
sheet=Image.new('RGB',(tw*cols+ (cols-1)*4, (th+18)*rows),(15,15,15))
d=ImageDraw.Draw(sheet)
for i,f in enumerate(frames):
    im=Image.open(os.path.join(HERE,'ref',f'{f:04d}.jpg')).convert('RGB').resize((tw,th),Image.LANCZOS)
    x=(i%cols)*(tw+4); y=(i//cols)*(th+18)
    sheet.paste(im,(x,y+18)); d.text((x+4,y+3),str(f),fill=(240,240,240))
out=os.path.join(HERE,'cmp',f'contact_ref_{frames[0]}_{frames[-1]}.jpg')
os.makedirs(os.path.dirname(out),exist_ok=True)
sheet.save(out,quality=90); print(out, sheet.size)
