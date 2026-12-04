import sys, os
from PIL import Image
HERE=os.path.dirname(os.path.abspath(__file__))
# crop.py frame x0 y0 x1 y1 scale outname
f=int(sys.argv[1]); x0,y0,x1,y1=[float(v) for v in sys.argv[2:6]]; sc=float(sys.argv[6]); out=sys.argv[7]
im=Image.open(os.path.join(HERE,'ref',f'{f:04d}.jpg')).convert('RGB')
W,H=im.size
box=(int(x0*W),int(y0*H),int(x1*W),int(y1*H))
c=im.crop(box); c=c.resize((int(c.width*sc),int(c.height*sc)),Image.LANCZOS)
p=os.path.join(HERE,'cmp',out); c.save(p,quality=92); print(p,c.size)
