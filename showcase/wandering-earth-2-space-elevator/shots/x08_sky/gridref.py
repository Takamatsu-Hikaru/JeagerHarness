import sys, os
from PIL import Image, ImageDraw
HERE=os.path.dirname(os.path.abspath(__file__))
for f in [int(x) for x in sys.argv[1].split(',')]:
    im=Image.open(os.path.join(HERE,'ref',f'{f:04d}.jpg')).convert('RGB')
    W,H=im.size; d=ImageDraw.Draw(im)
    for i in range(1,10):
        x=int(W*i/10); d.line([(x,0),(x,H)],fill=(255,0,0),width=1)
        y=int(H*i/10); d.line([(0,y),(W,y)],fill=(255,0,0),width=1)
    for i in range(1,10):
        d.text((int(W*i/10)+3,4),f'{i/10:.1f}',fill=(255,80,80))
        d.text((4,int(H*i/10)+2),f'{i/10:.1f}',fill=(255,80,80))
    out=os.path.join(HERE,'cmp',f'grid_{f:04d}.jpg'); im.save(out,quality=92); print(out)
