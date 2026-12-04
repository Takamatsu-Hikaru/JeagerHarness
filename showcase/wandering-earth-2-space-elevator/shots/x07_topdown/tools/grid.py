import cv2, numpy as np, sys
frames=[int(x) for x in sys.argv[1].split(',')]
cols=int(sys.argv[2]) if len(sys.argv)>2 else 3
ims=[]
for f in frames:
    im=cv2.imread(f'shots/x07_topdown/ref/{f:04d}.jpg')
    im=cv2.resize(im,(640,282))
    cv2.putText(im,str(f),(10,30),cv2.FONT_HERSHEY_SIMPLEX,0.9,(0,0,255),2)
    ims.append(im)
rows=[]
for i in range(0,len(ims),cols):
    r=ims[i:i+cols]
    while len(r)<cols: r.append(np.zeros_like(ims[0]))
    rows.append(np.hstack(r))
out=np.vstack(rows)
cv2.imwrite('shots/x07_topdown/tools/grid.jpg',out,[cv2.IMWRITE_JPEG_QUALITY,90])
print(out.shape)
