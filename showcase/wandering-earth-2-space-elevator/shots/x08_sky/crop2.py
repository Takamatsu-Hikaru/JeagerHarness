import sys, os
from PIL import Image
HERE=os.path.dirname(os.path.abspath(__file__))
# crop2.py ref|full|final f x0 y0 x1 y1 scale out
src,f=sys.argv[1],int(sys.argv[2]); x0,y0,x1,y1=[float(v) for v in sys.argv[3:7]]; sc=float(sys.argv[7]); out=sys.argv[8]
p=os.path.join(HERE,'ref' if src=='ref' else os.path.join('out',src),f'{f:04d}.'+('jpg' if src=='ref' else 'png'))
im=Image.open(p).convert('RGB'); W,H=im.size
c=im.crop((int(x0*W),int(y0*H),int(x1*W),int(y1*H))); c=c.resize((int(c.width*sc),int(c.height*sc)),Image.LANCZOS)
q=os.path.join(HERE,'cmp',out); c.save(q,quality=92); print(q,c.size)
